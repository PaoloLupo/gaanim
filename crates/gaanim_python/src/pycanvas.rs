//! Python scene facade and its visual canvas configuration.

use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use pyo3::prelude::*;
use pyo3::types::{PyAny, PyDict, PySequence, PyTuple};

use gaanim_api::canvas::{
    AngleDimensionOptions, BadgeSpec, BannerPosition, BannerSpec, BooleanRule,
    CameraConstraintHandle, CanvasEndpoint, CanvasRay, CanvasTheme, CardSpec, ChipSpec,
    CurveControl, CurveElement, DimensionExtensionStyle, DimensionOptions, EditorialAlign,
    EditorialAppearance, EditorialStyle, EditorialVariant, ImageCrop, ImageFit, ImageOptions,
    LottieOptions, LowerThirdSide, LowerThirdSpec, PlayItem, PresentationBrand, QuoteCardSpec,
    SceneModel as ApiCanvas, SectionHeaderSpec, SegmentHandle, StatCardSpec, SurroundingRectHandle,
    ThemeFont, VideoOptions,
};

use crate::brush::PyPaint;
use crate::color::{PyColor, PyColorMapArg};
use crate::py3d::{PyMaterial3D, PyPrimitive3D};
use crate::pydrawable::{PyAnchorPoint, PyCanvasAnim, PyDrawable};
use crate::pylayout::{PyAnchor, PyBox, PyConstraintSet, PyLayoutConstraint};
use crate::pystyle::{PyAxesStyle, PyStyle};
use crate::pytext::{PyText, PyTextFlow, PyTextSelection, PyTextStyle, build_text_spec};
use crate::transition::PyTransitionType;
use crate::visualization::{PyParameter, PyVariable, extract_scalar_source};
use gaanim_layout::{Align, LayoutNodeKind};

/// The options of a video drawable, from the arguments the media factories
/// share.
#[allow(clippy::too_many_arguments)]
fn video_options(
    width: Option<f64>,
    height: Option<f64>,
    fit: &str,
    crop: Option<(f64, f64, f64, f64)>,
    quality: &str,
    offset: f64,
    duration: Option<f64>,
    looping: bool,
    speed: f64,
    audio: bool,
    volume: f64,
) -> PyResult<VideoOptions> {
    let fit = match fit {
        "contain" => ImageFit::Contain,
        "cover" => ImageFit::Cover,
        "stretch" => ImageFit::Stretch,
        _ => {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "fit must be 'contain', 'cover', or 'stretch'",
            ));
        }
    };
    Ok(VideoOptions {
        image: ImageOptions {
            width,
            height,
            fit,
            crop: crop.map(|(x, y, width, height)| ImageCrop {
                x,
                y,
                width,
                height,
            }),
            quality: image_quality(quality)?,
        },
        offset,
        duration,
        looping,
        speed,
        audio,
        volume,
    })
}

/// The Python exception of a failed video, animated image or sequence.
fn video_load_error(error: gaanim_api::canvas::VideoLoadError) -> PyErr {
    use gaanim_api::canvas::FramesError;
    use gaanim_api::canvas::VideoLoadError;
    match &error {
        VideoLoadError::Options(_)
        | VideoLoadError::InvalidNumber { .. }
        | VideoLoadError::OffsetOutOfRange
        | VideoLoadError::DurationOutOfRange
        | VideoLoadError::Frames(
            FramesError::Decode { .. }
            | FramesError::Empty { .. }
            | FramesError::TooLarge { .. }
            | FramesError::NoFiles
            | FramesError::SizeMismatch { .. }
            | FramesError::InvalidFps
            | FramesError::InvalidPattern { .. },
        ) => pyo3::exceptions::PyValueError::new_err(error.to_string()),
        VideoLoadError::Frames(FramesError::NoMatches { .. }) => {
            pyo3::exceptions::PyFileNotFoundError::new_err(error.to_string())
        }
        VideoLoadError::Frames(FramesError::Read { source, .. })
            if source.kind() == std::io::ErrorKind::NotFound =>
        {
            pyo3::exceptions::PyFileNotFoundError::new_err(error.to_string())
        }
        VideoLoadError::Frames(FramesError::Read { .. }) => {
            pyo3::exceptions::PyOSError::new_err(error.to_string())
        }
        _ => pyo3::exceptions::PyRuntimeError::new_err(error.to_string()),
    }
}

pub(crate) fn image_quality(value: &str) -> PyResult<gaanim_core::peniko::ImageQuality> {
    match value {
        "low" => Ok(gaanim_core::peniko::ImageQuality::Low),
        "medium" => Ok(gaanim_core::peniko::ImageQuality::Medium),
        "high" => Ok(gaanim_core::peniko::ImageQuality::High),
        _ => Err(pyo3::exceptions::PyValueError::new_err(
            "quality must be 'low', 'medium', or 'high'",
        )),
    }
}

/// Folder of the Python file that called into Gaanim.
fn caller_directory(py: Python<'_>) -> PyResult<PathBuf> {
    let frame = py.import("inspect")?.call_method0("currentframe")?;
    let filename = frame
        .getattr("f_code")?
        .getattr("co_filename")?
        .extract::<String>()?;
    let directory = PathBuf::from(filename)
        .parent()
        .map(std::path::Path::to_path_buf)
        .unwrap_or_default();
    Ok(std::path::absolute(&directory).unwrap_or(directory))
}

/// The nearest `gaanim.toml` in `start` or one of its parent folders, as
/// `git` finds `.git`: a module deep inside a project still loads the
/// project's manifest.
fn find_manifest_upward(start: &std::path::Path) -> Option<PathBuf> {
    start
        .ancestors()
        .map(|directory| directory.join("gaanim.toml"))
        .find(|manifest| manifest.is_file())
}

/// The relay session of the project the calling script belongs to (or of
/// its folder, outside a project): the relay its `[polls] relay` or the user
/// set, and the session code kept for that project on this computer.
fn resolve_poll_session(py: Python<'_>) -> PyResult<gaanim_api::canvas::PollSession> {
    let directory = caller_directory(py)?;
    let (scope, project_relay) = gaanim_project::relay::scope_of(&directory);
    let relay = gaanim_project::relay::resolve(project_relay.as_deref()).map(|(url, _)| url);
    let session = gaanim_project::relay::session_for(&scope)
        .map_err(pyo3::exceptions::PyRuntimeError::new_err)?;
    Ok(gaanim_api::canvas::PollSession {
        relay,
        code: session.code,
    })
}

fn default_project_manifest(py: Python<'_>) -> PyResult<PathBuf> {
    let directory = caller_directory(py)?;
    find_manifest_upward(&directory).ok_or_else(|| {
        pyo3::exceptions::PyRuntimeError::new_err(format!(
            "no gaanim.toml in {} or any parent folder; pass its path, e.g. \
             scene.assets.load_project(\"path/to/gaanim.toml\")",
            directory.display()
        ))
    })
}

/// Folder used when `gaanim.toml` omits `assets_dir`; matches the default of
/// `gaanim_project::resolve_project` and the `gaanim init` scaffold.
const DEFAULT_ASSETS_DIR: &str = "assets";

/// A relative file read outside a scene (a post-process, transition,
/// shader background or theme font) is found where a scene without an asset folder finds
/// its assets: in the working directory, then in the calling script's
/// `assets` folder, then beside the script.
pub(crate) fn script_asset_path(py: Python<'_>, path: PathBuf) -> PathBuf {
    if path.is_absolute() || path.exists() {
        return path;
    }
    let Ok(directory) = caller_directory(py) else {
        return path;
    };
    let shared = workspace_asset_roots(&directory);
    [directory.join(DEFAULT_ASSETS_DIR), directory]
        .into_iter()
        .chain(shared)
        .map(|folder| folder.join(&path))
        .find(|candidate| candidate.exists())
        .unwrap_or(path)
}

/// The shared asset folders of the workspace `directory` belongs to, where
/// a relative path is looked up after the scene's own folders.
fn workspace_asset_roots(directory: &std::path::Path) -> Vec<PathBuf> {
    gaanim_project::locate_folder(directory)
        .ok()
        .and_then(|location| location.workspace)
        .map(|workspace| workspace.asset_roots)
        .unwrap_or_default()
}

/// The project of the script being run (`sys.argv[0]`), for a
/// `load_project()` called from `directory` whose nearest manifest is that
/// project's or its workspace's, or that has none: a shared module of a
/// workspace then loads the member that runs, not the workspace.
fn running_project(
    py: Python<'_>,
    directory: &std::path::Path,
) -> Option<gaanim_project::ResolvedProject> {
    let script = py
        .import("sys")
        .ok()?
        .getattr("argv")
        .ok()?
        .get_item(0)
        .ok()?
        .extract::<String>()
        .ok()?;
    let project = gaanim_project::find_project_for_script(std::path::Path::new(&script))?;
    let applies = match find_manifest_upward(directory) {
        None => true,
        Some(nearest) => {
            let nearest = nearest.canonicalize().unwrap_or(nearest);
            nearest == project.manifest_path
                || project
                    .workspace
                    .as_ref()
                    .is_some_and(|workspace| workspace.manifest_path == nearest)
        }
    };
    applies.then_some(project)
}

/// Read the top-level `assets_dir` string from a project manifest, falling
/// back to [`DEFAULT_ASSETS_DIR`] when the key is absent. A present key whose
/// value is not a single- or double-quoted string is an error rather than a
/// silent fallback.
fn manifest_assets_dir(source: &str) -> Result<String, String> {
    for line in source.lines() {
        let line = line.trim();
        if line.starts_with('[') {
            break;
        }
        let Some(value) = line
            .strip_prefix("assets_dir")
            .and_then(|rest| rest.trim_start().strip_prefix('='))
        else {
            continue;
        };
        let value = value.trim();
        let parsed = value
            .chars()
            .next()
            .filter(|quote| matches!(quote, '"' | '\''))
            .and_then(|quote| {
                let body = &value[1..];
                let close = body.find(quote)?;
                let rest = body[close + 1..].trim_start();
                (rest.is_empty() || rest.starts_with('#')).then(|| body[..close].to_owned())
            });
        return parsed.ok_or_else(|| format!("assets_dir must be a quoted string, got `{value}`"));
    }
    Ok(DEFAULT_ASSETS_DIR.to_owned())
}

#[pyclass(name = "PointRef", module = "gaanim_core", frozen, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyPointRef(pub gaanim_api::canvas::PointRef);

fn reactive_scalar(value: Bound<'_, PyAny>) -> PyResult<(gaanim_api::canvas::DrawableHandle, f64)> {
    if let Ok(parameter) = value.extract::<PyRef<'_, PyParameter>>() {
        Ok((
            parameter.inner.drawable().clone(),
            parameter.inner.current(),
        ))
    } else if let Ok(variable) = value.extract::<PyRef<'_, PyVariable>>() {
        Ok((
            variable.parameter.inner.drawable().clone(),
            variable.parameter.inner.current(),
        ))
    } else {
        Err(pyo3::exceptions::PyTypeError::new_err(
            "tracker must be a Parameter or Variable",
        ))
    }
}

#[pyclass(name = "Dimension", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PyDimension {
    line: PyDrawable,
    extensions: PyDrawable,
    label: Option<PyDrawable>,
    number: Option<PyDrawable>,
    unit: Option<PyDrawable>,
}

#[pyclass(name = "AngleDimension", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PyAngleDimension {
    arc: PyDrawable,
    arrows: PyDrawable,
    extensions: PyDrawable,
    label: Option<PyDrawable>,
    number: Option<PyDrawable>,
    unit: Option<PyDrawable>,
}

#[pyclass(name = "SurroundingRect", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PySurroundingRect {
    handle: SurroundingRectHandle,
    scene: Arc<Mutex<ApiCanvas>>,
}

impl PySurroundingRect {
    fn initializer(
        handle: SurroundingRectHandle,
        scene: Arc<Mutex<ApiCanvas>>,
    ) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(handle.drawable.clone()))
            .add_subclass(Self { handle, scene })
    }
}

#[pyclass(name = "ParallaxLayer", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PyParallaxLayer {
    layer: gaanim_api::canvas::DrawableHandle,
    depth: f64,
    scene: Arc<Mutex<ApiCanvas>>,
}

#[pymethods]
impl PyParallaxLayer {
    /// Move drawables into the layer, keeping their current place.
    #[pyo3(signature = (drawable, *others))]
    fn add<'py>(
        slf: PyRef<'py, Self>,
        drawable: &PyDrawable,
        others: &Bound<'_, PyTuple>,
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        let members = drawable_args(drawable, others)?;
        {
            let mut scene = slf.scene.lock().expect("scene canvas poisoned");
            for member in &members {
                scene
                    .add_to_parallax_layer(&slf.layer, member)
                    .map_err(pyo3::exceptions::PyValueError::new_err)?;
            }
        }
        Ok(slf)
    }

    #[getter]
    fn depth(&self) -> f64 {
        self.depth
    }
}

pub(crate) fn bounds_targets(
    value: &Bound<'_, PyAny>,
) -> PyResult<
    Vec<(
        gaanim_api::canvas::BoundsTarget,
        gaanim_api::canvas::DrawableHandle,
    )>,
> {
    fn one(
        value: &Bound<'_, PyAny>,
    ) -> PyResult<(
        gaanim_api::canvas::BoundsTarget,
        gaanim_api::canvas::DrawableHandle,
    )> {
        if let Ok(selection) = value.extract::<PyRef<'_, PyTextSelection>>() {
            return Ok((selection.bounds_target(), selection.owner().clone()));
        }
        if let Ok(drawable) = value.extract::<PyRef<'_, PyDrawable>>() {
            return Ok((drawable.0.bounds_target(), drawable.0.clone()));
        }
        Err(pyo3::exceptions::PyTypeError::new_err(
            "targets must contain only Drawable or TextSelection values",
        ))
    }

    if let Ok(target) = one(value) {
        return Ok(vec![target]);
    }
    let sequence = value.cast::<PySequence>().map_err(|_| {
        pyo3::exceptions::PyTypeError::new_err(
            "targets must be a Drawable, TextSelection, or a non-empty sequence of them",
        )
    })?;
    let mut result = Vec::new();
    for item in sequence.try_iter()? {
        result.push(one(&item?)?);
    }
    if result.is_empty() {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "targets must contain at least one value",
        ));
    }
    Ok(result)
}

pub(crate) fn surrounding_padding(value: Option<Bound<'_, PyAny>>) -> PyResult<[f64; 4]> {
    let padding = if let Some(value) = value {
        if let Ok(all) = value.extract::<f64>() {
            [all; 4]
        } else if let Ok((vertical, horizontal)) = value.extract::<(f64, f64)>() {
            [vertical, horizontal, vertical, horizontal]
        } else if let Ok((top, right, bottom, left)) = value.extract::<(f64, f64, f64, f64)>() {
            [top, right, bottom, left]
        } else {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "padding must be a scalar, (vertical, horizontal), or (top, right, bottom, left)",
            ));
        }
    } else {
        [0.12; 4]
    };
    if padding
        .iter()
        .any(|value| !value.is_finite() || *value < 0.0)
    {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "padding must contain finite non-negative values",
        ));
    }
    Ok(padding)
}

#[pymethods]
impl PySurroundingRect {
    /// Move and resize this frame to new live drawable or text-selection bounds.
    fn retarget(&self, targets: &Bound<'_, PyAny>) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let targets = bounds_targets(targets)?;
        let canvas = self.scene.lock().expect("scene canvas poisoned");
        if targets
            .iter()
            .any(|(_, target)| !canvas.owns_drawable(target))
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "every surrounding_rect target must belong to this Scene",
            ));
        }
        drop(canvas);
        let targets = targets.into_iter().map(|(target, _)| target).collect();
        Ok(PyCanvasAnim {
            inner: self
                .handle
                .retarget(targets, None)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?,
        })
    }
}

impl PyAngleDimension {
    fn initializer(handle: gaanim_api::canvas::AngleDimensionHandle) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(handle.drawable)).add_subclass(Self {
            arc: PyDrawable(handle.arc),
            arrows: PyDrawable(handle.arrows),
            extensions: PyDrawable(handle.extensions),
            label: handle.label.map(PyDrawable),
            number: handle.number.map(PyDrawable),
            unit: handle.unit.map(PyDrawable),
        })
    }
}

#[pymethods]
impl PyAngleDimension {
    #[getter]
    fn arc(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.arc.clone())
    }
    #[getter]
    fn arrows(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.arrows.clone())
    }
    #[getter]
    fn extensions(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.extensions.clone())
    }
    #[getter]
    fn label(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.label.clone())
    }
    #[getter]
    fn number(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.number.clone())
    }
    #[getter]
    fn unit(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.unit.clone())
    }
}

#[pyclass(name = "Support", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PySupport {
    joint: PyDrawable,
    body: PyDrawable,
    ground: PyDrawable,
    rollers: PyDrawable,
    guides: PyDrawable,
    hatching: PyDrawable,
}

#[pyclass(name = "ForceVector", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone)]
pub struct PyForceVector {
    shaft: PyDrawable,
    head: PyDrawable,
    label: Option<PyDrawable>,
    number: Option<PyDrawable>,
    unit: Option<PyDrawable>,
}

impl PyForceVector {
    fn initializer(handle: gaanim_api::canvas::ForceVectorHandle) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(handle.drawable)).add_subclass(Self {
            shaft: PyDrawable(handle.shaft),
            head: PyDrawable(handle.head),
            label: handle.label.map(PyDrawable),
            number: handle.number.map(PyDrawable),
            unit: handle.unit.map(PyDrawable),
        })
    }
}

#[pymethods]
impl PyForceVector {
    #[getter]
    fn shaft(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.shaft.clone())
    }
    #[getter]
    fn head(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.head.clone())
    }
    #[getter]
    fn label(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.label.clone())
    }
    #[getter]
    fn number(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.number.clone())
    }
    #[getter]
    fn unit(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.unit.clone())
    }
}

impl PySupport {
    fn initializer(handle: gaanim_api::canvas::SupportHandle) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(handle.drawable)).add_subclass(Self {
            joint: PyDrawable(handle.joint),
            body: PyDrawable(handle.body),
            ground: PyDrawable(handle.ground),
            rollers: PyDrawable(handle.rollers),
            guides: PyDrawable(handle.guides),
            hatching: PyDrawable(handle.hatching),
        })
    }
}

#[pymethods]
impl PySupport {
    #[getter]
    fn joint(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.joint.clone())
    }
    #[getter]
    fn body(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.body.clone())
    }
    #[getter]
    fn ground(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.ground.clone())
    }
    #[getter]
    fn rollers(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.rollers.clone())
    }
    #[getter]
    fn guides(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.guides.clone())
    }
    #[getter]
    fn hatching(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.hatching.clone())
    }
}

impl PyDimension {
    fn initializer(handle: gaanim_api::canvas::DimensionHandle) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(handle.drawable)).add_subclass(Self {
            line: PyDrawable(handle.line),
            extensions: PyDrawable(handle.extensions),
            label: handle.label.map(PyDrawable),
            number: handle.number.map(PyDrawable),
            unit: handle.unit.map(PyDrawable),
        })
    }
}

#[pymethods]
impl PyDimension {
    #[getter]
    fn line(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.line.clone())
    }

    #[getter]
    fn extensions(&self) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.extensions.clone())
    }

    #[getter]
    fn label(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.label.clone())
    }

    #[getter]
    fn number(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.number.clone())
    }

    #[getter]
    fn unit(&self) -> PyResult<Option<PyDrawable>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.unit.clone())
    }
}

fn drawable_args(
    first: &PyDrawable,
    others: &Bound<'_, PyTuple>,
) -> PyResult<Vec<gaanim_api::canvas::DrawableHandle>> {
    let mut drawables = vec![first.0.clone()];
    for item in others.iter() {
        let drawable = item.extract::<PyRef<'_, PyDrawable>>()?;
        drawables.push(drawable.0.clone());
    }
    Ok(drawables)
}

fn parse_curve_elements(commands: &Bound<'_, PyAny>) -> PyResult<Vec<CurveElement>> {
    let mut elements = Vec::new();
    for command in commands.try_iter()? {
        let command = command?;
        let (kind, arguments): (String, Bound<'_, PyAny>) = command.extract()?;
        let arguments: Vec<Bound<'_, PyAny>> = arguments.try_iter()?.collect::<PyResult<_>>()?;
        let (kind, relative) = match kind.as_str() {
            "move" => ("move", false),
            "move_rel" => ("move", true),
            "line" => ("line", false),
            "line_rel" => ("line", true),
            "quad" => ("quad", false),
            "quad_rel" => ("quad", true),
            "cubic" => ("cubic", false),
            "cubic_rel" => ("cubic", true),
            "close" | "close_smooth" => (kind.as_str(), false),
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "unknown path command {kind:?}; expected move, line, quad, cubic, close, or close_smooth (with optional _rel)"
                )));
            }
        };
        let point = |value: &Bound<'_, PyAny>| -> PyResult<(f64, f64)> {
            value.extract().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err("path points must be (x, y) pairs")
            })
        };
        let control = |value: &Bound<'_, PyAny>| -> PyResult<CurveControl> {
            if value.is_none() {
                Ok(CurveControl::None)
            } else if let Ok(name) = value.extract::<&str>() {
                if name == "auto" {
                    Ok(CurveControl::Auto)
                } else {
                    Err(pyo3::exceptions::PyValueError::new_err(
                        "path controls may only use the string 'auto'",
                    ))
                }
            } else {
                point(value).map(CurveControl::Point)
            }
        };
        let element = match (kind, arguments.as_slice()) {
            ("move", [to]) => CurveElement::Move {
                to: point(to)?,
                relative,
            },
            ("line", [to]) => CurveElement::Line {
                to: point(to)?,
                relative,
            },
            ("quad", [handle, to]) => CurveElement::Quad {
                control: control(handle)?,
                to: point(to)?,
                relative,
            },
            ("cubic", [start, end, to]) => CurveElement::Cubic {
                control_start: control(start)?,
                control_end: control(end)?,
                to: point(to)?,
                relative,
            },
            ("close", []) => CurveElement::Close { smooth: false },
            ("close_smooth", []) => CurveElement::Close { smooth: true },
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "invalid arguments for path command {kind:?}"
                )));
            }
        };
        elements.push(element);
    }
    Ok(elements)
}

#[derive(Clone, Copy)]
struct ComponentPalette {
    foreground: gaanim_core::peniko::Color,
    accent: gaanim_core::peniko::Color,
    panel: gaanim_core::peniko::Color,
    header: gaanim_core::peniko::Color,
    rule: gaanim_core::peniko::Color,
}

fn component_palette(scene: &ApiCanvas) -> ComponentPalette {
    use gaanim_core::peniko::Color;

    if let Some(theme) = &scene.theme_style {
        ComponentPalette {
            foreground: theme.palette.foreground,
            accent: theme.palette.accent,
            panel: theme.palette.panel,
            header: theme.palette.header,
            rule: theme.palette.rule,
        }
    } else {
        ComponentPalette {
            foreground: Color::from_rgb8(0xE6, 0xED, 0xF5),
            accent: Color::from_rgb8(0xF2, 0xA5, 0x41),
            panel: Color::from_rgb8(0x10, 0x16, 0x20),
            header: Color::from_rgb8(0x16, 0x2B, 0x46),
            rule: Color::from_rgb8(0x5B, 0x70, 0x88),
        }
    }
}

/// Overlay direct typography keywords on an optional reusable `TextStyle`.
fn label_text_style(
    style: Option<PyTextStyle>,
    font: Option<String>,
    weight: Option<u16>,
    size: Option<f64>,
    color: Option<PyColor>,
) -> gaanim_text::prelude::TextStyle {
    let mut style = style.map(|style| style.0).unwrap_or_default();
    if font.is_some() {
        style.font = font;
    }
    if weight.is_some() {
        style.weight = weight;
    }
    if size.is_some() {
        style.size = size;
    }
    if let Some(color) = color {
        style.color = Some(color.0);
    }
    style
}

fn editorial_style(
    variant: &str,
    appearance: &str,
    color: Option<PyColor>,
    background: Option<PyColor>,
    border: Option<PyColor>,
) -> PyResult<EditorialStyle> {
    let variant = match variant.to_ascii_lowercase().as_str() {
        "neutral" => EditorialVariant::Neutral,
        "accent" => EditorialVariant::Accent,
        "success" => EditorialVariant::Success,
        "warning" => EditorialVariant::Warning,
        "danger" => EditorialVariant::Danger,
        _ => {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "variant must be 'neutral', 'accent', 'success', 'warning', or 'danger'",
            ));
        }
    };
    let appearance = match appearance.to_ascii_lowercase().as_str() {
        "soft" => EditorialAppearance::Soft,
        "solid" => EditorialAppearance::Solid,
        "outline" => EditorialAppearance::Outline,
        _ => {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "appearance must be 'soft', 'solid', or 'outline'",
            ));
        }
    };
    Ok(EditorialStyle {
        variant,
        appearance,
        color: color.map(|color| color.0),
        background: background.map(|color| color.0),
        border: border.map(|color| color.0),
    })
}

fn editorial_error(error: gaanim_api::canvas::EditorialError) -> PyErr {
    pyo3::exceptions::PyValueError::new_err(error.to_string())
}

/// A theme argument: a built-in scheme name or alias, or a `Theme`.
/// `None` is handled by the caller as "no theme".
// Built once per scene or clip, not stored in bulk: boxing the large
// variant would only add indirection.
#[allow(clippy::large_enum_variant)]
pub(crate) enum PyThemeInput {
    /// Keep the scene's default theme (never produced from Python values).
    Default,
    Theme(CanvasTheme),
}

impl<'a, 'py> FromPyObject<'a, 'py> for PyThemeInput {
    type Error = PyErr;

    fn extract(obj: pyo3::Borrowed<'a, 'py, PyAny>) -> Result<Self, Self::Error> {
        if let Ok(name) = obj.extract::<String>() {
            return CanvasTheme::builtin(&name)
                .map(Self::Theme)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()));
        }
        if let Ok(theme) = obj.cast::<PyTheme>() {
            return Ok(Self::Theme(theme.borrow().inner.clone()));
        }
        Err(pyo3::exceptions::PyTypeError::new_err(
            "theme must be a built-in scheme name, Theme, or None",
        ))
    }
}

impl PyThemeInput {
    /// Apply this choice to `canvas`; `None` removes the theme.
    fn apply_to(choice: Option<Self>, canvas: &mut ApiCanvas) {
        match choice {
            Some(Self::Default) => {}
            Some(Self::Theme(theme)) => canvas.apply_theme(theme),
            None => canvas.clear_theme(),
        }
    }
}

/// Reusable colors, typography, and embedded font files for a scene.
#[pyclass(name = "Theme", module = "gaanim_core")]
#[derive(Clone)]
pub struct PyTheme {
    pub(crate) inner: CanvasTheme,
}

#[pymethods]
impl PyTheme {
    /// Create a theme from scratch, from a built-in scheme name, or from
    /// another Theme. Dictionaries override only the supplied semantic roles.
    #[new]
    #[pyo3(signature = (
        base=None,
        *,
        name=None,
        colors=None,
        fonts=None,
        sizes=None,
        text=None,
        styles=None,
        series=None,
        heatmap=None,
        palette=None,
        layout=None,
        font_files=None,
        font_dir=None,
        text_markup=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        py: Python<'_>,
        base: Option<&Bound<'_, PyAny>>,
        name: Option<String>,
        colors: Option<HashMap<String, PyColor>>,
        fonts: Option<HashMap<String, String>>,
        sizes: Option<HashMap<String, f64>>,
        text: Option<&Bound<'_, PyDict>>,
        styles: Option<&Bound<'_, PyDict>>,
        series: Option<Vec<PyColor>>,
        heatmap: Option<Vec<PyColor>>,
        palette: Option<crate::color::PyPaletteArg>,
        layout: Option<HashMap<String, f64>>,
        font_files: Option<HashMap<String, String>>,
        font_dir: Option<std::path::PathBuf>,
        text_markup: Option<bool>,
    ) -> PyResult<Self> {
        let mut theme = match base {
            Some(base) => {
                if let Ok(name) = base.extract::<String>() {
                    CanvasTheme::builtin(&name).map_err(|error| {
                        pyo3::exceptions::PyValueError::new_err(error.to_string())
                    })?
                } else if let Ok(theme) = base.extract::<PyRef<'_, PyTheme>>() {
                    theme.inner.clone()
                } else {
                    return Err(pyo3::exceptions::PyTypeError::new_err(
                        "Theme base must be a built-in scheme name, another Theme, or None",
                    ));
                }
            }
            None => CanvasTheme::custom(name.clone().unwrap_or_else(|| "custom".into())),
        };
        if let Some(name) = name {
            theme.name = name;
        } else if base.is_some_and(|base| base.extract::<PyRef<'_, PyTheme>>().is_ok()) {
            theme.name = format!("{}-derived", theme.name);
        }
        if let Some(colors) = colors {
            let colors = colors
                .into_iter()
                .map(|(role, color)| (role, color.0))
                .collect();
            theme
                .set_colors(&colors)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(fonts) = fonts {
            theme
                .set_fonts(&fonts)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(sizes) = sizes {
            theme
                .set_sizes(&sizes)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(text) = text {
            let mut overlays = HashMap::new();
            for (role, style) in text.iter() {
                let role_name = role.extract::<String>()?;
                let role = match role_name.as_str() {
                    "title" => gaanim_text::prelude::TextRole::Title,
                    "subtitle" => gaanim_text::prelude::TextRole::Subtitle,
                    "kicker" => gaanim_text::prelude::TextRole::Kicker,
                    "heading" => gaanim_text::prelude::TextRole::Heading,
                    "body" => gaanim_text::prelude::TextRole::Body,
                    "caption" => gaanim_text::prelude::TextRole::Caption,
                    "label" => gaanim_text::prelude::TextRole::Label,
                    "math" => gaanim_text::prelude::TextRole::Math,
                    "code" => gaanim_text::prelude::TextRole::Code,
                    _ => {
                        return Err(pyo3::exceptions::PyValueError::new_err(format!(
                            "unknown theme text role '{role_name}'"
                        )));
                    }
                };
                overlays.insert(role, style.extract::<PyTextStyle>()?.0);
            }
            theme
                .set_text_styles(&overlays)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(styles) = styles {
            let mut rules = HashMap::new();
            for (selector, style) in styles.iter() {
                let selector = selector.extract::<String>()?;
                if let Ok(style) = style.extract::<PyStyle>() {
                    rules.insert(selector, style.0);
                } else if let Ok(style) = style.extract::<PyAxesStyle>() {
                    rules.extend(style.expand(&selector));
                } else {
                    return Err(pyo3::exceptions::PyTypeError::new_err(format!(
                        "theme style '{selector}' must be Style or AxesStyle"
                    )));
                }
            }
            theme
                .set_styles(&rules)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(series) = series {
            if series.is_empty() {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "series must contain at least one color",
                ));
            }
            theme.series = series.into_iter().map(|color| color.0).collect();
        }
        if let Some(heatmap) = heatmap {
            if heatmap.len() < 2 {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "heatmap must contain at least two colors",
                ));
            }
            theme.heatmap = heatmap.into_iter().map(|color| color.0).collect();
        }
        if let Some(palette) = palette {
            theme.categorical = palette.0;
        }
        if let Some(layout) = layout {
            theme
                .layout
                .set(&layout)
                .map_err(pyo3::exceptions::PyValueError::new_err)?;
        }
        if let Some(font_files) = font_files {
            for (family, path) in font_files {
                let bytes =
                    std::fs::read(script_asset_path(py, path.clone().into())).map_err(|error| {
                        pyo3::exceptions::PyIOError::new_err(format!(
                            "could not read font file '{path}' for '{family}': {error}"
                        ))
                    })?;
                // Typst finds a font only by the family its file declares,
                // so a key that names another family never reaches it.
                let declared = gaanim_text::prelude::declared_families(&bytes);
                if let Some(real) = declared.first()
                    && !declared
                        .iter()
                        .any(|name| name.to_lowercase() == family.to_lowercase())
                {
                    let message = format!(
                        "Theme font_files: '{path}' declares the family {real:?}, not \
                         {family:?}; texts find this font only by its own family, so use \
                         {real:?} as the key and in fonts="
                    );
                    let category = py.get_type::<pyo3::exceptions::PyUserWarning>();
                    PyErr::warn(
                        py,
                        category.as_any(),
                        &std::ffi::CString::new(message).map_err(|error| {
                            pyo3::exceptions::PyValueError::new_err(error.to_string())
                        })?,
                        1,
                    )?;
                }
                theme.fonts.push(ThemeFont {
                    family,
                    bytes: bytes.into(),
                });
            }
        }
        if let Some(font_dir) = font_dir {
            theme
                .add_font_dir(script_asset_path(py, font_dir.clone()))
                .map_err(|error| {
                    let message =
                        format!("could not load font_dir '{}': {error}", font_dir.display());
                    match error.kind() {
                        std::io::ErrorKind::InvalidData | std::io::ErrorKind::InvalidInput => {
                            pyo3::exceptions::PyValueError::new_err(message)
                        }
                        _ => pyo3::exceptions::PyIOError::new_err(message),
                    }
                })?;
        }
        if let Some(text_markup) = text_markup {
            theme.text_markup = text_markup;
        }
        Ok(Self { inner: theme })
    }

    #[getter]
    fn name(&self) -> &str {
        &self.inner.name
    }

    /// Default markup mode for text that does not pass ``markup=``.
    #[getter]
    fn text_markup(&self) -> bool {
        self.inner.text_markup
    }

    /// Names accepted by `Theme(name)` and `scene.canvas.set_theme(name)`.
    #[staticmethod]
    fn schemes() -> Vec<&'static str> {
        CanvasTheme::BUILTIN_NAMES.to_vec()
    }

    /// Resolve a semantic token for styling manual primitives.
    fn color(&self, role: &str) -> PyResult<PyColor> {
        self.inner
            .color(role)
            .map(PyColor)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Resolve a named spacing/layout token.
    fn layout_token(&self, name: &str) -> PyResult<f64> {
        self.inner
            .layout
            .get(name)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Return contrast and typography warnings. An empty list is presentation-ready.
    fn validate(&self) -> Vec<String> {
        self.inner.validate()
    }

    fn __repr__(&self) -> String {
        format!("Theme({:?})", self.inner.name)
    }
}

/// Visual configuration owned by a [`PyScene`].
///
/// A canvas deliberately has no timeline or mobject factories.  Those belong to
/// `Scene`; this object only controls the viewport shared by that scene.
#[pyclass(name = "Canvas", module = "gaanim_core")]
pub struct PyCanvas {
    inner: Arc<Mutex<ApiCanvas>>,
}

/// A validated audio declaration that starts only when passed to ``Scene.play``.
#[pyclass(name = "Audio", module = "gaanim_core", frozen, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyAudio {
    pub(crate) inner: gaanim_api::canvas::AudioClip,
    canvas: Arc<Mutex<ApiCanvas>>,
}

fn analysis_error(error: gaanim_api::canvas::AudioAnalysisError) -> PyErr {
    use gaanim_api::canvas::AudioAnalysisError as AnalysisError;
    match error {
        AnalysisError::InvalidBand { .. }
        | AnalysisError::InvalidGrid(_)
        | AnalysisError::InvalidDecay(_)
        | AnalysisError::InvalidThreshold(_)
        | AnalysisError::InvalidOnsetGap(_)
        | AnalysisError::InvalidSmoothing(_)
        | AnalysisError::InvalidTempoRange { .. }
        | AnalysisError::InvalidDecibelRange(_) => {
            pyo3::exceptions::PyValueError::new_err(error.to_string())
        }
        _ => pyo3::exceptions::PyRuntimeError::new_err(error.to_string()),
    }
}

/// Both ends of a frequency band, or neither.
fn optional_band(
    method: &str,
    low: Option<f64>,
    high: Option<f64>,
) -> PyResult<Option<(f64, f64)>> {
    match (low, high) {
        (None, None) => Ok(None),
        (Some(low), Some(high)) => Ok(Some((low, high))),
        _ => Err(pyo3::exceptions::PyValueError::new_err(format!(
            "{method} takes both low and high, or neither"
        ))),
    }
}

/// The steady tempo of an audio clip, from ``Audio.tempo``.
#[pyclass(name = "AudioTempo", module = "gaanim_core", frozen)]
pub struct PyAudioTempo {
    #[pyo3(get)]
    bpm: f64,
    #[pyo3(get)]
    offset: f64,
    #[pyo3(get)]
    confidence: f64,
}

#[pymethods]
impl PyAudioTempo {
    fn __repr__(&self) -> String {
        format!(
            "AudioTempo(bpm={:.2}, offset={:.3}, confidence={:.2})",
            self.bpm, self.offset, self.confidence
        )
    }
}

/// A repeating bar pattern in the clip's time, from ``Audio.grid``.
#[pyclass(name = "AudioGrid", module = "gaanim_core", frozen)]
pub struct PyAudioGrid {
    inner: gaanim_api::canvas::AudioGrid,
    canvas: Arc<Mutex<ApiCanvas>>,
}

fn grid_index(value: i64) -> PyResult<u32> {
    u32::try_from(value)
        .map_err(|_| pyo3::exceptions::PyValueError::new_err("grid index out of range"))
}

fn grid_steps(steps: Option<Vec<i64>>) -> PyResult<Option<Vec<u32>>> {
    steps
        .map(|values| values.into_iter().map(grid_index).collect())
        .transpose()
}

#[pymethods]
impl PyAudioGrid {
    #[getter]
    fn bpm(&self) -> f64 {
        self.inner.tempo().bpm
    }

    #[getter]
    fn offset(&self) -> f64 {
        self.inner.tempo().offset
    }

    #[getter]
    fn beats_per_bar(&self) -> u32 {
        self.inner.tempo().beats_per_bar
    }

    #[getter]
    fn confidence(&self) -> Option<f64> {
        self.inner.confidence()
    }

    /// Clip seconds for the selected zero-based steps of every bar.
    #[pyo3(signature = (subdivision=1, *, steps=None))]
    fn times(&self, subdivision: i64, steps: Option<Vec<i64>>) -> PyResult<Vec<f64>> {
        self.inner
            .times(grid_index(subdivision)?, grid_steps(steps)?.as_deref())
            .map_err(analysis_error)
    }

    /// Flash on the selected steps, fading exponentially over decay seconds.
    #[pyo3(signature = (subdivision=1, *, steps=None, decay=0.15))]
    fn pulse(
        &self,
        subdivision: i64,
        steps: Option<Vec<i64>>,
        decay: f64,
    ) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        let source = self
            .inner
            .pulse(
                grid_index(subdivision)?,
                grid_steps(steps)?.as_deref(),
                decay,
            )
            .map_err(analysis_error)?;
        Ok(crate::visualization::PyComputed::time_source(
            &self.canvas,
            source,
        ))
    }

    /// Fraction of the current bar elapsed, zero outside playback.
    fn phase(&self) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(crate::visualization::PyComputed::time_source(
            &self.canvas,
            self.inner.phase(),
        ))
    }
}

/// The analysis of an audio file as plain numbers, from ``Audio.analysis``.
#[pyclass(name = "AudioData", module = "gaanim_core", frozen)]
pub struct PyAudioData {
    analysis: std::sync::Arc<gaanim_api::canvas::AudioAnalysis>,
}

#[pymethods]
impl PyAudioData {
    /// Analysis frames per second of the file.
    #[getter]
    fn frame_rate(&self) -> f64 {
        self.analysis.frame_rate
    }

    /// Seconds of audio in the file.
    #[getter]
    fn duration(&self) -> f64 {
        self.analysis.duration
    }

    /// The file second of every frame.
    #[getter]
    fn times(&self) -> Vec<f64> {
        (0..self.analysis.frames())
            .map(|frame| frame as f64 / self.analysis.frame_rate)
            .collect()
    }

    /// Loudness of every frame, 0 to 1 like ``Audio.level``.
    #[getter]
    fn level(&self) -> Vec<f32> {
        self.analysis.level().values.to_vec()
    }

    /// Loudness of every frame in decibels below the loud end of the file.
    #[getter]
    fn level_db(&self) -> Vec<f32> {
        self.analysis.level_db()
    }

    /// Center frequency, in Hz, of every spectrum bin, lowest first.
    #[getter]
    fn frequencies(&self) -> Vec<f64> {
        self.analysis
            .bin_edges()
            .windows(2)
            .map(|edge| (edge[0] * edge[1]).sqrt())
            .collect()
    }

    /// One row per frame with the amplitude of every bin, 0 to 1 against the
    /// loud end of the whole file, so rows keep the spectrum's shape.
    #[getter]
    fn spectrum(&self) -> Vec<Vec<f32>> {
        let rows: Vec<Vec<f32>> = (0..self.analysis.frames())
            .map(|frame| {
                self.analysis
                    .spectrum_row(frame)
                    .iter()
                    .map(|power| power.sqrt())
                    .collect()
            })
            .collect();
        let reference = self.analysis.loud_end(rows.iter().flatten().copied());
        rows.into_iter()
            .map(|row| {
                row.into_iter()
                    .map(|value| (value / reference).clamp(0.0, 1.0))
                    .collect()
            })
            .collect()
    }

    /// File seconds where a sound starts, or only between ``low`` and
    /// ``high`` Hz.
    #[pyo3(signature = (*, low=None, high=None, threshold=None, min_gap=0.08))]
    fn onsets(
        &self,
        low: Option<f64>,
        high: Option<f64>,
        threshold: Option<f64>,
        min_gap: f64,
    ) -> PyResult<Vec<f64>> {
        self.analysis
            .detect_onsets(optional_band("onsets", low, high)?, threshold, min_gap)
            .map_err(analysis_error)
    }

    /// The amplitude between ``low`` and ``high`` Hz in every frame, 0 to 1
    /// like ``Audio.band``.
    fn band(&self, low: f64, high: f64) -> PyResult<Vec<f32>> {
        Ok(self
            .analysis
            .band(low, high)
            .map_err(analysis_error)?
            .values
            .to_vec())
    }

    fn __repr__(&self) -> String {
        format!(
            "AudioData({} frames at {:.2} fps, {:.2} s)",
            self.analysis.frames(),
            self.analysis.frame_rate,
            self.analysis.duration
        )
    }
}

impl PyAudio {
    /// The clip's analysis packed for a shader and its time uniform, for
    /// `PostProcess.shader(audio=...)`.
    pub(crate) fn shader_input(
        &self,
        py: Python<'_>,
    ) -> PyResult<(
        std::sync::Arc<[[f32; 4]]>,
        crate::visualization::DeferredScalar,
    )> {
        let (data, time) = self.inner.shader_data().map_err(analysis_error)?;
        let computed = Py::new(
            py,
            crate::visualization::PyComputed::time_source(&self.canvas, time),
        )?;
        let time =
            crate::visualization::extract_deferred_scalar(computed.into_bound(py).into_any())?;
        Ok((data, time))
    }
}

#[pymethods]
impl PyAudio {
    /// Loudness of the clip where it plays, from 0 (silence) to 1 (its loud
    /// end), as a signal that animates anything that takes a number; with
    /// `range_db`, on a decibel scale from that far below the loud end.
    #[pyo3(signature = (*, smoothing=0.0, range_db=None))]
    fn level(
        &self,
        smoothing: f64,
        range_db: Option<f64>,
    ) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        let source = self
            .inner
            .level(smoothing, range_db)
            .map_err(analysis_error)?;
        Ok(crate::visualization::PyComputed::time_source(
            &self.canvas,
            source,
        ))
    }

    /// Amplitude of the frequencies between `low` and `high` Hz, from 0 to 1.
    #[pyo3(signature = (low, high, *, smoothing=0.0))]
    fn band(
        &self,
        low: f64,
        high: f64,
        smoothing: f64,
    ) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        let source = self
            .inner
            .band(low, high, smoothing)
            .map_err(analysis_error)?;
        Ok(crate::visualization::PyComputed::time_source(
            &self.canvas,
            source,
        ))
    }

    /// 1 at each onset (a hit, a note, a syllable), decaying to 0 with time
    /// constant `decay` seconds; see `gaanim_core.pyi`.
    #[pyo3(signature = (decay=0.15, *, low=None, high=None, threshold=None, min_gap=0.08))]
    fn pulse(
        &self,
        decay: f64,
        low: Option<f64>,
        high: Option<f64>,
        threshold: Option<f64>,
        min_gap: f64,
    ) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        let band = optional_band("pulse", low, high)?;
        let source = self
            .inner
            .pulse_with(decay, band, threshold, min_gap)
            .map_err(analysis_error)?;
        Ok(crate::visualization::PyComputed::time_source(
            &self.canvas,
            source,
        ))
    }

    /// One signal per log-spaced frequency band, lowest first; see
    /// `gaanim_core.pyi`.
    #[pyo3(signature = (bands=32, *, low=40.0, high=None, smoothing=0.0, normalize="band"))]
    fn spectrum(
        &self,
        bands: usize,
        low: f64,
        high: Option<f64>,
        smoothing: f64,
        normalize: &str,
    ) -> PyResult<Vec<crate::visualization::PyComputed>> {
        crate::custom::ensure_authoring_allowed()?;
        let scale = match normalize {
            "band" => gaanim_api::canvas::SpectrumScale::Band,
            "global" => gaanim_api::canvas::SpectrumScale::Global,
            other => {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "normalize must be \"band\" or \"global\", got {other:?}"
                )));
            }
        };
        if !(1..=256).contains(&bands) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "bands must be between 1 and 256",
            ));
        }
        let sources = self
            .inner
            .spectrum(bands, low, high, smoothing, scale)
            .map_err(analysis_error)?;
        Ok(sources
            .into_iter()
            .map(|source| crate::visualization::PyComputed::time_source(&self.canvas, source))
            .collect())
    }

    /// The loudness (or a band) over the last `span` seconds, oldest first;
    /// see `gaanim_core.pyi`.
    #[pyo3(signature = (points=64, *, span=2.0, low=None, high=None, smoothing=0.0))]
    fn waveform(
        &self,
        points: usize,
        span: f64,
        low: Option<f64>,
        high: Option<f64>,
        smoothing: f64,
    ) -> PyResult<Vec<crate::visualization::PyComputed>> {
        crate::custom::ensure_authoring_allowed()?;
        if !(2..=512).contains(&points) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "points must be between 2 and 512",
            ));
        }
        if !(span.is_finite() && span > 0.0) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "span must be a positive number of seconds",
            ));
        }
        let band = optional_band("waveform", low, high)?;
        let sources = self
            .inner
            .waveform(points, span, band, smoothing)
            .map_err(analysis_error)?;
        Ok(sources
            .into_iter()
            .map(|source| crate::visualization::PyComputed::time_source(&self.canvas, source))
            .collect())
    }

    /// The signed waveform over the last `span` seconds, oldest first; see
    /// `gaanim_core.pyi`.
    #[pyo3(signature = (points=256, *, span=0.05))]
    fn samples(&self, points: usize, span: f64) -> PyResult<Vec<crate::visualization::PyComputed>> {
        crate::custom::ensure_authoring_allowed()?;
        if !(2..=1024).contains(&points) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "points must be between 2 and 1024",
            ));
        }
        if !(span.is_finite() && span > 0.0) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "span must be a positive number of seconds",
            ));
        }
        let sources = self.inner.samples(points, span).map_err(analysis_error)?;
        Ok(sources
            .into_iter()
            .map(|source| crate::visualization::PyComputed::time_source(&self.canvas, source))
            .collect())
    }

    /// Seconds from the clip's start at which a sound starts, in order, or
    /// only between ``low`` and ``high`` Hz.
    #[pyo3(signature = (*, low=None, high=None, threshold=None, min_gap=0.08))]
    fn beats(
        &self,
        low: Option<f64>,
        high: Option<f64>,
        threshold: Option<f64>,
        min_gap: f64,
    ) -> PyResult<Vec<f64>> {
        let band = optional_band("beats", low, high)?;
        self.inner
            .onsets_with(band, threshold, min_gap)
            .map_err(analysis_error)
    }

    /// A steady grid anchored to this clip, estimated unless bpm is supplied.
    #[pyo3(signature = (*, bpm=None, offset=None, beats_per_bar=4))]
    fn grid(
        &self,
        bpm: Option<f64>,
        offset: Option<f64>,
        beats_per_bar: i64,
    ) -> PyResult<PyAudioGrid> {
        Ok(PyAudioGrid {
            inner: self
                .inner
                .grid(bpm, offset, grid_index(beats_per_bar)?)
                .map_err(analysis_error)?,
            canvas: self.canvas.clone(),
        })
    }

    /// The steady tempo of the clip; see `gaanim_core.pyi`.
    #[pyo3(signature = (*, min_bpm=60.0, max_bpm=200.0))]
    fn tempo(&self, min_bpm: f64, max_bpm: f64) -> PyResult<PyAudioTempo> {
        let estimate = self.inner.tempo(min_bpm, max_bpm).map_err(analysis_error)?;
        Ok(PyAudioTempo {
            bpm: estimate.bpm,
            offset: estimate.offset,
            confidence: estimate.confidence,
        })
    }

    /// The analysis of the clip's file as plain numbers.
    fn analysis(&self) -> PyResult<PyAudioData> {
        Ok(PyAudioData {
            analysis: self.inner.analysis().map_err(analysis_error)?,
        })
    }

    /// Seconds the clip plays for: its ``duration``, or the file from its start.
    #[getter]
    fn duration(&self) -> PyResult<f64> {
        self.inner.length().map_err(analysis_error)
    }

    /// Timeline second where the clip last started playing, or ``None``.
    #[getter]
    fn start(&self) -> Option<f64> {
        self.inner.start_time()
    }

    fn __repr__(&self) -> String {
        match self.inner.start_time() {
            Some(start) => format!("Audio(start={start:.3})"),
            None => "Audio(not played)".to_string(),
        }
    }
}

/// A voiceover block whose narration take sets the pace of the scene.
#[pyclass(name = "Voiceover", module = "gaanim_core")]
pub struct PyVoiceover {
    scene: Arc<Mutex<ApiCanvas>>,
    handle: gaanim_api::canvas::VoiceoverHandle,
}

fn voiceover_error(error: gaanim_api::canvas::VoiceoverError) -> PyErr {
    pyo3::exceptions::PyValueError::new_err(error.to_string())
}

/// How a poll asks: several answers, and the picture at `image` (relative
/// to the calling script) read for phones.
fn poll_style(
    py: Python<'_>,
    multiple: bool,
    image: Option<PathBuf>,
) -> PyResult<gaanim_api::canvas::PollStyle> {
    let image = match image {
        Some(path) => {
            let path = if path.is_absolute() {
                path
            } else {
                calling_script_dir(py)?.join(path)
            };
            Some(gaanim_api::canvas::poll_image(&path).map_err(crate::poll::poll_error)?)
        }
        None => None,
    };
    Ok(gaanim_api::canvas::PollStyle { multiple, image })
}

/// Directory of the script calling into the scene API.
fn calling_script_dir(py: Python<'_>) -> PyResult<PathBuf> {
    let frame = py.import("inspect")?.call_method0("currentframe")?;
    let filename = frame
        .getattr("f_code")?
        .getattr("co_filename")?
        .extract::<String>()?;
    Ok(PathBuf::from(filename)
        .parent()
        .map(std::path::Path::to_path_buf)
        .unwrap_or_else(|| PathBuf::from(".")))
}

/// Takes live in `narration/` under the asset directory; scenes without one
/// keep them where [`narration_root`] says.
fn prepare_narration_directory(py: Python<'_>, scene: &mut ApiCanvas) -> PyResult<()> {
    if scene.asset_root.is_none() {
        scene.set_narration_fallback_root(narration_root(&calling_script_dir(py)?));
    }
    Ok(())
}

/// Where `narration/` (the script and the takes) lives for a scene whose
/// script is in `script_dir` and that set no asset folder: the asset folder
/// of the project it belongs to (the nearest `gaanim.toml` above it), as in
/// `gaanim init` projects, unless an older project keeps `narration/` beside
/// the script and not there; outside a project, beside the script.
fn narration_root(script_dir: &std::path::Path) -> PathBuf {
    let assets = find_manifest_upward(script_dir).and_then(|manifest| {
        let source = std::fs::read_to_string(&manifest).ok()?;
        let assets_dir = manifest_assets_dir(&source).ok()?;
        Some(manifest.parent()?.join(assets_dir))
    });
    let narration = gaanim_api::canvas::NARRATION_DIR;
    match assets {
        Some(assets) if assets.join(narration).is_dir() || !script_dir.join(narration).is_dir() => {
            assets
        }
        _ => script_dir.to_path_buf(),
    }
}

impl PyVoiceover {
    fn warn_if_missing(
        &self,
        py: Python<'_>,
        name: &str,
        source: gaanim_api::canvas::MarkerSource,
    ) -> PyResult<()> {
        if source != gaanim_api::canvas::MarkerSource::Missing {
            return Ok(());
        }
        let key = self
            .scene
            .lock()
            .expect("scene canvas poisoned")
            .voiceover_spec(self.handle)
            .key
            .clone();
        let message = format!(
            "voiceover {key:?}: marker {name:?} is not in its text, transcript or tapped \
             markers; the scene continues without waiting"
        );
        let category = py.get_type::<pyo3::exceptions::PyUserWarning>();
        PyErr::warn(
            py,
            category.as_any(),
            &std::ffi::CString::new(message).expect("marker names contain no NUL"),
            1,
        )
    }
}

#[pymethods]
impl PyVoiceover {
    fn __enter__(slf: PyRef<'_, Self>) -> PyRef<'_, Self> {
        slf
    }

    /// Leaving the block waits for the rest of the take. After an exception
    /// the block is left open so the original error surfaces unchanged.
    fn __exit__(
        &self,
        exc_type: Option<&Bound<'_, PyAny>>,
        _exc: Option<&Bound<'_, PyAny>>,
        _traceback: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<bool> {
        if exc_type.is_none_or(|exc_type| exc_type.is_none()) {
            self.finish()?;
        }
        Ok(false)
    }

    /// Advance the scene cursor to a named marker of the take.
    fn wait_until(&self, py: Python<'_>, marker: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let source = self
            .scene
            .lock()
            .expect("scene canvas poisoned")
            .voiceover_wait_until(self.handle, marker)
            .map_err(voiceover_error)?;
        self.warn_if_missing(py, marker, source)
    }

    /// Seconds from the scene cursor to a named marker, never negative.
    fn until(&self, py: Python<'_>, marker: &str) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        let (seconds, source) = self
            .scene
            .lock()
            .expect("scene canvas poisoned")
            .voiceover_until(self.handle, marker)
            .map_err(voiceover_error)?;
        self.warn_if_missing(py, marker, source)?;
        Ok(seconds)
    }

    /// Wait for the rest of the take and close the block.
    fn finish(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.scene
            .lock()
            .expect("scene canvas poisoned")
            .finish_voiceover(self.handle);
        Ok(())
    }

    #[getter]
    fn key(&self) -> String {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_spec(self.handle).key.clone()
    }

    #[getter]
    fn text(&self) -> Option<String> {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_spec(self.handle).text.clone()
    }

    #[getter]
    fn start(&self) -> f64 {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_spec(self.handle).start_time
    }

    #[getter]
    fn duration(&self) -> f64 {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_spec(self.handle).duration
    }

    #[getter]
    fn end(&self) -> f64 {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        let spec = scene.voiceover_spec(self.handle);
        spec.start_time + spec.duration
    }

    #[getter]
    fn remaining(&self) -> f64 {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_remaining(self.handle)
    }

    #[getter]
    fn recorded(&self) -> bool {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        scene.voiceover_spec(self.handle).recorded
    }

    fn __repr__(&self) -> String {
        let scene = self.scene.lock().expect("scene canvas poisoned");
        let spec = scene.voiceover_spec(self.handle);
        format!(
            "Voiceover(key={:?}, start={}, duration={}, recorded={})",
            spec.key,
            spec.start_time,
            spec.duration,
            if spec.recorded { "True" } else { "False" }
        )
    }
}

/// A drawable video declaration that starts only when passed to ``Scene.play``.
pub(crate) use crate::pydrawable::{PyImage, PyVideo};

/// A drawable Lottie declaration that starts only when passed to ``Scene.play``.
#[pyclass(name = "Lottie", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyLottie {
    pub(crate) inner: gaanim_api::canvas::LottieClip,
}

impl PyLottie {
    fn initializer(inner: gaanim_api::canvas::LottieClip) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(inner.drawable.clone())).add_subclass(Self { inner })
    }
}

#[pymethods]
impl PyLottie {
    #[getter]
    fn animation_ids(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.animation_ids())
    }
    #[getter]
    fn theme_ids(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.theme_ids())
    }
    #[getter]
    fn state_machine_ids(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.state_machine_ids())
    }
    #[pyo3(signature = (id=None))]
    fn set_theme<'py>(slf: PyRef<'py, Self>, id: Option<&str>) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.inner
            .clone()
            .set_theme(id)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        Ok(slf)
    }
    fn set_input<'py>(
        slf: PyRef<'py, Self>,
        name: &str,
        value: &Bound<'py, PyAny>,
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        use gaanim_api::canvas::LottieInput;
        let value = if value.is_instance_of::<pyo3::types::PyBool>() {
            LottieInput::Boolean(value.extract()?)
        } else if value.is_instance_of::<pyo3::types::PyString>() {
            LottieInput::String(value.extract()?)
        } else if value.is_instance_of::<pyo3::types::PyFloat>()
            || value.is_instance_of::<pyo3::types::PyInt>()
        {
            LottieInput::Numeric(value.extract()?)
        } else {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "input value must be bool, int, float or str",
            ));
        };
        slf.inner
            .clone()
            .set_input(name, value)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        Ok(slf)
    }
    fn fire_event<'py>(slf: PyRef<'py, Self>, name: &str) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.inner
            .clone()
            .fire_event(name)
            .map_err(|e| pyo3::exceptions::PyValueError::new_err(e.to_string()))?;
        Ok(slf)
    }

    #[getter]
    fn source_width(&self) -> PyResult<usize> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.source_width())
    }

    #[getter]
    fn source_height(&self) -> PyResult<usize> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.source_height())
    }

    #[getter]
    fn frame_rate(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.frame_rate())
    }

    #[getter]
    fn source_duration(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.source_duration())
    }

    #[getter]
    fn warnings(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.warnings().to_vec())
    }
}

#[pymethods]
impl PyCanvas {
    #[getter]
    fn frame_width(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .frame
                .width
        })
    }

    #[getter]
    fn frame_height(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .frame
                .height
        })
    }

    #[getter]
    fn aspect_ratio(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .frame
                .aspect_ratio()
        })
    }

    #[getter]
    fn safe_width(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .safe_frame()
                .width()
        })
    }

    #[getter]
    fn safe_height(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .safe_frame()
                .height()
        })
    }

    #[getter]
    fn background(&self, py: Python<'_>) -> PyResult<Option<Py<PyAny>>> {
        crate::custom::ensure_authoring_allowed()?;
        let canvas = self.inner.lock().expect("scene canvas poisoned");
        let Some(paint) = canvas.background_paint.clone() else {
            return Ok(None);
        };
        match paint {
            gaanim_api::canvas::BackgroundPaint::Brush(gaanim_core::peniko::Brush::Solid(
                color,
            )) => Ok(Some(Py::new(py, PyColor(color))?.into_any())),
            paint => Ok(Some(
                Py::new(py, crate::brush::PyBackground(paint))?.into_any(),
            )),
        }
    }

    #[setter]
    fn set_background(&self, background: Option<crate::brush::PyBackgroundInput>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_background_paint(background.map(|background| background.0));
        Ok(())
    }

    /// Blur exported frames and snapshots over a shutter of `shutter_angle`
    /// degrees sampled `samples` times; `None` turns it off.
    #[pyo3(signature = (shutter_angle=Some(180.0), samples=8, *, phase=None))]
    fn motion_blur(
        &self,
        shutter_angle: Option<f64>,
        samples: u32,
        phase: Option<f64>,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let blur = shutter_angle
            .map(|angle| gaanim_api::canvas::MotionBlur::new(angle, samples, phase))
            .transpose()
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_motion_blur(blur);
        Ok(())
    }

    /// WGSL post-processing applied to the rendered 2D scene: None, one
    /// PostProcess, or a list of them applied in order.
    #[getter]
    fn post(&self, py: Python<'_>) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let passes = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .post_process
            .clone();
        crate::brush::post_process_value(py, &passes)
    }

    #[setter]
    fn set_post(&self, post: Option<&Bound<'_, PyAny>>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let passes = crate::brush::post_process_passes(post, &self.inner)?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_post_process(passes)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Name of the selected built-in or custom visual theme; `"technical"` by
    /// default and `None` after `set_theme(None)` or `Scene(theme=None)`.
    #[getter]
    fn theme(&self) -> PyResult<Option<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .theme
                .clone()
        })
    }

    /// Apply a built-in visual theme, a custom `Theme`, or remove it with None.
    ///
    /// Accepts either a built-in color-scheme name or a reusable `Theme`.
    /// Custom themes can derive a scheme and override semantic colors,
    /// typography, sizes, and embedded font files. `None` leaves a plain
    /// unthemed canvas (white, unless a background was set explicitly).
    fn set_theme(&self, theme: Option<PyThemeInput>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        PyThemeInput::apply_to(theme, &mut canvas);
        Ok(())
    }

    /// Override the canvas-wide prose, math, and code font families.
    ///
    /// Supplied families take priority over theme typography. Omitted values
    /// leave their existing override unchanged; object-level font options
    /// retain the highest priority.
    #[pyo3(signature = (*, font=None, math_font=None, code_font=None))]
    fn set_fonts(
        &self,
        font: Option<String>,
        math_font: Option<String>,
        code_font: Option<String>,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_fonts(font, math_font, code_font)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Resolve a semantic token from the active theme.
    /// The active theme's categorical palette.
    fn palette(&self) -> PyResult<crate::color::PyPalette> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(crate::color::PyPalette(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .categorical_palette(),
        ))
    }

    fn color(&self, role: &str) -> PyResult<PyColor> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .theme_color(role)
            .map(PyColor)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Resolve a layout token from the active theme or the default scale.
    fn layout_token(&self, name: &str) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .theme_layout_token(name)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Return readability warnings for the active theme.
    fn validate_theme(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .validate_theme()
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Set a uniform margin on all four sides. It affects `to_edge` and
    /// `to_corner` layout operations.
    fn set_margin(&self, margin: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner.lock().expect("scene canvas poisoned").margin =
            gaanim_api::canvas::Margin::all(margin);
        Ok(())
    }

    /// Configure a per-edge safe area in canvas coordinates.
    #[pyo3(signature = (*, top=0.0, right=0.0, bottom=0.0, left=0.0))]
    fn set_safe_area(&self, top: f64, right: f64, bottom: f64, left: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        for (name, value) in [
            ("top", top),
            ("right", right),
            ("bottom", bottom),
            ("left", left),
        ] {
            if !value.is_finite() || value < 0.0 {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "{name} safe-area margin must be a finite non-negative number"
                )));
            }
        }
        self.inner.lock().expect("scene canvas poisoned").margin = gaanim_api::canvas::Margin {
            top,
            right,
            bottom,
            left,
        };
        Ok(())
    }

    /// Apply a common logical frame and its conservative safe area.
    fn set_preset(&self, name: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let (frame, margin) = match name.to_ascii_lowercase().as_str() {
            "widescreen" | "youtube" | "16:9" => (
                gaanim_api::canvas::SceneFrame::WIDESCREEN,
                gaanim_api::canvas::Margin::all(0.5),
            ),
            "vertical" | "tiktok" | "9:16" => (
                gaanim_api::canvas::SceneFrame::VERTICAL,
                gaanim_api::canvas::Margin {
                    top: 1.0,
                    right: 0.5,
                    bottom: 1.5,
                    left: 0.5,
                },
            ),
            "square" | "instagram" | "1:1" => (
                gaanim_api::canvas::SceneFrame::SQUARE,
                gaanim_api::canvas::Margin::all(0.5),
            ),
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "preset must be 'widescreen', 'vertical', or 'square'",
                ));
            }
        };
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        canvas.frame = frame;
        canvas.margin = margin;
        Ok(())
    }
}

/// Top-level public facade for building a Gaanim animation.
#[pyclass(name = "Scene", module = "gaanim_core")]
pub struct PyScene {
    pub(crate) inner: Arc<Mutex<ApiCanvas>>,
}

/// A named timeline instant authored with `scene.marker`, in absolute seconds.
#[pyclass(name = "SceneMarker", module = "gaanim_core", frozen)]
pub struct PySceneMarker {
    #[pyo3(get)]
    name: String,
    #[pyo3(get)]
    time: f64,
    #[pyo3(get)]
    segment: String,
}

#[pymethods]
impl PySceneMarker {
    fn __repr__(&self) -> String {
        format!(
            "SceneMarker(name={:?}, time={}, segment={:?})",
            self.name, self.time, self.segment
        )
    }
}

/// An interactive stop authored with `scene.stop`, in absolute timeline seconds.
#[pyclass(name = "SceneStop", module = "gaanim_core", frozen)]
pub struct PySceneStop {
    name: Option<String>,
    time: f64,
    segment: String,
    loop_duration: Option<f64>,
}

#[pymethods]
impl PySceneStop {
    #[getter]
    fn loop_duration(&self) -> Option<f64> {
        self.loop_duration
    }

    #[getter]
    fn name(&self) -> Option<String> {
        self.name.clone()
    }

    #[getter]
    fn time(&self) -> f64 {
        self.time
    }

    #[getter]
    fn segment(&self) -> String {
        self.segment.clone()
    }

    fn __repr__(&self) -> String {
        format!(
            "SceneStop(name={}, time={}, segment={:?})",
            self.name
                .as_ref()
                .map_or_else(|| "None".to_owned(), |name| format!("{name:?}")),
            self.time,
            self.segment
        )
    }
}

macro_rules! scene_capability {
    ($rust:ident, $python:literal) => {
        #[pyclass(name = $python, module = "gaanim_core")]
        pub struct $rust {
            pub(crate) inner: Arc<Mutex<ApiCanvas>>,
        }
    };
}

macro_rules! contextual_scene_capability {
    ($rust:ident, $python:literal) => {
        #[pyclass(name = $python, module = "gaanim_core")]
        pub struct $rust {
            pub(crate) inner: Arc<Mutex<ApiCanvas>>,
            pub(crate) scene: Py<PyScene>,
        }
    };
}

scene_capability!(PyGeometry, "Geometry");
scene_capability!(PyTypography, "Typography");
scene_capability!(PyMediaLibrary, "MediaLibrary");
scene_capability!(PyMechanics, "Mechanics");
scene_capability!(PyFx, "Fx");
scene_capability!(PyAssetManager, "AssetManager");
contextual_scene_capability!(PyLayoutBuilder, "LayoutBuilder");
contextual_scene_capability!(PyVisualization, "Visualization");
contextual_scene_capability!(PySlideKit, "SlideKit");

/// Semantic camera controller exposed as ``scene.camera``.
#[pyclass(name = "Camera", module = "gaanim_core")]
#[derive(Clone)]
pub struct PyCamera {
    inner: Arc<Mutex<ApiCanvas>>,
}

#[pyclass(name = "CameraAnimation", module = "gaanim_core")]
#[derive(Clone)]
pub struct PyCameraAnimation {
    inner: Arc<Mutex<ApiCanvas>>,
}

/// Reusable complete authored camera state.
#[pyclass(name = "CameraState", module = "gaanim_core")]
#[derive(Clone)]
pub struct PyCameraState {
    inner: gaanim_api::canvas::CameraStateHandle,
}

/// Stable handle for a persistent native camera constraint.
#[pyclass(name = "CameraConstraint", module = "gaanim_core")]
#[derive(Clone)]
pub struct PyCameraConstraint {
    inner: CameraConstraintHandle,
}

#[pymethods]
impl PyCameraConstraint {
    /// Enable this constraint at the current timeline cursor.
    fn enable(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner.enable();
        Ok(())
    }

    /// Disable this constraint at the current timeline cursor.
    fn disable(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner.disable();
        Ok(())
    }
}

fn require_finite(value: f64, name: &str) -> PyResult<f64> {
    if value.is_finite() {
        Ok(value)
    } else {
        Err(pyo3::exceptions::PyValueError::new_err(format!(
            "{name} must be finite"
        )))
    }
}

impl PyGeometry {
    fn boolean_py_tuple(
        &self,
        operands: &Bound<'_, PyTuple>,
        op: gaanim_api::canvas::BooleanOperation,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        self.boolean_py(
            operands.extract::<Vec<PyDrawable>>()?,
            op,
            live,
            tolerance,
            rule,
        )
    }

    fn boolean_py(
        &self,
        operands: Vec<PyDrawable>,
        op: gaanim_api::canvas::BooleanOperation,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        let rule = match rule {
            "nonzero" => BooleanRule::NonZero,
            "evenodd" | "even_odd" => BooleanRule::EvenOdd,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "rule must be 'nonzero' or 'evenodd'",
                ));
            }
        };
        let refs: Vec<_> = operands.iter().map(|drawable| &drawable.0).collect();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .boolean(&refs, op, live, tolerance, rule)
            .map(PyDrawable)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }
}

fn validate_force_metrics(
    visual_scale: f64,
    label_gap: f64,
    font_size: Option<f64>,
) -> PyResult<()> {
    if !visual_scale.is_finite() || visual_scale <= 0.0 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "visual_scale must be finite and greater than zero",
        ));
    }
    if !label_gap.is_finite() || label_gap < 0.0 {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "label_gap must be finite and non-negative",
        ));
    }
    if font_size.is_some_and(|size| !size.is_finite() || size <= 0.0) {
        return Err(pyo3::exceptions::PyValueError::new_err(
            "font_size must be finite and greater than zero",
        ));
    }
    Ok(())
}

fn parse_zoom_interpolation(name: &str) -> PyResult<gaanim_math::ZoomInterpolation> {
    gaanim_math::ZoomInterpolation::parse(name).ok_or_else(|| {
        pyo3::exceptions::PyValueError::new_err("interpolation must be 'exponential' or 'linear'")
    })
}

impl PyCamera {
    fn commit_immediate(&self, animation: PyCanvasAnim) -> PyResult<()> {
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .play_items_configured(
                vec![PlayItem::Animation(animation.inner.duration(0.0))],
                None,
                None,
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }
}

#[pymethods]
impl PyCamera {
    /// Create a concrete orthographic camera state.
    #[pyo3(signature = (center=(0.0, 0.0), zoom=1.0, rotation=0.0))]
    fn state_2d(&self, center: (f64, f64), zoom: f64, rotation: f64) -> PyResult<PyCameraState> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_state_2d(
                gaanim_core::glam::DVec2::new(center.0, center.1),
                zoom,
                rotation,
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCameraState { inner })
    }

    /// Create a concrete perspective look-at camera state.
    #[pyo3(signature = (eye, target, up=None, fov_y=std::f64::consts::FRAC_PI_4, near=0.1, far=1000.0, *, screen_offset=(0.0, 0.0)))]
    #[allow(clippy::too_many_arguments)]
    fn state_3d(
        &self,
        eye: (f64, f64, f64),
        target: (f64, f64, f64),
        up: Option<(f64, f64, f64)>,
        fov_y: f64,
        near: f64,
        far: f64,
        screen_offset: (f64, f64),
    ) -> PyResult<PyCameraState> {
        crate::custom::ensure_authoring_allowed()?;
        let canvas = self.inner.lock().expect("scene canvas poisoned");
        let up = world_up_or(&canvas, up);
        let inner = canvas
            .camera_state_3d_shifted(
                gaanim_core::glam::DVec3::new(eye.0, eye.1, eye.2),
                gaanim_core::glam::DVec3::new(target.0, target.1, target.2),
                up,
                fov_y,
                near,
                far,
                gaanim_core::glam::DVec2::new(screen_offset.0, screen_offset.1),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCameraState { inner })
    }

    /// Create a concrete perspective state that looks at `target` from
    /// `azimuth` and `elevation` radians around `up`, `distance` away or as
    /// far as shows `scale` scene units per world unit across the target's
    /// plane.
    #[pyo3(signature = (target, azimuth, elevation, *, distance=None, scale=None, up=None, fov_y=std::f64::consts::FRAC_PI_4, near=0.1, far=1000.0, screen_offset=(0.0, 0.0)))]
    #[allow(clippy::too_many_arguments)]
    fn state_orbit(
        &self,
        target: (f64, f64, f64),
        azimuth: f64,
        elevation: f64,
        distance: Option<f64>,
        scale: Option<f64>,
        up: Option<(f64, f64, f64)>,
        fov_y: f64,
        near: f64,
        far: f64,
        screen_offset: (f64, f64),
    ) -> PyResult<PyCameraState> {
        crate::custom::ensure_authoring_allowed()?;
        let positive = |value: f64, name: &str| {
            if value.is_finite() && value > 0.0 {
                Ok(value)
            } else {
                Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "{name} must be finite and greater than zero"
                )))
            }
        };
        let reach = match (distance, scale) {
            (Some(distance), None) => {
                gaanim_api::canvas::OrbitReach::Distance(positive(distance, "distance")?)
            }
            (None, Some(scale)) => gaanim_api::canvas::OrbitReach::Scale(positive(scale, "scale")?),
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "state_orbit takes either distance= or scale=",
                ));
            }
        };
        let canvas = self.inner.lock().expect("scene canvas poisoned");
        let up = world_up_or(&canvas, up);
        let inner = canvas
            .camera_state_orbit(
                gaanim_core::glam::DVec3::new(target.0, target.1, target.2),
                azimuth,
                elevation,
                reach,
                up,
                fov_y,
                near,
                far,
                gaanim_core::glam::DVec2::new(screen_offset.0, screen_offset.1),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCameraState { inner })
    }

    /// Where a camera in `state` draws the world `point` on the frame, in
    /// HUD units.
    fn project(&self, point: (f64, f64, f64), state: &PyCameraState) -> PyResult<(f64, f64)> {
        crate::custom::ensure_authoring_allowed()?;
        let point = gaanim_core::glam::DVec3::new(point.0, point.1, point.2);
        if !point.is_finite() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "point must be finite",
            ));
        }
        let at = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_project(&state.inner, point)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok((at.x, at.y))
    }

    /// Project an endpoint or an anchor of a drawable's bounds in HUD units.
    #[pyo3(signature = (target, *, anchor=None))]
    fn screen_point(
        &self,
        target: &Bound<'_, PyAny>,
        anchor: Option<PyAnchor>,
    ) -> PyResult<PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        if let Some(anchor) = anchor {
            let drawable = target.extract::<PyRef<PyDrawable>>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "screen_point(anchor=...) requires a Drawable",
                )
            })?;
            return self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .camera_screen_anchor(&drawable.0, anchor.0)
                .map(PyPointRef)
                .map_err(pyo3::exceptions::PyValueError::new_err);
        }
        let target = resolve_reactive_endpoint_3d(target, &self.inner)?;
        Ok(PyPointRef(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .camera_screen_point(target),
        ))
    }

    /// Capture authored camera state at the current timeline cursor.
    fn capture(&self) -> PyResult<PyCameraState> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .camera_capture();
            PyCameraState { inner }
        })
    }

    #[getter]
    fn animate(&self) -> PyResult<PyCameraAnimation> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyCameraAnimation {
            inner: self.inner.clone(),
        })
    }
}

#[pymethods]
impl PyCamera {
    /// Show an enlarged detail of the scene in an inset screen.
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (target, *, zoom=None, at=None, size=None, aspect=None, shape="rounded", follow=false, connectors=true, color=None, fixed=false, background=crate::pydrawable::CameraViewBackgroundArg::Canvas, exclude=Vec::new(), layers=Vec::new()))]
    fn inset(
        &self,
        py: Python<'_>,
        target: Bound<'_, PyAny>,
        zoom: Option<Bound<'_, PyAny>>,
        at: Option<Bound<'_, PyAny>>,
        size: Option<Bound<'_, PyAny>>,
        aspect: Option<f64>,
        shape: &str,
        follow: bool,
        connectors: bool,
        color: Option<PyColor>,
        fixed: bool,
        background: crate::pydrawable::CameraViewBackgroundArg,
        exclude: Vec<PyDrawable>,
        layers: Vec<String>,
    ) -> PyResult<crate::pycamera_view::PyCameraView> {
        crate::custom::ensure_authoring_allowed()?;
        let zoom = zoom.unwrap_or_else(|| 2.0_f64.into_pyobject(py).unwrap().into_any());
        let at = match at {
            Some(at) => at,
            None => Py::new(py, PyAnchor(gaanim_layout::Anchor::TopRight))?
                .into_bound(py)
                .into_any(),
        };
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        crate::pycamera_view::camera_inset(
            &mut canvas,
            &target,
            &zoom,
            &at,
            size.as_ref(),
            aspect,
            shape,
            follow,
            connectors,
            color,
            fixed,
            background,
            exclude,
            layers,
        )
    }
}

/// Scene units `frame_to` leaves around its targets on every side when
/// no margin is given.
const DEFAULT_FRAME_MARGIN: f64 = 0.5;

#[pymethods]
impl PyCameraAnimation {
    /// Animate to a reusable camera state: straight, or around the target
    /// with `path="orbit"`.
    #[pyo3(signature = (state, *, path="linear"))]
    fn to(&self, state: &PyCameraState, path: &str) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let canvas = self.inner.lock().expect("scene canvas poisoned");
        let inner = match path {
            "linear" => canvas.camera_to(&state.inner, 1.0),
            "orbit" => canvas.camera_orbit_to(&state.inner, 1.0),
            other => {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "path must be 'linear' or 'orbit', not {other:?}"
                )));
            }
        }
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCanvasAnim { inner })
    }

    /// Animate to a previously saved named camera state.
    fn restore(&self, name: &str) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_restore(name, 1.0)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCanvasAnim { inner })
    }

    /// Pan to a world-space point.
    #[pyo3(signature = (target, y=None))]
    fn pan_to(&self, target: Bound<'_, PyAny>, y: Option<f64>) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = if let Some(y) = y {
            let x = target.extract::<f64>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "the two-coordinate overload requires numeric x and y",
                )
            })?;
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .camera_pan_to(require_finite(x, "x")?, require_finite(y, "y")?, 1.0)
        } else {
            let endpoint = resolve_endpoint(&target)?;
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .camera_pan_to_endpoint(endpoint, 1.0)
        };
        Ok(PyCanvasAnim { inner })
    }

    /// Set the orthographic zoom. Values above one zoom in.
    #[pyo3(signature = (zoom, *, interpolation="exponential"))]
    fn zoom_to(&self, zoom: Bound<'_, PyAny>, interpolation: &str) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let interpolation = parse_zoom_interpolation(interpolation)?;
        if let Ok(value) = zoom.extract::<f64>()
            && (!value.is_finite() || value <= 0.0)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "zoom must be finite and positive",
            ));
        }
        let zoom = extract_scalar_source(zoom, &self.inner)?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_zoom_to_source_with_interpolation(zoom, interpolation, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Pan and zoom in parallel so the target fits inside the safe viewport.
    #[pyo3(signature = (targets, margin=None, *, dynamic=false, interpolation="exponential"))]
    fn frame_to(
        &self,
        targets: Bound<'_, PyAny>,
        margin: Option<Bound<'_, PyAny>>,
        dynamic: bool,
        interpolation: &str,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let interpolation = parse_zoom_interpolation(interpolation)?;
        let margins = if let Some(margin) = margin {
            if let Ok(value) = margin.extract::<f64>() {
                [value; 4]
            } else if let Ok((vertical, horizontal)) = margin.extract::<(f64, f64)>() {
                [vertical, horizontal, vertical, horizontal]
            } else if let Ok(values) = margin.extract::<(f64, f64, f64, f64)>() {
                [values.0, values.1, values.2, values.3]
            } else {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "margin must be a scalar, (vertical, horizontal), or (top, right, bottom, left)",
                ));
            }
        } else {
            [DEFAULT_FRAME_MARGIN; 4]
        };
        if margins
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "margin must be finite and non-negative",
            ));
        }
        let targets = if let Ok(drawable) = targets.extract::<PyRef<'_, PyDrawable>>() {
            vec![drawable.0.clone()]
        } else {
            let sequence = targets.cast::<PySequence>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "targets must be a Drawable or a non-empty sequence of Drawable values",
                )
            })?;
            let mut drawables = Vec::new();
            for item in sequence.try_iter()? {
                let item = item?;
                let drawable = item.extract::<PyRef<'_, PyDrawable>>().map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "every frame_to target must be a Drawable",
                    )
                })?;
                drawables.push(drawable.0.clone());
            }
            drawables
        };
        if targets.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "targets must contain at least one Drawable",
            ));
        }
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_frame_many_with_interpolation(&targets, margins, dynamic, interpolation, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Rotate the camera around the viewport center, in radians.
    fn rotate_to(&self, angle: Bound<'_, PyAny>) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if let Ok(value) = angle.extract::<f64>() {
            require_finite(value, "angle")?;
        }
        let angle = extract_scalar_source(angle, &self.inner)?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_rotate_to_source(angle, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Keep the camera centered on a drawable while it moves, in 2D or 3D:
    /// moving with it, or with `turn` turning toward it where it stands.
    #[pyo3(signature = (target, *, offset=FollowOffset::ZERO, offset_space="world", lag=0.0, turn=false))]
    fn follow(
        &self,
        target: Bound<'_, PyAny>,
        offset: FollowOffset,
        offset_space: &str,
        lag: f64,
        turn: bool,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if !offset.0.is_finite() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "offset must be finite",
            ));
        }
        if !lag.is_finite() || lag < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "lag must be finite and non-negative",
            ));
        }
        let offset_space = match offset_space {
            "world" => gaanim_animation::FollowOffsetSpace::World,
            "local" => gaanim_animation::FollowOffsetSpace::Local,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "offset_space must be 'world' or 'local'",
                ));
            }
        };
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_follow_endpoint_with(
                resolve_endpoint(&target)?,
                offset.0,
                offset_space,
                lag,
                turn,
                1.0,
            );
        Ok(PyCanvasAnim { inner })
    }

    /// Apply a deterministic shake that settles at the original position.
    ///
    /// Passing `amplitude` without any trauma keyword keeps the legacy sine
    /// shake (`frequency` in cycles per clip, 0.5 s). Otherwise the shake uses
    /// the trauma/coherent-noise model (`frequency` in Hz) and lasts until the
    /// trauma has decayed.
    #[pyo3(signature = (amplitude=None, frequency=None, *, trauma=None, decay=None, rotation=None, seed=None))]
    fn shake(
        &self,
        amplitude: Option<f64>,
        frequency: Option<f64>,
        trauma: Option<f64>,
        decay: Option<f64>,
        rotation: Option<f64>,
        seed: Option<u64>,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let non_negative = |value: f64, name: &str| {
            if value.is_finite() && value >= 0.0 {
                Ok(value)
            } else {
                Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "{name} must be finite and non-negative"
                )))
            }
        };
        let legacy = amplitude.is_some()
            && trauma.is_none()
            && decay.is_none()
            && rotation.is_none()
            && seed.is_none();
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        if legacy {
            let amplitude = non_negative(amplitude.unwrap_or(0.12), "amplitude")?;
            let frequency = non_negative(frequency.unwrap_or(8.0), "frequency")?;
            let inner = canvas.camera_shake(amplitude, frequency, 0.5);
            return Ok(PyCanvasAnim { inner });
        }
        let defaults = gaanim_math::TraumaShake::default();
        let trauma = non_negative(trauma.unwrap_or(defaults.trauma), "trauma")?;
        if trauma > 1.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "trauma must be between 0 and 1",
            ));
        }
        let shake = gaanim_math::TraumaShake {
            trauma,
            decay: non_negative(decay.unwrap_or(defaults.decay), "decay")?,
            frequency: non_negative(frequency.unwrap_or(defaults.frequency), "frequency")?,
            amplitude: non_negative(amplitude.unwrap_or(defaults.amplitude), "amplitude")?,
            rotation: non_negative(rotation.unwrap_or(defaults.rotation), "rotation")?,
            seed: seed.unwrap_or(defaults.seed),
        };
        let inner = canvas.camera_trauma_shake(shake, shake.natural_duration());
        Ok(PyCanvasAnim { inner })
    }

    /// Set camera to look at target from eye (3D perspective), or from
    /// where it stands when `eye` is `None`.
    #[pyo3(signature = (eye, target, up=None))]
    fn look_at(
        &self,
        eye: Option<Bound<'_, PyAny>>,
        target: Bound<'_, PyAny>,
        up: Option<(f64, f64, f64)>,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if let Some(up) = up
            && ![up.0, up.1, up.2].iter().all(|v| v.is_finite())
        {
            return Err(pyo3::exceptions::PyValueError::new_err("up must be finite"));
        }
        let up_vec = world_up_or(&self.inner.lock().expect("scene canvas poisoned"), up);
        if up_vec.length_squared() <= f64::EPSILON {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "up must be non-zero",
            ));
        }
        if let (Some(Ok(eye_tuple)), Ok(target_tuple)) = (
            eye.as_ref().map(|eye| eye.extract::<(f64, f64, f64)>()),
            target.extract::<(f64, f64, f64)>(),
        ) {
            let eye_vec = gaanim_core::glam::DVec3::new(eye_tuple.0, eye_tuple.1, eye_tuple.2);
            let target_vec =
                gaanim_core::glam::DVec3::new(target_tuple.0, target_tuple.1, target_tuple.2);
            gaanim_math::Camera::validate_look_at(eye_vec, target_vec, up_vec)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        }
        // Reactive coordinates check their scene, which takes its lock.
        let eye = eye
            .as_ref()
            .map(|eye| resolve_reactive_endpoint_3d(eye, &self.inner))
            .transpose()?;
        let target = resolve_reactive_endpoint_3d(&target, &self.inner)?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_look_at_endpoints(eye, target, up_vec, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Orbit around current target by yaw/pitch (radians), scaling the
    /// distance to it by `dolly` on the way.
    #[pyo3(signature = (delta_yaw, delta_pitch, *, dolly=1.0))]
    fn orbit(&self, delta_yaw: f64, delta_pitch: f64, dolly: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if ![delta_yaw, delta_pitch].iter().all(|v| v.is_finite()) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "delta_yaw/delta_pitch must be finite",
            ));
        }
        if !dolly.is_finite() || dolly <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "dolly must be finite and positive",
            ));
        }
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_orbit_dolly(delta_yaw, delta_pitch, dolly, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Animate perspective projection (fov in radians).
    #[pyo3(signature = (fov_y, near=0.1, far=1000.0))]
    fn perspective(&self, fov_y: f64, near: f64, far: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if ![fov_y, near, far].iter().all(|v| v.is_finite())
            || fov_y <= 0.0
            || fov_y >= std::f64::consts::PI
            || near <= 0.0
            || far <= near
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "fov_y/near/far must be finite with 0 < near < far and 0 < fov_y < pi",
            ));
        }
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_perspective(fov_y, near, far, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Animate to orthographic projection. Values above one zoom in.
    #[pyo3(signature = (zoom=1.0))]
    fn orthographic(&self, zoom: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if !zoom.is_finite() || zoom <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "zoom must be finite and positive",
            ));
        }
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_orthographic(zoom, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Restore the default authored 2D pose and projection.
    fn reset(&self) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_reset(1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Move where a perspective camera draws the center of its view.
    fn screen_offset(&self, x: f64, y: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_screen_offset(gaanim_core::glam::DVec2::new(x, y), 1.0)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(PyCanvasAnim { inner })
    }

    /// Dolly camera toward/away from target (factor <1 closer).
    fn dolly(&self, factor: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        if !factor.is_finite() || factor <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "factor must be finite and positive",
            ));
        }
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_dolly(factor, 1.0);
        Ok(PyCanvasAnim { inner })
    }

    /// Move the camera along a drawable's path.
    #[pyo3(signature = (route, *, orient=false, rotate_offset=0.0, start=0.0, end=1.0))]
    fn follow_path(
        &self,
        route: &PyDrawable,
        orient: bool,
        rotate_offset: f64,
        start: f64,
        end: f64,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let follow = gaanim_api::anim::PathFollowOptions {
            orient: orient.then_some(rotate_offset),
            start,
            end,
        };
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_follow_path(&route.0, follow, 1.0)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(PyCanvasAnim { inner })
    }

    /// A fast pan to a point or drawable, eased hard at both ends.
    #[pyo3(signature = (to, y=None, *, blur=true))]
    fn whip_pan(&self, to: Bound<'_, PyAny>, y: Option<f64>, blur: bool) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let endpoint = if let Some(y) = y {
            let x = to.extract::<f64>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "the two-coordinate overload requires numeric x and y",
                )
            })?;
            gaanim_api::canvas::CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(
                require_finite(x, "x")?,
                require_finite(y, "y")?,
                0.0,
            ))
        } else {
            resolve_endpoint(&to)?
        };
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_whip_pan(endpoint, blur, 0.4);
        Ok(PyCanvasAnim { inner })
    }

    /// Animate the depth of field of parallax layers.
    #[pyo3(signature = (focus=None, *, aperture=None, max_blur=None))]
    fn depth_of_field(
        &self,
        focus: Option<f64>,
        aperture: Option<f64>,
        max_blur: Option<f64>,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_depth_of_field(focus, aperture, max_blur, 1.0)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(PyCanvasAnim { inner })
    }

    /// Rack focus: move the depth of field's focus to `focus`.
    fn focus_to(&self, focus: f64) -> PyResult<PyCanvasAnim> {
        self.depth_of_field(Some(focus), None, None)
    }

    /// A dolly zoom (vertigo shot) of a perspective camera.
    fn dolly_zoom(&self, factor: f64) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_dolly_zoom(factor, 1.0)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(PyCanvasAnim { inner })
    }
}

#[pymethods]
impl PyCamera {
    fn save(&self, name: &str) -> PyResult<PyCameraState> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_save(name)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyCameraState { inner })
    }

    fn to(&self, state: &PyCameraState) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .to(state, "linear")?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    fn restore(&self, name: &str) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .restore(name)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    #[pyo3(signature = (target, y=None))]
    fn pan_to(&self, target: Bound<'_, PyAny>, y: Option<f64>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .pan_to(target, y)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    /// Set the depth of field of parallax layers at the cursor.
    #[pyo3(signature = (focus=None, *, aperture=None, max_blur=None))]
    fn depth_of_field(
        &self,
        focus: Option<f64>,
        aperture: Option<f64>,
        max_blur: Option<f64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .depth_of_field(focus, aperture, max_blur)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    fn zoom_to(&self, zoom: Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .zoom_to(zoom, "exponential")?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    #[pyo3(signature = (targets, margin=None, *, dynamic=false))]
    fn frame_to(
        &self,
        targets: Bound<'_, PyAny>,
        margin: Option<Bound<'_, PyAny>>,
        dynamic: bool,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .frame_to(targets, margin, dynamic, "exponential")?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    fn rotate_to(&self, angle: Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .rotate_to(angle)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    #[pyo3(signature = (eye, target, up=None))]
    fn look_at(
        &self,
        eye: Option<Bound<'_, PyAny>>,
        target: Bound<'_, PyAny>,
        up: Option<(f64, f64, f64)>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .look_at(eye, target, up)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    #[pyo3(signature = (fov_y, near=0.1, far=1000.0))]
    fn perspective(&self, fov_y: f64, near: f64, far: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .perspective(fov_y, near, far)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    #[pyo3(signature = (zoom=1.0))]
    fn orthographic(&self, zoom: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .orthographic(zoom)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    fn reset(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .reset()?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    fn screen_offset(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = PyCameraAnimation {
            inner: self.inner.clone(),
        }
        .screen_offset(x, y)?;
        self.commit_immediate(animation)?;
        Ok(self.clone())
    }

    /// Persistently bind orthographic camera channels to native reactive sources.
    #[pyo3(signature = (*, center=None, zoom=None, rotation=None, influence=None, enabled=true, scope="scene"))]
    #[allow(clippy::too_many_arguments)]
    fn bind_2d(
        &self,
        center: Option<Bound<'_, PyAny>>,
        zoom: Option<Bound<'_, PyAny>>,
        rotation: Option<Bound<'_, PyAny>>,
        influence: Option<Bound<'_, PyAny>>,
        enabled: bool,
        scope: &str,
    ) -> PyResult<PyCameraConstraint> {
        crate::custom::ensure_authoring_allowed()?;
        let segment_scoped = constraint_scope(scope)?;
        let center = center.as_ref().map(resolve_endpoint).transpose()?;
        let zoom = zoom
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?;
        let rotation = rotation
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?;
        let influence = influence
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?
            .unwrap_or_else(|| gaanim_animation::ScalarSource::constant(1.0));
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_bind_2d(center, zoom, rotation, influence, enabled)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        if segment_scoped {
            handle.until_segment_end();
        }
        Ok(PyCameraConstraint { inner: handle })
    }

    /// Persistently bind perspective camera channels to native reactive sources.
    #[pyo3(signature = (*, eye=None, target=None, fov_y=None, up=None, screen_offset=None, influence=None, enabled=true, scope="scene"))]
    #[allow(clippy::too_many_arguments)]
    fn bind_3d(
        &self,
        eye: Option<Bound<'_, PyAny>>,
        target: Option<Bound<'_, PyAny>>,
        fov_y: Option<Bound<'_, PyAny>>,
        up: Option<Bound<'_, PyAny>>,
        screen_offset: Option<(Bound<'_, PyAny>, Bound<'_, PyAny>)>,
        influence: Option<Bound<'_, PyAny>>,
        enabled: bool,
        scope: &str,
    ) -> PyResult<PyCameraConstraint> {
        crate::custom::ensure_authoring_allowed()?;
        let segment_scoped = constraint_scope(scope)?;
        let eye = eye
            .as_ref()
            .map(|eye| resolve_reactive_endpoint_3d(eye, &self.inner))
            .transpose()?;
        let target = target
            .as_ref()
            .map(|target| resolve_reactive_endpoint_3d(target, &self.inner))
            .transpose()?;
        let up = match up.as_ref() {
            Some(up) => resolve_reactive_endpoint_3d(up, &self.inner)?,
            None => {
                CanvasEndpoint::Static(self.inner.lock().expect("scene canvas poisoned").world_up)
            }
        };
        let screen_offset = screen_offset
            .map(|(x, y)| {
                PyResult::Ok([
                    extract_scalar_source(x, &self.inner)?,
                    extract_scalar_source(y, &self.inner)?,
                ])
            })
            .transpose()?;
        let fov_y = fov_y
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?;
        let influence = influence
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?
            .unwrap_or_else(|| gaanim_animation::ScalarSource::constant(1.0));
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .camera_bind_3d(eye, target, fov_y, up, screen_offset, influence, enabled)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        if segment_scoped {
            handle.until_segment_end();
        }
        Ok(PyCameraConstraint { inner: handle })
    }
}

/// Whether a constraint's `scope` lets it go as its segment ends.
fn constraint_scope(scope: &str) -> PyResult<bool> {
    match scope {
        "scene" => Ok(false),
        "segment" => Ok(true),
        other => Err(pyo3::exceptions::PyValueError::new_err(format!(
            "scope must be 'scene' or 'segment', not {other:?}"
        ))),
    }
}

/// Stable handle for one authored segment.
#[pyclass(name = "Segment", module = "gaanim_core")]
pub struct PySegment {
    scene: Py<PyScene>,
    template: Option<Py<PyAny>>,
    pub(crate) inner: SegmentHandle,
}

#[pymethods]
impl PySegment {
    /// Bind template slots and return the segment's root box.
    #[pyo3(signature = (**slots))]
    fn bind<'py>(
        &self,
        py: Python<'py>,
        slots: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        crate::custom::ensure_authoring_allowed()?;
        let template = self.template.as_ref().ok_or_else(|| {
            pyo3::exceptions::PyValueError::new_err(
                "this segment has no template; pass template= to scene.segment()",
            )
        })?;
        let result = template.bind(py).call((self.scene.bind(py),), slots)?;
        if !result.is_instance_of::<PyBox>() {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "a segment template must return a Box",
            ));
        }
        Ok(result.extract::<Py<PyBox>>()?)
    }

    /// Blur this segment's motion like `scene.canvas.motion_blur`, in place
    /// of the scene's; `None` keeps the segment sharp.
    #[pyo3(signature = (shutter_angle=Some(180.0), samples=8, *, phase=None))]
    fn motion_blur<'py>(
        slf: PyRef<'py, Self>,
        py: Python<'py>,
        shutter_angle: Option<f64>,
        samples: u32,
        phase: Option<f64>,
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        let blur = shutter_angle
            .map(|angle| gaanim_api::canvas::MotionBlur::new(angle, samples, phase))
            .transpose()
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        slf.scene
            .bind(py)
            .borrow()
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .set_segment_motion_blur(&slf.inner, blur)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(slf)
    }
}

#[pymethods]
impl PyScene {
    /// Seeded random stream for authoring (same generator as the runtime).
    #[pyo3(signature = (seed=0))]
    fn random(&self, seed: u64) -> PyResult<crate::procedural::PyRandom> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(crate::procedural::PyRandom::new(seed))
    }

    /// Coherent fBm noise over timeline time, evaluated natively per frame.
    #[pyo3(signature = (*, frequency=1.0, amplitude=1.0, octaves=1, seed=0, center=0.0))]
    fn noise(
        &self,
        frequency: f64,
        amplitude: f64,
        octaves: u32,
        seed: u64,
        center: f64,
    ) -> PyResult<crate::visualization::PyComputed> {
        crate::custom::ensure_authoring_allowed()?;
        for (name, value) in [
            ("frequency", frequency),
            ("amplitude", amplitude),
            ("center", center),
        ] {
            if !value.is_finite() {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "{name} must be finite"
                )));
            }
        }
        if frequency <= 0.0 || amplitude < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "frequency must be positive and amplitude non-negative",
            ));
        }
        if !(1..=8).contains(&octaves) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "octaves must be between 1 and 8",
            ));
        }
        let noise = gaanim_math::Noise::new(seed, frequency, amplitude, octaves);
        crate::visualization::PyComputed::native_time_source(
            &self.inner,
            format!(
                "noise(frequency={frequency}, amplitude={amplitude}, octaves={octaves}, seed={seed}, center={center})"
            ),
            move |time| center + noise.at_time(time, 0),
        )
    }

    /// Absolute timeline time as a pure reactive input.
    #[getter]
    fn time(&self) -> PyResult<crate::visualization::PyTimeInput> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(crate::visualization::PyTimeInput {
            canvas: self.inner.clone(),
        })
    }

    #[new]
    #[pyo3(signature = (
        *,
        frame=(16.0, 9.0),
        background=None,
        margin=None,
        theme=Some(PyThemeInput::Default),
        post=None,
        design_resolution=1080.0,
        up="y",
    ))]
    #[allow(clippy::too_many_arguments)]
    fn new(
        py: Python<'_>,
        frame: (f64, f64),
        background: Option<crate::brush::PyBackgroundInput>,
        margin: Option<f64>,
        theme: Option<PyThemeInput>,
        post: Option<&Bound<'_, PyAny>>,
        design_resolution: f64,
        up: &str,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let world_up = match up {
            "y" => gaanim_core::glam::DVec3::Y,
            "z" => gaanim_core::glam::DVec3::Z,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "up must be 'y' or 'z'",
                ));
            }
        };
        if !design_resolution.is_finite() || design_resolution <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "design_resolution must be a positive number of pixels",
            ));
        }
        let frame = gaanim_api::canvas::SceneFrame::new(frame.0, frame.1)
            .validate()
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        // New scenes start with the default "technical" theme; `theme=None`
        // opts out and an explicit `background=` always wins.
        let mut canvas = ApiCanvas::new(frame.width, frame.height);
        PyThemeInput::apply_to(theme, &mut canvas);
        if let Some(background) = background {
            canvas.set_background_paint(Some(background.0));
        }
        if let Some(margin) = margin {
            canvas.margin = gaanim_api::canvas::Margin::all(margin);
        }
        canvas.design_resolution = design_resolution;
        canvas.world_up = world_up;
        // Without an asset folder, a relative path missing from the working
        // directory is found next to the script or in its `assets` folder.
        if let Ok(directory) = caller_directory(py) {
            canvas.shared_asset_roots = workspace_asset_roots(&directory);
            canvas.asset_search = vec![directory.join(DEFAULT_ASSETS_DIR), directory];
        }
        let inner = canvas.into_shared();
        let passes = crate::brush::post_process_passes(post, &inner)?;
        inner
            .lock()
            .expect("scene canvas poisoned")
            .set_post_process(passes)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(Self { inner })
    }

    /// The scene viewport and visual configuration.
    #[getter]
    fn canvas(&self) -> PyResult<PyCanvas> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyCanvas {
            inner: self.inner.clone(),
        })
    }

    /// Editorial camera controller.
    #[getter]
    fn camera(&self) -> PyResult<PyCamera> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyCamera {
            inner: self.inner.clone(),
        })
    }

    #[getter]
    fn geometry(slf: &Bound<'_, Self>) -> PyResult<PyGeometry> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyGeometry { inner }
        })
    }

    #[getter]
    fn text(slf: &Bound<'_, Self>) -> PyResult<PyTypography> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyTypography { inner }
        })
    }

    #[getter]
    fn layout(slf: &Bound<'_, Self>) -> PyResult<PyLayoutBuilder> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyLayoutBuilder {
                inner,
                scene: slf.clone().unbind(),
            }
        })
    }

    /// Section navigation: agendas and progress rails from `gaanim.sections`.
    #[getter]
    fn sections<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.py()
            .import("gaanim.sections")?
            .getattr("SceneSections")?
            .call1((slf,))
    }

    #[getter]
    fn media(slf: &Bound<'_, Self>) -> PyResult<PyMediaLibrary> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyMediaLibrary { inner }
        })
    }

    #[getter]
    fn viz(slf: &Bound<'_, Self>) -> PyResult<PyVisualization> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyVisualization {
                inner,
                scene: slf.clone().unbind(),
            }
        })
    }

    #[getter]
    fn ui(slf: &Bound<'_, Self>) -> PyResult<PyUi> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyUi {
                scene: slf.clone().unbind(),
            }
        })
    }

    #[getter]
    fn slides(slf: &Bound<'_, Self>) -> PyResult<PySlideKit> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PySlideKit {
                inner,
                scene: slf.clone().unbind(),
            }
        })
    }

    #[getter]
    fn mechanics(slf: &Bound<'_, Self>) -> PyResult<PyMechanics> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyMechanics { inner }
        })
    }

    #[getter]
    fn fx(slf: &Bound<'_, Self>) -> PyResult<PyFx> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyFx { inner }
        })
    }

    #[getter]
    fn assets(slf: &Bound<'_, Self>) -> PyResult<PyAssetManager> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            let inner = slf.borrow().inner.clone();
            PyAssetManager { inner }
        })
    }
}

#[pymethods]
impl PySlideKit {
    /// Configure a reusable logo, footer, rule, and slide numbering treatment.
    #[pyo3(signature = (*, logo=None, footer=None, slide_numbers=true, number_anchor=None, rule=true, show_on_cover=false, logo_scale=1.0))]
    #[allow(clippy::too_many_arguments)]
    fn brand(
        &self,
        logo: Option<String>,
        footer: Option<String>,
        slide_numbers: bool,
        number_anchor: Option<crate::pylayout::PyAnchor>,
        rule: bool,
        show_on_cover: bool,
        logo_scale: f64,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if !logo_scale.is_finite() || logo_scale <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "logo_scale must be finite and positive",
            ));
        }
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_branding(PresentationBrand {
                logo: logo.map(PathBuf::from),
                footer,
                slide_numbers,
                number_anchor: number_anchor.map(|anchor| anchor.0),
                rule,
                show_on_cover,
                logo_scale,
            });
        Ok(())
    }

    /// Plan how many seconds the whole talk should last, or none.
    fn target(&self, seconds: Option<f64>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_talk_target(seconds)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }
}

/// `up`, or the scene's up axis (`Scene(up=)`) without one.
fn world_up_or(canvas: &ApiCanvas, up: Option<(f64, f64, f64)>) -> gaanim_core::glam::DVec3 {
    up.map_or(canvas.world_up, |(x, y, z)| {
        gaanim_core::glam::DVec3::new(x, y, z)
    })
}

/// The region `within` names: the safe area (also without one), the frame,
/// a zone or a drawable's box.
pub(crate) fn within_region(
    canvas: &Arc<Mutex<ApiCanvas>>,
    within: Option<&Bound<'_, PyAny>>,
) -> PyResult<gaanim_math::Bounds3D> {
    let canvas = canvas.lock().expect("scene canvas poisoned");
    let Some(within) = within else {
        return Ok(canvas.safe_frame());
    };
    if let Ok(name) = within.extract::<String>() {
        return match name.as_str() {
            "safe" => Ok(canvas.safe_frame()),
            "frame" => Ok(canvas.frame.bounds()),
            _ => Err(pyo3::exceptions::PyValueError::new_err(
                "within must be 'safe', 'frame', a Zone or a Drawable",
            )),
        };
    }
    drop(canvas);
    crate::pyzones::target_bounds(within)
}

impl PyLayoutBuilder {
    fn region(&self, within: Option<&Bound<'_, PyAny>>) -> PyResult<gaanim_math::Bounds3D> {
        within_region(&self.inner, within)
    }

    #[allow(clippy::too_many_arguments)]
    fn build<'py>(
        &self,
        py: Python<'py>,
        kind: LayoutNodeKind,
        align: Align,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
        direction: Option<&str>,
    ) -> PyResult<Py<PyBox>> {
        crate::custom::ensure_authoring_allowed()?;
        // `row`, `column`, `grid` and `stack` name their direction: a
        // `direction` from a style or a class does not turn a column into a
        // row. One written in the call still does.
        let props = match direction {
            Some(direction) => {
                let named = PyDict::new(py);
                if let Some(props) = props {
                    named.update(props.as_mapping())?;
                }
                if named
                    .get_item("direction")?
                    .is_none_or(|value| value.is_none())
                {
                    named.set_item("direction", direction)?;
                }
                Some(named)
            }
            None => props.cloned(),
        };
        let props = props.as_ref();
        PyBox::create(
            py,
            self.inner.clone(),
            self.scene.clone_ref(py).into_any(),
            kind,
            gaanim_layout::LayoutStyle {
                align,
                ..gaanim_layout::LayoutStyle::default()
            },
            children,
            style,
            props,
        )
    }
}

#[pymethods]
impl PyLayoutBuilder {
    /// A box (like a CSS ``div``): its children flow in a column by default;
    /// ``direction`` switches to ``"row"``, ``"grid"`` or ``"stack"``.
    #[pyo3(name = "box", signature = (*children, style=None, **props))]
    fn box_<'py>(
        &self,
        py: Python<'py>,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        self.build(
            py,
            LayoutNodeKind::Column { wrap: false },
            Align::Start,
            children,
            style,
            props,
            None,
        )
    }

    /// A box whose children flow left to right.
    #[pyo3(signature = (*children, style=None, **props))]
    fn row<'py>(
        &self,
        py: Python<'py>,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        self.build(
            py,
            LayoutNodeKind::Row { wrap: false },
            Align::Start,
            children,
            style,
            props,
            Some("row"),
        )
    }

    /// A box whose children flow top to bottom.
    #[pyo3(signature = (*children, style=None, **props))]
    fn column<'py>(
        &self,
        py: Python<'py>,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        self.build(
            py,
            LayoutNodeKind::Column { wrap: false },
            Align::Start,
            children,
            style,
            props,
            Some("column"),
        )
    }

    /// A box that places its children in the cells of a grid.
    #[pyo3(signature = (*children, style=None, **props))]
    fn grid<'py>(
        &self,
        py: Python<'py>,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        let kind = LayoutNodeKind::Grid {
            rows: vec![gaanim_layout::Track::Auto],
            columns: vec![gaanim_layout::Track::Fraction(1.0)],
            auto_flow: gaanim_layout::AutoFlow::Row,
        };
        self.build(
            py,
            kind,
            Align::Stretch,
            children,
            style,
            props,
            Some("grid"),
        )
    }

    /// Divide a region with a ``Zones`` template. ``within`` is ``"safe"``
    /// (the frame minus its margin, by default), ``"frame"``, a Zone or a
    /// Drawable (its current box).
    #[pyo3(signature = (template, *, within=None))]
    fn zones(
        &self,
        py: Python<'_>,
        template: PyRef<'_, crate::pyzones::PyZones>,
        within: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<crate::pyzones::PyZoneSet> {
        crate::custom::ensure_authoring_allowed()?;
        let region = self.region(within)?;
        crate::pyzones::PyZoneSet::resolve(py, self.inner.clone(), &template, region)
    }

    /// Place `items` at seeded positions inside `region` (the safe area by
    /// default) where none overlaps another or anything in `avoid` (drawables
    /// or zones, by their boxes), with at least `gap` between them. Each item
    /// is only moved, never owned. The same seed gives the same layout; a
    /// layout with no room raises ``ValueError`` and moves nothing.
    #[pyo3(signature = (items, region=None, *, avoid=None, gap=None, seed=0))]
    fn scatter(
        &self,
        items: &Bound<'_, PyAny>,
        region: Option<&Bound<'_, PyAny>>,
        avoid: Option<&Bound<'_, PyAny>>,
        gap: Option<&Bound<'_, PyAny>>,
        seed: u64,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if items.is_instance_of::<pyo3::types::PyString>() {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "scatter() needs a sequence of Drawables",
            ));
        }
        let mut handles = Vec::new();
        for item in items.try_iter()? {
            let handle = crate::pyzones::handle_of(&item?)?;
            if !self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .owns_drawable(&handle)
            {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "scatter() items must belong to this Scene",
                ));
            }
            crate::pydrawable::PyDrawable(handle.clone()).require_free_position("scatter")?;
            handles.push(handle);
        }
        let region = self.region(region)?;
        let mut obstacles = Vec::new();
        if let Some(avoid) = avoid {
            for target in avoid.try_iter()? {
                obstacles.push(crate::pyzones::target_bounds(&target?)?);
            }
        }
        let gap = match gap {
            Some(gap) => crate::pylayout::Units::new(self.inner.clone()).length(gap, "gap")?,
            None => 0.2,
        };
        gaanim_api::canvas::scatter(&handles, region, &obstacles, gap, seed)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// The safe area: the frame minus the scene margin.
    #[getter]
    fn safe(&self) -> PyResult<crate::pyzones::PyZone> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(crate::pyzones::PyZone::new(
            self.inner.clone(),
            self.region(None)?,
        ))
    }

    /// The whole frame, edge to edge.
    #[getter]
    fn frame(&self) -> PyResult<crate::pyzones::PyZone> {
        crate::custom::ensure_authoring_allowed()?;
        let bounds = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .frame
            .bounds();
        Ok(crate::pyzones::PyZone::new(self.inner.clone(), bounds))
    }

    /// Name reusable box styles, like CSS classes: ``classes(pill=BoxStyle(...))``
    /// then ``box("Nuevo", class_="pill")``. Later definitions replace earlier
    /// ones of the same name.
    #[pyo3(signature = (**styles))]
    fn classes(&self, py: Python<'_>, styles: Option<&Bound<'_, PyDict>>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        match styles {
            Some(styles) => crate::pylayout::define_classes(py, &self.inner, styles),
            None => Ok(()),
        }
    }

    /// A box that layers its children on top of one another.
    #[pyo3(signature = (*children, style=None, **props))]
    fn stack<'py>(
        &self,
        py: Python<'py>,
        children: &Bound<'py, PyTuple>,
        style: Option<&Bound<'py, PyAny>>,
        props: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyBox>> {
        self.build(
            py,
            LayoutNodeKind::Stack,
            Align::Start,
            children,
            style,
            props,
            Some("stack"),
        )
    }

    /// Register prioritized linear relations between drawable bounds.
    #[pyo3(signature = (*constraints))]
    fn constrain(&self, constraints: &Bound<'_, PyTuple>) -> PyResult<PyConstraintSet> {
        crate::custom::ensure_authoring_allowed()?;
        let mut parsed = Vec::with_capacity(constraints.len());
        for constraint in constraints.iter() {
            let constraint = constraint
                .extract::<PyRef<'_, PyLayoutConstraint>>()
                .map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "constrain() arguments must be LayoutConstraint values",
                    )
                })?;
            if !self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .owns_drawable(&constraint.owner)
            {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "layout constraint belongs to a different Scene",
                ));
            }
            parsed.push(constraint.inner.clone());
        }
        let constraints = parsed;
        if constraints.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "constrain() requires at least one LayoutConstraint",
            ));
        }
        let count = constraints.len();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .constrain_layout(constraints, None)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyConstraintSet { count })
    }

    /// Return weak-constraint diagnostics known before rendering.
    fn check_layout(&self) -> PyResult<Vec<String>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .compiled_layout_diagnostics()
                .into_iter()
                .map(|(_, message)| message)
                .collect()
        })
    }
}

#[pymethods]
impl PyAssetManager {
    /// Sets the directory used to resolve relative image and SVG paths.
    fn assets_dir(&self, path: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_asset_root(path)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Resolve and validate raster/SVG assets before the scene is played.
    fn preload(&self, paths: Vec<String>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let paths = paths
            .into_iter()
            .map(std::path::PathBuf::from)
            .collect::<Vec<_>>();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .preload(&paths)
            .map_err(|error| pyo3::exceptions::PyRuntimeError::new_err(error.to_string()))
    }

    /// Load the minimal project manifest. Without an explicit path, it uses
    /// the nearest `gaanim.toml`, from the folder of the calling Python file
    /// up through its parents. It
    /// reads one setting, `assets_dir`, resolved relative to the manifest
    /// file; like the CLI and editor, a manifest without it uses `"assets"`.
    /// In a workspace, without a path, it loads the project of the script
    /// being run, and its workspace's shared asset folders.
    #[pyo3(signature = (path=None))]
    fn load_project(&self, py: Python<'_>, path: Option<&str>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if path.is_none()
            && let Some(project) = running_project(py, &caller_directory(py)?)
        {
            let mut canvas = self.inner.lock().expect("scene canvas poisoned");
            let assets =
                gaanim_core::console::plain_path(&project.root).join(&project.manifest.assets_dir);
            // A member may keep no assets of its own and use the shared ones.
            if project.workspace.is_none() || assets.is_dir() {
                canvas
                    .set_asset_root(assets)
                    .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            }
            canvas.shared_asset_roots = project
                .workspace
                .map(|workspace| workspace.asset_roots)
                .unwrap_or_default();
            return Ok(());
        }
        let manifest = match path {
            Some(path) => PathBuf::from(path),
            None => default_project_manifest(py)?,
        };
        let source = std::fs::read_to_string(&manifest).map_err(|error| {
            pyo3::exceptions::PyRuntimeError::new_err(format!(
                "could not read project manifest {}: {error}",
                manifest.display()
            ))
        })?;
        let assets_dir = manifest_assets_dir(&source).map_err(|message| {
            pyo3::exceptions::PyValueError::new_err(format!(
                "{message} in project manifest {}",
                manifest.display()
            ))
        })?;
        let root = manifest
            .parent()
            .unwrap_or_else(|| std::path::Path::new("."))
            .join(assets_dir);
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_asset_root(root)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Invalidate decoded raster assets so a hot reload reads changed files.
    fn reload_assets(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .reload_assets();
        Ok(())
    }
}

#[pymethods]
impl PyMediaLibrary {
    /// Declare an audio file for later activation with `Scene.play`.
    #[pyo3(signature = (
        path,
        *,
        duration=None,
        end=None,
        volume=1.0,
        fade_in=0.0,
        fade_out=0.0,
    ))]
    fn audio(
        &self,
        path: &str,
        duration: Option<f64>,
        end: Option<f64>,
        volume: f64,
        fade_in: f64,
        fade_out: f64,
    ) -> PyResult<PyAudio> {
        crate::custom::ensure_authoring_allowed()?;
        let canvas = self.inner.lock().expect("scene canvas poisoned");
        let clip = match (duration, end) {
            (Some(_), Some(_)) => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "audio() takes duration or end, not both",
                ));
            }
            (_, Some(end)) => canvas.audio_until(path, end, volume, fade_in, fade_out),
            (duration, None) => canvas.audio(path, duration, volume, fade_in, fade_out),
        };
        clip.map(|inner| PyAudio {
            inner,
            canvas: self.inner.clone(),
        })
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Place a sound effect at absolute timeline second `at` (the cursor by default).
    #[pyo3(signature = (path, at=None, *, volume=1.0))]
    fn sfx(&self, path: &str, at: Option<f64>, volume: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .sfx(path, at, volume)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }
}

/// Fill omitted solid-arrow dimensions with the scene-unit defaults.
fn arrow_dimensions(
    head_length: Option<f64>,
    head_width: Option<f64>,
    body_width: Option<f64>,
) -> (f64, f64, f64) {
    use gaanim_objects::primitives::{
        DEFAULT_ARROW_BODY_WIDTH, DEFAULT_ARROW_HEAD_LENGTH, DEFAULT_ARROW_HEAD_WIDTH,
    };
    (
        head_length.unwrap_or(DEFAULT_ARROW_HEAD_LENGTH),
        head_width.unwrap_or(DEFAULT_ARROW_HEAD_WIDTH),
        body_width.unwrap_or(DEFAULT_ARROW_BODY_WIDTH),
    )
}

#[pymethods]
impl PyGeometry {
    fn circle(&self, radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .circle(radius),
            )
        })
    }
    fn rect(&self, width: f64, height: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .rect(width, height),
            )
        })
    }
    fn rounded_rect(&self, width: f64, height: f64, radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .rounded_rect(width, height, radius),
            )
        })
    }
    /// Create a live frame around drawable or text-selection bounds.
    #[pyo3(signature = (targets, *, padding=None, corner_radius=0.08))]
    fn surrounding_rect(
        &self,
        py: Python<'_>,
        targets: &Bound<'_, PyAny>,
        padding: Option<Bound<'_, PyAny>>,
        corner_radius: f64,
    ) -> PyResult<Py<PySurroundingRect>> {
        crate::custom::ensure_authoring_allowed()?;
        let targets = bounds_targets(targets)?;
        let padding = surrounding_padding(padding)?;
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        if targets
            .iter()
            .any(|(_, target)| !canvas.owns_drawable(target))
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "every surrounding_rect target must belong to this Scene",
            ));
        }
        let targets = targets.into_iter().map(|(target, _)| target).collect();
        let handle = canvas
            .surrounding_rect(targets, padding, corner_radius)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        drop(canvas);
        Py::new(
            py,
            PySurroundingRect::initializer(handle, self.inner.clone()),
        )
    }
    fn square(&self, s: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").square(s),
        ))
    }
    fn dot(&self, radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .dot(radius),
            )
        })
    }
    fn ellipse(&self, rx: f64, ry: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .ellipse(rx, ry),
            )
        })
    }
    #[pyo3(signature = (p1=None, p2=None, x2=None, y2=None, *, length=None, direction=None))]
    fn line(
        &self,
        p1: Option<Bound<'_, PyAny>>,
        p2: Option<Bound<'_, PyAny>>,
        x2: Option<f64>,
        y2: Option<f64>,
        length: Option<f64>,
        direction: Option<&crate::pylayout::PyDirection>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        if let Some(length) = length {
            if p1.is_some() || p2.is_some() || x2.is_some() || y2.is_some() {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "line(length=...) cannot be combined with endpoints or coordinates",
                ));
            }
            return canvas
                .line_with_length(
                    length,
                    direction.map_or(gaanim_layout::Direction::Right, |direction| direction.0),
                )
                .map(PyDrawable)
                .map_err(pyo3::exceptions::PyValueError::new_err);
        }
        if direction.is_some() {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "line(direction=...) requires length",
            ));
        }
        let (Some(p1), Some(p2)) = (p1, p2) else {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "line() expects length=..., two endpoints, or four numeric coordinates",
            ));
        };
        match (x2, y2) {
            (None, None) => Ok(PyDrawable(
                canvas.line_between(resolve_endpoint(&p1)?, resolve_endpoint(&p2)?),
            )),
            (Some(x2), Some(y2)) => {
                let x1 = p1.extract::<f64>().map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "legacy line(x1, y1, x2, y2) requires four numeric coordinates",
                    )
                })?;
                let y1 = p2.extract::<f64>().map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "legacy line(x1, y1, x2, y2) requires four numeric coordinates",
                    )
                })?;
                Ok(PyDrawable(canvas.line(x1, y1, x2, y2)))
            }
            _ => Err(pyo3::exceptions::PyTypeError::new_err(
                "line() expects two endpoints or four numeric coordinates",
            )),
        }
    }
    #[pyo3(signature = (x1, y1, x2, y2, *, head_length=None, head_width=None, body_width=None, max_head_ratio=None))]
    #[allow(clippy::too_many_arguments)]
    fn arrow(
        &self,
        x1: f64,
        y1: f64,
        x2: f64,
        y2: f64,
        head_length: Option<f64>,
        head_width: Option<f64>,
        body_width: Option<f64>,
        max_head_ratio: Option<f64>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let (head_length, head_width, body_width) =
            arrow_dimensions(head_length, head_width, body_width);
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        canvas
            .arrow_with_dimensions(
                (x1, y1),
                (x2, y2),
                head_length,
                head_width,
                body_width,
                max_head_ratio,
            )
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }
    #[pyo3(signature = (start, end, *, via=None, head_length=0.18, head_width=0.15, body_width=0.036, max_head_ratio=None))]
    #[allow(clippy::too_many_arguments)]
    fn connector(
        &self,
        start: &Bound<'_, PyAny>,
        end: &Bound<'_, PyAny>,
        via: Option<Vec<Bound<'_, PyAny>>>,
        head_length: f64,
        head_width: f64,
        body_width: f64,
        max_head_ratio: Option<f64>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        // Preserve ownership when a drawable is used directly as an endpoint.
        let endpoint = |value: &Bound<'_, PyAny>| -> PyResult<CanvasEndpoint> {
            if let Ok(drawable) = value.extract::<PyRef<PyDrawable>>() {
                Ok(drawable
                    .0
                    .anchor_point(
                        gaanim_api::canvas::Anchor::Center,
                        gaanim_core::glam::DVec3::ZERO,
                    )
                    .into())
            } else {
                resolve_endpoint(value)
            }
        };
        let start = endpoint(start)?;
        let end = endpoint(end)?;
        let via = via
            .unwrap_or_default()
            .iter()
            .map(endpoint)
            .collect::<PyResult<Vec<_>>>()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .connector(
                start,
                end,
                via,
                head_length,
                head_width,
                body_width,
                max_head_ratio,
            )
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }
    #[pyo3(signature = (p1, p2, x2=None, y2=None, *, dash_length=0.16, gap_length=0.10))]
    fn dashed_line(
        &self,
        p1: Bound<'_, PyAny>,
        p2: Bound<'_, PyAny>,
        x2: Option<f64>,
        y2: Option<f64>,
        dash_length: f64,
        gap_length: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !dash_length.is_finite()
            || !gap_length.is_finite()
            || dash_length <= 0.0
            || gap_length <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "dash_length and gap_length must be finite positive numbers",
            ));
        }
        // The same endpoints `line` takes: two points or drawables, or four
        // coordinates.
        let (from, to) = match (x2, y2) {
            (None, None) => (resolve_endpoint(&p1)?, resolve_endpoint(&p2)?),
            (Some(x2), Some(y2)) => {
                let coordinate = |value: &Bound<'_, PyAny>| {
                    value.extract::<f64>().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err(
                            "dashed_line(x1, y1, x2, y2) requires four numeric coordinates",
                        )
                    })
                };
                (
                    CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(
                        coordinate(&p1)?,
                        coordinate(&p2)?,
                        0.0,
                    )),
                    CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(x2, y2, 0.0)),
                )
            }
            _ => {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "dashed_line() expects two endpoints or four numeric coordinates",
                ));
            }
        };
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .dashed_line_between(from, to, dash_length, gap_length),
        ))
    }

    #[pyo3(signature = (x1, y1, x2, y2, *, head_length=None, head_width=None, body_width=None))]
    #[allow(clippy::too_many_arguments)]
    fn double_arrow(
        &self,
        x1: f64,
        y1: f64,
        x2: f64,
        y2: f64,
        head_length: Option<f64>,
        head_width: Option<f64>,
        body_width: Option<f64>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        for value in [head_length, head_width, body_width].into_iter().flatten() {
            if !value.is_finite() || value <= 0.0 {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "head_length, head_width and body_width must be finite positive numbers",
                ));
            }
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .double_arrow(x1, y1, x2, y2, head_length, head_width, body_width),
        ))
    }

    /// One drawable holding a filled circle of `radius` at each position.
    #[pyo3(signature = (positions, radius = 0.06))]
    fn points(&self, positions: Vec<(f64, f64)>, radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .points(positions, radius)
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    #[pyo3(signature = (view="isometric", *, azimuth=None, elevation=None, origin=(0.0, 0.0), scale=1.0))]
    fn axonometric(
        &self,
        view: &str,
        azimuth: Option<f64>,
        elevation: Option<f64>,
        origin: (f64, f64),
        scale: f64,
    ) -> PyResult<crate::pyaxonometric::PyAxonometric> {
        crate::custom::ensure_authoring_allowed()?;
        let view = crate::pyaxonometric::axonometric_view(view, azimuth, elevation, origin, scale)?;
        Ok(crate::pyaxonometric::PyAxonometric {
            inner: self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .axonometric(view),
        })
    }

    fn polygon(&self, points: Vec<(f64, f64)>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if points.len() < 3 || points.iter().any(|(x, y)| !x.is_finite() || !y.is_finite()) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "polygon requires at least three finite points",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .polygon(points),
        ))
    }

    fn star(&self, points: u32, outer_radius: f64, inner_radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if points < 2
            || !outer_radius.is_finite()
            || !inner_radius.is_finite()
            || outer_radius <= 0.0
            || inner_radius <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "star requires at least two points and finite positive radii",
            ));
        }
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").star(
                points,
                outer_radius,
                inner_radius,
            ),
        ))
    }

    fn regular_polygon(&self, sides: u32, radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if sides < 3 || !radius.is_finite() || radius <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "regular_polygon requires at least three sides and a finite positive radius",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .regular_polygon(sides, radius),
        ))
    }

    fn sector(
        &self,
        cx: f64,
        cy: f64,
        radius: f64,
        start_angle: f64,
        sweep_angle: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !radius.is_finite()
            || !start_angle.is_finite()
            || !sweep_angle.is_finite()
            || radius <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "sector requires a finite positive radius and finite angles",
            ));
        }
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").sector(
                cx,
                cy,
                radius,
                start_angle,
                sweep_angle,
            ),
        ))
    }

    fn annulus(&self, outer_radius: f64, inner_radius: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !outer_radius.is_finite()
            || !inner_radius.is_finite()
            || inner_radius <= 0.0
            || outer_radius <= inner_radius
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "annulus requires finite radii with outer_radius greater than inner_radius",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .annulus(outer_radius, inner_radius),
        ))
    }

    fn brace(&self, x1: f64, y1: f64, x2: f64, y2: f64, height: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !x1.is_finite()
            || !y1.is_finite()
            || !x2.is_finite()
            || !y2.is_finite()
            || !height.is_finite()
            || height == 0.0
            || (x1 == x2 && y1 == y2)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "brace requires distinct finite endpoints and a non-zero finite height",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .brace(x1, y1, x2, y2, height),
        ))
    }

    fn checkmark(&self, size: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !size.is_finite() || size <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "checkmark size must be a finite positive number",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .checkmark(size),
        ))
    }

    fn cross(&self, size: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !size.is_finite() || size <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "cross size must be a finite positive number",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .cross(size),
        ))
    }

    fn right_angle(&self, arm_length: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !arm_length.is_finite() || arm_length <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "right_angle arm_length must be a finite positive number",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .right_angle(arm_length),
        ))
    }

    fn arc(
        &self,
        cx: f64,
        cy: f64,
        radius: f64,
        start_angle: f64,
        sweep_angle: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(self.inner.lock().expect("scene canvas poisoned").arc(
                cx,
                cy,
                radius,
                start_angle,
                sweep_angle,
            ))
        })
    }

    #[allow(clippy::too_many_arguments)]
    fn ellipse_arc(
        &self,
        cx: f64,
        cy: f64,
        rx: f64,
        ry: f64,
        start_angle: f64,
        sweep_angle: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if ![cx, cy, start_angle, sweep_angle]
            .iter()
            .all(|value| value.is_finite())
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "ellipse_arc center and angles must be finite",
            ));
        }
        if !(rx.is_finite() && ry.is_finite() && rx > 0.0 && ry > 0.0) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "ellipse_arc radii must be finite and positive",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .ellipse_arc(cx, cy, rx, ry, start_angle, sweep_angle),
        ))
    }
    #[pyo3(signature = (x1, y1, x2, y2, angle, *, head_length=None, head_width=None, body_width=None, max_head_ratio=None))]
    #[allow(clippy::too_many_arguments)]
    fn curved_arrow(
        &self,
        x1: f64,
        y1: f64,
        x2: f64,
        y2: f64,
        angle: f64,
        head_length: Option<f64>,
        head_width: Option<f64>,
        body_width: Option<f64>,
        max_head_ratio: Option<f64>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let (head_length, head_width, body_width) =
            arrow_dimensions(head_length, head_width, body_width);
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .curved_arrow_with_dimensions(
                (x1, y1),
                (x2, y2),
                angle,
                head_length,
                head_width,
                body_width,
                max_head_ratio,
            )
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }
    #[pyo3(signature = (cx, cy, radius, start_angle, sweep_angle, *, head_length=None, head_width=None, body_width=None, max_head_ratio=None))]
    #[allow(clippy::too_many_arguments)]
    fn curved_arrow_arc(
        &self,
        cx: f64,
        cy: f64,
        radius: f64,
        start_angle: f64,
        sweep_angle: f64,
        head_length: Option<f64>,
        head_width: Option<f64>,
        body_width: Option<f64>,
        max_head_ratio: Option<f64>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let (head_length, head_width, body_width) =
            arrow_dimensions(head_length, head_width, body_width);
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .curved_arrow_arc_with_dimensions(
                (cx, cy),
                radius,
                start_angle,
                sweep_angle,
                head_length,
                head_width,
                body_width,
                max_head_ratio,
            )
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }
}

#[pymethods]
impl PyFx {
    /// Dim everything outside `target` while an overlay with a hole around it
    /// fades in and, by default, back out.
    #[pyo3(signature = (target, *, dim=0.7, padding=None, corner_radius=0.1))]
    fn spotlight(
        &self,
        target: &Bound<'_, PyAny>,
        dim: f64,
        padding: Option<Bound<'_, PyAny>>,
        corner_radius: f64,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let targets = bounds_targets(target)?;
        let padding = match padding {
            Some(value) => surrounding_padding(Some(value))?,
            None => [0.2; 4],
        };
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        if targets
            .iter()
            .any(|(_, target)| !canvas.owns_drawable(target))
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "every spotlight target must belong to this Scene",
            ));
        }
        let targets = targets.into_iter().map(|(target, _)| target).collect();
        let inner = canvas
            .spotlight(targets, dim, padding, corner_radius)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Ok(PyCanvasAnim { inner })
    }

    /// A deterministic particle emitter: continuous emission at `rate` from
    /// the cursor plus bursts from `burst` and `animate.burst`.
    #[pyo3(signature = (
        emitter=None,
        *,
        rate=30.0,
        duration=None,
        lifetime=None,
        speed=None,
        direction=std::f64::consts::FRAC_PI_2,
        spread=std::f64::consts::TAU,
        gravity=(0.0, 0.0),
        drag=0.0,
        size=None,
        size_end=1.0,
        fade=0.3,
        spin=None,
        flutter=0.0,
        shape="circle",
        color=None,
        seed=0,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn particles<'py>(
        &self,
        py: Python<'py>,
        emitter: Option<Bound<'py, PyAny>>,
        rate: f64,
        duration: Option<f64>,
        lifetime: Option<Bound<'py, PyAny>>,
        speed: Option<Bound<'py, PyAny>>,
        direction: f64,
        spread: f64,
        gravity: (f64, f64),
        drag: f64,
        size: Option<Bound<'py, PyAny>>,
        size_end: f64,
        fade: f64,
        spin: Option<Bound<'py, PyAny>>,
        flutter: f64,
        shape: &str,
        color: Option<Bound<'py, PyAny>>,
        seed: u64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let or =
            |value: Option<Bound<'py, PyAny>>, default: Bound<'py, PyAny>| value.unwrap_or(default);
        let pair = |low: f64, high: f64| -> PyResult<Bound<'py, PyAny>> {
            Ok((low, high).into_pyobject(py)?.into_any())
        };
        let emitter = match emitter {
            Some(emitter) => emitter,
            None => (0.0, 0.0).into_pyobject(py)?.into_any(),
        };
        let args = crate::particles::ParticleArgs {
            rate,
            duration,
            lifetime: or(lifetime, pair(0.6, 1.2)?),
            speed: or(speed, pair(1.0, 2.0)?),
            direction,
            spread,
            gravity,
            drag,
            size: or(size, pair(0.03, 0.06)?),
            size_end,
            fade,
            spin: or(spin, 0.0f64.into_pyobject(py)?.into_any()),
            flutter,
            shape: shape.to_string(),
            color: or(color, "#ffffff".into_pyobject(py)?.into_any()),
            seed,
        };
        crate::particles::particles(&self.inner, &emitter, args)
    }

    /// Confetti thrown up from `origin`: `count` spinning paper strips burst
    /// at the cursor, then fall and sway.
    #[pyo3(signature = (
        origin=None,
        count=120,
        *,
        seed=0,
        colors=None,
        speed=None,
        direction=std::f64::consts::FRAC_PI_2,
        spread=0.9,
        gravity=(0.0, -6.0),
        lifetime=None,
        size=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn confetti<'py>(
        &self,
        py: Python<'py>,
        origin: Option<Bound<'py, PyAny>>,
        count: u32,
        seed: u64,
        colors: Option<Bound<'py, PyAny>>,
        speed: Option<Bound<'py, PyAny>>,
        direction: f64,
        spread: f64,
        gravity: (f64, f64),
        lifetime: Option<Bound<'py, PyAny>>,
        size: Option<Bound<'py, PyAny>>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let origin = match origin {
            Some(origin) => origin,
            None => (0.0, 0.0).into_pyobject(py)?.into_any(),
        };
        let args = crate::particles::ConfettiArgs {
            count,
            seed,
            colors,
            speed,
            direction,
            spread,
            gravity,
            lifetime,
            size,
        };
        crate::particles::confetti(&self.inner, &origin, args)
    }
}

#[pymethods]
impl PyMechanics {
    fn dimension(&self, x1: f64, y1: f64, x2: f64, y2: f64, offset: f64) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        Ok({
            PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .dimension(x1, y1, x2, y2, offset),
            )
        })
    }
}

#[pymethods]
impl PyGeometry {
    /// Create an open polyline from points or a composed path from cursor commands.
    ///
    /// This is the primary path entry point. `polyline()` and `curve()` remain
    /// available when the caller prefers an explicit shape kind.
    fn path(&self, definition: Bound<'_, PyAny>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if let Ok(points) = definition.extract::<Vec<(f64, f64)>>() {
            if points.len() < 2 {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "a point path requires at least two points",
                ));
            }
            return Ok(PyDrawable(
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .polyline(&points),
            ));
        }

        let elements = parse_curve_elements(&definition)?;
        if elements.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "a command path requires at least one command",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .curve(elements),
        ))
    }

    #[pyo3(signature = (points, *, closed=false))]
    fn polyline(
        &self,
        points: Vec<(Bound<'_, PyAny>, Bound<'_, PyAny>)>,
        closed: bool,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let constant = |value: &Bound<'_, PyAny>| {
            value
                .extract::<f64>()
                .ok()
                .filter(|_| !value.is_instance_of::<pyo3::types::PyBool>())
        };
        let fixed: Option<Vec<(f64, f64)>> = points
            .iter()
            .map(|(x, y)| Some((constant(x)?, constant(y)?)))
            .collect();
        if let Some(fixed) = &fixed {
            let mut canvas = self.inner.lock().expect("scene canvas poisoned");
            return Ok(PyDrawable(if closed {
                canvas.closed_polyline(fixed)
            } else {
                canvas.polyline(fixed)
            }));
        }
        // Signals in the coordinates make a polyline redrawn every frame.
        let mut sources = Vec::with_capacity(points.len());
        for (x, y) in points {
            let mut pair = [None, None];
            for (slot, value) in pair.iter_mut().zip([x, y]) {
                let scalar = crate::visualization::extract_deferred_scalar(value)?;
                scalar.validate(&self.inner)?;
                *slot = Some(scalar.source);
            }
            let [Some(x), Some(y)] = pair else {
                unreachable!("both coordinates are read")
            };
            sources.push((x, y));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .reactive_polyline(sources, closed),
        ))
    }

    #[pyo3(signature = (balls, *, threshold=1.0, smoothness=0.4))]
    fn metaballs(
        &self,
        balls: Vec<PyDrawable>,
        threshold: f64,
        smoothness: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if balls.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "metaballs needs at least one drawable",
            ));
        }
        let handles: Vec<&gaanim_api::canvas::DrawableHandle> =
            balls.iter().map(|ball| &ball.0).collect();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .metaballs(&handles, threshold, smoothness)
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    fn bezier(
        &self,
        start: (f64, f64),
        controls: Vec<(f64, f64)>,
        end: (f64, f64),
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !(1..=2).contains(&controls.len()) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "controls must contain one point (quadratic) or two points (cubic)",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .bezier(start, controls, end),
        ))
    }

    /// Create a composed native curve from Typst-inspired cursor commands.
    ///
    /// Each command is `(name, arguments)`. Use `move`, `line`, `quad`, and
    /// `cubic` for absolute coordinates; append `_rel` to make every point an
    /// offset from the current cursor. `quad` takes `(control, endpoint)` and
    /// `cubic` takes `(start_control, end_control, endpoint)`. A control may be
    /// a point, `None` (a collapsed handle), or `"auto"` (a reflected handle).
    /// Finish a subpath with `close` or `close_smooth`, both with no arguments.
    fn curve(&self, commands: Bound<'_, PyAny>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let elements = parse_curve_elements(&commands)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .curve(elements),
        ))
    }
}

impl PyTypography {
    /// Markup mode used when a call does not pass ``markup=``.
    fn default_markup(&self) -> bool {
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .default_text_markup()
    }
}

impl PySlideKit {
    /// Markup mode used when a call does not pass ``markup=``.
    fn default_markup(&self) -> bool {
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .default_text_markup()
    }
}

#[pymethods]
impl PyTypography {
    #[pyo3(signature = (*content, role=None, style=None, flow=None, font=None, math_font=None, size=None, weight=None, italic=None, color=None, opacity=None, letter_spacing=None, word_spacing=None, baseline=None, wrap=None, text_align=None, line_spacing=None, max_lines=None, overflow=None, direction=None, hyphenate=None, lang=None, markup=None, text_box=None))]
    #[allow(clippy::too_many_arguments)]
    fn __call__<'py>(
        &self,
        py: Python<'py>,
        content: &Bound<'py, PyTuple>,
        role: Option<&str>,
        style: Option<PyTextStyle>,
        flow: Option<PyTextFlow>,
        font: Option<String>,
        math_font: Option<String>,
        size: Option<f64>,
        weight: Option<u16>,
        italic: Option<bool>,
        color: Option<PyColor>,
        opacity: Option<f32>,
        letter_spacing: Option<f64>,
        word_spacing: Option<f64>,
        baseline: Option<f64>,
        wrap: Option<&Bound<'py, PyAny>>,
        text_align: Option<&str>,
        line_spacing: Option<f64>,
        max_lines: Option<usize>,
        overflow: Option<&str>,
        direction: Option<&str>,
        hyphenate: Option<bool>,
        lang: Option<String>,
        markup: Option<bool>,
        text_box: Option<&str>,
    ) -> PyResult<Py<PyText>> {
        crate::custom::ensure_authoring_allowed()?;
        let markup = markup.unwrap_or_else(|| self.default_markup());
        // Without an explicit alignment, an anchored move_to decides it.
        let derive_align = flow.is_none() && text_align.is_none();
        let spec = build_text_spec(
            content,
            false,
            role,
            style,
            flow,
            font,
            math_font,
            size,
            weight,
            italic,
            color,
            opacity,
            letter_spacing,
            word_spacing,
            baseline,
            wrap,
            text_align,
            line_spacing,
            max_lines,
            overflow,
            direction,
            hyphenate,
            lang,
            markup,
        )?;
        let mut spec = spec;
        if let Some(value) = text_box {
            spec.flow.text_box = crate::pytext::parse_text_box(value)?;
        }
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .text_spec(spec.clone());
        Py::new(
            py,
            PyText::initializer_with_derived_align(handle, spec, derive_align),
        )
    }

    /// Create a Text whose glyphs follow the path of a drawable.
    #[pyo3(signature = (content, path, *, align="start", orient=true, reverse=false, offset=0.0, role=None, style=None, font=None, size=None, weight=None, italic=None, color=None, opacity=None, letter_spacing=None, word_spacing=None, markup=None))]
    #[allow(clippy::too_many_arguments)]
    fn on_path<'py>(
        &self,
        py: Python<'py>,
        content: &Bound<'py, PyAny>,
        path: &PyDrawable,
        align: &str,
        orient: bool,
        reverse: bool,
        offset: f64,
        role: Option<&str>,
        style: Option<PyTextStyle>,
        font: Option<String>,
        size: Option<f64>,
        weight: Option<u16>,
        italic: Option<bool>,
        color: Option<PyColor>,
        opacity: Option<f32>,
        letter_spacing: Option<f64>,
        word_spacing: Option<f64>,
        markup: Option<bool>,
    ) -> PyResult<Py<PyText>> {
        crate::custom::ensure_authoring_allowed()?;
        let align = gaanim_api::canvas::TextPathAlign::parse(align).ok_or_else(|| {
            pyo3::exceptions::PyValueError::new_err(format!(
                "align must be {}",
                gaanim_api::canvas::TextPathAlign::NAMES
            ))
        })?;
        let markup = markup.unwrap_or_else(|| self.default_markup());
        let mut spec = build_text_spec(
            &PyTuple::new(py, [content])?,
            false,
            role,
            style,
            None,
            font,
            None,
            size,
            weight,
            italic,
            color,
            opacity,
            letter_spacing,
            word_spacing,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            markup,
        )?;
        // One line laid along the path: wrapping would stack glyphs on it.
        spec.flow.wrap = gaanim_text::prelude::TextWrap::NoWrap;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .text_on_path(spec.clone(), &path.0, align, orient, reverse, offset)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Py::new(py, PyText::initializer(handle, spec))
    }

    #[pyo3(signature = (*content, role=None, style=None, flow=None, font=None, math_font=None, size=None, weight=None, italic=None, color=None, opacity=None, letter_spacing=None, word_spacing=None, baseline=None, wrap=None, text_align=None, line_spacing=None, max_lines=None, overflow=None, direction=None, hyphenate=None))]
    #[allow(clippy::too_many_arguments)]
    fn equation<'py>(
        &self,
        py: Python<'py>,
        content: &Bound<'py, PyTuple>,
        role: Option<&str>,
        style: Option<PyTextStyle>,
        flow: Option<PyTextFlow>,
        font: Option<String>,
        math_font: Option<String>,
        size: Option<f64>,
        weight: Option<u16>,
        italic: Option<bool>,
        color: Option<PyColor>,
        opacity: Option<f32>,
        letter_spacing: Option<f64>,
        word_spacing: Option<f64>,
        baseline: Option<f64>,
        wrap: Option<&Bound<'py, PyAny>>,
        text_align: Option<&str>,
        line_spacing: Option<f64>,
        max_lines: Option<usize>,
        overflow: Option<&str>,
        direction: Option<&str>,
        hyphenate: Option<bool>,
    ) -> PyResult<Py<PyText>> {
        crate::custom::ensure_authoring_allowed()?;
        let spec = build_text_spec(
            content,
            true,
            role,
            style,
            flow,
            font,
            math_font,
            size,
            weight,
            italic,
            color,
            opacity,
            letter_spacing,
            word_spacing,
            baseline,
            wrap,
            text_align,
            line_spacing,
            max_lines,
            overflow,
            direction,
            hyphenate,
            None,
            true,
        )?;
        let errors = gaanim_text::typst_compiler::typst_source_errors(&spec.spaced_text());
        if !errors.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "invalid equation: {}",
                errors.join("; ")
            )));
        }
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .text_spec(spec.clone());
        Py::new(py, PyText::initializer(handle, spec))
    }
}

#[pymethods]
impl PyVisualization {
    /// Create a selectable matrix composed from individual drawables.
    #[pyo3(signature = (data, **options))]
    fn matrix<'py>(
        &self,
        py: Python<'py>,
        data: &Bound<'py, PyAny>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.matrix")?;
        Ok(module
            .getattr("_build_matrix")?
            .call((self.scene.bind(py), data), options)?
            .unbind())
    }

    /// An array of cells with indices and pointers; see `gaanim_core.pyi`.
    #[pyo3(signature = (values, **options))]
    fn array<'py>(
        &self,
        py: Python<'py>,
        values: &Bound<'py, PyAny>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.data_structures")?;
        Ok(module
            .getattr("_build_array")?
            .call((self.scene.bind(py), values), options)?
            .unbind())
    }

    /// A stack of cells that grows upward; see `gaanim_core.pyi`.
    #[pyo3(signature = (values=None, **options))]
    fn stack<'py>(
        &self,
        py: Python<'py>,
        values: Option<&Bound<'py, PyAny>>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.data_structures")?;
        Ok(module
            .getattr("_build_stack")?
            .call(
                (
                    self.scene.bind(py),
                    values.map_or_else(|| PyTuple::empty(py).into_any(), |values| values.clone()),
                ),
                options,
            )?
            .unbind())
    }

    /// A queue of cells, front on the left; see `gaanim_core.pyi`.
    #[pyo3(signature = (values=None, **options))]
    fn queue<'py>(
        &self,
        py: Python<'py>,
        values: Option<&Bound<'py, PyAny>>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.data_structures")?;
        Ok(module
            .getattr("_build_queue")?
            .call(
                (
                    self.scene.bind(py),
                    values.map_or_else(|| PyTuple::empty(py).into_any(), |values| values.clone()),
                ),
                options,
            )?
            .unbind())
    }

    /// Nodes linked by arrows; see `gaanim_core.pyi`.
    #[pyo3(signature = (values, **options))]
    fn linked_list<'py>(
        &self,
        py: Python<'py>,
        values: &Bound<'py, PyAny>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.data_structures")?;
        Ok(module
            .getattr("_build_linked_list")?
            .call((self.scene.bind(py), values), options)?
            .unbind())
    }

    /// Draw one element per signal (a spectrum, a waveform); see
    /// `gaanim_core.pyi`.
    #[pyo3(signature = (values, **options))]
    fn equalizer<'py>(
        &self,
        py: Python<'py>,
        values: &Bound<'py, PyAny>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.audio_viz")?;
        Ok(module
            .getattr("_build_equalizer")?
            .call((self.scene.bind(py), values), options)?
            .unbind())
    }

    /// An axis of dates whose labelled events stack in lanes; see
    /// `gaanim_core.pyi`.
    #[pyo3(signature = (start, end, **options))]
    fn timeline<'py>(
        &self,
        py: Python<'py>,
        start: &Bound<'py, PyAny>,
        end: &Bound<'py, PyAny>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.timeline")?;
        Ok(module
            .getattr("_build_timeline")?
            .call((self.scene.bind(py), start, end), options)?
            .unbind())
    }
}

/// `scene.ui`: interface elements built in Python from the scene's public API.
#[pyclass(name = "UI", module = "gaanim_core")]
pub struct PyUi {
    pub(crate) scene: Py<PyScene>,
}

#[pymethods]
impl PyUi {
    /// A mouse pointer for software demonstrations; see `gaanim_core.pyi`.
    #[pyo3(signature = (**options))]
    fn pointer<'py>(
        &self,
        py: Python<'py>,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Py<PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let module = py.import("gaanim.pointer")?;
        Ok(module
            .getattr("_build_pointer")?
            .call((self.scene.bind(py),), options)?
            .unbind())
    }
}

#[pymethods]
impl PyGeometry {
    /// Extrude the outline a 2D drawable fills into a 3D mesh.
    #[pyo3(signature = (source, depth=0.2, *, bevel=0.0, material=None, tolerance=0.01, keep_source=false))]
    #[allow(clippy::too_many_arguments)]
    fn extrude<'py>(
        &self,
        py: Python<'py>,
        source: &PyDrawable,
        depth: f64,
        bevel: f64,
        material: Option<PyMaterial3D>,
        tolerance: f64,
        keep_source: bool,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .extrude(
                &source.0,
                depth,
                bevel,
                tolerance,
                material.map(|value| value.0),
                keep_source,
            )
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (size=2.0, *, material=None))]
    fn cube<'py>(
        &self,
        py: Python<'py>,
        size: f64,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .cube(size, material.map(|value| value.0).unwrap_or_default())
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (radius=1.0, *, segments=32, rings=16, material=None, color_at=None))]
    fn sphere<'py>(
        &self,
        py: Python<'py>,
        radius: f64,
        segments: u32,
        rings: u32,
        material: Option<PyMaterial3D>,
        color_at: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let material = material.map(|value| value.0).unwrap_or_default();
        let invalid = |error: gaanim_objects::primitives3d::Primitive3DError| {
            pyo3::exceptions::PyValueError::new_err(error.to_string())
        };
        // Evaluate user code before taking the scene lock.
        let colors = if let Some(color_at) = color_at {
            let samples =
                gaanim_objects::primitives3d::sphere_color_samples(radius, segments, rings)
                    .map_err(invalid)?;
            Some(
                samples
                    .map(|sample| Ok(color_at.call1(sample)?.extract::<PyColor>()?.0))
                    .collect::<PyResult<Vec<_>>>()?,
            )
        } else {
            None
        };
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let handle = match colors {
            Some(colors) => scene.sphere_with_colors(radius, segments, rings, material, colors),
            None => scene.sphere(radius, segments, rings, material),
        }
        .map_err(invalid)?;
        drop(scene);
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (radius=1.0, height=2.0, *, segments=32, caps=true, material=None))]
    fn cylinder<'py>(
        &self,
        py: Python<'py>,
        radius: f64,
        height: f64,
        segments: u32,
        caps: bool,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .cylinder(
                radius,
                height,
                segments,
                caps,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (radius=1.0, height=2.0, *, segments=32, cap=true, material=None))]
    fn cone<'py>(
        &self,
        py: Python<'py>,
        radius: f64,
        height: f64,
        segments: u32,
        cap: bool,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .cone(
                radius,
                height,
                segments,
                cap,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (width=2.0, height=2.0, *, subdivisions=(1, 1), material=None))]
    fn plane<'py>(
        &self,
        py: Python<'py>,
        width: f64,
        height: f64,
        subdivisions: (u32, u32),
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .plane(
                width,
                height,
                subdivisions,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (major_radius=1.0, minor_radius=0.3, *, segments=48, rings=24, material=None))]
    fn torus<'py>(
        &self,
        py: Python<'py>,
        major_radius: f64,
        minor_radius: f64,
        segments: u32,
        rings: u32,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .torus(
                major_radius,
                minor_radius,
                segments,
                rings,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (start, end, *, shaft_radius=None, head_radius=None, head_length=None, segments=24, material=None))]
    #[allow(clippy::too_many_arguments)]
    fn arrow_3d<'py>(
        &self,
        py: Python<'py>,
        start: (f64, f64, f64),
        end: (f64, f64, f64),
        shaft_radius: Option<f64>,
        head_radius: Option<f64>,
        head_length: Option<f64>,
        segments: u32,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let sizes = gaanim_api::canvas::ArrowSizes {
            shaft_radius,
            head_radius,
            head_length,
        };
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .arrow_3d(
                [start.0, start.1, start.2],
                [end.0, end.1, end.2],
                sizes,
                segments,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (points, radius=0.1, *, segments=16, closed=false, caps=true, material=None))]
    #[allow(clippy::too_many_arguments)]
    fn tube<'py>(
        &self,
        py: Python<'py>,
        points: Vec<(f64, f64, f64)>,
        radius: f64,
        segments: u32,
        closed: bool,
        caps: bool,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let points: Vec<[f64; 3]> = points.into_iter().map(|(x, y, z)| [x, y, z]).collect();
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .tube(
                &points,
                radius,
                segments,
                closed,
                caps,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// A lit 3D line between two endpoints that follows them as they move.
    #[pyo3(signature = (start, end, thickness=0.05, *, segments=16, caps=true, material=None))]
    #[allow(clippy::too_many_arguments)]
    fn line_3d<'py>(
        &self,
        py: Python<'py>,
        start: Bound<'py, PyAny>,
        end: Bound<'py, PyAny>,
        thickness: f64,
        segments: u32,
        caps: bool,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let from = resolve_endpoint(&start)?;
        let to = resolve_endpoint(&end)?;
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        // Drawables of other scenes may share ids with this one's.
        let foreign = |end: &Bound<'py, PyAny>| {
            end.extract::<PyRef<PyDrawable>>()
                .is_ok_and(|drawable| !canvas.owns(&drawable.0))
        };
        if foreign(&start) || foreign(&end) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                gaanim_api::canvas::Line3DError::InvalidEndpoint.to_string(),
            ));
        }
        let handle = canvas
            .line_3d(
                from,
                to,
                thickness,
                segments,
                caps,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        drop(canvas);
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// One drawable with a lit sphere at each of many points.
    #[pyo3(signature = (positions, radius=0.05, *, colors=None, segments=12, rings=8, material=None))]
    #[allow(clippy::too_many_arguments)]
    fn points_3d<'py>(
        &self,
        py: Python<'py>,
        positions: Vec<[f64; 3]>,
        radius: f64,
        colors: Option<Vec<PyColor>>,
        segments: u32,
        rings: u32,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .points_3d(
                &positions,
                radius,
                (segments, rings),
                colors.map(|colors| colors.into_iter().map(|color| color.0).collect()),
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// One drawable that draws a primitive's mesh at each of many points.
    #[pyo3(signature = (mesh, positions, *, scales=None, rotations=None, colors=None, keep_mesh=false))]
    #[allow(clippy::too_many_arguments)]
    fn instances<'py>(
        &self,
        py: Python<'py>,
        mesh: PyRef<'py, PyDrawable>,
        positions: Vec<[f64; 3]>,
        scales: Option<Vec<Bound<'py, PyAny>>>,
        rotations: Option<Vec<[f64; 3]>>,
        colors: Option<Vec<PyColor>>,
        keep_mesh: bool,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        // A scale is one number for all three axes, or one per axis.
        let scales = scales
            .map(|scales| {
                scales
                    .iter()
                    .map(|scale| match scale.extract::<f64>() {
                        Ok(value) => Ok([value as f32; 3]),
                        Err(_) => scale
                            .extract::<[f64; 3]>()
                            .map(|axes| axes.map(|value| value as f32))
                            .map_err(|_| {
                                pyo3::exceptions::PyTypeError::new_err(
                                    "each scale is a number or an (x, y, z) triple",
                                )
                            }),
                    })
                    .collect::<PyResult<Vec<_>>>()
            })
            .transpose()?;
        let copies = gaanim_scene::MeshCopies {
            positions: positions
                .iter()
                .map(|point| point.map(|value| value as f32))
                .collect(),
            scales,
            rotations: rotations.map(|turns| {
                turns
                    .iter()
                    .map(|[x, y, z]| {
                        gaanim_core::glam::DQuat::from_euler(
                            gaanim_core::glam::EulerRot::XYZ,
                            *x,
                            *y,
                            *z,
                        )
                        .as_quat()
                        .to_array()
                    })
                    .collect()
            }),
            colors: colors.map(|colors| {
                colors
                    .into_iter()
                    .map(|color| gaanim_api::canvas::linear_color(color.0))
                    .collect()
            }),
        };
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        let handle = canvas
            .instances(&mesh.0, copies, keep_mesh)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        drop(canvas);
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// A lit mesh from vertices and triangles in its own coordinates.
    #[pyo3(signature = (vertices, triangles, *, colors=None, material=None))]
    fn mesh<'py>(
        &self,
        py: Python<'py>,
        vertices: Vec<[f64; 3]>,
        triangles: Vec<[u32; 3]>,
        colors: Option<Vec<PyColor>>,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .mesh_3d(
                &vertices,
                &triangles,
                colors.map(|colors| colors.into_iter().map(|color| color.0).collect()),
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// The lit surface where a scalar field equals `level`.
    #[pyo3(signature = (field, level=0.0, *, x_range=(-1.0, 1.0), y_range=(-1.0, 1.0), z_range=(-1.0, 1.0), resolution=crate::field::Resolution::Each(48), vectorized=false, material=None))]
    #[allow(clippy::too_many_arguments)]
    fn isosurface<'py>(
        &self,
        py: Python<'py>,
        field: Bound<'py, PyAny>,
        level: f64,
        x_range: (f64, f64),
        y_range: (f64, f64),
        z_range: (f64, f64),
        resolution: crate::field::Resolution,
        vectorized: bool,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let sampled = crate::field::sample(
            py,
            &field,
            [x_range, y_range, z_range],
            &resolution,
            vectorized,
        )?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .isosurface(
                &sampled,
                level as f32,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// A scalar field drawn as a cloud that glows and absorbs light.
    #[pyo3(signature = (field, *, x_range=(-1.0, 1.0), y_range=(-1.0, 1.0), z_range=(-1.0, 1.0), resolution=crate::field::Resolution::Each(48), vectorized=false, color_map=None, value_range=None, opacity=vec![0.0, 1.0], density=4.0))]
    #[allow(clippy::too_many_arguments)]
    fn volume<'py>(
        &self,
        py: Python<'py>,
        field: Bound<'py, PyAny>,
        x_range: (f64, f64),
        y_range: (f64, f64),
        z_range: (f64, f64),
        resolution: crate::field::Resolution,
        vectorized: bool,
        color_map: Option<crate::color::PyColorMapArg>,
        value_range: Option<(f64, f64)>,
        opacity: Vec<f64>,
        density: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if opacity.len() < 2 || !opacity.iter().all(|value| (0.0..=1.0).contains(value)) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "opacity needs at least two values, each between 0 and 1",
            ));
        }
        if !density.is_finite() || density < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "density must be finite and non-negative",
            ));
        }
        if value_range
            .is_some_and(|(low, high)| !low.is_finite() || !high.is_finite() || low == high)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "value_range must be two different finite values",
            ));
        }
        let color_map = match color_map {
            Some(color_map) => color_map.0,
            None => gaanim_core::ColorMap::named("viridis")
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?,
        };
        let colors = color_map
            .colors(256)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        // The opacity at each value: its stops spread evenly over the range,
        // straight lines between them.
        let stretch = (opacity.len() - 1) as f64;
        let mut transfer = [[0_u8; 4]; 256];
        for (index, (texel, color)) in transfer.iter_mut().zip(&colors).enumerate() {
            let at = index as f64 / 255.0 * stretch;
            let below = (at.floor() as usize).min(opacity.len() - 2);
            let alpha =
                opacity[below] + (opacity[below + 1] - opacity[below]) * (at - below as f64);
            let rgba = color.to_rgba8();
            let alpha = alpha * f64::from(rgba.a) / 255.0;
            *texel = [rgba.r, rgba.g, rgba.b, (alpha * 255.0).round() as u8];
        }
        let sampled = crate::field::sample(
            py,
            &field,
            [x_range, y_range, z_range],
            &resolution,
            vectorized,
        )?;
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").volume(
                &sampled,
                &transfer,
                value_range.map(|(low, high)| (low as f32, high as f32)),
                density as f32,
            ),
        ))
    }

    /// A lit solid of revolution: a `(r, y)` profile swept around the y axis.
    #[pyo3(signature = (profile, *, segments=64, material=None))]
    fn revolve<'py>(
        &self,
        py: Python<'py>,
        profile: Vec<[f64; 2]>,
        segments: u32,
        material: Option<PyMaterial3D>,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .revolve(
                &profile,
                segments,
                material.map(|value| value.0).unwrap_or_default(),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    /// Lay the outline a 2D drawable fills flat as a two-sided 3D sheet.
    #[pyo3(signature = (source, *, material=None, tolerance=0.01, keep_source=false))]
    fn flat_3d<'py>(
        &self,
        py: Python<'py>,
        source: &PyDrawable,
        material: Option<PyMaterial3D>,
        tolerance: f64,
        keep_source: bool,
    ) -> PyResult<Py<PyPrimitive3D>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .flat_3d(
                &source.0,
                tolerance,
                material.map(|value| value.0),
                keep_source,
            )
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Py::new(py, PyPrimitive3D::initializer(handle))
    }

    #[pyo3(signature = (kind="point", *, color=None, intensity=1.0, target=(0.0, 0.0, 0.0), angle=0.5, softness=0.25))]
    fn light_3d(
        &self,
        kind: &str,
        color: Option<PyColor>,
        intensity: f32,
        target: (f64, f64, f64),
        angle: f32,
        softness: f32,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !intensity.is_finite() || intensity < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "intensity must be finite and non-negative",
            ));
        }
        let kind = match kind {
            "point" => gaanim_scene::LightKind3D::Point,
            "directional" => gaanim_scene::LightKind3D::Directional,
            "spot" => {
                let target = gaanim_core::glam::DVec3::new(target.0, target.1, target.2);
                if !target.is_finite() {
                    return Err(pyo3::exceptions::PyValueError::new_err(
                        "target must be finite",
                    ));
                }
                let widest = gaanim_scene::SpotCone::MAX_ANGLE;
                if !(angle > 0.0 && angle <= widest) {
                    return Err(pyo3::exceptions::PyValueError::new_err(format!(
                        "angle must be above 0 and at most {widest} radians"
                    )));
                }
                if !(0.0..=1.0).contains(&softness) {
                    return Err(pyo3::exceptions::PyValueError::new_err(
                        "softness must be between 0 and 1",
                    ));
                }
                gaanim_scene::LightKind3D::Spot(gaanim_scene::SpotCone {
                    target,
                    angle,
                    softness,
                })
            }
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "kind must be 'point', 'directional' or 'spot'",
                ));
            }
        };
        let color = color.map_or(gaanim_core::peniko::Color::WHITE, |color| color.0);
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .light_3d(kind, color, intensity),
        ))
    }

    #[pyo3(signature = (preset="studio", intensity=1.0, shadows=true))]
    fn lighting_3d(&self, preset: &str, intensity: f32, shadows: bool) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if !intensity.is_finite() || intensity < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "intensity must be finite and non-negative",
            ));
        }
        let enabled = match preset {
            "studio" => true,
            "none" => false,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "preset must be 'studio' or 'none'",
                ));
            }
        };
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .lighting_3d(enabled, intensity, shadows);
        Ok(())
    }

    #[pyo3(signature = (mode="sorted", *, layers=4))]
    fn transparency_3d(&self, mode: &str, layers: i64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let max = i64::from(gaanim_scene::Transparency3D::MAX_LAYERS);
        if !(1..=max).contains(&layers) {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "layers must be between 1 and {max}"
            )));
        }
        let layers = match mode {
            "sorted" => 0,
            "order_independent" => layers as u8,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "mode must be 'sorted' or 'order_independent'",
                ));
            }
        };
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .transparency_3d(layers);
        Ok(())
    }

    #[pyo3(signature = (function, x_range=(-5.0, 5.0), y_range=(-5.0, 5.0), x_samples=20, y_samples=20, color=None))]
    fn surface(
        &self,
        function: Bound<'_, PyAny>,
        x_range: (f64, f64),
        y_range: (f64, f64),
        x_samples: usize,
        y_samples: usize,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if ![x_range.0, x_range.1, y_range.0, y_range.1]
            .iter()
            .all(|v| v.is_finite())
            || x_range.0 >= x_range.1
            || y_range.0 >= y_range.1
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "x_range/y_range must be finite with min < max",
            ));
        }
        if x_samples < 2 || y_samples < 2 || x_samples > 200 || y_samples > 200 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "x_samples/y_samples must be between 2 and 200",
            ));
        }
        let mut vertices: Vec<[f32; 3]> = Vec::with_capacity(x_samples * y_samples);
        for j in 0..y_samples {
            let y = y_range.0 + (y_range.1 - y_range.0) * (j as f64 / (y_samples - 1) as f64);
            for i in 0..x_samples {
                let x = x_range.0 + (x_range.1 - x_range.0) * (i as f64 / (x_samples - 1) as f64);
                let z: f64 = function.call1((x, y))?.extract()?;
                if !z.is_finite() {
                    return Err(pyo3::exceptions::PyValueError::new_err(
                        "surface function must return finite z",
                    ));
                }
                vertices.push([x as f32, y as f32, z as f32]);
            }
        }
        let mut indices: Vec<u32> = Vec::with_capacity((x_samples - 1) * (y_samples - 1) * 6);
        for j in 0..(y_samples - 1) {
            for i in 0..(x_samples - 1) {
                let a = (j * x_samples + i) as u32;
                let b = (j * x_samples + i + 1) as u32;
                let c = ((j + 1) * x_samples + i) as u32;
                let d = ((j + 1) * x_samples + i + 1) as u32;
                indices.extend_from_slice(&[a, b, d, a, d, c]);
            }
        }
        let color = color.map(|c| c.0);
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .surface_mesh(vertices, indices, color),
        ))
    }

    #[pyo3(signature = (points, color=None, *, colors=None, colormap=None))]
    fn polyline_3d(
        &self,
        points: Vec<(Bound<'_, PyAny>, Bound<'_, PyAny>, Bound<'_, PyAny>)>,
        color: Option<PyColor>,
        colors: Option<Vec<PyColor>>,
        colormap: Option<PyColorMapArg>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if points.len() < 2 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "polyline_3d requires at least 2 points",
            ));
        }
        let constant = |value: &Bound<'_, PyAny>| {
            value
                .extract::<f64>()
                .ok()
                .filter(|_| !value.is_instance_of::<pyo3::types::PyBool>())
        };
        let fixed: Option<Vec<(f64, f64, f64)>> = points
            .iter()
            .map(|(x, y, z)| Some((constant(x)?, constant(y)?, constant(z)?)))
            .collect();
        // Signals in the coordinates make a line redrawn every frame.
        let Some(points) = fixed else {
            let mut sources = Vec::with_capacity(points.len());
            for (x, y, z) in points {
                let mut point = Vec::with_capacity(3);
                for value in [x, y, z] {
                    let scalar = crate::visualization::extract_deferred_scalar(value)?;
                    scalar.validate(&self.inner)?;
                    point.push(scalar.source);
                }
                let [x, y, z]: [gaanim_animation::ScalarSource; 3] =
                    point.try_into().expect("three coordinates are read");
                sources.push([x, y, z]);
            }
            let per_vertex = polyline_3d_colors(sources.len(), colors, colormap)?;
            let mut handle = self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .reactive_polyline_3d(sources, per_vertex.clone());
            if per_vertex.is_none()
                && let Some(color) = color
            {
                handle = handle.fill(color.0);
            }
            return Ok(PyDrawable(handle));
        };
        for (x, y, z) in &points {
            if ![x, y, z].iter().all(|v| v.is_finite()) {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "all points must be finite",
                ));
            }
        }
        let verts: Vec<[f32; 3]> = points
            .iter()
            .map(|(x, y, z)| [*x as f32, *y as f32, *z as f32])
            .collect();

        let per_vertex = polyline_3d_colors(points.len(), colors, colormap)?;

        let handle = if let Some(cols) = per_vertex {
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .polyline_3d_with_colors(verts, cols)
        } else {
            let verts2 = verts.clone();
            let mut h = self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .polyline_3d(verts2);
            if let Some(c) = color {
                h = h.fill(c.0);
            }
            // If we have uniform color via fill fallback, the per-vertex path is not needed.
            // We already handled colormap case above, so just return uniform.
            return Ok(PyDrawable(h));
        };
        // For per-vertex case, uniform `color` is still allowed as tint? ignore, vertex colors dominate.
        // But we allow `color` to override base if provided and no vertex? already handled.
        // If both per-vertex and uniform color provided, we respect per-vertex.
        Ok(PyDrawable(handle))
    }
}

/// The colors of a 3D polyline of `count` points, one per point: the
/// explicit list, which must match, else the colormap's; `None` for one
/// color.
fn polyline_3d_colors(
    count: usize,
    colors: Option<Vec<PyColor>>,
    colormap: Option<PyColorMapArg>,
) -> PyResult<Option<Vec<gaanim_core::peniko::Color>>> {
    if let Some(colors) = colors {
        if colors.len() != count {
            return Err(pyo3::exceptions::PyValueError::new_err(format!(
                "colors length {} must match points length {count}",
                colors.len(),
            )));
        }
        return Ok(Some(colors.into_iter().map(|color| color.0).collect()));
    }
    colormap
        .map(|map| {
            map.0
                .colors(count)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
        })
        .transpose()
}

#[pymethods]
impl PyTypography {
    /// Compile full Typst markup into a vector drawable with optional custom page width (e.g. `width="16cm"` or `width=800`).
    #[pyo3(signature = (source, *, width=None))]
    fn typst(
        &self,
        py: pyo3::Python<'_>,
        source: &Bound<'_, PyAny>,
        width: Option<pyo3::Py<pyo3::PyAny>>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let source = if let Ok(source) = source.extract::<String>() {
            if source.trim().is_empty() {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "Typst source must not be empty",
                ));
            }
            TypstSource::Inline(source)
        } else {
            TypstSource::Asset(source.extract::<PathBuf>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "source must be inline Typst text or an os.PathLike .typ asset",
                )
            })?)
        };
        let handle = if let Some(w) = width {
            // ponytail: String first, then f64 (covers int) — i64 branch is dead code
            let width_str = if let Ok(s) = w.extract::<String>(py) {
                s
            } else if let Ok(f) = w.extract::<f64>(py) {
                if f.is_finite() {
                    if f.fract() == 0.0 {
                        format!("{}pt", f as i64)
                    } else {
                        format!("{}pt", f)
                    }
                } else {
                    return Err(pyo3::exceptions::PyValueError::new_err(
                        "width must be a finite number",
                    ));
                }
            } else {
                return Err(pyo3::exceptions::PyTypeError::new_err(
                    "width must be a string (e.g. '16cm', '800pt') or a number",
                ));
            };
            if width_str.trim().is_empty() || width_str.contains(['\n', '\r', ';', '"', '\'']) {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "width must be a valid Typst length like '16cm' or '800pt'",
                ));
            }
            let mut canvas = self.inner.lock().expect("scene canvas poisoned");
            match source {
                TypstSource::Inline(source) => canvas.typst_with_width(&source, &width_str),
                TypstSource::Asset(path) => canvas
                    .typst_asset_with_width(path, &width_str)
                    .map_err(|error| {
                        pyo3::exceptions::PyRuntimeError::new_err(error.to_string())
                    })?,
            }
        } else {
            let mut canvas = self.inner.lock().expect("scene canvas poisoned");
            match source {
                TypstSource::Inline(source) => canvas.typst(&source),
                TypstSource::Asset(path) => canvas.typst_asset(path).map_err(|error| {
                    pyo3::exceptions::PyRuntimeError::new_err(error.to_string())
                })?,
            }
        };

        Ok(PyDrawable(handle))
    }
}

#[pymethods]
impl PyGeometry {
    /// Auto-match by shape geometry — improved TransformMatchingShapes.
    ///
    /// Matches submobjects between `source` and `target` using Hungarian algorithm,
    /// normalized shape hashing, position, and color cost. Matched source submobjects
    /// morph into target submobjects, surplus source elements fade out, and new target
    /// elements fade in.
    #[pyo3(signature = (source, target, *, duration=1.0))]
    fn transform_matching_shapes(
        &self,
        source: &PyDrawable,
        target: &PyDrawable,
        duration: f64,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if !duration.is_finite() || duration <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "duration must be a finite positive number",
            ));
        }
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .transform_matching_shapes(&source.0, &target.0, duration);
        Ok(())
    }
    /// Generic auto-matching morph. `mode` is "shapes", or "tex" (also "text")
    /// to match the glyphs of texts and equations by character: an
    /// order-preserving longest common subsequence on character keys, then
    /// Hungarian assignment for the rest. Another mode raises ValueError.
    #[pyo3(signature = (source, target, *, mode="shapes", duration=1.0))]
    fn transform_matching(
        &self,
        source: &PyDrawable,
        target: &PyDrawable,
        mode: &str,
        duration: f64,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if !duration.is_finite() || duration <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "duration must be a finite positive number",
            ));
        }
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .transform_matching(&source.0, &target.0, mode, duration)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(())
    }
}

#[pymethods]
impl PyMediaLibrary {
    /// Load a PNG, JPEG, or WebP image with optional size, fit mode, crop, and sampling quality.
    /// `crop` is `(x, y, width, height)` in source pixels, from the top-left.
    #[pyo3(signature = (path, *, width=None, height=None, fit="contain", crop=None, quality="medium"))]
    #[allow(clippy::too_many_arguments)]
    fn image(
        &self,
        py: Python<'_>,
        path: &str,
        width: Option<f64>,
        height: Option<f64>,
        fit: &str,
        crop: Option<(f64, f64, f64, f64)>,
        quality: &str,
    ) -> PyResult<Py<PyImage>> {
        crate::custom::ensure_authoring_allowed()?;
        let fit = match fit {
            "contain" => ImageFit::Contain,
            "cover" => ImageFit::Cover,
            "stretch" => ImageFit::Stretch,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "fit must be 'contain', 'cover', or 'stretch'",
                ));
            }
        };
        let options = ImageOptions {
            width,
            height,
            fit,
            crop: crop.map(|(x, y, width, height)| ImageCrop {
                x,
                y,
                width,
                height,
            }),
            quality: image_quality(quality)?,
        };
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .image_with_options(path, options)
            .map_err(|error| match error {
                gaanim_api::canvas::ImageLoadError::Options(error) => {
                    pyo3::exceptions::PyValueError::new_err(error.to_string())
                }
                error => pyo3::exceptions::PyRuntimeError::new_err(error.to_string()),
            })
            .and_then(|inner| Py::new(py, PyImage::initializer(inner)))
    }

    /// Load an MP4 as a timeline-synchronized drawable with embedded audio.
    #[pyo3(signature = (
        path,
        *,
        width=None,
        height=None,
        fit="contain",
        crop=None,
        quality="medium",
        offset=0.0,
        duration=None,
        r#loop=false,
        speed=1.0,
        audio=true,
        volume=1.0,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn video(
        &self,
        py: Python<'_>,
        path: &str,
        width: Option<f64>,
        height: Option<f64>,
        fit: &str,
        crop: Option<(f64, f64, f64, f64)>,
        quality: &str,
        offset: f64,
        duration: Option<f64>,
        r#loop: bool,
        speed: f64,
        audio: bool,
        volume: f64,
    ) -> PyResult<Py<PyVideo>> {
        crate::custom::ensure_authoring_allowed()?;
        let options = video_options(
            width, height, fit, crop, quality, offset, duration, r#loop, speed, audio, volume,
        )?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .video_with_options(path, options)
            .map_err(video_load_error)?;
        Py::new(py, PyVideo::initializer(inner))
    }

    /// Load the frames of an animated GIF, WebP or PNG as a silent Video.
    #[pyo3(signature = (
        path,
        *,
        width=None,
        height=None,
        fit="contain",
        crop=None,
        quality="medium",
        offset=0.0,
        duration=None,
        r#loop=true,
        speed=1.0,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn animated_image(
        &self,
        py: Python<'_>,
        path: PathBuf,
        width: Option<f64>,
        height: Option<f64>,
        fit: &str,
        crop: Option<(f64, f64, f64, f64)>,
        quality: &str,
        offset: f64,
        duration: Option<f64>,
        r#loop: bool,
        speed: f64,
    ) -> PyResult<Py<PyVideo>> {
        crate::custom::ensure_authoring_allowed()?;
        let options = video_options(
            width, height, fit, crop, quality, offset, duration, r#loop, speed, false, 1.0,
        )?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .animated_image_with_options(path, options)
            .map_err(video_load_error)?;
        Py::new(py, PyVideo::initializer(inner))
    }

    /// Show numbered image files one after another as a silent Video.
    #[pyo3(signature = (
        frames,
        *,
        fps=24.0,
        width=None,
        height=None,
        fit="contain",
        crop=None,
        quality="medium",
        offset=0.0,
        duration=None,
        r#loop=false,
        speed=1.0,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn image_sequence(
        &self,
        py: Python<'_>,
        frames: &Bound<'_, PyAny>,
        fps: f64,
        width: Option<f64>,
        height: Option<f64>,
        fit: &str,
        crop: Option<(f64, f64, f64, f64)>,
        quality: &str,
        offset: f64,
        duration: Option<f64>,
        r#loop: bool,
        speed: f64,
    ) -> PyResult<Py<PyVideo>> {
        crate::custom::ensure_authoring_allowed()?;
        let options = video_options(
            width, height, fit, crop, quality, offset, duration, r#loop, speed, false, 1.0,
        )?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let paths: Vec<PathBuf> = match frames.extract::<PathBuf>() {
            Ok(pattern) => scene
                .numbered_files(pattern)
                .map_err(video_load_error)?,
            Err(_) => frames.extract::<Vec<PathBuf>>().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "frames must be a numbered pattern such as 'frame_%04d.png' or a sequence of paths",
                )
            })?,
        };
        let inner = scene
            .image_sequence_with_options(&paths, fps, options)
            .map_err(video_load_error)?;
        drop(scene);
        Py::new(py, PyVideo::initializer(inner))
    }

    /// Load a Lottie JSON composition as a timeline-synchronized vector drawable.
    #[pyo3(signature = (
        path,
        *,
        animation_id=None,
        theme_id=None,
        state_machine_id=None,
        width=None,
        height=None,
        fit="contain",
        offset=0.0,
        duration=None,
        r#loop=false,
        speed=1.0,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn lottie(
        &self,
        py: Python<'_>,
        path: &str,
        animation_id: Option<String>,
        theme_id: Option<String>,
        state_machine_id: Option<String>,
        width: Option<f64>,
        height: Option<f64>,
        fit: &str,
        offset: f64,
        duration: Option<f64>,
        r#loop: bool,
        speed: f64,
    ) -> PyResult<Py<PyLottie>> {
        crate::custom::ensure_authoring_allowed()?;
        let fit = match fit {
            "contain" => ImageFit::Contain,
            "cover" => ImageFit::Cover,
            "stretch" => ImageFit::Stretch,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "fit must be 'contain', 'cover', or 'stretch'",
                ));
            }
        };
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .lottie_with_package_options(
                path,
                LottieOptions {
                    width,
                    height,
                    fit,
                    offset,
                    duration,
                    looping: r#loop,
                    speed,
                },
                gaanim_api::canvas::LottiePackageOptions {
                    animation_id,
                    theme_id,
                    state_machine_id,
                },
            )
            .map_err(|error| {
                if error.is_value_error() {
                    pyo3::exceptions::PyValueError::new_err(error.to_string())
                } else {
                    pyo3::exceptions::PyRuntimeError::new_err(error.to_string())
                }
            })?;
        Py::new(py, PyLottie::initializer(inner))
    }

    /// Load an SVG as an animatable group of vector paths.
    ///
    /// Imported at 100 SVG pixels per logical scene unit, centered on the origin.
    fn svg(&self, path: &str) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .svg(path)
            .map(PyDrawable)
            .map_err(|error| pyo3::exceptions::PyRuntimeError::new_err(error.to_string()))
    }

    /// Import a glTF 2.0 model (`.gltf` or `.glb`): a drawable per node in
    /// its rest pose, under a root at the model's origin. `scene` picks one
    /// of the file's scenes by name or index; by default its default scene.
    #[pyo3(signature = (path, *, scene=None))]
    fn gltf(&self, path: &str, scene: Option<&Bound<'_, PyAny>>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        use gaanim_objects::gltf::{GltfLoadError, GltfSceneSelector};
        let selector = match scene {
            None => GltfSceneSelector::Default,
            Some(scene) if scene.is_none() => GltfSceneSelector::Default,
            Some(scene) => {
                if let Ok(index) = scene.extract::<usize>() {
                    GltfSceneSelector::Index(index)
                } else if let Ok(name) = scene.extract::<String>() {
                    GltfSceneSelector::Name(name)
                } else {
                    return Err(pyo3::exceptions::PyTypeError::new_err(
                        "scene must be a scene's name, its index, or None",
                    ));
                }
            }
        };
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .gltf(path, &selector)
            .map(PyDrawable)
            .map_err(|error| match error {
                GltfLoadError::Missing { .. } => {
                    pyo3::exceptions::PyFileNotFoundError::new_err(error.to_string())
                }
                GltfLoadError::UnknownSceneIndex { .. }
                | GltfLoadError::UnknownSceneName { .. } => {
                    pyo3::exceptions::PyValueError::new_err(error.to_string())
                }
                _ => pyo3::exceptions::PyRuntimeError::new_err(error.to_string()),
            })
    }
}

#[pymethods]
impl PyGeometry {
    /// Members as a sequence, `group([a, b])`, or one by one, `group(a, b)`;
    /// `origin` is the point, in scene coordinates, it turns about and that
    /// `move_to` places, instead of the center of its members' box.
    #[pyo3(signature = (*members, origin=None))]
    fn group(
        &self,
        members: &Bound<'_, PyTuple>,
        origin: Option<Bound<'_, PyAny>>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let mut flat = Vec::with_capacity(members.len());
        for member in members.iter() {
            if let Ok(drawable) = member.extract::<PyDrawable>() {
                flat.push(drawable);
            } else if let Ok(sequence) = member.extract::<Vec<PyDrawable>>() {
                flat.extend(sequence);
            } else {
                return Err(pyo3::exceptions::PyTypeError::new_err(format!(
                    "group() takes drawables, group(a, b), or one sequence of them, \
                     group([a, b]); got {}",
                    member.get_type().name()?
                )));
            }
        }
        let members = flat;
        let origin = origin
            .map(|origin| {
                origin
                    .extract::<(f64, f64, f64)>()
                    .or_else(|_| origin.extract::<(f64, f64)>().map(|(x, y)| (x, y, 0.0)))
                    .ok()
                    .map(|(x, y, z)| gaanim_core::glam::DVec3::new(x, y, z))
                    .filter(|origin| origin.is_finite())
                    .ok_or_else(|| {
                        pyo3::exceptions::PyValueError::new_err(
                            "origin must be a finite (x, y) or (x, y, z) point",
                        )
                    })
            })
            .transpose()?;
        let refs: Vec<&gaanim_api::canvas::DrawableHandle> = members.iter().map(|m| &m.0).collect();
        let mut canvas = self.inner.lock().expect("scene canvas poisoned");
        Ok(PyDrawable(match origin {
            Some(origin) => canvas.group_about(&refs, origin),
            None => canvas.group(&refs),
        }))
    }

    /// `count` copies of `shape`, each turned, scaled and shifted by one more
    /// step than the one before; `shape` itself is copy 0.
    #[pyo3(signature = (shape, count, *, rotate=0.0, scale=1.0, offset=(0.0, 0.0), opacity=(1.0, 1.0), about=None))]
    #[allow(clippy::too_many_arguments)]
    fn repeat(
        &self,
        shape: PyDrawable,
        count: usize,
        rotate: f64,
        scale: f64,
        offset: (f64, f64),
        opacity: (f32, f32),
        about: Option<(f64, f64)>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        crate::pyduplicate::repeat(
            &self.inner,
            &shape,
            count,
            gaanim_api::canvas::RepeatStep {
                rotate,
                scale,
                offset: gaanim_core::glam::DVec2::new(offset.0, offset.1),
                opacity,
                about: about.map(|(x, y)| gaanim_core::glam::DVec2::new(x, y)),
            },
        )
    }

    /// Copies of `shape` at every point of `distribution`; `shape` itself
    /// moves to the first one.
    fn duplicate(
        &self,
        shape: PyDrawable,
        distribution: PyRef<'_, crate::pyduplicate::PyDistribution>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        crate::pyduplicate::duplicate(&self.inner, &shape, &distribution)
    }

    /// Live plexus lines between points that follow them as they move.
    #[pyo3(signature = (points, max_distance=1.5, *, mode="range", neighbors=2, fade_by_distance=true))]
    fn connect(
        &self,
        points: &Bound<'_, PyAny>,
        max_distance: f64,
        mode: &str,
        neighbors: usize,
        fade_by_distance: bool,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let points: Vec<PyDrawable> = match points.extract::<PyDrawable>() {
            Ok(group) => vec![group],
            Err(_) => points.extract().map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "points must be a Drawable group or a sequence of Drawables",
                )
            })?,
        };
        let mode = match mode {
            "range" => gaanim_api::canvas::ConnectMode::Range,
            "nearest" => gaanim_api::canvas::ConnectMode::Nearest,
            "sequential" => gaanim_api::canvas::ConnectMode::Sequential,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "mode must be 'range', 'nearest' or 'sequential'",
                ));
            }
        };
        let refs: Vec<_> = points.iter().map(|drawable| &drawable.0).collect();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .connect(&refs, max_distance, mode, neighbors, fade_by_distance)
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    #[pyo3(signature = (*operands, live=false, tolerance=0.0025, rule="nonzero"))]
    fn union(
        &self,
        operands: &Bound<'_, PyTuple>,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.boolean_py_tuple(
            operands,
            gaanim_api::canvas::BooleanOperation::Union,
            live,
            tolerance,
            rule,
        )
    }
    #[pyo3(signature = (*operands, live=false, tolerance=0.0025, rule="nonzero"))]
    fn intersection(
        &self,
        operands: &Bound<'_, PyTuple>,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.boolean_py_tuple(
            operands,
            gaanim_api::canvas::BooleanOperation::Intersection,
            live,
            tolerance,
            rule,
        )
    }
    #[pyo3(signature = (subject, *clips, live=false, tolerance=0.0025, rule="nonzero"))]
    fn difference(
        &self,
        subject: PyDrawable,
        clips: &Bound<'_, PyTuple>,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let mut operands = vec![subject];
        operands.extend(clips.extract::<Vec<PyDrawable>>()?);
        self.boolean_py(
            operands,
            gaanim_api::canvas::BooleanOperation::Difference,
            live,
            tolerance,
            rule,
        )
    }
    #[pyo3(signature = (*operands, live=false, tolerance=0.0025, rule="nonzero"))]
    fn xor(
        &self,
        operands: &Bound<'_, PyTuple>,
        live: bool,
        tolerance: f64,
        rule: &str,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.boolean_py_tuple(
            operands,
            gaanim_api::canvas::BooleanOperation::Xor,
            live,
            tolerance,
            rule,
        )
    }

    #[pyo3(signature = (mask, paint, level=None, *, direction="up", keep_outline=true))]
    fn fill_level(
        &self,
        mask: &PyDrawable,
        paint: PyPaint,
        level: Option<&Bound<'_, PyAny>>,
        direction: &str,
        keep_outline: bool,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let level = level
            .map(|value| crate::visualization::extract_scalar_source(value.clone(), &self.inner))
            .transpose()?
            .unwrap_or_else(|| gaanim_animation::ScalarSource::constant(0.0));
        let direction = match direction {
            "up" => gaanim_api::canvas::FillLevelDirection::Up,
            "down" => gaanim_api::canvas::FillLevelDirection::Down,
            "left" => gaanim_api::canvas::FillLevelDirection::Left,
            "right" => gaanim_api::canvas::FillLevelDirection::Right,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "direction must be 'up', 'down', 'left', or 'right'",
                ));
            }
        };
        let result = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .fill_level(
                &mask.0,
                paint.0,
                level.constant_value().unwrap_or(0.0),
                direction,
                keep_outline,
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        if level.constant_value().is_some() {
            return Ok(PyDrawable(result));
        }
        result
            .set_fill_level(level)
            .map(PyDrawable)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }
}

#[pymethods]
impl PySlideKit {
    /// Create an auto-sized editorial badge.
    #[pyo3(signature = (text, *, variant="neutral", appearance="soft", padding=(0.18, 0.10), radius=None, font_size=None, min_width=None, color=None, background=None, border=None, font=None, weight=None, style=None, markup=None))]
    #[pyo3(name = "badge")]
    #[allow(clippy::too_many_arguments)]
    fn badge_py(
        &self,
        text: String,
        variant: &str,
        appearance: &str,
        padding: (f64, f64),
        radius: Option<f64>,
        font_size: Option<f64>,
        min_width: Option<f64>,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
        font: Option<String>,
        weight: Option<u16>,
        style: Option<PyTextStyle>,
        markup: Option<bool>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let markup = markup.unwrap_or_else(|| self.default_markup());
        let text_style = label_text_style(style, font, weight, None, None);
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = BadgeSpec::new(text)
            .style(style)
            .text_style(text_style)
            .markup(markup);
        spec.padding = padding;
        spec.radius = radius;
        spec.font_size = font_size;
        spec.min_width = min_width;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        scene.badge(spec).map(PyDrawable).map_err(editorial_error)
    }

    /// Create a compact chip with an optional semantic dot.
    #[pyo3(signature = (text, *, dot=true, variant="neutral", appearance="soft", padding=(0.14, 0.08), radius=None, font_size=None, color=None, background=None, border=None, font=None, weight=None, style=None, markup=None))]
    #[allow(clippy::too_many_arguments)]
    fn chip(
        &self,
        text: String,
        dot: bool,
        variant: &str,
        appearance: &str,
        padding: (f64, f64),
        radius: Option<f64>,
        font_size: Option<f64>,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
        font: Option<String>,
        weight: Option<u16>,
        style: Option<PyTextStyle>,
        markup: Option<bool>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let markup = markup.unwrap_or_else(|| self.default_markup());
        let text_style = label_text_style(style, font, weight, None, None);
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = ChipSpec::new(text)
            .style(style)
            .text_style(text_style)
            .markup(markup);
        spec.dot = dot;
        spec.padding = padding;
        spec.radius = radius;
        spec.font_size = font_size;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .chip(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create an auto-height card with title, body, and footer slots.
    #[pyo3(signature = (title, body=None, footer=None, *, width=4.2, min_height=1.8, padding=(0.28, 0.24), gap=0.14, radius=0.18, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn card(
        &self,
        title: String,
        body: Option<String>,
        footer: Option<String>,
        width: f64,
        min_height: f64,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = CardSpec::new(title).style(style);
        spec.body = body;
        spec.footer = footer;
        spec.width = width;
        spec.min_height = min_height;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .card(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a safe-area-aware banner at the top or bottom edge.
    #[pyo3(signature = (title, subtitle=None, *, position="top", width=None, margin=0.32, padding=(0.28, 0.18), gap=0.08, radius=0.14, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn banner(
        &self,
        title: String,
        subtitle: Option<String>,
        position: &str,
        width: Option<f64>,
        margin: f64,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let position = match position.to_ascii_lowercase().as_str() {
            "top" => BannerPosition::Top,
            "bottom" => BannerPosition::Bottom,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "position must be 'top' or 'bottom'",
                ));
            }
        };
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = BannerSpec::new(title).style(style);
        spec.subtitle = subtitle;
        spec.position = position;
        spec.width = width;
        spec.margin = margin;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .banner(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a lower-third card in a safe bottom corner.
    #[pyo3(signature = (title, subtitle=None, *, kicker=None, side="left", width=5.2, margin=0.32, padding=(0.28, 0.20), gap=0.08, radius=0.16, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn lower_third(
        &self,
        title: String,
        subtitle: Option<String>,
        kicker: Option<String>,
        side: &str,
        width: f64,
        margin: f64,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let side = match side.to_ascii_lowercase().as_str() {
            "left" => LowerThirdSide::Left,
            "right" => LowerThirdSide::Right,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "side must be 'left' or 'right'",
                ));
            }
        };
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = LowerThirdSpec::new(title).style(style);
        spec.subtitle = subtitle;
        spec.kicker = kicker;
        spec.side = side;
        spec.width = width;
        spec.margin = margin;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .lower_third(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a metric card with value, label, and optional delta.
    #[pyo3(signature = (value, label, *, delta=None, width=2.8, min_height=1.7, padding=(0.24, 0.20), gap=0.08, radius=0.18, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn stat_card(
        &self,
        value: String,
        label: String,
        delta: Option<String>,
        width: f64,
        min_height: f64,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = StatCardSpec::new(value, label).style(style);
        spec.delta = delta;
        spec.width = width;
        spec.min_height = min_height;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .stat_card(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a wrapped quotation card with optional attribution.
    #[pyo3(signature = (quote, attribution=None, *, width=6.2, padding=(0.32, 0.28), gap=0.16, radius=0.18, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn quote_card(
        &self,
        quote: String,
        attribution: Option<String>,
        width: f64,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = QuoteCardSpec::new(quote).style(style);
        spec.attribution = attribution;
        spec.width = width;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .quote_card(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a section heading with optional kicker, subtitle, and opt-in rule.
    #[pyo3(signature = (title, *, kicker=None, subtitle=None, width=7.2, align="left", rule=false, padding=(0.24, 0.18), gap=0.10, radius=0.12, variant="neutral", appearance="soft", color=None, background=None, border=None))]
    #[allow(clippy::too_many_arguments)]
    fn section_header(
        &self,
        title: String,
        kicker: Option<String>,
        subtitle: Option<String>,
        width: f64,
        align: &str,
        rule: bool,
        padding: (f64, f64),
        gap: f64,
        radius: f64,
        variant: &str,
        appearance: &str,
        color: Option<PyColor>,
        background: Option<PyColor>,
        border: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let align = match align.to_ascii_lowercase().as_str() {
            "left" => EditorialAlign::Left,
            "center" => EditorialAlign::Center,
            "right" => EditorialAlign::Right,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "align must be 'left', 'center', or 'right'",
                ));
            }
        };
        let style = editorial_style(variant, appearance, color, background, border)?;
        let mut spec = SectionHeaderSpec::new(title).style(style);
        spec.kicker = kicker;
        spec.subtitle = subtitle;
        spec.width = width;
        spec.align = align;
        spec.rule = rule;
        spec.padding = padding;
        spec.gap = gap;
        spec.radius = radius;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .section_header(spec)
            .map(PyDrawable)
            .map_err(editorial_error)
    }

    /// Create a labeled card with a native connector that follows `target`.
    #[pyo3(signature = (
        text,
        target,
        *,
        offset=(1.60, 0.96),
        width=2.40,
        height=0.72,
        background=None,
        color=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn callout(
        &self,
        text: String,
        target: &PyDrawable,
        offset: (f64, f64),
        width: f64,
        height: f64,
        background: Option<PyColor>,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if text.trim().is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "callout text must not be empty",
            ));
        }
        if !offset.0.is_finite()
            || !offset.1.is_finite()
            || !width.is_finite()
            || !height.is_finite()
            || width <= 0.0
            || height <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "offset must be finite and width and height must be finite positive numbers",
            ));
        }

        let palette = {
            let scene = self.inner.lock().expect("scene canvas poisoned");
            component_palette(&scene)
        };
        let background = background.map(|color| color.0).unwrap_or(palette.panel);
        let color = color.map(|color| color.0).unwrap_or(palette.foreground);
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let card = scene
            .rounded_rect(width, height, 0.12)
            .fill(background)
            .stroke(color, 0.02);
        card.follow_to(&target.0, offset.0, offset.1);
        let label = scene.text(&text).fill(color);
        label.follow_to(&target.0, offset.0, offset.1);
        let connector = scene
            .tracking_line(
                CanvasEndpoint::Entity(target.0.id),
                CanvasEndpoint::Entity(card.id),
            )
            .no_fill()
            .stroke(color, 0.02)
            .z_index(-1);
        Ok(PyDrawable(scene.group(&[&connector, &card, &label])))
    }

    /// Create a centered title card with an optional subtitle and accent rule.
    #[pyo3(signature = (
        title,
        subtitle=None,
        *,
        width=7.60,
        height=3.20,
        panel=false,
        background=None,
        color=None,
        accent=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn title_card(
        &self,
        title: String,
        subtitle: Option<String>,
        width: f64,
        height: f64,
        panel: bool,
        background: Option<PyColor>,
        color: Option<PyColor>,
        accent: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if title.trim().is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "title must not be empty",
            ));
        }
        if !width.is_finite() || !height.is_finite() || width <= 0.0 || height <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "width and height must be finite positive numbers",
            ));
        }
        if subtitle
            .as_ref()
            .is_some_and(|subtitle| subtitle.trim().is_empty())
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "subtitle must not be empty when provided",
            ));
        }

        let palette = {
            let scene = self.inner.lock().expect("scene canvas poisoned");
            component_palette(&scene)
        };
        let background = background.map(|color| color.0).unwrap_or(palette.panel);
        let color = color.map(|color| color.0).unwrap_or(palette.foreground);
        let accent = accent.map(|color| color.0).unwrap_or(palette.accent);
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let title_y = if subtitle.is_some() { 0.44 } else { 0.0 };
        let title_spec = gaanim_text::prelude::TextSpec::new(
            vec![title.into()],
            Some(gaanim_text::prelude::TextRole::Title),
            gaanim_text::prelude::TextStyle::default(),
            gaanim_text::prelude::TextFlow::default(),
        )
        .expect("title card validates title text");
        let title = scene
            .text_spec(title_spec)
            .fill(color)
            .move_to(0.0, title_y);
        let rule = scene
            .line(-width * 0.28, -0.12, width * 0.28, -0.12)
            .stroke(accent, 0.05);
        let mut members = Vec::new();
        if panel {
            members.push(
                scene
                    .rounded_rect(width, height, 0.24)
                    .fill(background)
                    .stroke(accent, 0.03),
            );
        }
        members.push(title);
        members.push(rule);
        if let Some(subtitle) = subtitle {
            let subtitle_spec = gaanim_text::prelude::TextSpec::new(
                vec![subtitle.into()],
                Some(gaanim_text::prelude::TextRole::Subtitle),
                gaanim_text::prelude::TextStyle::default(),
                gaanim_text::prelude::TextFlow::default(),
            )
            .expect("title card validates subtitle text");
            members.push(
                scene
                    .text_spec(subtitle_spec)
                    .fill(color)
                    .move_to(0.0, -0.64),
            );
        }
        let refs: Vec<&gaanim_api::canvas::DrawableHandle> = members.iter().collect();
        Ok(PyDrawable(scene.group(&refs)))
    }

    /// Create a vertically arranged editorial bullet list.
    #[pyo3(signature = (
        items,
        *,
        width=7.20,
        gap=0.68,
        bullet_radius=0.08,
        bullet_color=None,
        color=None,
    ))]
    fn bullets(
        &self,
        py: Python<'_>,
        items: Vec<String>,
        width: f64,
        gap: f64,
        bullet_radius: f64,
        bullet_color: Option<PyColor>,
        color: Option<PyColor>,
    ) -> PyResult<Py<crate::slide_builds::PyBulletList>> {
        crate::custom::ensure_authoring_allowed()?;
        if items.is_empty() || items.iter().any(|item| item.trim().is_empty()) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "items must contain at least one non-empty string",
            ));
        }
        if !width.is_finite()
            || !gap.is_finite()
            || !bullet_radius.is_finite()
            || width <= 0.0
            || gap <= 0.0
            || bullet_radius <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "width, gap, and bullet_radius must be finite positive numbers",
            ));
        }
        let palette = {
            let scene = self.inner.lock().expect("scene canvas poisoned");
            component_palette(&scene)
        };
        let bullet_color = bullet_color.map(|color| color.0).unwrap_or(palette.accent);
        let color = color.map(|color| color.0).unwrap_or(palette.foreground);
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let start_y = (items.len().saturating_sub(1) as f64 * gap) * 0.5;
        let bullet_x = -width * 0.5;
        let text_left = bullet_x + bullet_radius * 4.0;
        let text_width = (width - bullet_radius * 4.0).max(1.0e-6);
        let mut points = Vec::with_capacity(items.len());
        for (index, item) in items.iter().enumerate() {
            let y = start_y - index as f64 * gap;
            let mark = scene
                .dot(bullet_radius)
                .fill(bullet_color)
                .move_to(bullet_x, y);
            let label_spec = gaanim_text::prelude::TextSpec::new(
                vec![item.clone().into()],
                Some(gaanim_text::prelude::TextRole::Body),
                gaanim_text::prelude::TextStyle::default(),
                gaanim_text::prelude::TextFlow {
                    wrap: gaanim_text::prelude::TextWrap::Width(text_width),
                    ..Default::default()
                },
            )
            .expect("bullet text is validated by its public arguments");
            // Each item starts right after its bullet, however short it is.
            let label = scene.text_spec(label_spec).fill(color).at_anchor(
                text_left,
                y,
                gaanim_api::canvas::Anchor::Left,
            );
            points.push(scene.group(&[&mark, &label]));
        }
        let refs: Vec<&gaanim_api::canvas::DrawableHandle> = points.iter().collect();
        let root = scene.group(&refs);
        drop(scene);
        Py::new(
            py,
            pyo3::pyclass_init::PyClassInitializer::from(PyDrawable(root)).add_subclass(
                crate::slide_builds::PyBulletList {
                    items: points,
                    labels: items,
                    scene: self.scene.clone_ref(py),
                },
            ),
        )
    }

    /// Create a labeled bar chart for finite non-negative values.
    /// Create a compact technical table with a muted header and construction rules.
    #[pyo3(signature = (
        headers,
        rows,
        *,
        width=7.60,
        row_height=0.58,
        header_background=None,
        rule_color=None,
        color=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn table(
        &self,
        py: Python<'_>,
        headers: Vec<String>,
        rows: Vec<Vec<String>>,
        width: f64,
        row_height: f64,
        header_background: Option<PyColor>,
        rule_color: Option<PyColor>,
        color: Option<PyColor>,
    ) -> PyResult<Py<crate::slide_builds::PySlideTable>> {
        crate::custom::ensure_authoring_allowed()?;
        if headers.is_empty() || headers.iter().any(|header| header.trim().is_empty()) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "headers must contain at least one non-empty string",
            ));
        }
        if rows.is_empty()
            || rows.iter().any(|row| {
                row.len() != headers.len() || row.iter().any(|cell| cell.trim().is_empty())
            })
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "rows must contain at least one complete row of non-empty cells",
            ));
        }
        if !width.is_finite() || !row_height.is_finite() || width <= 0.0 || row_height <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "width and row_height must be finite positive numbers",
            ));
        }

        let palette = {
            let scene = self.inner.lock().expect("scene canvas poisoned");
            component_palette(&scene)
        };
        let header_background = header_background
            .map(|color| color.0)
            .unwrap_or(palette.header);
        let rule_color = rule_color.map(|color| color.0).unwrap_or(palette.rule);
        let color = color.map(|color| color.0).unwrap_or(palette.foreground);
        let columns = headers.len() as f64;
        let total_height = row_height * (rows.len() as f64 + 1.0);
        let cell_width = width / columns;
        let top_y = total_height * 0.5;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let mut members = Vec::with_capacity((rows.len() + 1) * headers.len() + rows.len() + 3);

        members.push(
            scene
                .rounded_rect(width, row_height, 0.06)
                .fill(header_background)
                .move_to(0.0, top_y - row_height * 0.5),
        );
        for column in 1..headers.len() {
            let x = -width * 0.5 + cell_width * column as f64;
            members.push(
                scene
                    .line(x, -total_height * 0.5, x, total_height * 0.5)
                    .stroke(rule_color, 0.01),
            );
        }
        for row in 0..=(rows.len() + 1) {
            let y = top_y - row_height * row as f64;
            members.push(
                scene
                    .line(-width * 0.5, y, width * 0.5, y)
                    .stroke(rule_color, if row == 0 { 0.02 } else { 0.01 }),
            );
        }
        // The header and each data row are groups of their texts, drawn
        // after the background and the rules as before.
        let header_cells: Vec<_> = headers
            .iter()
            .enumerate()
            .map(|(column, header)| {
                let x = -width * 0.5 + cell_width * (column as f64 + 0.5);
                scene
                    .text(header)
                    .fill(color)
                    .move_to(x, top_y - row_height * 0.5)
            })
            .collect();
        let header_refs: Vec<_> = header_cells.iter().collect();
        let header = scene.group(&header_refs);
        members.push(header.clone());
        let mut cells = Vec::with_capacity(rows.len());
        let mut row_groups = Vec::with_capacity(rows.len());
        for (row_index, row) in rows.iter().enumerate() {
            let y = top_y - row_height * (row_index as f64 + 1.5);
            let row_cells: Vec<_> = row
                .iter()
                .enumerate()
                .map(|(column, cell)| {
                    let x = -width * 0.5 + cell_width * (column as f64 + 0.5);
                    scene.text(cell).fill(color).move_to(x, y)
                })
                .collect();
            let row_refs: Vec<_> = row_cells.iter().collect();
            let group = scene.group(&row_refs);
            members.push(group.clone());
            row_groups.push(group);
            cells.push(row_cells);
        }
        let refs: Vec<&gaanim_api::canvas::DrawableHandle> = members.iter().collect();
        let root = scene.group(&refs);
        drop(scene);
        Py::new(
            py,
            pyo3::pyclass_init::PyClassInitializer::from(PyDrawable(root)).add_subclass(
                crate::slide_builds::PySlideTable {
                    header,
                    header_cells,
                    headers,
                    rows: row_groups,
                    cells,
                    texts: rows,
                    scene: self.scene.clone_ref(py),
                },
            ),
        )
    }
}

#[pymethods]
impl PyTypography {
    /// Create a restrained monospaced code block backed by Typst vector text,
    /// with its tokens highlighted in the theme's code colors.
    #[pyo3(signature = (
        source,
        *,
        language="text",
        width=7.60,
        height=3.00,
        font_size=0.20,
        background=None,
        color=None,
        accent=None,
        theme=None,
        highlight=true,
        font=None,
    ))]
    #[allow(clippy::too_many_arguments)]
    fn code(
        &self,
        source: &str,
        language: &str,
        width: f64,
        height: f64,
        font_size: f64,
        background: Option<PyColor>,
        color: Option<PyColor>,
        accent: Option<PyColor>,
        theme: Option<PathBuf>,
        highlight: bool,
        font: Option<String>,
        py: Python<'_>,
    ) -> PyResult<Py<crate::code::PyCode>> {
        use gaanim_text::prelude::{CodeColors, CodeHighlight};
        crate::custom::ensure_authoring_allowed()?;
        if source.trim().is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "source must not be empty",
            ));
        }
        if language.trim().is_empty()
            || !language.chars().all(|character| {
                character.is_ascii_alphanumeric() || character == '-' || character == '_'
            })
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "language must contain only ASCII letters, digits, '-' or '_'",
            ));
        }
        if !width.is_finite()
            || !height.is_finite()
            || !font_size.is_finite()
            || width <= 0.0
            || height <= 0.0
            || font_size <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "width, height, and font_size must be finite positive numbers",
            ));
        }
        if font
            .as_deref()
            .is_some_and(|font| font.trim().is_empty() || font.contains(['"', '\\', '\n', '\r']))
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "font must be a non-empty font family name",
            ));
        }
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let palette = component_palette(&scene);
        let author_theme = theme
            .map(|path| {
                scene.read_code_theme(path).map_err(|error| match &error {
                    gaanim_api::canvas::CodeThemeError::Read { source, .. }
                        if source.kind() == std::io::ErrorKind::NotFound =>
                    {
                        pyo3::exceptions::PyFileNotFoundError::new_err(error.to_string())
                    }
                    gaanim_api::canvas::CodeThemeError::Read { .. } => {
                        pyo3::exceptions::PyOSError::new_err(error.to_string())
                    }
                    gaanim_api::canvas::CodeThemeError::Invalid { .. } => {
                        pyo3::exceptions::PyValueError::new_err(error.to_string())
                    }
                })
            })
            .transpose()?;
        // An author's theme brings its own text and background colors.
        let own_background = background
            .map(|color| color.0)
            .or(author_theme.as_ref().and_then(|theme| theme.background));
        let background = own_background.unwrap_or(palette.panel);
        // Derived over the actual background, so that plain text and every
        // token read over a background the theme was not made for.
        let code_colors = match &scene.theme_style {
            Some(theme) => theme.code_colors(background),
            None => CodeColors::derive(
                palette.foreground,
                background,
                palette.accent,
                palette.rule,
                palette.foreground,
            ),
        };
        let color = color
            .map(|color| color.0)
            .or(author_theme.as_ref().and_then(|theme| theme.foreground))
            .unwrap_or(code_colors.foreground);
        let accent = accent
            .map(|color| color.0)
            .unwrap_or_else(|| match own_background {
                Some(background) => gaanim_text::code::with_contrast(
                    palette.accent,
                    background,
                    gaanim_text::code::TOKEN_CONTRAST,
                ),
                None => palette.accent,
            });
        let highlight = match author_theme {
            _ if !highlight => CodeHighlight::Off,
            Some(theme) => CodeHighlight::TmTheme(theme.xml),
            None => CodeHighlight::Colors(code_colors),
        };
        let content_width = (width - 0.64).max(1.0e-6);
        let panel = scene
            .rounded_rect(width, height, 0.10)
            .fill(background)
            .stroke(accent, 0.015);
        let rule = scene
            .line(
                -width * 0.5 + 0.24,
                height * 0.5 - 0.40,
                width * 0.5 - 0.24,
                height * 0.5 - 0.40,
            )
            .stroke(accent, 0.01);
        // The language heads the panel and the code starts under the rule,
        // both from the panel's left padding, whatever their width. The
        // glyphs keep the colors Typst painted them.
        let left = -width * 0.5 + 0.32;
        let label = scene
            .typst_in_scene_units(&gaanim_text::code::code_caption_typst(
                &language.to_ascii_uppercase(),
                font_size * 0.7,
                accent,
            ))
            .at_anchor(left, height * 0.5 - 0.20, gaanim_api::canvas::Anchor::Left);
        let code = scene
            .code_block(
                &[&panel, &rule, &label],
                source,
                gaanim_api::canvas::CodeStyle {
                    language: language.to_owned(),
                    font_size,
                    width: content_width,
                    font,
                    foreground: color,
                    highlight,
                    top_left: (left, height * 0.5 - 0.62),
                },
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        drop(scene);
        crate::code::PyCode::create(py, code, self.inner.clone())
    }
}

#[pymethods]
impl PyScene {
    #[pyo3(signature = (name, transition=None, *, notes=None, template=None, background=None, post=None, target=None, step_rate=None, camera="keep", skip=false))]
    #[allow(clippy::too_many_arguments)]
    fn segment<'py>(
        slf: &Bound<'py, Self>,
        name: String,
        transition: Option<&PyTransitionType>,
        notes: Option<String>,
        template: Option<&Bound<'py, PyAny>>,
        background: Option<crate::brush::PyBackgroundInput>,
        post: Option<&Bound<'py, PyAny>>,
        target: Option<f64>,
        step_rate: Option<f64>,
        camera: &str,
        skip: bool,
    ) -> PyResult<PySegment> {
        crate::custom::ensure_authoring_allowed()?;
        let release_camera = match camera {
            "keep" => false,
            "reset" => true,
            other => {
                return Err(pyo3::exceptions::PyValueError::new_err(format!(
                    "camera must be 'keep' or 'reset', not {other:?}"
                )));
            }
        };
        let post = crate::brush::segment_post_process(post, &slf.borrow().inner)?;
        // Checked before the segment exists, so a bad target leaves none.
        let target = gaanim_api::canvas::segment_target(target)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        let step_rate = gaanim_api::canvas::segment_step_rate(step_rate)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        let template_name = template.and_then(|template| {
            template
                .getattr("__name__")
                .ok()
                .and_then(|name| name.extract::<String>().ok())
        });
        let scene = slf.borrow();
        let handle = {
            let mut canvas = scene.inner.lock().expect("scene canvas poisoned");
            // Where the narration script, which holds speaker notes, lives.
            if canvas.asset_root.is_none()
                && let Ok(directory) = calling_script_dir(slf.py())
            {
                canvas.set_narration_fallback_root(narration_root(&directory));
            }
            let handle = canvas
                .segment_with_background(
                    name,
                    transition.map(|transition| transition.0.clone()),
                    notes,
                    template_name,
                    background.map(|background| background.0),
                )
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            canvas
                .set_segment_post_process(&handle, post)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            canvas
                .set_segment_target(&handle, target)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            canvas
                .set_segment_step_rate(&handle, step_rate)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            if skip {
                canvas
                    .set_segment_backup(&handle, true)
                    .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            }
            if release_camera {
                canvas
                    .release_camera()
                    .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
            }
            handle
        };
        drop(scene);
        Ok(PySegment {
            scene: slf.clone().unbind(),
            template: template.map(|template| template.clone().unbind()),
            inner: handle,
        })
    }

    fn link(
        &self,
        from: &PySegment,
        to: &PySegment,
        transition: &PyTransitionType,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .link(&from.inner, &to.inner, transition.0.clone())
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Reuse one or more drawables in the active segment at the current cursor.
    #[pyo3(signature = (object, *others))]
    fn reuse(&self, object: &PyDrawable, others: &Bound<'_, PyTuple>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let drawables = drawable_args(object, others)?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .reuse_many(&drawables)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Create an empty 2.5D parallax layer at `depth`.
    fn layer(&self, py: Python<'_>, depth: f64) -> PyResult<Py<PyParallaxLayer>> {
        crate::custom::ensure_authoring_allowed()?;
        let layer = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .parallax_layer(depth)
            .map_err(pyo3::exceptions::PyValueError::new_err)?;
        Py::new(
            py,
            PyClassInitializer::from(PyDrawable(layer.clone())).add_subclass(PyParallaxLayer {
                layer,
                depth,
                scene: self.inner.clone(),
            }),
        )
    }

    /// Name the draw layers, from the back to the front.
    #[pyo3(signature = (*names, default=None))]
    fn z_layers(&self, names: Vec<String>, default: Option<String>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let names: Vec<&str> = names.iter().map(String::as_str).collect();
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .z_layers(&names, default.as_deref())
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Drive several drawables along one sampled series, each at its own
    /// scale, as `Drawable.drive_from_samples` drives one.
    #[pyo3(signature = (times, values, property = "x", *, targets, interpolation = "linear", offset = 0.0, absolute = false))]
    #[allow(clippy::too_many_arguments)]
    fn drive_from_samples(
        &self,
        times: Vec<f64>,
        values: Vec<f64>,
        property: &str,
        targets: Vec<(PyRef<'_, PyDrawable>, f64)>,
        interpolation: &str,
        offset: f64,
        absolute: bool,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let property = crate::pydrawable::parse_sampled_property(property)?;
        if matches!(property, gaanim_animation::SampledProperty::Signal) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "property 'signal' drives a Parameter; use Parameter.drive_from_samples",
            ));
        }
        let interpolation = crate::pydrawable::parse_sampled_interpolation(interpolation)?;
        if targets.is_empty() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "targets must name at least one (drawable, scale) pair",
            ));
        }
        let targets: Vec<(&gaanim_api::canvas::DrawableHandle, f64)> = targets
            .iter()
            .map(|(target, scale)| (&target.0, *scale))
            .collect();
        gaanim_api::canvas::DrawableHandle::drive_each_from_samples(
            &targets,
            times,
            values,
            property,
            interpolation,
            offset,
            absolute,
        )
        .map_err(|_| {
            pyo3::exceptions::PyValueError::new_err(
                "drive_from_samples requires non-empty matching times/values, finite values,                  scales and offset, and non-decreasing times",
            )
        })
    }

    /// Keep one or more drawables available across future segments.
    #[pyo3(signature = (object, *others))]
    fn persist(&self, object: &PyDrawable, others: &Bound<'_, PyTuple>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let drawables = drawable_args(object, others)?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .persist_many(&drawables)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Stop persistence and attach one or more drawables to the active segment.
    #[pyo3(signature = (object, *others))]
    fn release(&self, object: &PyDrawable, others: &Bound<'_, PyTuple>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let drawables = drawable_args(object, others)?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .release_many(&drawables)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    fn wait(&self, seconds: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .wait(seconds);
        Ok(())
    }

    /// Set the musical tempo used by `beats` and `wait_until(beat=...)`.
    #[pyo3(signature = (bpm, offset=0.0, *, beats_per_bar=4))]
    fn tempo(&self, bpm: f64, offset: f64, beats_per_bar: u32) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_tempo(bpm, offset, beats_per_bar)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Choose the instant a playback bundle shows as its cover image.
    #[pyo3(signature = (time=None))]
    fn thumbnail(&self, time: Option<f64>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .set_thumbnail(time)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Seconds that `n` beats last at the scene's tempo.
    fn beats(&self, n: f64) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .beats(n)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Advance the cursor to a beat or the start of a bar of the tempo, or to
    /// an instant of the timeline in seconds.
    #[pyo3(signature = (*, beat=None, bar=None, seconds=None))]
    fn wait_until(
        &self,
        beat: Option<f64>,
        bar: Option<f64>,
        seconds: Option<f64>,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let beat = match (beat, bar, seconds) {
            (None, None, Some(seconds)) => {
                return scene
                    .wait_until_time(seconds)
                    .map_err(pyo3::exceptions::PyValueError::new_err);
            }
            (Some(beat), None, None) => beat,
            (None, Some(bar), None) => {
                let tempo = scene.tempo().ok_or_else(|| {
                    pyo3::exceptions::PyValueError::new_err(
                        "set a tempo with scene.tempo(bpm) first",
                    )
                })?;
                bar * f64::from(tempo.beats_per_bar)
            }
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "wait_until() takes exactly one of beat=, bar= or seconds=",
                ));
            }
        };
        scene
            .wait_until_beat(beat)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    /// Insert an explicit zero-duration interactive stop, optionally with an
    /// ambient loop that repeats while the presentation rests there.
    ///
    /// A terminal stop holds the completed segment until playback advances.
    /// With `until`, a presentation that reaches the stop going forward
    /// advances by itself once the audience meets the condition.
    #[pyo3(signature = (name=None, *, r#loop=None, until=None))]
    fn stop(
        &self,
        name: Option<String>,
        r#loop: Option<&Bound<'_, PyAny>>,
        until: Option<PyRef<'_, crate::poll::PyCondition>>,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let stops_before = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .stop_count();
        match r#loop {
            None => self
                .inner
                .lock()
                .expect("scene canvas poisoned")
                .stop(name)
                .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?,
            Some(ambient) => {
                let composition = crate::composition::extract_play_root(ambient)?;
                self.inner
                    .lock()
                    .expect("scene canvas poisoned")
                    .stop_with_loop(name, composition)
                    .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?
            }
        }
        if let Some(until) = until {
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .gate_stop(stops_before, until.inner.clone());
        }
        Ok(())
    }

    /// Describe the made-up audience that plays the scene's polls outside a
    /// live presentation.
    #[pyo3(signature = (players=None, *, seed=0, arrive=None, skill=None, speed=0.5))]
    fn rehearsal(
        &self,
        players: Option<&Bound<'_, PyAny>>,
        seed: u64,
        arrive: Option<f64>,
        skill: Option<&Bound<'_, PyAny>>,
        speed: f64,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let defaults = gaanim_animation::rehearsal::RehearsalSpec::default();
        // One skill for everyone, or one per team.
        let (skill, team_skill) = match skill {
            None => (defaults.skill, Vec::new()),
            Some(skill) => match skill.extract::<f64>() {
                Ok(skill) => (skill, Vec::new()),
                Err(_) => {
                    let skills = skill.extract::<Vec<f64>>().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err(
                            "skill is a number from 0 to 1, or one per team",
                        )
                    })?;
                    let mean = skills.iter().sum::<f64>() / skills.len().max(1) as f64;
                    (mean, skills)
                }
            },
        };
        let names = match players {
            None => gaanim_animation::rehearsal::RehearsalSpec::default().names,
            Some(players) => match players.extract::<usize>() {
                Ok(count) => gaanim_animation::rehearsal::RehearsalSpec::names(count),
                Err(_) => players.extract::<Vec<String>>().map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "players is a number of players or a list of nicknames",
                    )
                })?,
            },
        };
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .rehearsal(gaanim_animation::rehearsal::RehearsalSpec {
                names,
                seed,
                arrive,
                skill,
                speed,
                team_skill,
            })
            .map_err(crate::poll::poll_error)
    }

    /// Open an audience poll at the cursor and return its data: the QR code,
    /// session code and live values the scene presents as it likes.
    #[pyo3(signature = (question, options, *, multiple=false, image=None, rehearse=None))]
    fn poll(
        &self,
        py: Python<'_>,
        question: String,
        options: Vec<String>,
        multiple: bool,
        image: Option<PathBuf>,
        rehearse: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<crate::poll::PyPoll> {
        let lean = crate::poll::lean(rehearse)?;
        let style = poll_style(py, multiple, image)?;
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        if scene.poll_session().is_none() {
            let session = resolve_poll_session(py)?;
            if session.relay.is_none() {
                let category = py.get_type::<pyo3::exceptions::PyUserWarning>();
                PyErr::warn(
                    py,
                    category.as_any(),
                    c"no poll relay is set, so poll QR codes lead nowhere; deploy one \
                      with `gaanim relay init` and set it with `gaanim relay use <URL>`",
                    1,
                )?;
            }
            scene.set_poll_session(session);
        }
        let inner = scene
            .poll(question, options, lean, style)
            .map_err(crate::poll::poll_error)?;
        Ok(crate::poll::PyPoll { inner })
    }

    /// Open a quiz at the cursor: a poll with a correct answer, `time`
    /// seconds to answer once, and up to `points` for a fast correct answer.
    #[pyo3(signature = (question, options, correct, *, time=20, points=1000, image=None, rehearse=None))]
    #[allow(clippy::too_many_arguments)]
    fn quiz(
        &self,
        py: Python<'_>,
        question: String,
        options: Vec<String>,
        correct: &Bound<'_, PyAny>,
        time: u32,
        points: u32,
        image: Option<PathBuf>,
        rehearse: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<crate::poll::PyPoll> {
        crate::custom::ensure_authoring_allowed()?;
        let lean = crate::poll::lean(rehearse)?;
        // One right answer, or a list of them for multiple choice.
        let (correct, multiple) = match correct.extract::<usize>() {
            Ok(one) => (vec![one], false),
            Err(_) => (
                correct.extract::<Vec<usize>>().map_err(|_| {
                    pyo3::exceptions::PyTypeError::new_err(
                        "correct is an answer's index, or a list of them",
                    )
                })?,
                true,
            ),
        };
        let style = poll_style(py, multiple, image)?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        if scene.poll_session().is_none() {
            let session = resolve_poll_session(py)?;
            scene.set_poll_session(session);
        }
        let inner = scene
            .quiz(question, options, correct, time, points, lean, style)
            .map_err(crate::poll::poll_error)?;
        Ok(crate::poll::PyPoll { inner })
    }

    /// Play the game in teams: players are dealt to the smallest team, or
    /// choose theirs on the phone with `choose`.
    #[pyo3(signature = (names, *, choose=false, colors=None))]
    fn teams(
        &self,
        py: Python<'_>,
        names: Vec<String>,
        choose: bool,
        colors: Option<Vec<String>>,
    ) -> PyResult<crate::poll::PyTeams> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        if scene.poll_session().is_none() {
            let session = resolve_poll_session(py)?;
            scene.set_poll_session(session);
        }
        let inner = scene
            .teams(names, colors, choose)
            .map_err(crate::poll::poll_error)?;
        Ok(crate::poll::PyTeams { inner })
    }

    /// Ask each player for one more thing when joining, such as a student
    /// code, kept only in the saved results.
    #[pyo3(signature = (ask, *, required=true))]
    fn roster(&self, py: Python<'_>, ask: String, required: bool) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        if scene.poll_session().is_none() {
            let session = resolve_poll_session(py)?;
            scene.set_poll_session(session);
        }
        scene.roster(ask, required).map_err(crate::poll::poll_error)
    }

    /// Open a question loaded with `gaanim.load_questions`: a quiz when it
    /// has right answers, else a poll. Its `image` is an absolute path.
    fn question(
        &self,
        py: Python<'_>,
        question: &Bound<'_, PyAny>,
    ) -> PyResult<crate::poll::PyPoll> {
        let text: String = question.getattr("text")?.extract()?;
        let options: Vec<String> = question.getattr("options")?.extract()?;
        let correct: Vec<usize> = question.getattr("correct")?.extract()?;
        let multiple: bool = question.getattr("multiple")?.extract()?;
        let image: Option<PathBuf> = question.getattr("image")?.extract()?;
        let rehearse = question.getattr("rehearse")?;
        let rehearse = (!rehearse.is_none()).then_some(&rehearse);
        if correct.is_empty() {
            return self.poll(py, text, options, multiple, image, rehearse);
        }
        let time: u32 = question.getattr("time")?.extract()?;
        let points: u32 = question.getattr("points")?.extract()?;
        let correct = if multiple || correct.len() > 1 {
            correct.into_pyobject(py)?.into_any()
        } else {
            correct[0].into_pyobject(py)?.into_any()
        };
        self.quiz(py, text, options, &correct, time, points, image, rehearse)
    }

    /// The game's leaderboard: players of the scene's quizzes, best first,
    /// as data the scene presents as it likes.
    fn leaderboard(&self) -> PyResult<crate::poll::PyLeaderboard> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .leaderboard();
        Ok(crate::poll::PyLeaderboard { inner })
    }

    /// A live zone at the cursor: while presenting, each player of
    /// `audience` arrives in it as their character, posed every frame by
    /// `behavior`, a Python function compiled now. It runs until
    /// `zone.close()` or the end of the segment.
    #[pyo3(signature = (audience, behavior, *, bounds=(-8.0, -4.5, 8.0, 4.5), size=1.2, squash=0.04, max_stretch=1.4, lean=0.05, max_lean=0.35, follow=1.0, look=0.4, names=false, name_size=0.24, name_color="#ffffff".to_string(), name_gap=0.08, name_weight=Some(700), state=None, update=None))]
    #[allow(clippy::too_many_arguments)]
    fn live_zone(
        &self,
        audience: PyRef<'_, crate::poll::PyAudience>,
        behavior: &Bound<'_, PyAny>,
        bounds: (f64, f64, f64, f64),
        size: f64,
        squash: f64,
        max_stretch: f64,
        lean: f64,
        max_lean: f64,
        follow: f64,
        look: f64,
        names: bool,
        name_size: f64,
        name_color: String,
        name_gap: f64,
        name_weight: Option<u16>,
        state: Option<&Bound<'_, pyo3::types::PyDict>>,
        update: Option<&Bound<'_, PyAny>>,
    ) -> PyResult<crate::live::PyLiveZone> {
        crate::custom::ensure_authoring_allowed()?;
        let motion = gaanim_api::canvas::LiveMotion {
            squash,
            max_stretch,
            lean,
            max_lean,
            follow,
            look,
        };
        let names = names.then(|| gaanim_api::canvas::LiveZoneNames {
            size: name_size,
            color: name_color,
            gap: name_gap,
            font: None,
            weight: name_weight,
            glyphs: Vec::new(),
        });
        // The numbers kept per player: their names in order and where they
        // start; the update and the behavior read them by name.
        let kept = match (state, update) {
            (None, None) => None,
            (Some(state), Some(update)) => {
                let mut names = Vec::new();
                let mut initial = Vec::new();
                for (name, value) in state.iter() {
                    names.push(name.extract::<String>().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err("state names are strings")
                    })?);
                    initial.push(value.extract::<f64>().map_err(|_| {
                        pyo3::exceptions::PyTypeError::new_err(
                            "state starts with numbers, like state={\"lives\": 3}",
                        )
                    })?);
                }
                let update = crate::live::compile_update(update, &names)?;
                Some(gaanim_api::canvas::LiveZoneState {
                    names,
                    initial,
                    update,
                })
            }
            (Some(_), None) => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "state= needs update=, the function that computes the next numbers",
                ));
            }
            (None, Some(_)) => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "update= needs state=, the numbers to keep and where they start",
                ));
            }
        };
        let state_names = kept
            .as_ref()
            .map_or_else(Vec::new, |kept| kept.names.clone());
        let program = crate::live::compile_behavior(behavior, &state_names)?;
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .live_zone(
                &audience.inner,
                program,
                [bounds.0, bounds.1, bounds.2, bounds.3],
                size,
                motion,
                names,
                kept,
            )
            .map_err(crate::live::live_error)?;
        Ok(crate::live::PyLiveZone { inner })
    }

    /// A character, like the ones phones make: it breathes, blinks and
    /// plays expressions. `avatar` is [body, color, eyes, mouth, extra];
    /// without one it is read from `name`, which also sets how it blinks.
    #[pyo3(signature = (avatar=None, *, name=String::new(), size=2.0))]
    fn character(
        &self,
        py: Python<'_>,
        avatar: Option<Vec<usize>>,
        name: String,
        size: f64,
    ) -> PyResult<Py<crate::character::PyCharacter>> {
        crate::custom::ensure_authoring_allowed()?;
        let avatar = match avatar {
            Some(parts) => Some(<[usize; 5]>::try_from(parts.as_slice()).map_err(|_| {
                pyo3::exceptions::PyValueError::new_err(format!(
                    "avatar is five indexes (body, color, eyes, mouth, extra), got {parts:?}"
                ))
            })?),
            None => None,
        };
        let inner = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .character(avatar, &name, size)
            .map_err(crate::character::character_error)?;
        crate::character::PyCharacter::create(py, inner)
    }

    /// The game's audience: players in the order they joined, as data the
    /// scene arranges and animates as it likes. Phones ask for a nickname as
    /// soon as they open the page.
    fn audience(&self, py: Python<'_>) -> PyResult<crate::poll::PyAudience> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        if scene.poll_session().is_none() {
            let session = resolve_poll_session(py)?;
            scene.set_poll_session(session);
        }
        let inner = scene.audience().map_err(crate::poll::poll_error)?;
        Ok(crate::poll::PyAudience { inner })
    }

    /// Start a voiceover block at the cursor, timed by `narration/<key>.*`.
    #[pyo3(signature = (key, *, text=None, volume=1.0))]
    fn voiceover(
        &self,
        py: Python<'_>,
        key: &str,
        text: Option<String>,
        volume: f64,
    ) -> PyResult<PyVoiceover> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        prepare_narration_directory(py, &mut scene)?;
        let explicit_text = text.is_some();
        let handle = scene
            .voiceover(key, text, volume)
            .map_err(voiceover_error)?;
        let missing_from_script = scene
            .narration_manifest()
            .script
            .filter(|script| !explicit_text && script.text(key).is_none())
            .map(|script| script.path);
        drop(scene);
        if let Some(path) = missing_from_script {
            let message = format!(
                "voiceover {key:?} has no \"## {key}\" section in {}",
                path.display()
            );
            let category = py.get_type::<pyo3::exceptions::PyUserWarning>();
            PyErr::warn(
                py,
                category.as_any(),
                &std::ffi::CString::new(message).expect("paths contain no NUL"),
                1,
            )?;
        }
        Ok(PyVoiceover {
            scene: self.inner.clone(),
            handle,
        })
    }

    /// Read the talk's script and voiceover texts from a Markdown file.
    fn narration_script(&self, py: Python<'_>, path: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        prepare_narration_directory(py, &mut scene)?;
        scene.narration_script(path).map_err(voiceover_error)
    }

    /// Start the live take; later stops become the pauses recorded in it.
    #[pyo3(signature = (key="live", *, volume=1.0))]
    fn live_take(&self, py: Python<'_>, key: &str, volume: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        prepare_narration_directory(py, &mut scene)?;
        scene.live_take(key, volume).map_err(voiceover_error)
    }

    /// Current authoring cursor in absolute timeline seconds.
    #[getter]
    fn cursor(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .current_time())
    }

    /// Stops authored so far, in timeline order, with absolute times.
    #[getter]
    fn stops(&self) -> PyResult<Vec<PySceneStop>> {
        crate::custom::ensure_authoring_allowed()?;
        let manifest = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .segment_manifest();
        Ok(manifest
            .segments
            .into_iter()
            .flat_map(|segment| {
                let name = segment.name;
                segment.stops.into_iter().map(move |stop| PySceneStop {
                    name: stop.name,
                    time: stop.time,
                    segment: name.clone(),
                    loop_duration: stop.ambient,
                })
            })
            .collect())
    }

    /// Name the current cursor on the global timeline.
    fn marker(&self, name: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .marker(name)
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// Markers authored so far, in timeline order, with absolute times.
    #[getter]
    fn markers(&self) -> PyResult<Vec<PySceneMarker>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .markers()
            .into_iter()
            .map(|marker| PySceneMarker {
                name: marker.name,
                time: marker.time,
                segment: marker.segment,
            })
            .collect())
    }

    #[pyo3(signature = (items, *, duration=None, easing=None, advance=true))]
    fn play(
        &self,
        items: &Bound<'_, PyAny>,
        duration: Option<f64>,
        easing: Option<&crate::easing::PyEasing>,
        advance: bool,
    ) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if duration.is_some_and(|value| !value.is_finite() || value < 0.0) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "duration must be finite and non-negative",
            ));
        }
        let composition = crate::composition::extract_play_root(items)?;
        let mut scene = self.inner.lock().expect("scene canvas poisoned");
        let easing = easing.map(|value| value.inner.clone());
        if advance {
            scene.play_composition_configured(composition, duration, easing)
        } else {
            scene.launch_composition_configured(composition, duration, easing)
        }
        .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))
    }

    /// `play(items, advance=False)`: start animations at the cursor and keep
    /// scheduling from the same instant.
    #[pyo3(signature = (items, *, duration=None, easing=None))]
    fn launch(
        &self,
        items: &Bound<'_, PyAny>,
        duration: Option<f64>,
        easing: Option<&crate::easing::PyEasing>,
    ) -> PyResult<()> {
        self.play(items, duration, easing, false)
    }

    fn fade_out_all(&self, seconds: f64) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .lock()
            .expect("scene canvas poisoned")
            .fade_out_all(seconds);
        Ok(())
    }
    fn render(&self, py: Python<'_>) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        // Every value a callback reads is final now; see `callback_recipe`.
        crate::callback_recipe::resolve_pending(py)?;
        if self.inner.lock().expect("scene canvas poisoned").render() {
            Ok(())
        } else {
            Err(pyo3::exceptions::PyRuntimeError::new_err(
                "Gaanim scenes can only be rendered inside the Gaanim application. \
                 Run your script with:  gaanim <script.py>",
            ))
        }
    }
    /// Ask the Gaanim host to render exact timeline seeks into PNG snapshots.
    fn snapshots(&self, py: Python<'_>, directory: &str, times: Vec<f64>) -> PyResult<usize> {
        crate::custom::ensure_authoring_allowed()?;
        let scene = self.inner.lock().expect("scene canvas poisoned").clone();
        // Capture renders synchronously while Bevy worker threads evaluate
        // Python callbacks, so release the GIL rather than deadlock them.
        py.detach(|| gaanim_api::host::request_snapshots(scene, directory, &times))
            .map_err(|error| pyo3::exceptions::PyRuntimeError::new_err(error.to_string()))
    }
}

#[pymethods]
impl PyGeometry {
    // -- Reactive objects --

    /// Create a dot positioned at the normalized arc-length of a sampled curve.
    fn point_on_curve(
        &self,
        curve: &PyDrawable,
        tracker: Bound<'_, PyAny>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .point_on_curve(&curve.0, tracker),
        ))
    }

    #[pyo3(signature = (curve, tracker, length=0.8))]
    fn tangent_on_curve(
        &self,
        curve: &PyDrawable,
        tracker: Bound<'_, PyAny>,
        length: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .tangent_on_curve(&curve.0, tracker, length),
        ))
    }

    #[pyo3(signature = (curve, tracker, length=0.8))]
    fn normal_on_curve(
        &self,
        curve: &PyDrawable,
        tracker: Bound<'_, PyAny>,
        length: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .normal_on_curve(&curve.0, tracker, length),
        ))
    }

    #[pyo3(signature = (curve, tracker, window=0.02))]
    fn curvature_on_curve(
        &self,
        curve: &PyDrawable,
        tracker: Bound<'_, PyAny>,
        window: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .curvature_on_curve(&curve.0, tracker, window),
        ))
    }

    #[pyo3(signature = (tracker, cx, cy, radius, start_angle, sweep_scale=1.0, sweep_offset=0.0))]
    #[allow(clippy::too_many_arguments)]
    fn always_redraw_arc(
        &self,
        tracker: Bound<'_, PyAny>,
        cx: f64,
        cy: f64,
        radius: f64,
        start_angle: f64,
        sweep_scale: f64,
        sweep_offset: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        // The arc's first shape; the source redraws it from its first frame.
        let current = reactive_scalar(tracker.clone())
            .map(|(_, current)| current)
            .ok();
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        let current = current.or(tracker.constant_value()).unwrap_or(0.0);
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .always_redraw_arc(
                    tracker,
                    cx,
                    cy,
                    radius,
                    start_angle,
                    current,
                    sweep_scale,
                    sweep_offset,
                ),
        ))
    }

    #[pyo3(signature = (source, *, dissipating_time=None, max_points=None, min_distance=0.01))]
    fn traced_path(
        &self,
        source: &PyDrawable,
        dissipating_time: Option<f64>,
        max_points: Option<usize>,
        min_distance: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !min_distance.is_finite() || min_distance < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "min_distance must be finite and non-negative",
            ));
        }
        if let Some(n) = max_points
            && n == 0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "max_points must be positive when provided",
            ));
        }
        if let Some(duration) = dissipating_time
            && (!duration.is_finite() || duration <= 0.0)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "dissipating_time must be finite and greater than zero",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .traced_path_with_options(&source.0, dissipating_time, max_points, min_distance),
        ))
    }

    /// 3D traced path — accumulates the 3D world position of `source` as a `LineList`.
    /// `colormap` may be any built-in name or a custom `ColorMap`.
    #[pyo3(signature = (source, *, colormap=None, dissipating_time=None, max_points=None, min_distance=0.1))]
    fn traced_path_3d(
        &self,
        source: &PyDrawable,
        colormap: Option<PyColorMapArg>,
        dissipating_time: Option<f64>,
        max_points: Option<usize>,
        min_distance: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !min_distance.is_finite() || min_distance < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "min_distance must be finite and non-negative",
            ));
        }
        if let Some(n) = max_points
            && n == 0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "max_points must be positive when provided",
            ));
        }
        if let Some(duration) = dissipating_time
            && (!duration.is_finite() || duration <= 0.0)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "dissipating_time must be finite and greater than zero",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .traced_path_3d_with_options(
                    &source.0,
                    colormap.map(|map| map.0),
                    max_points,
                    min_distance,
                    dissipating_time,
                ),
        ))
    }

    fn tracking_line(&self, from: Bound<'_, PyAny>, to: Bound<'_, PyAny>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let from = resolve_endpoint(&from)?;
        let to = resolve_endpoint(&to)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .tracking_line(from, to),
        ))
    }

    fn point_ref(&self, x: Bound<'_, PyAny>, y: Bound<'_, PyAny>) -> PyResult<PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        let x = extract_scalar_source(x, &self.inner)?;
        let y = extract_scalar_source(y, &self.inner)?;
        let point = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .point_ref(x, y);
        Ok(PyPointRef(point))
    }

    fn offset_point(
        &self,
        origin: Bound<'_, PyAny>,
        dx: Bound<'_, PyAny>,
        dy: Bound<'_, PyAny>,
    ) -> PyResult<PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        let dx = extract_scalar_source(dx, &self.inner)?;
        let dy = extract_scalar_source(dy, &self.inner)?;
        let point = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .offset_point(resolve_endpoint(&origin)?, dx, dy);
        Ok(PyPointRef(point))
    }

    #[pyo3(signature = (from, to, *, alpha=None, offset=(0.0, 0.0)))]
    fn point_between(
        &self,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        alpha: Option<Bound<'_, PyAny>>,
        offset: (f64, f64),
    ) -> PyResult<PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        if !offset.0.is_finite() || !offset.1.is_finite() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "alpha and offset must be finite",
            ));
        }
        let alpha = match alpha {
            Some(alpha) => extract_scalar_source(alpha, &self.inner)?,
            None => 0.5.into(),
        };
        let point = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .point_between(
                resolve_endpoint(&from)?,
                resolve_endpoint(&to)?,
                alpha,
                gaanim_core::glam::DVec3::new(offset.0, offset.1, 0.0),
            );
        Ok(PyPointRef(point))
    }

    fn polar_point(
        &self,
        origin: Bound<'_, PyAny>,
        radius: Bound<'_, PyAny>,
        angle: Bound<'_, PyAny>,
    ) -> PyResult<PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        let radius = extract_scalar_source(radius, &self.inner)?;
        let angle = extract_scalar_source(angle, &self.inner)?;
        let point = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .polar_point(resolve_endpoint(&origin)?, radius, angle);
        Ok(PyPointRef(point))
    }
}

#[pymethods]
impl PyMechanics {
    #[pyo3(signature = (from, to, *, width=0.08))]
    fn bar_between(
        &self,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        width: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !width.is_finite() || width <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "width must be finite and greater than zero",
            ));
        }
        let from = resolve_endpoint(&from)?;
        let to = resolve_endpoint(&to)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .bar_between(from, to, width),
        ))
    }

    #[pyo3(signature = (from, to, coils=8, amplitude=0.12, crossing=0.0, start_straight=0.12, end_straight=0.12))]
    #[allow(clippy::too_many_arguments)]
    fn spring_between(
        &self,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        coils: usize,
        amplitude: f64,
        crossing: f64,
        start_straight: f64,
        end_straight: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !start_straight.is_finite() || start_straight < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "start_straight must be finite and non-negative",
            ));
        }
        if !end_straight.is_finite() || end_straight < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "end_straight must be finite and non-negative",
            ));
        }
        let from = resolve_endpoint(&from)?;
        let to = resolve_endpoint(&to)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .spring_between_with_options(
                    from,
                    to,
                    coils,
                    amplitude,
                    crossing,
                    start_straight,
                    end_straight,
                ),
        ))
    }

    #[pyo3(signature = (from, to, offset, *, label=None, show_value=false, value=None, format=".2f", unit=None, scale=1.0, label_gap=0.10, label_orientation="upright", font_size=None, color=None, line_width=0.03, extension_style="solid", dash_length=0.12, gap_length=0.08, side=None, font=None, weight=None, label_style=None))]
    #[allow(clippy::too_many_arguments)]
    fn dimension_between<'py>(
        &self,
        py: Python<'py>,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        offset: f64,
        label: Option<String>,
        show_value: bool,
        value: Option<Bound<'py, PyAny>>,
        format: &str,
        unit: Option<String>,
        scale: f64,
        label_gap: f64,
        label_orientation: &str,
        font_size: Option<f64>,
        color: Option<PyColor>,
        line_width: f64,
        extension_style: &str,
        dash_length: f64,
        gap_length: f64,
        side: Option<&str>,
        font: Option<String>,
        weight: Option<u16>,
        label_style: Option<PyTextStyle>,
    ) -> PyResult<Py<PyDimension>> {
        crate::custom::ensure_authoring_allowed()?;
        crate::visualization::check_number_format(format)?;
        if !offset.is_finite() {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "offset must be finite",
            ));
        }
        if !scale.is_finite() || scale <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "scale must be finite and greater than zero",
            ));
        }
        if !label_gap.is_finite() || label_gap < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "label_gap must be finite and non-negative",
            ));
        }
        if font_size.is_some_and(|size| !size.is_finite() || size <= 0.0) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "font_size must be finite and greater than zero",
            ));
        }
        if !line_width.is_finite() || line_width <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "line_width must be finite and greater than zero",
            ));
        }
        if !dash_length.is_finite()
            || dash_length <= 0.0
            || !gap_length.is_finite()
            || gap_length <= 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "dash_length and gap_length must be finite and greater than zero",
            ));
        }
        let extension_style = match extension_style {
            "solid" => DimensionExtensionStyle::Solid,
            "dashed" => DimensionExtensionStyle::Dashed,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "extension_style must be 'solid' or 'dashed'",
                ));
            }
        };
        let orientation = match label_orientation {
            "upright" => gaanim_animation::DimensionLabelOrientation::Upright,
            "aligned" => gaanim_animation::DimensionLabelOrientation::Aligned,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "label_orientation must be 'upright' or 'aligned'",
                ));
            }
        };
        let side = side
            .map(|side| match side {
                "left" => Ok(gaanim_animation::DimensionSide::Left),
                "right" => Ok(gaanim_animation::DimensionSide::Right),
                "above" => Ok(gaanim_animation::DimensionSide::Above),
                "below" => Ok(gaanim_animation::DimensionSide::Below),
                _ => Err(pyo3::exceptions::PyValueError::new_err(
                    "side must be 'left', 'right', 'above' or 'below'",
                )),
            })
            .transpose()?;
        if weight.is_some_and(|weight| !(1..=1000).contains(&weight)) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "weight must be between 1 and 1000",
            ));
        }
        let label_style = label_text_style(label_style, font, weight, None, None);
        let from = resolve_endpoint(&from)?;
        let to = resolve_endpoint(&to)?;
        let value = value
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .dimension_between_with_options(
                from,
                to,
                offset,
                DimensionOptions {
                    label,
                    show_value,
                    value,
                    format: format.to_owned(),
                    unit,
                    scale,
                    label_gap,
                    label_orientation: orientation,
                    side,
                    font_size,
                    label_style,
                    color: color.map(|value| value.0),
                    line_width,
                    extension_style,
                    dash_length,
                    gap_length,
                },
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyDimension::initializer(handle))
    }

    #[pyo3(signature = (vertex, from, to, *, radius=0.64, label=None, show_value=false, format=".1f", unit="deg", sweep="minor", arrowheads="both", label_gap=0.12, label_orientation="upright", show_extensions=true, font_size=None, color=None))]
    #[allow(clippy::too_many_arguments)]
    fn angle_between<'py>(
        &self,
        py: Python<'py>,
        vertex: Bound<'_, PyAny>,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        radius: f64,
        label: Option<String>,
        show_value: bool,
        format: &str,
        unit: &str,
        sweep: &str,
        arrowheads: &str,
        label_gap: f64,
        label_orientation: &str,
        show_extensions: bool,
        font_size: Option<f64>,
        color: Option<PyColor>,
    ) -> PyResult<Py<PyAngleDimension>> {
        crate::custom::ensure_authoring_allowed()?;
        crate::visualization::check_number_format(format)?;
        if !radius.is_finite() || radius <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "radius must be finite and positive",
            ));
        }
        if !label_gap.is_finite() || label_gap < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "label_gap must be finite and non-negative",
            ));
        }
        if !matches!(unit, "deg" | "rad") {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "unit must be 'deg' or 'rad'",
            ));
        }
        let sweep = match sweep {
            "minor" => gaanim_animation::AngleSweep::Minor,
            "major" => gaanim_animation::AngleSweep::Major,
            "cw" => gaanim_animation::AngleSweep::Clockwise,
            "ccw" => gaanim_animation::AngleSweep::CounterClockwise,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "sweep must be 'minor', 'major', 'cw', or 'ccw'",
                ));
            }
        };
        let arrowheads = match arrowheads {
            "none" => gaanim_animation::AngleArrowheads::None,
            "start" => gaanim_animation::AngleArrowheads::Start,
            "end" => gaanim_animation::AngleArrowheads::End,
            "both" => gaanim_animation::AngleArrowheads::Both,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "arrowheads must be 'none', 'start', 'end', or 'both'",
                ));
            }
        };
        let orientation = match label_orientation {
            "upright" => gaanim_animation::DimensionLabelOrientation::Upright,
            "aligned" => gaanim_animation::DimensionLabelOrientation::Aligned,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "label_orientation must be 'upright' or 'aligned'",
                ));
            }
        };
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .angle_between_with_options(
                resolve_endpoint(&vertex)?,
                resolve_ray(&from)?,
                resolve_ray(&to)?,
                radius,
                AngleDimensionOptions {
                    label,
                    show_value,
                    format: format.into(),
                    unit: unit.into(),
                    sweep,
                    arrowheads,
                    label_gap,
                    label_orientation: orientation,
                    show_extensions,
                    font_size,
                    color: color.map(|value| value.0),
                },
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyAngleDimension::initializer(handle))
    }

    #[pyo3(signature = (from, to, *, label=None, show_value=false, format=".1f", unit=None, scale=1.0, label_gap=0.14, font_size=None, color=None))]
    #[allow(clippy::too_many_arguments)]
    fn vector_between(
        &self,
        py: Python<'_>,
        from: Bound<'_, PyAny>,
        to: Bound<'_, PyAny>,
        label: Option<String>,
        show_value: bool,
        format: &str,
        unit: Option<String>,
        scale: f64,
        label_gap: f64,
        font_size: Option<f64>,
        color: Option<PyColor>,
    ) -> PyResult<Py<PyForceVector>> {
        crate::custom::ensure_authoring_allowed()?;
        crate::visualization::check_number_format(format)?;
        if !scale.is_finite() || scale <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "scale must be finite and greater than zero",
            ));
        }
        if !label_gap.is_finite() || label_gap < 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "label_gap must be finite and non-negative",
            ));
        }
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .vector_between_with_parts(
                resolve_endpoint(&from)?,
                resolve_endpoint(&to)?,
                label,
                show_value,
                format.into(),
                unit,
                scale,
                label_gap,
                font_size,
                color.map(|value| value.0),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyForceVector::initializer(handle))
    }

    #[pyo3(signature = (origin, magnitude, *, direction=None, visual_scale=1.0, label=None, show_value=false, format=".1f", unit="N", label_gap=0.14, font_size=None, color=None))]
    #[allow(clippy::too_many_arguments)]
    fn force_at(
        &self,
        py: Python<'_>,
        origin: Bound<'_, PyAny>,
        magnitude: Bound<'_, PyAny>,
        direction: Option<Bound<'_, PyAny>>,
        visual_scale: f64,
        label: Option<String>,
        show_value: bool,
        format: &str,
        unit: &str,
        label_gap: f64,
        font_size: Option<f64>,
        color: Option<PyColor>,
    ) -> PyResult<Py<PyForceVector>> {
        crate::custom::ensure_authoring_allowed()?;
        crate::visualization::check_number_format(format)?;
        validate_force_metrics(visual_scale, label_gap, font_size)?;
        let magnitude = extract_scalar_source(magnitude, &self.inner)?;
        let direction = direction
            .map(|value| extract_scalar_source(value, &self.inner))
            .transpose()?
            .unwrap_or_else(|| gaanim_animation::ScalarSource::constant(0.0));
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .force_at(
                resolve_endpoint(&origin)?,
                magnitude,
                direction,
                visual_scale,
                label,
                show_value,
                format.into(),
                Some(unit.to_owned()),
                label_gap,
                font_size,
                color.map(|value| value.0),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyForceVector::initializer(handle))
    }

    #[pyo3(signature = (origin, fx, fy, *, visual_scale=1.0, label=None, show_value=false, format=".1f", unit="N", label_gap=0.14, font_size=None, color=None))]
    #[allow(clippy::too_many_arguments)]
    fn force_from_components(
        &self,
        py: Python<'_>,
        origin: Bound<'_, PyAny>,
        fx: Bound<'_, PyAny>,
        fy: Bound<'_, PyAny>,
        visual_scale: f64,
        label: Option<String>,
        show_value: bool,
        format: &str,
        unit: &str,
        label_gap: f64,
        font_size: Option<f64>,
        color: Option<PyColor>,
    ) -> PyResult<Py<PyForceVector>> {
        crate::custom::ensure_authoring_allowed()?;
        crate::visualization::check_number_format(format)?;
        validate_force_metrics(visual_scale, label_gap, font_size)?;
        let fx = extract_scalar_source(fx, &self.inner)?;
        let fy = extract_scalar_source(fy, &self.inner)?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .force_from_components(
                resolve_endpoint(&origin)?,
                fx,
                fy,
                visual_scale,
                label,
                show_value,
                format.into(),
                Some(unit.to_owned()),
                label_gap,
                font_size,
                color.map(|value| value.0),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Py::new(py, PyForceVector::initializer(handle))
    }

    #[pyo3(signature = (point, *, kind="pin", direction=None, size=0.48, ground_length=0.70, color=None))]
    #[allow(clippy::too_many_arguments)]
    fn support_at<'py>(
        &self,
        py: Python<'py>,
        point: Bound<'_, PyAny>,
        kind: &str,
        direction: Option<crate::pylayout::PyDirection>,
        size: f64,
        ground_length: f64,
        color: Option<PyColor>,
    ) -> PyResult<Py<PySupport>> {
        crate::custom::ensure_authoring_allowed()?;
        if !matches!(
            kind,
            "fixed" | "pin" | "roller" | "simple" | "guided" | "prismatic" | "cable" | "spring"
        ) {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "unknown support kind",
            ));
        }
        if !size.is_finite() || size <= 0.0 || !ground_length.is_finite() || ground_length <= 0.0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "size and ground_length must be finite and positive",
            ));
        }
        let direction = direction
            .map(|value| value.0.to_vector())
            .unwrap_or(gaanim_core::glam::DVec3::Y);
        if direction.length_squared() <= 1e-12 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "direction cannot be zero",
            ));
        }
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .support_at(
                resolve_endpoint(&point)?,
                kind,
                direction,
                size,
                ground_length,
                color.map(|value| value.0),
            );
        Py::new(py, PySupport::initializer(handle))
    }

    #[pyo3(signature = (point, *, direction=None, size=0.48, ground_length=0.70, color=None))]
    fn fixed_support<'py>(
        &self,
        py: Python<'py>,
        point: Bound<'_, PyAny>,
        direction: Option<crate::pylayout::PyDirection>,
        size: f64,
        ground_length: f64,
        color: Option<PyColor>,
    ) -> PyResult<Py<PySupport>> {
        crate::custom::ensure_authoring_allowed()?;
        self.support_at(py, point, "fixed", direction, size, ground_length, color)
    }

    #[pyo3(signature = (point, *, direction=None, size=0.48, ground_length=0.70, color=None))]
    fn pin_support<'py>(
        &self,
        py: Python<'py>,
        point: Bound<'_, PyAny>,
        direction: Option<crate::pylayout::PyDirection>,
        size: f64,
        ground_length: f64,
        color: Option<PyColor>,
    ) -> PyResult<Py<PySupport>> {
        crate::custom::ensure_authoring_allowed()?;
        self.support_at(py, point, "pin", direction, size, ground_length, color)
    }

    #[pyo3(signature = (point, *, direction=None, size=0.48, ground_length=0.70, color=None))]
    fn roller_support<'py>(
        &self,
        py: Python<'py>,
        point: Bound<'_, PyAny>,
        direction: Option<crate::pylayout::PyDirection>,
        size: f64,
        ground_length: f64,
        color: Option<PyColor>,
    ) -> PyResult<Py<PySupport>> {
        crate::custom::ensure_authoring_allowed()?;
        self.support_at(py, point, "roller", direction, size, ground_length, color)
    }

    #[pyo3(signature = (point, *, direction=None, size=0.48, ground_length=0.70, color=None))]
    fn guided_support<'py>(
        &self,
        py: Python<'py>,
        point: Bound<'_, PyAny>,
        direction: Option<crate::pylayout::PyDirection>,
        size: f64,
        ground_length: f64,
        color: Option<PyColor>,
    ) -> PyResult<Py<PySupport>> {
        crate::custom::ensure_authoring_allowed()?;
        self.support_at(py, point, "guided", direction, size, ground_length, color)
    }

    #[pyo3(signature = (point, *, kind="revolute", axis=None, size=0.36, color=None))]
    fn joint_at(
        &self,
        point: Bound<'_, PyAny>,
        kind: &str,
        axis: Option<crate::pylayout::PyDirection>,
        size: f64,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !matches!(kind, "revolute" | "prismatic") {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "kind must be 'revolute' or 'prismatic'",
            ));
        }
        let axis = axis
            .map(|value| value.0.to_vector())
            .unwrap_or(gaanim_core::glam::DVec3::X);
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").joint_at(
                resolve_endpoint(&point)?,
                kind,
                axis,
                size,
                color.map(|value| value.0),
            ),
        ))
    }

    #[pyo3(signature = (radius, teeth, *, bore_radius=0.08, color=None))]
    fn gear(
        &self,
        radius: f64,
        teeth: usize,
        bore_radius: f64,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !radius.is_finite()
            || radius <= 0.0
            || teeth < 4
            || !bore_radius.is_finite()
            || bore_radius < 0.0
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "radius must be positive, teeth >= 4, and bore_radius non-negative",
            ));
        }
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").gear(
                radius,
                teeth,
                bore_radius,
                color.map(|value| value.0),
            ),
        ))
    }

    #[pyo3(signature = (length, teeth, *, color=None))]
    fn rack(&self, length: f64, teeth: usize, color: Option<PyColor>) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if !length.is_finite() || length <= 0.0 || teeth == 0 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "length and teeth must be positive",
            ));
        }
        Ok(PyDrawable(
            self.inner.lock().expect("scene canvas poisoned").rack(
                length,
                teeth,
                color.map(|value| value.0),
            ),
        ))
    }

    #[pyo3(signature = (samples, *, bore_radius=0.08, color=None))]
    fn cam_profile(
        &self,
        samples: Vec<(f64, f64)>,
        bore_radius: f64,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        if samples.len() < 3
            || samples
                .iter()
                .any(|(angle, radius)| !angle.is_finite() || !radius.is_finite() || *radius <= 0.0)
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "samples need at least three finite positive radii",
            ));
        }
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .cam_profile(&samples, bore_radius, color.map(|value| value.0)),
        ))
    }

    #[pyo3(signature = (curve, tracker, *, tangent_length=0.80, normal_length=0.80))]
    fn contact_on_curve(
        &self,
        curve: &PyDrawable,
        tracker: Bound<'_, PyAny>,
        tangent_length: f64,
        normal_length: f64,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let tracker = extract_scalar_source(tracker, &self.inner)?;
        Ok(PyDrawable(
            self.inner
                .lock()
                .expect("scene canvas poisoned")
                .contact_on_curve(&curve.0, tracker, tangent_length, normal_length),
        ))
    }

    #[pyo3(signature = (center, radius, *, direction="ccw", label=None, color=None))]
    fn moment_about(
        &self,
        center: Bound<'_, PyAny>,
        radius: f64,
        direction: &str,
        label: Option<String>,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let ccw = match direction {
            "ccw" => true,
            "cw" => false,
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "direction must be 'cw' or 'ccw'",
                ));
            }
        };
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .moment_about(
                resolve_endpoint(&center)?,
                radius,
                ccw,
                label,
                color.map(|value| value.0),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyDrawable(handle))
    }

    #[pyo3(signature = (origin, x_direction, *, length=0.70, labels=None, color=None))]
    fn coordinate_frame_at(
        &self,
        origin: Bound<'_, PyAny>,
        x_direction: crate::pylayout::PyDirection,
        length: f64,
        labels: Option<(String, String)>,
        color: Option<PyColor>,
    ) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = self
            .inner
            .lock()
            .expect("scene canvas poisoned")
            .coordinate_frame_at(
                resolve_endpoint(&origin)?,
                x_direction.0.to_vector(),
                length,
                labels,
                color.map(|value| value.0),
            )
            .map_err(|error| pyo3::exceptions::PyValueError::new_err(error.to_string()))?;
        Ok(PyDrawable(handle))
    }
}

enum TypstSource {
    Inline(String),
    Asset(PathBuf),
}

/// A follow offset: `(x, y)` on the scene plane or `(x, y, z)` in 3D.
pub(crate) struct FollowOffset(pub gaanim_core::glam::DVec3);

impl FollowOffset {
    pub(crate) const ZERO: Self = Self(gaanim_core::glam::DVec3::ZERO);
}

impl<'a, 'py> FromPyObject<'a, 'py> for FollowOffset {
    type Error = PyErr;

    fn extract(obj: pyo3::Borrowed<'a, 'py, PyAny>) -> Result<Self, Self::Error> {
        if let Ok((x, y, z)) = obj.extract::<(f64, f64, f64)>() {
            return Ok(Self(gaanim_core::glam::DVec3::new(x, y, z)));
        }
        if let Ok((x, y)) = obj.extract::<(f64, f64)>() {
            return Ok(Self(gaanim_core::glam::DVec3::new(x, y, 0.0)));
        }
        Err(pyo3::exceptions::PyTypeError::new_err(
            "offset must be an (x, y) or (x, y, z) tuple",
        ))
    }
}

/// Resolve a Python object into a CanvasEndpoint.
/// Accepts a drawable, anchor, point reference, or static 2D/3D tuple.
pub(crate) fn resolve_endpoint(obj: &Bound<'_, PyAny>) -> PyResult<CanvasEndpoint> {
    if let Ok(drawable) = obj.extract::<PyRef<PyDrawable>>() {
        Ok(CanvasEndpoint::Entity(drawable.0.id))
    } else if let Ok(anchor) = obj.extract::<PyRef<PyAnchorPoint>>() {
        Ok(CanvasEndpoint::Anchor(anchor.0))
    } else if let Ok(point) = obj.extract::<PyRef<PyPointRef>>() {
        Ok(point.0.0.clone())
    } else if let Ok(tuple) = obj.extract::<(f64, f64, f64)>() {
        Ok(CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(
            tuple.0, tuple.1, tuple.2,
        )))
    } else if let Ok(tuple) = obj.extract::<(f64, f64)>() {
        Ok(CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(
            tuple.0, tuple.1, 0.0,
        )))
    } else {
        Err(pyo3::exceptions::PyTypeError::new_err(
            "Endpoint must be a Drawable, AnchorPoint, PointRef, or a 2D/3D tuple",
        ))
    }
}

/// Resolve a 3D camera endpoint. Static tuples must declare all three axes;
/// drawable, anchor, and PointRef endpoints retain their native world Z.
pub(crate) fn resolve_endpoint_3d(obj: &Bound<'_, PyAny>) -> PyResult<CanvasEndpoint> {
    if let Ok(drawable) = obj.extract::<PyRef<PyDrawable>>() {
        Ok(CanvasEndpoint::Entity(drawable.0.id))
    } else if let Ok(anchor) = obj.extract::<PyRef<PyAnchorPoint>>() {
        Ok(CanvasEndpoint::Anchor(anchor.0))
    } else if let Ok(point) = obj.extract::<PyRef<PyPointRef>>() {
        Ok(point.0.0.clone())
    } else if let Ok(tuple) = obj.extract::<(f64, f64, f64)>() {
        Ok(CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(
            tuple.0, tuple.1, tuple.2,
        )))
    } else {
        Err(pyo3::exceptions::PyTypeError::new_err(
            "3D Endpoint must be a Drawable, AnchorPoint, PointRef, or a (x, y, z) tuple",
        ))
    }
}

/// Resolve a 3D camera endpoint as [`resolve_endpoint_3d`] does, or an
/// `(x, y, z)` whose coordinates may also be a `Parameter`, a `Variable`, a
/// `Computed` or `scene.time` of `canvas`, which the camera reads every
/// frame.
pub(crate) fn resolve_reactive_endpoint_3d(
    obj: &Bound<'_, PyAny>,
    canvas: &Arc<Mutex<ApiCanvas>>,
) -> PyResult<CanvasEndpoint> {
    if obj.extract::<(f64, f64, f64)>().is_err()
        && !obj.is_instance_of::<pyo3::types::PyString>()
        && let Ok(items) = obj.extract::<Vec<Bound<'_, PyAny>>>()
        && items.len() == 3
    {
        let mut sources = items
            .into_iter()
            .map(|item| extract_scalar_source(item, canvas))
            .collect::<PyResult<Vec<_>>>()?;
        let (z, y, x) = (
            sources.pop().expect("three coordinates"),
            sources.pop().expect("three coordinates"),
            sources.pop().expect("three coordinates"),
        );
        return Ok(
            match (x.constant_value(), y.constant_value(), z.constant_value()) {
                (Some(x), Some(y), Some(z)) => {
                    CanvasEndpoint::Static(gaanim_core::glam::DVec3::new(x, y, z))
                }
                _ => CanvasEndpoint::Expression { x, y, z },
            },
        );
    }
    resolve_endpoint_3d(obj)
}

fn resolve_ray(obj: &Bound<'_, PyAny>) -> PyResult<CanvasRay> {
    if let Ok(direction) = obj.extract::<PyRef<crate::pylayout::PyDirection>>() {
        let vector = direction.0.to_vector();
        if vector.length_squared() <= 1e-12 {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "angle direction cannot be zero",
            ));
        }
        Ok(CanvasRay::Direction(vector))
    } else {
        resolve_endpoint(obj).map(CanvasRay::Endpoint)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Names in the stub's `ThemeName` literal, in declaration order.
    fn stub_theme_names() -> Vec<String> {
        let stub = include_str!("../gaanim/gaanim_core.pyi");
        let start = stub
            .find("ThemeName: TypeAlias = Literal[")
            .expect("the stub declares ThemeName");
        let rest = &stub[start..];
        let body = &rest[rest.find('[').unwrap() + 1..rest.find(']').unwrap()];
        body.split(',')
            .map(|name| name.trim().trim_matches('"').to_string())
            .filter(|name| !name.is_empty())
            .collect()
    }

    #[test]
    fn stub_theme_names_match_the_runtime_builtins_and_aliases() {
        let mut expected: Vec<String> = CanvasTheme::BUILTIN_NAMES
            .iter()
            .chain(CanvasTheme::BUILTIN_ALIASES.iter().map(|(alias, _)| alias))
            .map(|name| name.to_string())
            .collect();
        let mut declared = stub_theme_names();
        expected.sort();
        declared.sort();
        assert_eq!(
            declared, expected,
            "update ThemeName in gaanim_core.pyi and referencia/themes.typ"
        );
    }

    #[test]
    fn scenes_default_to_the_technical_theme_and_opt_out_with_none() {
        Python::initialize();
        Python::attach(|py| -> PyResult<()> {
            let module = PyModule::new(py, "gaanim_core")?;
            crate::gaanim_core(py, &module)?;
            let scene_class = module.getattr("Scene")?;
            let scene = |kwargs: &[(&str, Bound<'_, PyAny>)]| -> PyResult<ApiCanvas> {
                let dict = PyDict::new(py);
                for (key, value) in kwargs {
                    dict.set_item(key, value)?;
                }
                let scene = scene_class.call((), Some(&dict))?;
                let canvas = scene.extract::<PyRef<'_, PyScene>>()?.inner.clone();
                let canvas = canvas.lock().unwrap().clone();
                Ok(canvas)
            };
            let technical = CanvasTheme::builtin("technical")
                .unwrap()
                .palette
                .background;

            let default = scene(&[])?;
            assert_eq!(default.theme.as_deref(), Some("technical"));
            assert_eq!(default.background, Some(technical));
            assert!(default.theme_color("accent").is_ok());
            assert!(default.validate_theme().unwrap().is_empty());

            use gaanim_core::peniko::Color;
            let red = Color::from_rgb8(255, 0, 0);
            let explicit = scene(&[("background", "#ff0000".into_pyobject(py)?.into_any())])?;
            assert_eq!(explicit.theme.as_deref(), Some("technical"));
            assert_eq!(
                explicit.background,
                Some(red),
                "an explicit background wins"
            );

            let paper = scene(&[("theme", "light".into_pyobject(py)?.into_any())])?;
            assert_eq!(paper.theme.as_deref(), Some("paper"));
            assert_eq!(paper.background, Some(Color::WHITE));

            let plain = scene(&[("theme", py.None().into_bound(py))])?;
            assert_eq!(plain.theme, None);
            assert_eq!(plain.background, None);
            assert!(plain.theme_color("accent").is_err());
            assert!(plain.unthemed_contrast_warning().is_some());

            let kept = scene(&[
                ("theme", py.None().into_bound(py)),
                ("background", "#ff0000".into_pyobject(py)?.into_any()),
            ])?;
            assert_eq!((kept.theme, kept.background), (None, Some(red)));

            let live = scene_class.call((), None)?;
            let canvas = live.getattr("canvas")?;
            canvas.call_method1("set_theme", (py.None(),))?;
            assert!(canvas.getattr("theme")?.is_none());
            canvas.call_method1("set_theme", ("dracula",))?;
            assert_eq!(canvas.getattr("theme")?.extract::<String>()?, "dracula");
            let custom = module.getattr("Theme")?.call1(("paper",))?;
            canvas.call_method1("set_theme", (custom,))?;
            assert_eq!(canvas.getattr("theme")?.extract::<String>()?, "paper");
            assert!(canvas.call_method1("set_theme", ("nope",)).is_err());
            assert!(canvas.call_method1("set_theme", (3,)).is_err());
            Ok(())
        })
        .unwrap();
    }

    #[test]
    fn anchors_take_their_names_and_frame_to_leaves_half_a_unit() {
        use pyo3::types::IntoPyDict;
        Python::initialize();
        Python::attach(|py| -> PyResult<()> {
            let module = PyModule::new(py, "gaanim_core")?;
            crate::gaanim_core(py, &module)?;
            let named = |name: &str| name.into_pyobject(py).unwrap().extract::<PyAnchor>();
            assert!(matches!(
                named("top_left")?.0,
                gaanim_layout::Anchor::TopLeft
            ));
            assert!(matches!(
                named("Bottom-Right")?.0,
                gaanim_layout::Anchor::BottomRight
            ));
            assert!(
                named("middle")
                    .unwrap_err()
                    .is_instance_of::<pyo3::exceptions::PyValueError>(py)
            );
            let number = 3_i32.into_pyobject(py).unwrap().extract::<PyAnchor>();
            assert!(
                number
                    .unwrap_err()
                    .is_instance_of::<pyo3::exceptions::PyTypeError>(py)
            );

            let scene = module.getattr("Scene")?.call0()?;
            let circle = scene.getattr("geometry")?.call_method1("circle", (1.0,))?;
            let text = scene.call_method1("text", ("label",))?;
            let top_left = [("anchor", "top_left")].into_py_dict(py)?;
            circle.call_method("move_to", (2.0, 1.0), Some(&top_left))?;
            text.call_method("move_to", (2.0, 1.0), Some(&top_left))?;
            let other = scene.getattr("geometry")?.call_method1("circle", (0.5,))?;
            other.call_method1("align_to", (&circle, "left"))?;

            let frame = scene
                .getattr("camera")?
                .getattr("animate")?
                .call_method1("frame_to", (&circle,))?;
            let frame = frame.extract::<PyRef<'_, crate::pydrawable::PyCanvasAnim>>()?;
            assert!(matches!(
                frame.inner.inner.anim_type,
                gaanim_api::anim::AnimationType::CameraFrameMany { margins, .. }
                    if margins == [DEFAULT_FRAME_MARGIN; 4]
            ));
            Ok(())
        })
        .unwrap();
    }

    #[test]
    fn image_quality_accepts_the_public_values_and_rejects_unknown_ones() {
        use gaanim_core::peniko::ImageQuality;

        assert_eq!(image_quality("low").unwrap(), ImageQuality::Low);
        assert_eq!(image_quality("medium").unwrap(), ImageQuality::Medium);
        assert_eq!(image_quality("high").unwrap(), ImageQuality::High);
        assert!(image_quality("bicubic").is_err());
    }

    #[test]
    fn manifest_assets_dir_defaults_like_the_cli() {
        assert_eq!(
            manifest_assets_dir("kind = \"video\"\nentry = \"main.py\"\n").unwrap(),
            "assets"
        );
        assert_eq!(
            manifest_assets_dir("assets_dir = \"media\"  # comment\n").unwrap(),
            "media"
        );
        assert_eq!(manifest_assets_dir("assets_dir='img'").unwrap(), "img");
        assert_eq!(
            manifest_assets_dir("kind = \"video\"\n[tool]\nassets_dir = \"other\"\n").unwrap(),
            "assets"
        );
        assert!(manifest_assets_dir("assets_dir = media\n").is_err());
        assert!(manifest_assets_dir("assets_dir = \"media\n").is_err());
    }

    /// A fresh folder under the system temporary directory.
    fn scratch_dir(name: &str) -> PathBuf {
        let directory =
            std::env::temp_dir().join(format!("gaanim-manifest-{name}-{}", std::process::id()));
        let _ = std::fs::remove_dir_all(&directory);
        std::fs::create_dir_all(&directory).unwrap();
        directory
    }

    #[test]
    fn manifest_search_walks_up_from_a_nested_module() {
        let project = scratch_dir("nested");
        let chapter = project.join("capitulo4").join("partes");
        std::fs::create_dir_all(&chapter).unwrap();
        std::fs::write(project.join("gaanim.toml"), "kind = \"video\"\n").unwrap();

        assert_eq!(
            find_manifest_upward(&chapter),
            Some(project.join("gaanim.toml"))
        );
        // The nearest manifest wins, as in a project nested in another.
        std::fs::write(chapter.join("gaanim.toml"), "kind = \"slides\"\n").unwrap();
        assert_eq!(
            find_manifest_upward(&chapter),
            Some(chapter.join("gaanim.toml"))
        );
        std::fs::remove_dir_all(project).unwrap();
    }

    #[test]
    fn narration_lives_in_the_projects_asset_folder() {
        let project = scratch_dir("narration-root");
        let source = project.join("src");
        std::fs::create_dir_all(&source).unwrap();
        std::fs::write(project.join("gaanim.toml"), "assets_dir = \"media\"\n").unwrap();
        assert_eq!(narration_root(&source), project.join("media"));
        // An older project keeps narration/ beside its script.
        std::fs::create_dir_all(source.join("narration")).unwrap();
        assert_eq!(narration_root(&source), source);
        // Once the asset folder has one, it wins.
        std::fs::create_dir_all(project.join("media").join("narration")).unwrap();
        assert_eq!(narration_root(&source), project.join("media"));
        std::fs::remove_dir_all(project).unwrap();
    }

    #[pyfunction]
    fn caller_default_manifest(py: Python<'_>) -> PyResult<String> {
        Ok(default_project_manifest(py)?.to_string_lossy().into_owned())
    }

    /// Run `caller_default_manifest` from a module whose file is `filename`.
    fn manifest_seen_from(py: Python<'_>, filename: &std::path::Path) -> PyResult<String> {
        let module = PyModule::new(py, "manifest_path_test")?;
        module.add_function(pyo3::wrap_pyfunction!(caller_default_manifest, &module)?)?;
        py.import("sys")?
            .getattr("modules")?
            .set_item("manifest_path_test", &module)?;
        let source = std::ffi::CString::new(
            "from manifest_path_test import caller_default_manifest\nresult = caller_default_manifest()\n",
        )?;
        let filename = std::ffi::CString::new(filename.to_string_lossy().into_owned())?;
        let module_name = std::ffi::CString::new("project_module")?;
        let script = PyModule::from_code(py, &source, &filename, &module_name)?;
        script.getattr("result")?.extract::<String>()
    }

    #[test]
    fn default_manifest_is_the_project_one_for_a_module_in_a_package() {
        let project = scratch_dir("caller");
        let package = project.join("capitulo4");
        std::fs::create_dir_all(&package).unwrap();
        std::fs::write(project.join("gaanim.toml"), "kind = \"video\"\n").unwrap();
        Python::initialize();
        Python::attach(|py| -> PyResult<()> {
            assert_eq!(
                manifest_seen_from(py, &project.join("main.py"))?,
                project.join("gaanim.toml").to_string_lossy()
            );
            assert_eq!(
                manifest_seen_from(py, &package.join("estilo.py"))?,
                project.join("gaanim.toml").to_string_lossy()
            );
            std::fs::remove_file(project.join("gaanim.toml"))?;
            let error = manifest_seen_from(py, &package.join("estilo.py")).unwrap_err();
            assert!(
                error.to_string().contains("or any parent folder"),
                "{error}"
            );
            Ok(())
        })
        .unwrap();
        std::fs::remove_dir_all(project).unwrap();
    }
}
