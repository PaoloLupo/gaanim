//! Thin PyDrawable wrapper over gaanim_api DrawableHandle.

use pyo3::exceptions::{PyKeyError, PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::PyTuple;

use crate::brush::PyPaint;
use crate::color::PyColor;
use crate::easing::PyEasing;
use crate::py3d::PyMaterial3D;
use crate::pylayout::{PyAnchor, PyDirection, PyLayoutExpression, expression_for};
use crate::pystyle::PyStrokeStyle;
use crate::updater::PyUpdater;
use crate::visualization::extract_scalar_source_for_drawable;
use gaanim_animation::{PropertyChannel, PropertySources, ScalarSource};
use gaanim_api::anim::Appearance;

/// Parse the `align` of `stroke(...)`: `inside`, `center`, or `outside`.
pub(crate) fn parse_stroke_align(value: &str) -> PyResult<gaanim_api::canvas::StrokeAlign> {
    use gaanim_api::canvas::StrokeAlign;
    match value {
        "inside" => Ok(StrokeAlign::Inside),
        "center" => Ok(StrokeAlign::Center),
        "outside" => Ok(StrokeAlign::Outside),
        other => Err(PyValueError::new_err(format!(
            "stroke align must be 'inside', 'center', or 'outside', got {other:?}"
        ))),
    }
}

/// Public names of `Drawable.blend(...)`, in documentation order.
pub(crate) const BLEND_MODE_NAMES: [&str; 17] = [
    "normal",
    "multiply",
    "screen",
    "overlay",
    "darken",
    "lighten",
    "color_dodge",
    "color_burn",
    "hard_light",
    "soft_light",
    "difference",
    "exclusion",
    "hue",
    "saturation",
    "color",
    "luminosity",
    "add",
];

/// Parse the mode of `blend(...)`. `"normal"` is an explicit plain mode, so
/// a member restyled with it keeps painting plainly inside a blended group.
/// The echo of `count` copies, or none for a count of 0.
pub(crate) fn echo_spec(
    count: u32,
    delay: f64,
    decay: f64,
    hold: bool,
    start: Option<f64>,
    end: Option<f64>,
) -> PyResult<Option<gaanim_api::canvas::EchoSpec>> {
    if count == 0 {
        return Ok(None);
    }
    gaanim_api::canvas::EchoSpec::new(count, delay, decay)
        .and_then(|spec| spec.with_hold(hold).with_window(start, end))
        .map(Some)
        .map_err(PyValueError::new_err)
}

pub(crate) fn parse_blend_mode(value: &str) -> PyResult<Option<gaanim_core::peniko::BlendMode>> {
    use gaanim_core::peniko::{BlendMode, Compose, Mix};
    let mix = match value {
        "normal" => Mix::Normal,
        "add" => return Ok(Some(BlendMode::new(Mix::Normal, Compose::Plus))),
        "multiply" => Mix::Multiply,
        "screen" => Mix::Screen,
        "overlay" => Mix::Overlay,
        "darken" => Mix::Darken,
        "lighten" => Mix::Lighten,
        "color_dodge" => Mix::ColorDodge,
        "color_burn" => Mix::ColorBurn,
        "hard_light" => Mix::HardLight,
        "soft_light" => Mix::SoftLight,
        "difference" => Mix::Difference,
        "exclusion" => Mix::Exclusion,
        "hue" => Mix::Hue,
        "saturation" => Mix::Saturation,
        "color" => Mix::Color,
        "luminosity" => Mix::Luminosity,
        other => {
            return Err(PyValueError::new_err(format!(
                "unknown blend mode {other:?}; expected one of {}",
                BLEND_MODE_NAMES.join(", ")
            )));
        }
    };
    Ok(Some(mix.into()))
}

/// The grid options of `deform`: `samples` points along the longest side or
/// along each of x, y and z, and a `region` given as two corners.
fn deform_options(
    samples: Option<&Bound<'_, PyAny>>,
    region: Option<((f64, f64, f64), (f64, f64, f64))>,
) -> PyResult<(
    Option<gaanim_api::canvas::DeformSamples>,
    Option<gaanim_math::Bounds3D>,
)> {
    let samples = match samples {
        None => None,
        Some(value) => Some(if let Ok(longest) = value.extract::<usize>() {
            gaanim_api::canvas::DeformSamples::Longest(longest)
        } else {
            let (x, y, z) = value.extract::<(usize, usize, usize)>().map_err(|_| {
                PyTypeError::new_err("samples must be a count or three counts (x, y, z)")
            })?;
            gaanim_api::canvas::DeformSamples::Counts([x, y, z])
        }),
    };
    let region = region.map(|(low, high)| {
        gaanim_math::Bounds3D::new(
            gaanim_core::glam::DVec3::new(low.0, low.1, low.2),
            gaanim_core::glam::DVec3::new(high.0, high.1, high.2),
        )
    });
    Ok((samples, region))
}

/// `field` sampled at the points of `grid`: one displacement per point,
/// from `field(x, y, z) -> (dx, dy, dz)`, or `field(x, y) -> (dx, dy)` in
/// the plane; `None` for no field.
fn sampled_field(
    py: Python<'_>,
    field: &Bound<'_, PyAny>,
    grid: &gaanim_api::canvas::DeformGrid,
) -> PyResult<Option<Vec<gaanim_core::glam::DVec3>>> {
    use gaanim_core::glam::DVec3;
    if field.is_none() {
        return Ok(None);
    }
    if !field.is_callable() {
        return Err(PyTypeError::new_err(
            "field must be a callable (x, y, z) -> (dx, dy, dz) or (x, y) -> (dx, dy), or None",
        ));
    }
    // A field of two arguments is a field of the plane.
    let planar = py
        .import("inspect")?
        .call_method1("signature", (field,))
        .and_then(|signature| signature.getattr("parameters"))
        .and_then(|parameters| parameters.len())
        .is_ok_and(|count| count == 2);
    let mut values = Vec::with_capacity(grid.len());
    for point in grid.points() {
        let result = if planar {
            field.call1((point.x, point.y))?
        } else {
            field.call1((point.x, point.y, point.z))?
        };
        let components: Vec<f64> = result.extract().map_err(|_| {
            PyTypeError::new_err(
                "a field returns a displacement: (dx, dy, dz), or (dx, dy) in the plane",
            )
        })?;
        let value = match (planar, components.as_slice()) {
            (true, [dx, dy]) => DVec3::new(*dx, *dy, 0.0),
            (_, [dx, dy, dz]) => DVec3::new(*dx, *dy, *dz),
            _ => {
                return Err(PyValueError::new_err(
                    "a field returns (dx, dy, dz), or (dx, dy) when it takes (x, y)",
                ));
            }
        };
        if !value.is_finite() {
            return Err(PyValueError::new_err(format!(
                "the field is not finite at {:?}",
                point.to_array()
            )));
        }
        values.push(value);
    }
    Ok(Some(values))
}

fn scalar_for_anim(value: &Bound<'_, PyAny>, anim: &PyCanvasAnim) -> PyResult<ScalarSource> {
    let drawable = anim.inner.property_drawable().ok_or_else(|| {
        PyTypeError::new_err("reactive sources require a Drawable animation proxy")
    })?;
    extract_scalar_source_for_drawable(value.clone(), &drawable)
}

fn binding_result(drawable: &PyDrawable, sources: PropertySources) -> PyResult<PyDrawable> {
    drawable
        .0
        .clone()
        .bind_property(sources)
        .map(PyDrawable)
        .map_err(PyValueError::new_err)
}

fn source_anim(anim: &PyCanvasAnim, sources: PropertySources) -> PyResult<PyCanvasAnim> {
    anim.inner
        .clone()
        .property_source(sources)
        .map(|inner| PyCanvasAnim { inner })
        .map_err(PyValueError::new_err)
}

fn free_channel(
    drawable: &gaanim_api::canvas::DrawableHandle,
    channel: PropertyChannel,
) -> PyResult<()> {
    if drawable.property_is_bound(channel) {
        Err(PyValueError::new_err(format!(
            "{} is reactively bound; animate its Parameter or assign a fixed value first",
            channel.name()
        )))
    } else {
        Ok(())
    }
}

pub(crate) fn parse_sampled_property(value: &str) -> PyResult<gaanim_animation::SampledProperty> {
    match value {
        "x" => Ok(gaanim_animation::SampledProperty::TranslateX),
        "y" => Ok(gaanim_animation::SampledProperty::TranslateY),
        "z" => Ok(gaanim_animation::SampledProperty::TranslateZ),
        "rotation" => Ok(gaanim_animation::SampledProperty::RotateZ),
        "scale" => Ok(gaanim_animation::SampledProperty::UniformScale),
        "opacity" => Ok(gaanim_animation::SampledProperty::Opacity),
        "signal" => Ok(gaanim_animation::SampledProperty::Signal),
        _ => Err(PyValueError::new_err(
            "property must be one of 'x', 'y', 'xy', 'z', 'rotation', 'orientation', 'scale', \
             'opacity', 'signal', 'fill'",
        )),
    }
}

pub(crate) fn parse_sampled_interpolation(
    value: &str,
) -> PyResult<gaanim_animation::SampledInterpolation> {
    match value {
        "linear" => Ok(gaanim_animation::SampledInterpolation::Linear),
        "step" => Ok(gaanim_animation::SampledInterpolation::Step),
        _ => Err(PyValueError::new_err(
            "interpolation must be 'linear' or 'step'",
        )),
    }
}

#[pyclass(name = "AnchorPoint", module = "gaanim_core", frozen)]
#[derive(Clone, Copy, Debug)]
pub struct PyAnchorPoint(pub gaanim_api::canvas::AnchorPoint);
copy_from_py_object!(PyAnchorPoint);

#[pyclass(name = "Anim", module = "gaanim_core", subclass, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyCanvasAnim {
    pub inner: gaanim_api::canvas::Anim,
}

impl PyCanvasAnim {
    pub(crate) fn require_native_animation(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        if matches!(
            self.inner.inner.anim_type,
            gaanim_api::anim::AnimationType::CustomProperties(_)
                | gaanim_api::anim::AnimationType::Motion(_)
                | gaanim_api::anim::AnimationType::SignalKeyframes(_)
        ) {
            Err(PyValueError::new_err(
                "custom(), keyframes(), throw() and inertia() cannot be combined with property setters or native effects in one Anim; combine separate animations with parallel()",
            ))
        } else {
            Ok(())
        }
    }

    /// Repetition only retimes a clip: keyframes, throws and glides repeat
    /// like native animations; custom callbacks do not.
    fn require_repeatable(&self) -> PyResult<()> {
        if matches!(
            self.inner.inner.anim_type,
            gaanim_api::anim::AnimationType::CustomProperties(_)
        ) {
            Err(PyValueError::new_err(
                "custom() cannot be combined with property setters or native effects in one Anim; combine separate animations with parallel()",
            ))
        } else {
            Ok(())
        }
    }

    pub(crate) fn appearance(&self, name: &str, style: Appearance, exit: bool) -> PyResult<Self> {
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(format!(
                "{name}() requires a Drawable animation proxy"
            )));
        }
        self.require_effect_slot(name)?;
        if !matches!(
            style,
            Appearance::Blur(_)
                | Appearance::Glitch { .. }
                | Appearance::Pixelate(_)
                | Appearance::Dissolve { .. }
                | Appearance::Flicker { .. }
                | Appearance::Shatter { .. }
                | Appearance::Assemble { .. }
                | Appearance::Dust { .. }
                | Appearance::Sparkle { .. }
        ) && !style.uses_clip()
        {
            self.require_transformable()?;
        }
        Ok(Self {
            inner: self.inner.clone().appearance(style, exit),
        })
    }

    fn strips(&self, name: &str, axis: &str, bands: Option<i64>, exit: bool) -> PyResult<Self> {
        let vertical = match axis {
            "x" => false,
            "y" => true,
            _ => return Err(PyValueError::new_err("axis must be x or y")),
        };
        let style = match bands {
            None => Appearance::Split { vertical },
            Some(bands @ 2..=128) => Appearance::Blinds {
                vertical,
                bands: bands as u8,
            },
            Some(_) => return Err(PyValueError::new_err("bands must be between 2 and 128")),
        };
        self.appearance(name, style, exit)
    }

    fn digital_preset(&self, name: &str, style: Appearance, exit: bool) -> PyResult<Self> {
        match style {
            Appearance::Glitch { intensity, .. } if !(0.0..=1.0).contains(&intensity) => {
                return Err(PyValueError::new_err("intensity must be between 0 and 1"));
            }
            Appearance::Pixelate(size) | Appearance::Dissolve { grain: size, .. }
                if !(1.0..=1080.0).contains(&size) =>
            {
                return Err(PyValueError::new_err(
                    "cell size must be between 1 and 1080",
                ));
            }
            Appearance::Shatter {
                columns,
                rows,
                spread,
                ..
            }
            | Appearance::Assemble {
                columns,
                rows,
                spread,
                ..
            } => {
                if !(1..=64).contains(&(u16::from(columns) * u16::from(rows))) {
                    return Err(PyValueError::new_err("expected 1 to 64 grid cells"));
                }
                if !spread.is_finite() || spread < 0.0 {
                    return Err(PyValueError::new_err(
                        "spread must be finite and non-negative",
                    ));
                }
            }
            Appearance::Sparkle { size, .. } if !size.is_finite() || size <= 0.0 => {
                return Err(PyValueError::new_err("size must be finite and positive"));
            }
            Appearance::Flicker { flashes, .. } if !(1..=32).contains(&flashes) => {
                return Err(PyValueError::new_err("flashes must be between 1 and 32"));
            }
            _ => {}
        }
        self.appearance(name, style, exit)
    }

    fn dust_preset(
        &self,
        direction: Option<PyDirection>,
        distance: f64,
        grain: f64,
        seed: u32,
        exit: bool,
    ) -> PyResult<Self> {
        use gaanim_layout::Direction;
        if !grain.is_finite() || grain <= 0.0 {
            return Err(PyValueError::new_err("grain must be finite and positive"));
        }
        let side = direction.unwrap_or(PyDirection(if exit {
            Direction::Right
        } else {
            Direction::Left
        }));
        self.directional(
            if exit { "dust_out" } else { "dust_in" },
            &side,
            distance,
            |offset| Appearance::Dust {
                offset,
                grain,
                seed,
            },
            exit,
        )
    }

    fn box_pivot(pivot: Option<PyDirection>) -> PyResult<gaanim_core::glam::DVec3> {
        let Some(direction) = pivot else {
            return Ok(gaanim_core::glam::DVec3::ZERO);
        };
        let vector = direction.0.to_vector();
        if !vector.is_finite() || vector.truncate().length_squared() == 0.0 {
            return Err(PyValueError::new_err("pivot must be a non-zero direction"));
        }
        Ok(vector)
    }

    fn flip_preset(
        &self,
        axis: &str,
        perspective: f64,
        pivot: Option<PyDirection>,
        exit: bool,
    ) -> PyResult<Self> {
        let around_y = match axis {
            "x" => false,
            "y" => true,
            _ => return Err(PyValueError::new_err("axis must be x or y")),
        };
        if !perspective.is_finite() || perspective.abs() >= 1.0 {
            return Err(PyValueError::new_err(
                "perspective must be strictly between -1 and 1",
            ));
        }
        self.appearance(
            if exit { "flip_out" } else { "flip_in" },
            Appearance::Flip {
                around_y,
                perspective,
                pivot: Self::box_pivot(pivot)?,
            },
            exit,
        )
    }

    fn elastic_preset(
        &self,
        amplitude: f64,
        period: f64,
        pivot: Option<PyDirection>,
        exit: bool,
    ) -> PyResult<Self> {
        if !amplitude.is_finite() || amplitude < 1.0 || !period.is_finite() || period <= 0.0 {
            return Err(PyValueError::new_err(
                "elastic requires finite amplitude >= 1 and period > 0",
            ));
        }
        self.appearance(
            if exit { "elastic_out" } else { "elastic_in" },
            Appearance::Elastic {
                amplitude,
                period,
                pivot: Self::box_pivot(pivot)?,
            },
            exit,
        )
    }

    fn roll_preset(
        &self,
        direction: Option<PyDirection>,
        distance: f64,
        angle: f64,
        exit: bool,
    ) -> PyResult<Self> {
        use gaanim_layout::Direction;
        if !angle.is_finite() {
            return Err(PyValueError::new_err("angle must be finite"));
        }
        let side = direction.unwrap_or(PyDirection(if exit {
            Direction::Right
        } else {
            Direction::Left
        }));
        self.directional(
            if exit { "roll_out" } else { "roll_in" },
            &side,
            distance,
            |offset| Appearance::Roll { offset, angle },
            exit,
        )
    }

    fn swing_preset(&self, pivot: Option<PyDirection>, angle: f64, exit: bool) -> PyResult<Self> {
        if !angle.is_finite() {
            return Err(PyValueError::new_err("angle must be finite"));
        }
        let pivot = Self::box_pivot(Some(
            pivot.unwrap_or(PyDirection(gaanim_layout::Direction::Up)),
        ))?;
        self.appearance(
            if exit { "swing_out" } else { "swing_in" },
            Appearance::Swing { pivot, angle },
            exit,
        )
    }

    fn directional(
        &self,
        name: &str,
        direction: &PyDirection,
        distance: f64,
        build: impl FnOnce(gaanim_core::glam::DVec3) -> Appearance,
        exit: bool,
    ) -> PyResult<Self> {
        let vector = direction.0.to_vector().truncate().normalize_or_zero();
        if vector == gaanim_core::glam::DVec2::ZERO || !distance.is_finite() || distance < 0.0 {
            return Err(PyValueError::new_err(
                "expected a non-zero direction and a finite non-negative distance",
            ));
        }
        self.appearance(name, build((vector * distance).extend(0.0)), exit)
    }

    /// An effect replaces the proxy's animation, so it needs a proxy without
    /// property targets or an earlier effect; the builder asserts the same.
    fn require_effect_slot(&self, effect: &str) -> PyResult<()> {
        if self.inner.inner.anim_type.is_empty_properties() {
            Ok(())
        } else {
            Err(PyValueError::new_err(format!(
                "{effect}() cannot be combined with property targets or another effect in one Anim; combine separate animations with parallel()"
            )))
        }
    }

    /// Property targets extend a compound property animation, so they cannot
    /// follow an effect; the builder asserts the same.
    fn require_property_slot(&self, setter: &str) -> PyResult<()> {
        use gaanim_api::anim::AnimationType;
        if matches!(
            self.inner.inner.anim_type,
            AnimationType::Properties(_) | AnimationType::TextSelectionProperties { .. }
        ) {
            Ok(())
        } else {
            Err(PyValueError::new_err(format!(
                "{setter}() cannot follow an effect in one Anim; combine separate animations with parallel()"
            )))
        }
    }

    /// Emphasis effects that exist only for `text[...]` selections.
    fn require_drawable_effect(&self, name: &str) -> PyResult<()> {
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(format!(
                "{name}() requires a Drawable animation proxy"
            )));
        }
        self.require_property_slot(name)
    }

    pub(crate) fn require_selection_effect_slot(&self, effect: &str) -> PyResult<()> {
        use gaanim_api::anim::AnimationType;
        if !matches!(
            self.inner.inner.anim_type,
            AnimationType::TextSelectionProperties { .. } | AnimationType::TextSelection { .. }
        ) {
            return Err(PyTypeError::new_err(format!(
                "{effect}() is only available on text selections, e.g. text[\"part\"].animate.{effect}()"
            )));
        }
        self.require_effect_slot(effect)
    }
}

/// Validates the Python arguments of `marker()` into a native marker style.
pub(crate) fn text_marker_style(
    color: Option<PyColor>,
    skew: f64,
    blend: &str,
    opacity: f32,
    padding: Option<f64>,
) -> PyResult<gaanim_api::anim::TextMarkerStyle> {
    use gaanim_api::anim::{MarkerBlend, TextMarkerStyle};
    if !skew.is_finite() {
        return Err(PyValueError::new_err("marker() skew must be finite"));
    }
    if !opacity.is_finite() || !(0.0..=1.0).contains(&opacity) {
        return Err(PyValueError::new_err(
            "marker() opacity must be between 0 and 1",
        ));
    }
    if padding.is_some_and(|padding| !padding.is_finite() || padding < 0.0) {
        return Err(PyValueError::new_err(
            "marker() padding must be finite and non-negative",
        ));
    }
    let Some(blend) = MarkerBlend::parse(blend) else {
        return Err(PyValueError::new_err(format!(
            "unknown marker blend {blend:?}; expected \"normal\" or \"multiply\""
        )));
    };
    let mut style = TextMarkerStyle::default();
    if let Some(color) = color {
        style.color = color.0;
    }
    style.skew = skew;
    style.opacity = opacity;
    style.padding = padding;
    style.blend = blend;
    Ok(style)
}

/// The directions a drawing's x and y axes take on a model plane: `"xy"`,
/// `"xz"`, `"yz"` or a pair of directions `(u, v)`.
fn model_plane(
    plane: &Bound<'_, PyAny>,
) -> PyResult<(gaanim_core::glam::DVec3, gaanim_core::glam::DVec3)> {
    use gaanim_core::glam::DVec3;
    let (u, v) = if let Ok(name) = plane.extract::<String>() {
        match name.as_str() {
            "xy" => (DVec3::X, DVec3::Y),
            "xz" => (DVec3::X, DVec3::Z),
            "yz" => (DVec3::Y, DVec3::Z),
            _ => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "plane must be 'xy', 'xz', 'yz' or two directions (u, v)",
                ));
            }
        }
    } else {
        let (u, v) = plane
            .extract::<((f64, f64, f64), (f64, f64, f64))>()
            .map_err(|_| {
                pyo3::exceptions::PyTypeError::new_err(
                    "plane must be 'xy', 'xz', 'yz' or two directions (u, v)",
                )
            })?;
        (DVec3::new(u.0, u.1, u.2), DVec3::new(v.0, v.1, v.2))
    };
    Ok((u, v))
}

#[pymethods]
impl PyCanvasAnim {
    #[pyo3(signature = (x, y, width, height, *, normalized=false))]
    fn crop(&self, x: f64, y: f64, width: f64, height: f64, normalized: bool) -> PyResult<Self> {
        self.require_native_animation()?;
        self.require_property_slot("crop")?;
        self.inner
            .clone()
            .crop(x, y, width, height, normalized)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    /// Evaluate a pure callback at exact eased progress during playback and seek.
    #[pyo3(signature = (callback, *, channels))]
    fn custom(&self, callback: Py<PyAny>, channels: Vec<String>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let animation = crate::custom::animation(callback, channels)?;
        self.inner
            .clone()
            .custom(animation)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    /// Transforms animate freely, box children included: their layout gives
    /// them a place to rest, and a reflow keeps their offset from it. Only
    /// live derived geometry, which rewrites the transform every frame,
    /// refuses them.
    pub(crate) fn require_transformable(&self) -> PyResult<()> {
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        crate::custom::ensure_authoring_allowed()?;
        if self.inner.property_transform_is_live_derived() {
            Err(PyValueError::new_err(
                "live derived geometry owns this drawable's transform",
            ))
        } else {
            Ok(())
        }
    }

    fn fill_level(&self, level: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if !level.is_finite() || !(0.0..=1.0).contains(&level) {
            return Err(PyValueError::new_err(
                "fill level must be finite and between zero and one",
            ));
        }
        self.require_property_slot("fill_level")?;
        self.inner
            .clone()
            .try_fill_level(level)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }
    fn fill(&self, color: PyPaint) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_property_slot("fill")?;
        self.inner
            .clone()
            .try_fill_paint(color.0)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    fn stroke(&self, color: PyPaint, width: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        if self.inner.property_target_is_primitive_3d() {
            return Err(PyTypeError::new_err(
                "stroke() is only available for vector drawables; animate fill() or material() on Primitive3D",
            ));
        }
        self.require_property_slot("stroke")?;
        self.inner
            .clone()
            .try_stroke_paint(color.0, width)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    fn material(&self, material: PyMaterial3D) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        if !self.inner.property_target_is_primitive_3d() {
            return Err(PyTypeError::new_err(
                "material() is only available for native Primitive3D drawables",
            ));
        }
        self.require_property_slot("material")?;
        Ok(Self {
            inner: self.inner.clone().material(material.0),
        })
    }

    fn opacity(&self, value: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_property_slot("opacity")?;
        if let Ok(value) = value.extract::<f32>() {
            return Ok(Self {
                inner: self.inner.clone().opacity(value),
            });
        }
        source_anim(
            self,
            PropertySources::Opacity(scalar_for_anim(value, self)?),
        )
    }

    #[pyo3(signature = (color=None, radius=0.16, intensity=1.0))]
    fn glow(&self, color: Option<PyColor>, radius: f64, intensity: f32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("glow")?;
        if !radius.is_finite() || radius <= 0.0 {
            return Err(PyValueError::new_err("radius must be finite and positive"));
        }
        if !intensity.is_finite() || intensity < 0.0 {
            return Err(PyValueError::new_err(
                "intensity must be finite and non-negative",
            ));
        }
        let glow = color.map(|color| gaanim_api::canvas::Glow {
            color: color.0,
            radius,
            intensity,
        });
        Ok(Self {
            inner: self.inner.clone().glow(glow),
        })
    }

    /// Emit `count` particles from a particle emitter at the start of this animation.
    fn burst(&self, count: u32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("burst")?;
        self.require_effect_slot("burst")?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .burst(count)
                .map_err(PyValueError::new_err)?,
        })
    }

    fn count(&self, count: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("count")?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .count(count)
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (points, *, path="linear", about=None))]
    fn points(
        &self,
        points: Vec<(f64, f64)>,
        path: &str,
        about: Option<(f64, f64)>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("points")?;
        let path = match (path, about) {
            ("linear", None) => gaanim_api::canvas::VertexPath::Linear,
            ("linear", Some(_)) => {
                return Err(PyValueError::new_err("about requires path='rigid'"));
            }
            ("rigid", about) => gaanim_api::canvas::VertexPath::Rigid {
                about: about.map(gaanim_core::kurbo::Point::from),
            },
            (other, _) => {
                return Err(PyValueError::new_err(format!(
                    "path must be 'linear' or 'rigid', not {other:?}"
                )));
            }
        };
        Ok(Self {
            inner: self
                .inner
                .clone()
                .points_along(points, path)
                .map_err(PyValueError::new_err)?,
        })
    }

    fn dash_offset(&self, offset: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("dash_offset")?;
        if !offset.is_finite() {
            return Err(PyValueError::new_err("dash offset must be finite"));
        }
        Ok(Self {
            inner: self.inner.clone().dash_offset(offset),
        })
    }

    /// Animate the weight of the morph target `name` of a glTF node's
    /// mesh, or of every node of a model that has one by that name.
    fn morph(&self, name: &str, weight: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_property_slot("morph")?;
        self.inner
            .clone()
            .morph(name, weight)
            .map(|inner| Self { inner })
            .map_err(morph_target_error)
    }

    #[pyo3(signature = (sigma=0.04))]
    fn blur(&self, sigma: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("blur")?;
        if !sigma.is_finite() || sigma < 0.0 {
            return Err(PyValueError::new_err(
                "sigma must be finite and non-negative",
            ));
        }
        let blur = (sigma > 0.0).then_some(gaanim_api::canvas::GaussianBlur { sigma });
        Ok(Self {
            inner: self.inner.clone().blur(blur),
        })
    }

    #[pyo3(signature = (color=None, x=0.08, y=-0.08, blur=0.06))]
    fn shadow(&self, color: Option<PyColor>, x: f64, y: f64, blur: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_drawable_effect("shadow")?;
        if !x.is_finite() || !y.is_finite() {
            return Err(PyValueError::new_err("shadow offset must be finite"));
        }
        if !blur.is_finite() || blur < 0.0 {
            return Err(PyValueError::new_err(
                "shadow blur must be finite and non-negative",
            ));
        }
        let shadow = color.map(|color| gaanim_api::canvas::DropShadow {
            color: color.0,
            offset: gaanim_core::glam::DVec2::new(x, y),
            blur_radius: blur,
        });
        Ok(Self {
            inner: self.inner.clone().shadow(shadow),
        })
    }

    fn set(&self, value: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if !value.is_finite() {
            return Err(PyValueError::new_err("parameter values must be finite"));
        }
        self.require_effect_slot("set")?;
        Ok(Self {
            inner: self.inner.clone().set(value),
        })
    }

    fn transform_to(&self, target: &PyDrawable) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("transform_to")?;
        self.inner
            .clone()
            .transform_to(&target.0)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    fn shift_by(&self, dx: f64, dy: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        if self.inner.property_transform_is_live_derived() {
            return Err(PyValueError::new_err(
                "live derived geometry owns this drawable's transform",
            ));
        }
        self.require_property_slot("shift_by")?;
        Ok(Self {
            inner: self.inner.clone().shift_by(dx, dy),
        })
    }

    #[pyo3(signature = (x, y=None, anchor=None))]
    pub(crate) fn move_to(
        &self,
        x: &Bound<'_, PyAny>,
        y: Option<&Bound<'_, PyAny>>,
        anchor: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("move_to")?;
        // A text without an anchor lands where `Text.move_to` puts it: by
        // its baseline, not its visual center.
        let text_default = anchor.is_none() && self.inner.property_target_is_text();
        if let Some(y) = y {
            let sx = scalar_for_anim(x, self)?;
            let sy = scalar_for_anim(y, self)?;
            if let (Some(x), Some(y)) = (sx.constant_value(), sy.constant_value()) {
                return Ok(Self {
                    inner: if text_default {
                        self.inner.clone().move_to_text(x, y)
                    } else if let Some(anchor) = anchor {
                        self.inner.clone().move_to_anchor(x, y, anchor.0)
                    } else {
                        self.inner.clone().move_to(x, y)
                    },
                });
            }
            if text_default {
                return source_anim(
                    self,
                    PropertySources::TextTranslation {
                        values: [sx, sy, 0.0.into()],
                        horizontal: 0.0,
                        center_multiline: true,
                    },
                );
            }
            // A group about an origin follows the point by its origin.
            let anchor =
                (anchor.is_some() || !self.inner.property_target_has_group_origin()).then(|| {
                    let anchor = anchor
                        .map(|anchor| anchor.0)
                        .unwrap_or_default()
                        .to_offset();
                    gaanim_core::glam::DVec3::new(anchor.x, anchor.y, 0.0)
                });
            return source_anim(
                self,
                PropertySources::Translation {
                    values: [sx, sy, 0.0.into()],
                    anchor,
                },
            );
        }
        let inner = match resolve_at_target("move_to", x, None, anchor.is_some())? {
            PyAtTarget::Drawable(reference) => self.inner.clone().move_to_drawable(&reference),
            PyAtTarget::AnchorPoint(point) => self.inner.clone().move_to_anchor_point(point),
            PyAtTarget::Coordinates { x, y } if text_default => {
                Ok(self.inner.clone().move_to_text(x, y))
            }
            PyAtTarget::Coordinates { x, y } => Ok(self.inner.clone().move_to(x, y)),
        }
        .map_err(PyValueError::new_err)?;
        Ok(Self { inner })
    }

    fn shift_by_3d(&self, dx: f64, dy: f64, dz: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        if self.inner.property_transform_is_live_derived() {
            return Err(PyValueError::new_err(
                "live derived geometry owns this drawable's transform",
            ));
        }
        self.require_property_slot("shift_by_3d")?;
        Ok(Self {
            inner: self.inner.clone().shift_by_3d(dx, dy, dz),
        })
    }

    fn move_to_3d(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("move_to_3d")?;
        let values = [
            scalar_for_anim(x, self)?,
            scalar_for_anim(y, self)?,
            scalar_for_anim(z, self)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self {
                inner: self.inner.clone().move_to_3d(x, y, z),
            });
        }
        source_anim(
            self,
            PropertySources::Translation {
                values,
                anchor: None,
            },
        )
    }

    fn scale_by(&self, factor: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("scale_by")?;
        Ok(Self {
            inner: self.inner.clone().scale_by(factor),
        })
    }

    fn scale_to(&self, factor: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("scale_to")?;
        let source = scalar_for_anim(factor, self)?;
        if let Some(value) = source.constant_value() {
            return Ok(Self {
                inner: self.inner.clone().scale_to(value),
            });
        }
        source_anim(
            self,
            PropertySources::Scale([source.clone(), source.clone(), source]),
        )
    }

    fn scale_to_3d(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("scale_to_3d")?;
        let values = [
            scalar_for_anim(x, self)?,
            scalar_for_anim(y, self)?,
            scalar_for_anim(z, self)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self {
                inner: self.inner.clone().scale_to_3d(x, y, z),
            });
        }
        source_anim(self, PropertySources::Scale(values))
    }

    fn scale_by_3d(&self, x: f64, y: f64, z: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("scale_by_3d")?;
        Ok(Self {
            inner: self.inner.clone().scale_by_3d(x, y, z),
        })
    }

    fn rotate_by(&self, radians: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("rotate_by")?;
        Ok(Self {
            inner: self.inner.clone().rotate_by(radians),
        })
    }

    pub(crate) fn rotate_to(&self, radians: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("rotate_to")?;
        let source = scalar_for_anim(radians, self)?;
        if let Some(value) = source.constant_value() {
            return Ok(Self {
                inner: self.inner.clone().rotate_to(value),
            });
        }
        source_anim(
            self,
            PropertySources::Rotation([0.0.into(), 0.0.into(), source]),
        )
    }

    fn skew_to(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("skew_to")?;
        finite_skew(x, y)?;
        Ok(Self {
            inner: self.inner.clone().skew_to(x, y),
        })
    }

    fn matrix_to(&self, matrix: ((f64, f64), (f64, f64))) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate supports only fill and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("matrix_to")?;
        let map = linear_map(matrix)?;
        Ok(Self {
            inner: self.inner.clone().matrix_to(map),
        })
    }

    fn rotate_by_3d(&self, axis: &str, radians: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "TextSelection.animate() supports only fill/color and opacity targets",
            ));
        }
        self.require_transformable()?;
        self.require_property_slot("rotate_by_3d")?;
        self.inner
            .clone()
            .rotate_by_3d(axis, radians)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    fn rotate_to_3d(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("rotate_to_3d")?;
        let values = [
            scalar_for_anim(x, self)?,
            scalar_for_anim(y, self)?,
            scalar_for_anim(z, self)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self {
                inner: self.inner.clone().rotate_to_3d(x, y, z),
            });
        }
        source_anim(self, PropertySources::Rotation(values))
    }

    fn orient_3d(&self, x_axis: (f64, f64, f64), y_axis: (f64, f64, f64)) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_property_slot("orient_3d")?;
        self.inner
            .clone()
            .orient_3d(x_axis.into(), y_axis.into())
            .map(|inner| Self { inner })
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    fn fade_in(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "fade_in() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("fade_in")?;
        Ok(Self {
            inner: self.inner.clone().fade_in(),
        })
    }

    #[pyo3(signature = (direction, distance=0.48))]
    fn fade_in_from(&self, direction: &PyDirection, distance: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "fade_in_from() requires a Drawable animation proxy",
            ));
        }
        self.require_transformable()?;
        if !distance.is_finite() || distance < 0.0 {
            return Err(PyValueError::new_err(
                "distance must be a finite non-negative number",
            ));
        }
        self.require_effect_slot("fade_in_from")?;
        Ok(Self {
            inner: self.inner.clone().fade_in_from(direction.0, distance),
        })
    }

    fn fade_out(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "fade_out() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("fade_out")?;
        Ok(Self {
            inner: self.inner.clone().fade_out(),
        })
    }

    #[pyo3(signature = (*, by="grapheme", order="forward", stagger=None, brush="pen", seed=0))]
    fn write(
        &self,
        by: &str,
        order: &str,
        stagger: Option<f64>,
        brush: &str,
        seed: u64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "write() requires a Drawable animation proxy",
            ));
        }
        if !matches!(by, "grapheme" | "word" | "line" | "part") {
            return Err(PyValueError::new_err(
                "by must be grapheme, word, line, or part",
            ));
        }
        if !matches!(order, "forward" | "reverse" | "center" | "random") {
            return Err(PyValueError::new_err(
                "order must be forward, reverse, center, or random",
            ));
        }
        if let Some(stagger) = stagger
            && (!stagger.is_finite() || stagger < 0.0)
        {
            return Err(PyValueError::new_err(
                "stagger must be finite and non-negative",
            ));
        }
        if !matches!(brush, "pen" | "chalk") {
            return Err(PyValueError::new_err("brush must be pen or chalk"));
        }
        self.require_effect_slot("write")?;
        use gaanim_api::anim::DrawOrder;
        use gaanim_text::prelude::TextRevealUnit;
        let unit = match by {
            "word" => TextRevealUnit::Word,
            "line" => TextRevealUnit::Line,
            "part" => TextRevealUnit::Part,
            _ => TextRevealUnit::Grapheme,
        };
        let order = match order {
            "reverse" => DrawOrder::Reverse,
            "center" => DrawOrder::Center,
            "random" => DrawOrder::Random,
            _ => DrawOrder::Forward,
        };
        let mut inner = self
            .inner
            .clone()
            .write()
            .reveal_unit(unit)
            .draw_order(order)
            .draw_seed(seed);
        if let Some(stagger) = stagger {
            inner = inner.lag_ratio(stagger);
        }
        if brush == "chalk" {
            inner = inner.chalk(seed, 0.01);
        }
        Ok(Self { inner })
    }

    fn create(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "create() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("create")?;
        Ok(Self {
            inner: self.inner.clone().create(),
        })
    }

    fn unwrite(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "unwrite() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("unwrite")?;
        Ok(Self {
            inner: self.inner.clone().unwrite(),
        })
    }

    fn uncreate(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "uncreate() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("uncreate")?;
        Ok(Self {
            inner: self.inner.clone().uncreate(),
        })
    }

    fn grow_from_center(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("grow_from_center")?;
        Ok({
            Self {
                inner: self.inner.clone().grow_from_center(),
            }
        })
    }

    fn grow_from_point(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "grow_from_point() requires a Drawable animation proxy",
            ));
        }
        self.require_transformable()?;
        if !x.is_finite() || !y.is_finite() {
            return Err(PyValueError::new_err(
                "grow_from_point() coordinates must be finite",
            ));
        }
        self.require_effect_slot("grow_from_point")?;
        Ok(Self {
            inner: self.inner.clone().grow_from_point(x, y),
        })
    }

    /// Move the target's shape to a displacement field, or back with
    /// `None`; see `gaanim_core.pyi`.
    #[pyo3(signature = (field, *, samples=None, region=None))]
    fn deform(
        &self,
        py: Python<'_>,
        field: &Bound<'_, PyAny>,
        samples: Option<&Bound<'_, PyAny>>,
        region: Option<((f64, f64, f64), (f64, f64, f64))>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "deform() requires a Drawable animation proxy",
            ));
        }
        let (samples, region) = deform_options(samples, region)?;
        let grid = self
            .inner
            .deform_grid(samples, region)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        let values = sampled_field(py, field, &grid)?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .deform(values)
                .map_err(|error| PyValueError::new_err(error.to_string()))?,
        })
    }

    /// Reveal the target behind a straight edge that sweeps across it.
    #[pyo3(signature = (direction=None))]
    fn wipe(&self, direction: Option<PyDirection>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "wipe() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("wipe")?;
        let direction = direction.map_or(gaanim_layout::Direction::Right, |direction| direction.0);
        Ok(Self {
            inner: self
                .inner
                .clone()
                .wipe(direction)
                .map_err(|error| PyValueError::new_err(error.to_string()))?,
        })
    }

    fn grow_from_edge(&self, direction: &PyDirection) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "grow_from_edge() requires a Drawable animation proxy",
            ));
        }
        self.require_transformable()?;
        self.require_effect_slot("grow_from_edge")?;
        Ok(Self {
            inner: self.inner.clone().grow_from_edge(direction.0),
        })
    }

    fn grow_arrow(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "grow_arrow() requires a Drawable animation proxy",
            ));
        }
        self.require_effect_slot("grow_arrow")?;
        Ok(Self {
            inner: self.inner.clone().grow_arrow(),
        })
    }

    #[pyo3(signature = (direction, distance=0.48))]
    fn fade_out_to(&self, direction: &PyDirection, distance: f64) -> PyResult<Self> {
        self.directional(
            "fade_out_to",
            direction,
            distance,
            Appearance::FadeShift,
            true,
        )
    }
    #[pyo3(signature = (direction, distance=0.48))]
    fn slide_in(&self, direction: &PyDirection, distance: f64) -> PyResult<Self> {
        self.directional("slide_in", direction, distance, Appearance::Slide, false)
    }
    #[pyo3(signature = (direction, distance=0.48))]
    fn slide_out(&self, direction: &PyDirection, distance: f64) -> PyResult<Self> {
        self.directional("slide_out", direction, distance, Appearance::Slide, true)
    }
    fn fly_in(&self, direction: &PyDirection) -> PyResult<Self> {
        self.directional("fly_in", direction, 1.0, Appearance::Fly, false)
    }
    fn fly_out(&self, direction: &PyDirection) -> PyResult<Self> {
        self.directional("fly_out", direction, 1.0, Appearance::Fly, true)
    }
    fn shrink_to_edge(&self, direction: &PyDirection) -> PyResult<Self> {
        self.directional(
            "shrink_to_edge",
            direction,
            1.0,
            Appearance::ShrinkEdge,
            true,
        )
    }
    #[pyo3(signature = (direction=None))]
    fn wipe_in(&self, direction: Option<PyDirection>) -> PyResult<Self> {
        self.directional(
            "wipe_in",
            &direction.unwrap_or(PyDirection(gaanim_layout::Direction::Right)),
            1.0,
            Appearance::Wipe,
            false,
        )
    }
    #[pyo3(signature = (direction=None))]
    fn wipe_out(&self, direction: Option<PyDirection>) -> PyResult<Self> {
        self.directional(
            "wipe_out",
            &direction.unwrap_or(PyDirection(gaanim_layout::Direction::Right)),
            1.0,
            Appearance::Wipe,
            true,
        )
    }
    fn iris_in(&self) -> PyResult<Self> {
        self.appearance("iris_in", Appearance::Iris, false)
    }
    fn iris_out(&self) -> PyResult<Self> {
        self.appearance("iris_out", Appearance::Iris, true)
    }
    #[pyo3(signature = (axis="x"))]
    fn split_in(&self, axis: &str) -> PyResult<Self> {
        self.strips("split_in", axis, None, false)
    }
    #[pyo3(signature = (axis="x"))]
    fn split_out(&self, axis: &str) -> PyResult<Self> {
        self.strips("split_out", axis, None, true)
    }
    #[pyo3(signature = (bands=6, *, axis="y"))]
    fn blinds_in(&self, bands: i64, axis: &str) -> PyResult<Self> {
        self.strips("blinds_in", axis, Some(bands), false)
    }
    #[pyo3(signature = (bands=6, *, axis="y"))]
    fn blinds_out(&self, bands: i64, axis: &str) -> PyResult<Self> {
        self.strips("blinds_out", axis, Some(bands), true)
    }
    fn zoom_in(&self) -> PyResult<Self> {
        self.appearance("zoom_in", Appearance::Zoom, false)
    }
    fn zoom_out(&self) -> PyResult<Self> {
        self.appearance("zoom_out", Appearance::Zoom, true)
    }
    fn pop_in(&self) -> PyResult<Self> {
        self.appearance("pop_in", Appearance::Pop, false)
    }
    fn pop_out(&self) -> PyResult<Self> {
        self.appearance("pop_out", Appearance::Pop, true)
    }
    fn bounce_in(&self) -> PyResult<Self> {
        self.appearance("bounce_in", Appearance::Bounce, false)
    }
    fn bounce_out(&self) -> PyResult<Self> {
        self.appearance("bounce_out", Appearance::Bounce, true)
    }
    #[pyo3(signature = (axis="y", *, perspective=0.35, pivot=None))]
    fn flip_in(&self, axis: &str, perspective: f64, pivot: Option<PyDirection>) -> PyResult<Self> {
        self.flip_preset(axis, perspective, pivot, false)
    }
    #[pyo3(signature = (axis="y", *, perspective=0.35, pivot=None))]
    fn flip_out(&self, axis: &str, perspective: f64, pivot: Option<PyDirection>) -> PyResult<Self> {
        self.flip_preset(axis, perspective, pivot, true)
    }
    #[pyo3(signature = (amplitude=1.0, period=0.3, *, pivot=None))]
    fn elastic_in(
        &self,
        amplitude: f64,
        period: f64,
        pivot: Option<PyDirection>,
    ) -> PyResult<Self> {
        self.elastic_preset(amplitude, period, pivot, false)
    }
    #[pyo3(signature = (amplitude=1.0, period=0.3, *, pivot=None))]
    fn elastic_out(
        &self,
        amplitude: f64,
        period: f64,
        pivot: Option<PyDirection>,
    ) -> PyResult<Self> {
        self.elastic_preset(amplitude, period, pivot, true)
    }
    #[pyo3(signature = (direction=None, distance=2.0, *, angle=-std::f64::consts::PI))]
    fn roll_in(&self, direction: Option<PyDirection>, distance: f64, angle: f64) -> PyResult<Self> {
        self.roll_preset(direction, distance, angle, false)
    }
    #[pyo3(signature = (direction=None, distance=2.0, *, angle=-std::f64::consts::PI))]
    fn roll_out(
        &self,
        direction: Option<PyDirection>,
        distance: f64,
        angle: f64,
    ) -> PyResult<Self> {
        self.roll_preset(direction, distance, angle, true)
    }
    #[pyo3(signature = (pivot=None, *, angle=std::f64::consts::FRAC_PI_3))]
    fn swing_in(&self, pivot: Option<PyDirection>, angle: f64) -> PyResult<Self> {
        self.swing_preset(pivot, angle, false)
    }
    #[pyo3(signature = (pivot=None, *, angle=std::f64::consts::FRAC_PI_3))]
    fn swing_out(&self, pivot: Option<PyDirection>, angle: f64) -> PyResult<Self> {
        self.swing_preset(pivot, angle, true)
    }
    #[pyo3(signature = (intensity=0.8, *, seed=0))]
    fn glitch_in(&self, intensity: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("glitch_in", Appearance::Glitch { intensity, seed }, false)
    }
    #[pyo3(signature = (intensity=0.8, *, seed=0))]
    fn glitch_out(&self, intensity: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("glitch_out", Appearance::Glitch { intensity, seed }, true)
    }
    #[pyo3(signature = (size=180.0))]
    fn pixelate_in(&self, size: f64) -> PyResult<Self> {
        self.digital_preset("pixelate_in", Appearance::Pixelate(size), false)
    }
    #[pyo3(signature = (size=180.0))]
    fn pixelate_out(&self, size: f64) -> PyResult<Self> {
        self.digital_preset("pixelate_out", Appearance::Pixelate(size), true)
    }
    #[pyo3(signature = (grain=48.0, *, seed=0))]
    fn dissolve_in(&self, grain: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("dissolve_in", Appearance::Dissolve { grain, seed }, false)
    }
    #[pyo3(signature = (grain=48.0, *, seed=0))]
    fn dissolve_out(&self, grain: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("dissolve_out", Appearance::Dissolve { grain, seed }, true)
    }
    #[pyo3(signature = (flashes=3, *, seed=0))]
    fn flicker_in(&self, flashes: u8, seed: u32) -> PyResult<Self> {
        self.digital_preset("flicker_in", Appearance::Flicker { flashes, seed }, false)
    }
    #[pyo3(signature = (flashes=3, *, seed=0))]
    fn flicker_out(&self, flashes: u8, seed: u32) -> PyResult<Self> {
        self.digital_preset("flicker_out", Appearance::Flicker { flashes, seed }, true)
    }
    #[pyo3(signature = (columns=5, rows=3, *, spread=1.5, seed=0))]
    fn shatter_in(&self, columns: u8, rows: u8, spread: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset(
            "shatter_in",
            Appearance::Shatter {
                columns,
                rows,
                spread,
                seed,
            },
            false,
        )
    }
    #[pyo3(signature = (columns=5, rows=3, *, spread=1.5, seed=0))]
    fn shatter_out(&self, columns: u8, rows: u8, spread: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset(
            "shatter_out",
            Appearance::Shatter {
                columns,
                rows,
                spread,
                seed,
            },
            true,
        )
    }
    #[pyo3(signature = (columns=6, rows=3, *, spread=1.2, seed=0))]
    fn assemble_in(&self, columns: u8, rows: u8, spread: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset(
            "assemble_in",
            Appearance::Assemble {
                columns,
                rows,
                spread,
                seed,
            },
            false,
        )
    }
    #[pyo3(signature = (columns=6, rows=3, *, spread=1.2, seed=0))]
    fn assemble_out(&self, columns: u8, rows: u8, spread: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset(
            "assemble_out",
            Appearance::Assemble {
                columns,
                rows,
                spread,
                seed,
            },
            true,
        )
    }
    #[pyo3(signature = (direction=None, distance=1.5, *, grain=0.035, seed=0))]
    fn dust_in(
        &self,
        direction: Option<PyDirection>,
        distance: f64,
        grain: f64,
        seed: u32,
    ) -> PyResult<Self> {
        self.dust_preset(direction, distance, grain, seed, false)
    }
    #[pyo3(signature = (direction=None, distance=1.5, *, grain=0.035, seed=0))]
    fn dust_out(
        &self,
        direction: Option<PyDirection>,
        distance: f64,
        grain: f64,
        seed: u32,
    ) -> PyResult<Self> {
        self.dust_preset(direction, distance, grain, seed, true)
    }
    #[pyo3(signature = (size=0.18, *, seed=0))]
    fn sparkle_in(&self, size: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("sparkle_in", Appearance::Sparkle { size, seed }, false)
    }
    #[pyo3(signature = (size=0.18, *, seed=0))]
    fn sparkle_out(&self, size: f64, seed: u32) -> PyResult<Self> {
        self.digital_preset("sparkle_out", Appearance::Sparkle { size, seed }, true)
    }
    fn spin_in(&self) -> PyResult<Self> {
        self.appearance("spin_in", Appearance::Spin, false)
    }
    fn spin_out(&self) -> PyResult<Self> {
        self.appearance("spin_out", Appearance::Spin, true)
    }
    fn shrink_to_point(&self, x: f64, y: f64) -> PyResult<Self> {
        if !x.is_finite() || !y.is_finite() {
            return Err(PyValueError::new_err(
                "the point coordinates must be finite",
            ));
        }
        self.appearance(
            "shrink_to_point",
            Appearance::ShrinkPoint(gaanim_core::glam::DVec3::new(x, y, 0.0)),
            true,
        )
    }

    fn shrink_to_center(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("shrink_to_center")?;
        Ok({
            Self {
                inner: self.inner.clone().shrink_to_center(),
            }
        })
    }

    fn spin_in_from_nothing(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        self.require_effect_slot("spin_in_from_nothing")?;
        Ok(Self {
            inner: self.inner.clone().spin_in_from_nothing(),
        })
    }

    fn draw_border_then_fill(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("draw_border_then_fill")?;
        Ok({
            Self {
                inner: self.inner.clone().draw_border_then_fill(),
            }
        })
    }

    #[pyo3(signature = (*, color=None, width=None, padding=None, corner_radius=0.08))]
    fn circumscribe(
        &self,
        color: Option<PyColor>,
        width: Option<f64>,
        padding: Option<Bound<'_, PyAny>>,
        corner_radius: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("circumscribe")?;
        let padding = crate::pycanvas::surrounding_padding(padding)?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .circumscribe(color.map(|color| color.0), width, padding, corner_radius)
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (*, color=None, width=None, lines=12, length=0.3, gap=0.15))]
    fn flash(
        &self,
        color: Option<PyColor>,
        width: Option<f64>,
        lines: u32,
        length: f64,
        gap: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("flash")?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .flash(color.map(|color| color.0), width, lines, length, gap)
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (*, time_width=0.2))]
    fn show_passing_flash(&self, time_width: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if !time_width.is_finite() || time_width <= 0.0 || time_width > 1.0 {
            return Err(PyValueError::new_err(
                "time_width must be finite and in (0, 1]",
            ));
        }
        self.require_effect_slot("show_passing_flash")?;
        Ok(Self {
            inner: self.inner.clone().show_passing_flash(time_width),
        })
    }

    #[pyo3(signature = (target, *, orient=false, rotate_offset=0.0, start=0.0, end=1.0))]
    fn move_along(
        &self,
        target: &PyDrawable,
        orient: bool,
        rotate_offset: f64,
        start: f64,
        end: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_transformable()?;
        if !rotate_offset.is_finite() || !start.is_finite() || !end.is_finite() {
            return Err(PyValueError::new_err(
                "rotate_offset, start and end must be finite",
            ));
        }
        if !((0.0..=1.0).contains(&start) && (0.0..=1.0).contains(&end) && start != end) {
            return Err(PyValueError::new_err(
                "move_along requires start and end in [0, 1] with start != end",
            ));
        }
        self.require_effect_slot("move_along")?;
        self.inner
            .clone()
            .move_along_with(
                &target.0,
                gaanim_api::anim::PathFollowOptions {
                    orient: orient.then_some(rotate_offset),
                    start,
                    end,
                },
            )
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    #[pyo3(signature = (start=None, end=None, offset=None))]
    fn trim(&self, start: Option<f64>, end: Option<f64>, offset: Option<f64>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if self.inner.property_target_is_text_selection() {
            return Err(PyTypeError::new_err(
                "trim() requires a Drawable animation proxy",
            ));
        }
        validate_trim(start, end, offset)?;
        if start.is_none() && end.is_none() && offset.is_none() {
            return Err(PyValueError::new_err(
                "trim() needs at least one of start, end or offset",
            ));
        }
        self.require_effect_slot("trim")?;
        Ok(Self {
            inner: self.inner.clone().trim(start, end, offset),
        })
    }

    fn path_arc(&self, angle: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if !angle.is_finite() {
            return Err(PyValueError::new_err("path_arc angle must be finite"));
        }
        let has_translation = matches!(
            &self.inner.inner.anim_type,
            gaanim_api::anim::AnimationType::Properties(properties) if properties.translation.is_some()
        );
        if !has_translation {
            return Err(PyValueError::new_err(
                "path_arc() follows a move_to or shift_by target; add one first, e.g. .move_to(4, 0).path_arc(1.0)",
            ));
        }
        Ok(Self {
            inner: self.inner.clone().path_arc(angle),
        })
    }

    fn fade_transform_to(&self, target: &PyDrawable) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("fade_transform_to")?;
        self.inner
            .clone()
            .fade_transform_to(&target.0)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    fn replacement_transform_to(&self, target: &PyDrawable) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("replacement_transform_to")?;
        self.inner
            .clone()
            .replacement_transform_to(&target.0)
            .map(|inner| Self { inner })
            .map_err(PyValueError::new_err)
    }

    #[pyo3(signature = (*, color=None, scale_factor=gaanim_api::anim::DEFAULT_INDICATE_SCALE))]
    fn indicate(&self, color: Option<PyColor>, scale_factor: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("indicate")?;
        if !scale_factor.is_finite() || scale_factor <= 0.0 {
            return Err(PyValueError::new_err(
                "scale_factor must be finite and positive",
            ));
        }
        Ok(Self {
            inner: self
                .inner
                .clone()
                .indicate(color.map(|color| color.0), scale_factor),
        })
    }

    #[pyo3(signature = (amplitude=gaanim_api::anim::DEFAULT_WIGGLE_AMPLITUDE, count=gaanim_api::anim::DEFAULT_WIGGLE_COUNT))]
    fn wiggle(&self, amplitude: f64, count: u32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("wiggle")?;
        if !amplitude.is_finite() || amplitude < 0.0 {
            return Err(PyValueError::new_err(
                "amplitude must be finite and non-negative",
            ));
        }
        if count == 0 {
            return Err(PyValueError::new_err("count must be at least 1"));
        }
        Ok(Self {
            inner: self.inner.clone().wiggle(amplitude, count),
        })
    }

    #[pyo3(signature = (count=3))]
    fn blink(&self, count: u32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("blink")?;
        if count == 0 {
            return Err(PyValueError::new_err("count must be at least 1"));
        }
        Ok(Self {
            inner: self.inner.clone().blink(count),
        })
    }

    #[pyo3(signature = (count=4, max_scale=3.0, lag=0.2))]
    fn broadcast(&self, count: usize, max_scale: f64, lag: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("broadcast")?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .broadcast(count, max_scale, lag)
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (*, color=None, width=None, padding=None, corner_radius=0.08, time_width=0.4))]
    fn flash_around(
        &self,
        color: Option<PyColor>,
        width: Option<f64>,
        padding: Option<Bound<'_, PyAny>>,
        corner_radius: f64,
        time_width: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("flash_around")?;
        let padding = crate::pycanvas::surrounding_padding(padding)?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .flash_around(
                    color.map(|color| color.0),
                    width,
                    padding,
                    corner_radius,
                    time_width,
                )
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (*, color=None, width=None, gap=0.06, overhang=0.04, time_width=0.5))]
    fn flash_under(
        &self,
        color: Option<PyColor>,
        width: Option<f64>,
        gap: f64,
        overhang: f64,
        time_width: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_effect_slot("flash_under")?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .flash_under(color.map(|color| color.0), width, gap, overhang, time_width)
                .map_err(PyValueError::new_err)?,
        })
    }

    fn pulse(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("pulse")?;
        Ok(Self {
            inner: self.inner.clone().pulse(),
        })
    }

    fn wave(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("wave")?;
        Ok(Self {
            inner: self.inner.clone().wave(),
        })
    }

    /// Reveal a whole text or just the selected glyphs.
    #[pyo3(signature = (style=None, *, by=None, mask=None, stagger=None, order=None, seed=None))]
    pub(crate) fn reveal(
        &self,
        style: Option<&str>,
        by: Option<&str>,
        mask: Option<bool>,
        stagger: Option<f64>,
        order: Option<&str>,
        seed: Option<u64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        let selection = self.inner.property_target_is_text_selection()
            || matches!(
                self.inner.inner.anim_type,
                gaanim_api::anim::AnimationType::TextSelection { .. }
            );
        if !selection {
            return crate::pytext_animator::text_reveal(
                self,
                style.unwrap_or("slide_up"),
                by.unwrap_or("line"),
                mask.unwrap_or(true),
                stagger.unwrap_or(0.06),
                order.unwrap_or("forward"),
                seed.unwrap_or(0),
            );
        }
        self.selection_preset(
            style.unwrap_or("fade"),
            by,
            mask,
            stagger,
            order,
            seed,
            false,
        )
    }

    #[pyo3(signature = (label="", *, above=false))]
    pub(crate) fn brace(&self, label: &str, above: bool) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("brace")?;
        Ok(Self {
            inner: self.inner.clone().brace(label, above),
        })
    }

    #[pyo3(signature = (label, offset=(0.0, 0.6)))]
    pub(crate) fn annotate(&self, label: &str, offset: (f64, f64)) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        if !offset.0.is_finite() || !offset.1.is_finite() {
            return Err(PyValueError::new_err("annotate() offset must be finite"));
        }
        self.require_selection_effect_slot("annotate")?;
        Ok(Self {
            inner: self.inner.clone().annotate(
                label,
                gaanim_core::glam::DVec3::new(offset.0, offset.1, 0.0),
            ),
        })
    }

    #[pyo3(signature = (color=None, *, skew=0.05, blend="normal", opacity=0.45, padding=None))]
    pub(crate) fn marker(
        &self,
        color: Option<PyColor>,
        skew: f64,
        blend: &str,
        opacity: f32,
        padding: Option<f64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        let style = text_marker_style(color, skew, blend, opacity, padding)?;
        self.require_selection_effect_slot("marker")?;
        Ok(Self {
            inner: self.inner.clone().marker(style),
        })
    }

    fn highlight(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("highlight")?;
        Ok(Self {
            inner: self.inner.clone().highlight(),
        })
    }

    fn focus(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("focus")?;
        Ok(Self {
            inner: self.inner.clone().focus(),
        })
    }

    fn cancel(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.require_selection_effect_slot("cancel")?;
        Ok(Self {
            inner: self.inner.clone().cancel(),
        })
    }

    fn duration(&self, seconds: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !seconds.is_finite() || seconds < 0.0 {
            return Err(PyValueError::new_err(
                "seconds must be finite and non-negative",
            ));
        }
        Ok(Self {
            inner: self.inner.clone().duration(seconds),
        })
    }

    fn easing(&self, easing: &PyEasing) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self {
            inner: self.inner.clone().rate_func(easing.inner.clone()),
        })
    }

    /// Play a sound effect when this animation starts, anchored to it.
    #[pyo3(signature = (path, *, volume=1.0, offset=0.0))]
    fn sound(&self, path: &str, volume: f64, offset: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let cue = gaanim_timeline::sound::SoundCue::with_options(path, volume, offset)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(Self {
            inner: self.inner.clone().sound(cue),
        })
    }

    fn delay(&self, seconds: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !seconds.is_finite() || seconds < 0.0 {
            return Err(PyValueError::new_err(
                "seconds must be finite and non-negative",
            ));
        }
        Ok(Self {
            inner: self.inner.clone().delay(seconds),
        })
    }

    /// Add an inertial bounce after the last value (see ``Anim.settle``).
    #[pyo3(signature = (overshoot=0.12, frequency=3.0, decay=6.0))]
    fn settle(&self, overshoot: f64, frequency: f64, decay: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        Ok(Self {
            inner: self
                .inner
                .clone()
                .settle(overshoot, frequency, decay)
                .map_err(PyValueError::new_err)?,
        })
    }

    #[pyo3(signature = (count, *, yoyo=false, delay=0.0))]
    fn repeat(&self, count: i64, yoyo: bool, delay: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_repeatable()?;
        if !(1..=10_000).contains(&count) {
            return Err(PyValueError::new_err("count must be between 1 and 10000"));
        }
        if !delay.is_finite() || delay < 0.0 {
            return Err(PyValueError::new_err(
                "delay must be a finite non-negative number",
            ));
        }
        let mode = if yoyo {
            gaanim_math::RepeatMode::PingPong
        } else {
            gaanim_math::RepeatMode::Cycle
        };
        Ok(Self {
            inner: self.inner.clone().repeat(count as u32, mode, delay),
        })
    }

    #[pyo3(name = "loop", signature = (mode="cycle", *, until, delay=0.0))]
    fn loop_for(&self, mode: &str, until: f64, delay: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_repeatable()?;
        let mode = match mode {
            "cycle" => gaanim_math::RepeatMode::Cycle,
            "pingpong" => gaanim_math::RepeatMode::PingPong,
            "offset" => gaanim_math::RepeatMode::Offset,
            other => {
                return Err(PyValueError::new_err(format!(
                    "unknown loop mode {other:?}; expected \"cycle\", \"pingpong\" or \"offset\""
                )));
            }
        };
        if !until.is_finite() || until <= 0.0 {
            return Err(PyValueError::new_err(
                "until must be a finite positive number of seconds",
            ));
        }
        if !delay.is_finite() || delay < 0.0 {
            return Err(PyValueError::new_err(
                "delay must be a finite non-negative number",
            ));
        }
        Ok(Self {
            inner: self.inner.clone().loop_for(until, mode, delay),
        })
    }

    fn lag_ratio(&self, value: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        Ok({
            Self {
                inner: self.inner.clone().lag_ratio(value),
            }
        })
    }

    fn stroke_width(&self, value: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        Ok({
            Self {
                inner: self.inner.clone().stroke_width(value),
            }
        })
    }

    fn with_pen_tip(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        Ok({
            Self {
                inner: self.inner.clone().with_pen_tip(),
            }
        })
    }

    fn pivot(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        Ok({
            Self {
                inner: self.inner.clone().pivot(x, y),
            }
        })
    }

    fn about_point(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_native_animation()?;
        self.pivot(x, y)
    }
}

fn validate_trim(start: Option<f64>, end: Option<f64>, offset: Option<f64>) -> PyResult<()> {
    for (name, value) in [("start", start), ("end", end)] {
        if value.is_some_and(|value| !value.is_finite() || !(0.0..=1.0).contains(&value)) {
            return Err(PyValueError::new_err(format!(
                "{name} must be within [0, 1]"
            )));
        }
    }
    if offset.is_some_and(|value| !value.is_finite()) {
        return Err(PyValueError::new_err("offset must be finite"));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use gaanim_api::anim::AnimationType;
    use gaanim_api::canvas::SceneModel;

    #[test]
    fn write_without_explicit_stagger_preserves_adaptive_scheduling() {
        let mut scene = SceneModel::new(640, 360);
        let text = scene.text("sequential");
        let animation = PyCanvasAnim {
            inner: text.animate(),
        }
        .write("grapheme", "forward", None, "pen", 0)
        .expect("default write should be valid");

        let AnimationType::Write { config } = animation.inner.inner.anim_type else {
            panic!("write() should produce a Write animation");
        };
        assert_eq!(config.lag_ratio, None);
    }

    #[test]
    fn write_forwards_grouping_and_order() {
        let mut scene = SceneModel::new(640, 360);
        let text = scene.text("uno dos");
        let animation = PyCanvasAnim {
            inner: text.animate(),
        }
        .write("word", "center", Some(0.3), "pen", 0)
        .expect("grouped write should be valid");

        let AnimationType::Write { config } = animation.inner.inner.anim_type else {
            panic!("write() should produce a Write animation");
        };
        assert_eq!(
            config.reveal_unit,
            gaanim_text::prelude::TextRevealUnit::Word
        );
        assert_eq!(config.order, gaanim_api::anim::DrawOrder::Center);
        assert_eq!(config.lag_ratio, Some(0.3));
    }

    fn error_is<T: pyo3::PyTypeInfo>(result: PyResult<PyCanvasAnim>) -> bool {
        Python::initialize();
        let error = result.expect_err("the chain should be rejected");
        Python::attach(|py| error.is_instance_of::<T>(py))
    }

    #[test]
    fn selection_only_effects_reject_drawable_proxies_without_panicking() {
        let mut scene = SceneModel::new(640, 360);
        let circle = PyCanvasAnim {
            inner: scene.circle(1.0).animate(),
        };
        let effects: [fn(&PyCanvasAnim) -> PyResult<PyCanvasAnim>; 5] = [
            PyCanvasAnim::pulse,
            PyCanvasAnim::wave,
            PyCanvasAnim::highlight,
            PyCanvasAnim::focus,
            PyCanvasAnim::cancel,
        ];
        for effect in effects {
            assert!(error_is::<PyTypeError>(effect(&circle)));
        }

        let text = scene.text("uno dos");
        let selection = PyCanvasAnim {
            inner: text.select("uno").animate_properties(),
        };
        assert!(selection.pulse().is_ok());
        let colored = PyCanvasAnim {
            inner: selection.inner.clone().opacity(0.5),
        };
        assert!(error_is::<PyValueError>(colored.pulse()));
        assert!(error_is::<PyValueError>(colored.indicate(None, 1.2)));
        let pulsed = selection.pulse().unwrap();
        assert!(error_is::<PyValueError>(pulsed.wave()));
    }

    #[test]
    fn effects_reject_property_targets_and_earlier_effects() {
        let mut scene = SceneModel::new(640, 360);
        let circle = scene.circle(1.0);
        let moved = PyCanvasAnim {
            inner: circle.animate().opacity(0.5),
        };
        assert!(error_is::<PyValueError>(moved.fade_in()));
        assert!(error_is::<PyValueError>(moved.indicate(None, 1.2)));
        let faded = PyCanvasAnim {
            inner: circle.animate(),
        }
        .fade_in()
        .unwrap();
        assert!(error_is::<PyValueError>(faded.fade_out()));
        assert!(error_is::<PyValueError>(
            faded.write("grapheme", "forward", None, "pen", 0)
        ));
    }

    #[test]
    fn property_targets_reject_earlier_effects_without_panicking() {
        let mut scene = SceneModel::new(640, 360);
        let circle = scene.circle(1.0);
        let faded = PyCanvasAnim {
            inner: circle.animate(),
        }
        .fade_in()
        .unwrap();
        let white = || {
            PyPaint(gaanim_core::peniko::Brush::Solid(
                gaanim_core::peniko::Color::WHITE,
            ))
        };
        assert!(error_is::<PyValueError>(faded.scale_by(2.0)));
        assert!(error_is::<PyValueError>(faded.rotate_by(0.5)));
        assert!(error_is::<PyValueError>(faded.fill(white())));
        assert!(error_is::<PyValueError>(faded.stroke(white(), 0.1)));
        Python::attach(|py| {
            let one = pyo3::types::PyFloat::new(py, 1.0).into_any();
            let half = pyo3::types::PyFloat::new(py, 0.5).into_any();
            let is_value_error = |result: PyResult<PyCanvasAnim>| {
                result.is_err_and(|error| error.is_instance_of::<PyValueError>(py))
            };
            assert!(is_value_error(faded.move_to(&one, Some(&one), None)));
            assert!(is_value_error(faded.opacity(&half)));
            let indicated = PyCanvasAnim {
                inner: circle.animate(),
            }
            .indicate(None, 1.2)
            .unwrap();
            assert!(is_value_error(indicated.opacity(&half)));
        });

        let text = scene.text("uno dos");
        let written = PyCanvasAnim {
            inner: text.animate(),
        }
        .write("grapheme", "forward", None, "pen", 0)
        .unwrap();
        assert!(error_is::<PyValueError>(written.fill(white())));
        // Draw modifiers still configure the effect itself.
        assert!(written.stroke_width(0.05).is_ok());
    }

    #[test]
    fn grow_effects_build_their_animation_types() {
        let mut scene = SceneModel::new(640, 360);
        let bar = PyCanvasAnim {
            inner: scene.rect(1.0, 2.0).animate(),
        };
        let edge = bar
            .grow_from_edge(&PyDirection(gaanim_layout::Direction::Down))
            .unwrap();
        assert!(matches!(
            edge.inner.inner.anim_type,
            AnimationType::GrowFromEdge { direction } if direction == gaanim_core::glam::DVec3::NEG_Y
        ));
        let point = bar.grow_from_point(2.0, 1.0).unwrap();
        assert!(matches!(
            point.inner.inner.anim_type,
            AnimationType::GrowFromPoint { px: 2.0, py: 1.0 }
        ));
        assert!(error_is::<PyValueError>(bar.grow_from_point(f64::NAN, 0.0)));
        assert!(error_is::<PyValueError>(point.grow_from_point(0.0, 0.0)));

        let text = scene.text("uno dos");
        let selection = PyCanvasAnim {
            inner: text.select("uno").animate_properties(),
        };
        assert!(error_is::<PyTypeError>(selection.grow_from_point(0.0, 0.0)));
    }

    #[test]
    fn selection_reveal_brace_and_annotate_are_selection_effects() {
        use gaanim_api::anim::TextSelectionEffect;
        let mut scene = SceneModel::new(640, 360);
        let text = scene.text("E = m c^2");
        let selection = PyCanvasAnim {
            inner: text.select("m").animate_properties(),
        };
        let effect = |anim: PyCanvasAnim| match anim.inner.inner.anim_type {
            AnimationType::TextSelection { effect, .. } => effect,
            other => panic!("expected a selection effect, got {other:?}"),
        };
        assert!(matches!(
            effect(
                selection
                    .reveal(Some("from_below"), None, None, None, None, None)
                    .unwrap()
            ),
            TextSelectionEffect::RevealFromBelow
        ));
        assert!(matches!(
            effect(selection.brace("masa", true).unwrap()),
            TextSelectionEffect::Brace { label, above: true } if label == "masa"
        ));
        assert!(matches!(
            effect(selection.annotate("c", (0.0, 0.6)).unwrap()),
            TextSelectionEffect::Annotate { offset, .. } if offset.y == 0.6
        ));
        assert!(error_is::<PyValueError>(selection.reveal(
            Some("slide"),
            None,
            None,
            None,
            None,
            None
        )));
        assert!(error_is::<PyValueError>(
            selection.annotate("c", (f64::INFINITY, 0.0))
        ));

        let circle = PyCanvasAnim {
            inner: scene.circle(1.0).animate(),
        };
        assert!(error_is::<PyTypeError>(circle.reveal(
            Some("fade"),
            None,
            None,
            None,
            None,
            None
        )));
        assert!(error_is::<PyTypeError>(circle.brace("", false)));
        assert!(error_is::<PyTypeError>(circle.annotate("x", (0.0, 0.6))));
    }

    #[test]
    fn selection_marker_validates_and_builds_its_style() {
        use gaanim_api::anim::{MarkerBlend, TextSelectionEffect};
        let mut scene = SceneModel::new(640, 360);
        let text = scene.text("uno dos tres");
        let selection = PyCanvasAnim {
            inner: text.select("dos").animate_properties(),
        };
        let marked = selection
            .marker(None, 0.08, "multiply", 0.6, Some(0.05))
            .unwrap();
        let AnimationType::TextSelection {
            effect: TextSelectionEffect::Marker(style),
            ..
        } = marked.inner.inner.anim_type
        else {
            panic!("expected a marker selection effect");
        };
        assert_eq!(style.blend, MarkerBlend::Multiply);
        assert_eq!(style.opacity, 0.6);
        assert_eq!(style.skew, 0.08);
        assert_eq!(style.padding, Some(0.05));
        assert_eq!(
            style.color,
            gaanim_api::anim::TextMarkerStyle::default().color
        );

        assert!(error_is::<PyValueError>(
            selection.marker(None, 0.05, "screen", 0.45, None)
        ));
        assert!(error_is::<PyValueError>(selection.marker(
            None,
            f64::NAN,
            "normal",
            0.45,
            None
        )));
        assert!(error_is::<PyValueError>(
            selection.marker(None, 0.05, "normal", 1.5, None)
        ));
        assert!(error_is::<PyValueError>(selection.marker(
            None,
            0.05,
            "normal",
            0.45,
            Some(-0.1)
        )));
        let circle = PyCanvasAnim {
            inner: scene.circle(1.0).animate(),
        };
        assert!(error_is::<PyTypeError>(
            circle.marker(None, 0.05, "normal", 0.45, None)
        ));
    }
}

/// `background` of `Drawable.camera_view`: `"canvas"`, `None` or a paint.
pub(crate) enum CameraViewBackgroundArg {
    Canvas,
    None,
    Paint(gaanim_core::peniko::Brush),
}

impl<'a, 'py> FromPyObject<'a, 'py> for CameraViewBackgroundArg {
    type Error = PyErr;

    fn extract(obj: pyo3::Borrowed<'a, 'py, PyAny>) -> Result<Self, Self::Error> {
        if obj.is_none() {
            return Ok(Self::None);
        }
        if let Ok("canvas") = obj.extract::<&str>() {
            return Ok(Self::Canvas);
        }
        PyPaint::extract(obj)
            .map(|paint| Self::Paint(paint.0))
            .map_err(|_| {
                PyValueError::new_err("background must be 'canvas', None, a color or a Brush")
            })
    }
}

#[pyclass(name = "Drawable", module = "gaanim_core", subclass, from_py_object)]
#[derive(Clone)]
pub struct PyDrawable(pub gaanim_api::canvas::DrawableHandle);

pub(crate) enum PyAtTarget {
    Coordinates { x: f64, y: f64 },
    Drawable(gaanim_api::canvas::DrawableHandle),
    AnchorPoint(gaanim_api::canvas::AnchorPoint),
}

pub(crate) fn validate_at_target_owner(
    target: &PyAtTarget,
    drawable: &gaanim_api::canvas::DrawableHandle,
) -> PyResult<()> {
    let valid = match target {
        PyAtTarget::Drawable(reference) => drawable.same_canvas(reference),
        PyAtTarget::AnchorPoint(point) => drawable.owns_anchor_point(*point),
        PyAtTarget::Coordinates { .. } => true,
    };
    if valid {
        Ok(())
    } else {
        Err(PyValueError::new_err(
            "move_to target must belong to the same Scene",
        ))
    }
}

pub(crate) fn resolve_at_target(
    operation: &str,
    x: &Bound<'_, PyAny>,
    y: Option<f64>,
    has_anchor: bool,
) -> PyResult<PyAtTarget> {
    if let Ok(point) = x.extract::<PyRef<'_, PyAnchorPoint>>() {
        if y.is_some() || has_anchor {
            return Err(PyTypeError::new_err(format!(
                "{operation}() with an AnchorPoint accepts no y or anchor"
            )));
        }
        return Ok(PyAtTarget::AnchorPoint(point.0));
    }

    if let Ok(reference) = x.extract::<PyRef<'_, PyDrawable>>() {
        if y.is_some() || has_anchor {
            return Err(PyTypeError::new_err(format!(
                "{operation}() with a Drawable accepts no y or anchor"
            )));
        }
        return Ok(PyAtTarget::Drawable(reference.0.clone()));
    }

    let x = x.extract::<f64>().map_err(|_| {
        PyTypeError::new_err(format!(
            "{operation}() expects a Drawable, AnchorPoint, or numeric x and y coordinates"
        ))
    })?;
    let y = y.ok_or_else(|| {
        PyTypeError::new_err(format!(
            "{operation}() with numeric coordinates requires both x and y"
        ))
    })?;
    Ok(PyAtTarget::Coordinates { x, y })
}

impl PyDrawable {
    /// Move so the object's `anchor` lands on `point` (used by `place`).
    pub(crate) fn move_to_point(
        &self,
        point: gaanim_core::glam::DVec3,
        anchor: gaanim_api::canvas::Anchor,
    ) -> PyResult<()> {
        self.require_free_position("place")?;
        self.0.clone().at_anchor(point.x, point.y, anchor);
        Ok(())
    }

    /// Scales, rotations and shears keep a box child in its slot, as CSS
    /// transforms do: only live derived geometry refuses them.
    pub(crate) fn require_free_shape(&self, operation: &str) -> PyResult<()> {
        if self.0.is_live_derived_geometry() {
            return Err(PyValueError::new_err(format!(
                "live derived geometry owns this drawable's path and position; operation '{operation}' is not available"
            )));
        }
        Ok(())
    }

    pub(crate) fn require_free_position(&self, operation: &str) -> PyResult<()> {
        if self.0.is_live_derived_geometry() {
            return Err(PyValueError::new_err(format!(
                "live derived geometry owns this drawable's path and position; operation '{operation}' is not available"
            )));
        }
        if self.0.layout_owner().is_some() {
            Err(crate::LayoutOwnershipError::new_err(format!(
                "layout owns this drawable's translation; move the box, use .item(offset=...) or box.detach(child) first. Operation: {operation}"
            )))
        } else {
            Ok(())
        }
    }
}

/// Validates the rows `((a, b), (c, d))` of a 2D linear map.
fn linear_map(rows: ((f64, f64), (f64, f64))) -> PyResult<gaanim_api::canvas::LinearMap2D> {
    let ((a, b), (c, d)) = rows;
    gaanim_api::canvas::LinearMap2D::new([[a, b], [c, d]])
        .map_err(|error| PyValueError::new_err(error.to_string()))
}

/// Shear factors are tangents; infinities or NaN would collapse the shape.
fn finite_skew(x: f64, y: f64) -> PyResult<()> {
    if x.is_finite() && y.is_finite() {
        Ok(())
    } else {
        Err(PyValueError::new_err("skew_to() factors must be finite"))
    }
}

/// A drawable's box in scene units, measured with `Drawable.bounds()`.
#[pyclass(name = "Bounds", module = "gaanim_core", frozen)]
pub struct PyBounds {
    left: f64,
    bottom: f64,
    right: f64,
    top: f64,
}

#[pymethods]
impl PyBounds {
    #[getter]
    fn left(&self) -> f64 {
        self.left
    }

    #[getter]
    fn right(&self) -> f64 {
        self.right
    }

    #[getter]
    fn bottom(&self) -> f64 {
        self.bottom
    }

    #[getter]
    fn top(&self) -> f64 {
        self.top
    }

    #[getter]
    fn width(&self) -> f64 {
        self.right - self.left
    }

    #[getter]
    fn height(&self) -> f64 {
        self.top - self.bottom
    }

    /// Center x.
    #[getter]
    fn x(&self) -> f64 {
        (self.left + self.right) * 0.5
    }

    /// Center y.
    #[getter]
    fn y(&self) -> f64 {
        (self.bottom + self.top) * 0.5
    }

    #[getter]
    fn center(&self) -> (f64, f64) {
        (
            (self.left + self.right) * 0.5,
            (self.bottom + self.top) * 0.5,
        )
    }

    fn __repr__(&self) -> String {
        format!(
            "Bounds(left={}, bottom={}, right={}, top={})",
            self.left, self.bottom, self.right, self.top
        )
    }
}

/// A morph target that is not there is a `KeyError`; a drawable without any,
/// a `TypeError`; a weight that is not a number, a `ValueError`.
fn morph_target_error(error: gaanim_api::canvas::MorphTargetError) -> PyErr {
    match error {
        gaanim_api::canvas::MorphTargetError::Unknown { .. } => {
            pyo3::exceptions::PyKeyError::new_err(error.to_string())
        }
        gaanim_api::canvas::MorphTargetError::NoTargets => {
            pyo3::exceptions::PyTypeError::new_err(error.to_string())
        }
        gaanim_api::canvas::MorphTargetError::InvalidWeight => {
            PyValueError::new_err(error.to_string())
        }
    }
}

/// The Python object a fluent setter returns: the receiver itself (keeping its
/// class, e.g. a `Readout` with `.number`) when the setter changed this very
/// drawable, or a new `Drawable` for a different one, such as a part.
fn same_drawable<'py>(
    slf: &Bound<'py, PyDrawable>,
    result: PyResult<PyDrawable>,
) -> PyResult<Bound<'py, PyAny>> {
    let result = result?;
    if slf.borrow().0.is_same_handle(&result.0) {
        return Ok(slf.clone().into_any());
    }
    Ok(Bound::new(slf.py(), result)?.into_any())
}

/// Bodies of the fluent setters, callable from Rust.
impl PyDrawable {
    pub(crate) fn part_impl(&self, id: &str) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if id.is_empty() {
            return Err(PyKeyError::new_err("part selector must not be empty"));
        }
        match self.0.part(id) {
            Ok(part) => Ok(Self(part)),
            Err(error @ gaanim_api::canvas::SvgPartError::NotSvg) => {
                Err(PyValueError::new_err(error.to_string()))
            }
            Err(error @ gaanim_api::canvas::SvgPartError::Unknown { .. }) => {
                Err(PyKeyError::new_err(error.to_string()))
            }
        }
    }

    pub(crate) fn fill_impl(&self, paint: PyPaint) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().fill_brush(paint.0)))
    }

    pub(crate) fn no_fill_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().no_fill()))
    }

    pub(crate) fn stroke_impl(
        &self,
        paint: PyPaint,
        width: f64,
        align: Option<&str>,
        scale_with_object: Option<bool>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let align = align.map(parse_stroke_align).transpose()?;
        let mut handle = self.0.clone().stroke_brush(paint.0, width);
        if let Some(align) = align {
            handle = handle.stroke_align(align);
        }
        if let Some(enabled) = scale_with_object {
            handle = handle.scale_stroke_with_object(enabled);
        }
        Ok(Self(handle))
    }

    pub(crate) fn stroke_style_impl(&self, style: PyStrokeStyle) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let brush = match style.0.paint {
            gaanim_api::canvas::ThemePaint::Color(color) => {
                gaanim_core::peniko::Brush::Solid(color)
            }
            gaanim_api::canvas::ThemePaint::Brush(brush) => brush,
            gaanim_api::canvas::ThemePaint::Named(name) => {
                use std::str::FromStr;
                gaanim_core::peniko::Color::from_str(&name)
                    .map(gaanim_core::peniko::Brush::Solid)
                    .map_err(|_| {
                        PyValueError::new_err(
                            "individual stroke_style paint must be a literal CSS color; theme tokens are resolved inside Theme.styles",
                        )
                    })?
            }
        };
        let mut handle = self.0.clone().stroke_with_style(brush, style.0.style);
        if let Some(align) = style.0.align {
            handle = handle.stroke_align(align);
        }
        Ok(Self(handle))
    }

    pub(crate) fn no_stroke_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().no_stroke()))
    }

    pub(crate) fn style_class_impl(&self, name: &str) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .style_class(name)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn glow_impl(&self, color: PyColor, radius: f64, intensity: f32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !radius.is_finite() || radius <= 0.0 {
            return Err(PyValueError::new_err("radius must be finite and positive"));
        }
        if !intensity.is_finite() || intensity <= 0.0 {
            return Err(PyValueError::new_err(
                "intensity must be finite and positive",
            ));
        }
        Ok(Self(self.0.clone().glow(color.0, radius, intensity)))
    }

    pub(crate) fn trim_impl(
        &self,
        start: Option<f64>,
        end: Option<f64>,
        offset: Option<f64>,
        mode: Option<&str>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        validate_trim(start, end, offset)?;
        let sequential = match mode {
            None => None,
            Some("simultaneous") => Some(false),
            Some("sequential") => Some(true),
            Some(other) => {
                return Err(PyValueError::new_err(format!(
                    "unknown trim mode {other:?}; expected \"simultaneous\" or \"sequential\""
                )));
            }
        };
        Ok(Self(self.0.clone().trim(start, end, offset, sequential)))
    }

    pub(crate) fn blur_impl(&self, sigma: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !sigma.is_finite() || sigma < 0.0 {
            return Err(PyValueError::new_err(
                "sigma must be finite and non-negative",
            ));
        }
        Ok(Self(self.0.clone().blur(sigma)))
    }

    pub(crate) fn shadow_impl(&self, color: PyColor, x: f64, y: f64, blur: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !x.is_finite() || !y.is_finite() {
            return Err(PyValueError::new_err("shadow offset must be finite"));
        }
        if !blur.is_finite() || blur < 0.0 {
            return Err(PyValueError::new_err(
                "shadow blur must be finite and non-negative",
            ));
        }
        Ok(Self(self.0.clone().shadow(
            color.0,
            gaanim_core::glam::DVec2::new(x, y),
            blur,
        )))
    }

    pub(crate) fn no_effects_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().no_effects()))
    }

    pub(crate) fn tip_impl(
        &self,
        end: Option<&str>,
        start: Option<&str>,
        length: Option<f64>,
        width: Option<f64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let parse = |value: Option<&str>| -> PyResult<Option<gaanim_animation::TipKind>> {
            match value {
                None => Ok(None),
                Some("arrow") => Ok(Some(gaanim_animation::TipKind::Arrow)),
                Some("dot") => Ok(Some(gaanim_animation::TipKind::Dot)),
                Some(other) => Err(PyValueError::new_err(format!(
                    "tip must be 'arrow', 'dot' or None, got {other:?}"
                ))),
            }
        };
        let (start, end) = (parse(start)?, parse(end)?);
        self.0
            .clone()
            .tip(start, end, length, width)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn blend_impl(&self, mode: &str) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let mode = parse_blend_mode(mode)?;
        Ok(Self(self.0.clone().blend(mode)))
    }

    pub(crate) fn stroke_profile_impl(&self, profile: Option<Vec<(f64, f64)>>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .stroke_profile(profile)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn stroke_taper_impl(&self, start: f64, end: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .stroke_taper(start, end)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn burst_impl(&self, count: u32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .burst(count)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn count_impl(&self, count: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .count(count)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn points_impl(&self, points: Vec<(f64, f64)>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .points(points)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn squash_stretch_impl(&self, amount: f64, max_ratio: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .squash_stretch(amount, max_ratio)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn motion_blur_impl(&self, enabled: bool) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().motion_blur(enabled)))
    }

    pub(crate) fn post_process_impl(&self, enabled: bool) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().post_process(enabled)))
    }

    pub(crate) fn step_rate_impl(&self, rate: Option<f64>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .step_rate(rate)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn echo_impl(
        &self,
        count: u32,
        delay: f64,
        decay: f64,
        hold: bool,
        start: Option<f64>,
        end: Option<f64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(
            self.0
                .clone()
                .echo(echo_spec(count, delay, decay, hold, start, end)?),
        ))
    }

    pub(crate) fn wipe_impl(
        &self,
        reveal: &Bound<'_, PyAny>,
        direction: Option<&PyDirection>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let reveal = extract_scalar_source_for_drawable(reveal.clone(), &self.0)?;
        let direction = direction.map_or(gaanim_layout::Direction::Right, |direction| direction.0);
        self.0
            .wipe(reveal, direction)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(self.clone())
    }

    pub(crate) fn clip_impl(&self, mask: &PyDrawable, rule: &str, invert: bool) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let rule = match rule {
            "nonzero" => gaanim_core::peniko::Fill::NonZero,
            "evenodd" | "even_odd" => gaanim_core::peniko::Fill::EvenOdd,
            _ => {
                return Err(PyValueError::new_err("rule must be 'nonzero' or 'evenodd'"));
            }
        };
        Ok(Self(self.0.clone().clip_with(
            &mask.0,
            gaanim_api::canvas::ClipOptions { rule, invert },
        )))
    }

    pub(crate) fn no_clip_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().no_clip()))
    }

    pub(crate) fn no_camera_view_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().no_camera_view()))
    }

    pub(crate) fn view_layer_impl(&self, name: Option<String>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .view_layer(name.as_deref())
            .map(Self)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    pub(crate) fn set_fill_level_impl(&self, level: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let level = extract_scalar_source_for_drawable(level.clone(), &self.0)?;
        self.0
            .clone()
            .set_fill_level(level)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn opacity_impl(&self, op: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let value = extract_scalar_source_for_drawable(op.clone(), &self.0)?;
        if let Some(value) = value.constant_value() {
            return Ok(Self(self.0.clone().opacity(value as f32)));
        }
        binding_result(self, PropertySources::Opacity(value))
    }

    pub(crate) fn z_index_impl(&self, z: i32) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().z_index(z)))
    }

    pub(crate) fn z_layer_impl(&self, name: &str) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .clone()
            .z_layer(name)
            .map(Self)
            .map_err(pyo3::exceptions::PyValueError::new_err)
    }

    pub(crate) fn covers_on_purpose_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().covers_on_purpose()))
    }

    pub(crate) fn outside_safe_on_purpose_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().outside_safe_on_purpose()))
    }

    pub(crate) fn move_to_impl(
        &self,
        x: &Bound<'_, PyAny>,
        y: Option<&Bound<'_, PyAny>>,
        anchor: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("move_to")?;
        if let Some(y) = y {
            let sx = extract_scalar_source_for_drawable(x.clone(), &self.0)?;
            let sy = extract_scalar_source_for_drawable(y.clone(), &self.0)?;
            if let (Some(x), Some(y)) = (sx.constant_value(), sy.constant_value()) {
                return Ok(Self(if let Some(anchor) = anchor {
                    self.0.clone().at_anchor(x, y, anchor.0)
                } else {
                    self.0.clone().move_to_default(x, y)
                }));
            }
            // A group about an origin follows the point by its origin.
            let anchor = (anchor.is_some() || !self.0.has_group_origin()).then(|| {
                let anchor = anchor
                    .map(|anchor| anchor.0)
                    .unwrap_or_default()
                    .to_offset();
                gaanim_core::glam::DVec3::new(anchor.x, anchor.y, 0.0)
            });
            return binding_result(
                self,
                PropertySources::Translation {
                    values: [sx, sy, 0.0.into()],
                    anchor,
                },
            );
        }
        match resolve_at_target("move_to", x, None, anchor.is_some())? {
            PyAtTarget::Coordinates { x, y } => Ok(Self(self.0.clone().move_to_default(x, y))),
            PyAtTarget::Drawable(reference) => {
                if !self.0.same_canvas(&reference) {
                    return Err(PyValueError::new_err("target belongs to another Scene"));
                }
                Ok(Self(self.0.clone().at_anchor_point(
                    reference.anchor_point(
                        gaanim_api::canvas::Anchor::Center,
                        gaanim_core::glam::DVec3::ZERO,
                    ),
                )))
            }
            PyAtTarget::AnchorPoint(point) => {
                validate_at_target_owner(&PyAtTarget::AnchorPoint(point), &self.0)?;
                Ok(Self(self.0.clone().at_anchor_point(point)))
            }
        }
    }

    pub(crate) fn move_to_3d_impl(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("move_to_3d")?;
        let values = [
            extract_scalar_source_for_drawable(x.clone(), &self.0)?,
            extract_scalar_source_for_drawable(y.clone(), &self.0)?,
            extract_scalar_source_for_drawable(z.clone(), &self.0)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self(self.0.clone().move_to_3d(x, y, z)));
        }
        binding_result(
            self,
            PropertySources::Translation {
                values,
                anchor: None,
            },
        )
    }

    pub(crate) fn shift_by_impl(&self, dx: f64, dy: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("shift_by")?;
        free_channel(&self.0, PropertyChannel::Translation)?;
        Ok(Self(self.0.clone().shift_by(dx, dy)))
    }

    pub(crate) fn shift_by_3d_impl(&self, dx: f64, dy: f64, dz: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("shift_by_3d")?;
        free_channel(&self.0, PropertyChannel::Translation)?;
        Ok(Self(self.0.clone().shift_by_3d(dx, dy, dz)))
    }

    pub(crate) fn billboard_impl(
        &self,
        offset: (f64, f64),
        anchor: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !(offset.0.is_finite() && offset.1.is_finite()) {
            return Err(PyValueError::new_err("billboard offset must be finite"));
        }
        if offset == (0.0, 0.0) && anchor.is_none() {
            return Ok(Self(self.0.clone().billboard()));
        }
        Ok(Self(self.0.clone().billboard_shifted(
            gaanim_core::glam::DVec2::new(offset.0, offset.1),
            anchor.map(|anchor| anchor.0),
        )))
    }

    pub(crate) fn in_3d_impl(
        &self,
        material: Option<PyMaterial3D>,
        plane: Option<&Bound<'_, PyAny>>,
        origin: Option<(f64, f64, f64)>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        let placed = plane.is_some() || origin.is_some();
        if placed {
            self.require_free_position("in_3d(plane=, origin=)")?;
        }
        let material = material.map(|value| value.0);
        if !placed {
            return Ok(Self(self.0.clone().in_3d(material)));
        }
        let (x_axis, y_axis) = match plane {
            Some(plane) => model_plane(plane)?,
            None => (gaanim_core::glam::DVec3::X, gaanim_core::glam::DVec3::Y),
        };
        let origin = origin.unwrap_or((0.0, 0.0, 0.0));
        if ![origin.0, origin.1, origin.2]
            .iter()
            .all(|value| value.is_finite())
        {
            return Err(pyo3::exceptions::PyValueError::new_err(
                "origin must be finite",
            ));
        }
        let origin = gaanim_core::glam::DVec3::new(origin.0, origin.1, origin.2);
        self.0
            .clone()
            .in_3d_on_plane(material, x_axis, y_axis, origin)
            .map(Self)
            .map_err(|_| {
                pyo3::exceptions::PyValueError::new_err(
                    "the plane's directions must be finite, non-zero and not parallel",
                )
            })
    }

    pub(crate) fn hud_impl(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().hud()))
    }

    pub(crate) fn scale_to_impl(&self, factor: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("scale_to")?;
        let source = extract_scalar_source_for_drawable(factor.clone(), &self.0)?;
        if let Some(value) = source.constant_value() {
            return Ok(Self(self.0.clone().scale_to(value)));
        }
        binding_result(
            self,
            PropertySources::Scale([source.clone(), source.clone(), source]),
        )
    }

    pub(crate) fn scale_to_3d_impl(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("scale_to_3d")?;
        let values = [
            extract_scalar_source_for_drawable(x.clone(), &self.0)?,
            extract_scalar_source_for_drawable(y.clone(), &self.0)?,
            extract_scalar_source_for_drawable(z.clone(), &self.0)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self(self.0.clone().scale_to_3d(x, y, z)));
        }
        binding_result(self, PropertySources::Scale(values))
    }

    pub(crate) fn scale_by_impl(&self, factor: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("scale_by")?;
        free_channel(&self.0, PropertyChannel::Scale)?;
        Ok(Self(self.0.clone().scale_by(factor)))
    }

    pub(crate) fn scale_by_3d_impl(&self, x: f64, y: f64, z: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("scale_by_3d")?;
        free_channel(&self.0, PropertyChannel::Scale)?;
        Ok(Self(self.0.clone().scale_by_3d(x, y, z)))
    }

    pub(crate) fn rotate_to_impl(&self, radians: &Bound<'_, PyAny>) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("rotate_to")?;
        let source = extract_scalar_source_for_drawable(radians.clone(), &self.0)?;
        if let Some(value) = source.constant_value() {
            return Ok(Self(self.0.clone().rotate_to(value)));
        }
        binding_result(
            self,
            PropertySources::Rotation([0.0.into(), 0.0.into(), source]),
        )
    }

    pub(crate) fn rotate_to_3d_impl(
        &self,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("rotate_to_3d")?;
        let values = [
            extract_scalar_source_for_drawable(x.clone(), &self.0)?,
            extract_scalar_source_for_drawable(y.clone(), &self.0)?,
            extract_scalar_source_for_drawable(z.clone(), &self.0)?,
        ];
        if let (Some(x), Some(y), Some(z)) = (
            values[0].constant_value(),
            values[1].constant_value(),
            values[2].constant_value(),
        ) {
            return Ok(Self(self.0.clone().rotate_to_3d(x, y, z)));
        }
        binding_result(self, PropertySources::Rotation(values))
    }

    pub(crate) fn orient_3d_impl(
        &self,
        x_axis: (f64, f64, f64),
        y_axis: (f64, f64, f64),
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("orient_3d")?;
        self.0
            .clone()
            .orient_3d(x_axis.into(), y_axis.into())
            .map(Self)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    pub(crate) fn rotate_by_impl(&self, radians: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("rotate_by")?;
        free_channel(&self.0, PropertyChannel::Rotation)?;
        Ok(Self(self.0.clone().rotate_by(radians)))
    }

    pub(crate) fn skew_to_impl(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("skew_to")?;
        finite_skew(x, y)?;
        Ok(Self(self.0.clone().skew_to(x, y)))
    }

    pub(crate) fn matrix_to_impl(&self, matrix: ((f64, f64), (f64, f64))) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("matrix_to")?;
        free_channel(&self.0, PropertyChannel::Rotation)?;
        free_channel(&self.0, PropertyChannel::Scale)?;
        let map = linear_map(matrix)?;
        Ok(Self(self.0.clone().matrix_to(map)))
    }

    pub(crate) fn rotate_by_3d_impl(&self, axis: &str, radians: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_shape("rotate_by_3d")?;
        free_channel(&self.0, PropertyChannel::Rotation)?;
        self.0
            .clone()
            .rotate_by_3d(axis, radians)
            .map(Self)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    pub(crate) fn with_pivot_impl(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().with_pivot(x, y)))
    }

    pub(crate) fn with_pivot_3d_impl(&self, x: f64, y: f64, z: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().with_pivot_3d(x, y, z)))
    }

    pub(crate) fn pivot_impl(&self, x: f64, y: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.clone().pivot(x, y)))
    }

    pub(crate) fn next_to_impl(
        &self,
        reference: &PyDrawable,
        direction: &PyDirection,
        spacing: f64,
        aligned_edge: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("next_to")?;
        let aligned_edge = aligned_edge
            .map(|anchor| anchor.0)
            .unwrap_or(gaanim_api::canvas::Anchor::Center);
        Ok(Self(self.0.clone().next_to_aligned(
            &reference.0,
            direction.0,
            spacing,
            aligned_edge,
        )))
    }

    pub(crate) fn align_to_impl(
        &self,
        reference: &PyDrawable,
        target_anchor: PyAnchor,
        reference_anchor: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("align_to")?;
        let reference_anchor = reference_anchor
            .map(|anchor| anchor.0)
            .unwrap_or(target_anchor.0);
        Ok(Self(self.0.clone().align_to(
            &reference.0,
            target_anchor.0,
            reference_anchor,
        )))
    }

    pub(crate) fn to_edge_impl(&self, direction: &PyDirection, buff: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("to_edge")?;
        Ok(Self(self.0.clone().to_edge(direction.0, buff)))
    }

    pub(crate) fn to_corner_impl(&self, corner: PyAnchor, buff: f64) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        self.require_free_position("to_corner")?;
        Ok(Self(self.0.clone().to_corner(corner.0, buff)))
    }

    pub(crate) fn add_updater_fn_impl(
        &self,
        callback: Py<PyAny>,
        reset: Option<Py<PyAny>>,
        fixed_dt: Option<f64>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !Python::attach(|py| callback.bind(py).is_callable()) {
            return Err(PyValueError::new_err("callback must be callable"));
        }
        if let Some(reset) = reset.as_ref()
            && !Python::attach(|py| reset.bind(py).is_callable())
        {
            return Err(PyValueError::new_err("reset must be callable"));
        }
        match (reset.is_some(), fixed_dt.is_some()) {
            (true, false) => {
                return Err(PyValueError::new_err(
                    "reset requires fixed_dt for deterministic replay",
                ));
            }
            (false, true) => {
                return Err(PyValueError::new_err(
                    "fixed_dt requires reset so seeks and exports can rebuild simulation state",
                ));
            }
            _ => {}
        }

        let callback_clone = callback.clone();
        let updater_fn = move |dt: f64,
                               elapsed: f64,
                               entity: gaanim_scene::prelude::Entity,
                               world: &mut gaanim_scene::prelude::World| {
            let current = world
                .get::<gaanim_math::SpatialTransform>(entity)
                .map(|t| t.translation);
            let current = match current {
                Some(p) => p,
                None => return true,
            };
            let result: PyResult<(f64, f64, f64)> = Python::attach(|py| {
                let func = callback_clone.bind(py);
                let pos = (current.x, current.y, current.z);
                // Preferred signature: callback(pos, dt, elapsed)
                let v = func.call1((pos, dt, elapsed))?;
                // Accept either (x,y,z) tuple or list
                if let Ok(tup) = v.extract::<(f64, f64, f64)>() {
                    Ok(tup)
                } else if let Ok(vec) = v.extract::<Vec<f64>>() {
                    if vec.len() == 3 {
                        Ok((vec[0], vec[1], vec[2]))
                    } else {
                        Err(PyErr::new::<pyo3::exceptions::PyTypeError, _>(
                            "callback must return (x,y,z) tuple of 3 floats",
                        ))
                    }
                } else {
                    Err(PyErr::new::<pyo3::exceptions::PyTypeError, _>(
                        "callback must return (x,y,z) tuple",
                    ))
                }
            });
            match result {
                Ok((nx, ny, nz)) => {
                    if !nx.is_finite() || !ny.is_finite() || !nz.is_finite() {
                        Python::attach(|py| {
                            PyValueError::new_err("callback must return three finite coordinates")
                                .print(py)
                        });
                        return false;
                    }
                    if let Some(mut t) = world.get_mut::<gaanim_math::SpatialTransform>(entity) {
                        t.translation = gaanim_core::glam::DVec3::new(nx, ny, nz);
                    }
                    true
                }
                Err(e) => {
                    Python::attach(|py| e.print(py));
                    false
                }
            }
        };

        let updater = if let (Some(reset), Some(fixed_dt)) = (reset, fixed_dt) {
            let reset_clone = reset.clone();
            let reset_fn =
                move |_entity: gaanim_scene::prelude::Entity,
                      _world: &mut gaanim_scene::prelude::World| {
                    match Python::attach(|py| reset_clone.bind(py).call0().map(|_| ())) {
                        Ok(()) => true,
                        Err(e) => {
                            Python::attach(|py| e.print(py));
                            false
                        }
                    }
                };
            gaanim_animation::Updater::new_simulation(updater_fn, reset_fn, fixed_dt).map_err(
                |_| PyValueError::new_err("fixed_dt must be finite and greater than zero"),
            )?
        } else {
            gaanim_animation::Updater::new(updater_fn)
        };

        self.0.add_custom_updater(updater);
        Ok(self.clone())
    }

    #[allow(clippy::too_many_arguments)]
    pub(crate) fn drive_from_samples_impl(
        &self,
        times: Vec<f64>,
        values: &Bound<'_, PyAny>,
        property: &str,
        interpolation: &str,
        scale: f64,
        offset: f64,
        colors: Option<Vec<PyColor>>,
        domain: Option<(f64, f64)>,
        absolute: bool,
    ) -> PyResult<Self> {
        use gaanim_animation::{SampledProperty, SampledSeriesDriver};

        crate::custom::ensure_authoring_allowed()?;
        let interpolation = parse_sampled_interpolation(interpolation)?;
        let invalid = || {
            PyValueError::new_err(
                "drive_from_samples requires non-empty matching times/values, finite values, \
                 and non-decreasing times",
            )
        };
        if property == "fill" {
            let colors = colors.filter(|colors| colors.len() >= 2).ok_or_else(|| {
                PyValueError::new_err("property 'fill' requires colors= with at least two colors")
            })?;
            if domain
                .is_some_and(|(low, high)| !low.is_finite() || !high.is_finite() || low >= high)
            {
                return Err(PyValueError::new_err(
                    "domain must be two finite numbers with low < high",
                ));
            }
            let values = values
                .extract::<Vec<f64>>()
                .map_err(|_| PyValueError::new_err("values must be a sequence of numbers"))?;
            self.0
                .drive_fill_from_samples(
                    times,
                    values,
                    colors.into_iter().map(|color| color.0).collect(),
                    domain,
                    interpolation,
                    scale,
                    offset,
                )
                .map_err(|_| invalid())?;
            return Ok(self.clone());
        }
        if colors.is_some() || domain.is_some() {
            return Err(PyValueError::new_err(
                "colors= and domain= apply only to property 'fill'",
            ));
        }
        if property == "orientation" {
            if scale != 1.0 || offset != 0.0 {
                return Err(PyValueError::new_err(
                    "scale= and offset= do not apply to property 'orientation'",
                ));
            }
            let rows = values.extract::<Vec<Vec<f64>>>().map_err(|_| {
                PyValueError::new_err(
                    "property 'orientation' requires values as (w, x, y, z) quaternions",
                )
            })?;
            let orientations = rows
                .iter()
                .map(|row| match row.as_slice() {
                    [w, x, y, z] => Some(gaanim_core::glam::DQuat::from_xyzw(*x, *y, *z, *w)),
                    _ => None,
                })
                .collect::<Option<Vec<_>>>()
                .ok_or_else(|| {
                    PyValueError::new_err(
                        "property 'orientation' requires values as (w, x, y, z) quaternions",
                    )
                })?;
            self.0
                .drive_orientation_from_samples(times, orientations, interpolation)
                .map_err(|_| {
                    PyValueError::new_err(
                        "drive_from_samples requires non-empty matching times/values, \
                         non-zero finite quaternions, and non-decreasing times",
                    )
                })?;
            return Ok(self.clone());
        }
        let drive = if absolute {
            gaanim_api::canvas::DrawableHandle::drive_absolute_from_samples
        } else {
            gaanim_api::canvas::DrawableHandle::drive_from_samples
        };
        // "xy" drives both translation axes from (x, y) pairs as two
        // independent channels.
        let channels = if property == "xy" {
            // Accept tuples or two-element lists, e.g. `list(zip(xs, ys))`.
            let points = values
                .extract::<Vec<(f64, f64)>>()
                .ok()
                .or_else(|| {
                    let rows = values.extract::<Vec<Vec<f64>>>().ok()?;
                    rows.iter()
                        .map(|row| match row.as_slice() {
                            [x, y] => Some((*x, *y)),
                            _ => None,
                        })
                        .collect()
                })
                .ok_or_else(|| {
                    PyValueError::new_err("property 'xy' requires values as (x, y) pairs")
                })?;
            let (xs, ys) = points.into_iter().unzip();
            vec![
                (SampledProperty::TranslateX, xs),
                (SampledProperty::TranslateY, ys),
            ]
        } else {
            let property = parse_sampled_property(property)?;
            let values = values.extract::<Vec<f64>>().map_err(|_| {
                PyValueError::new_err(
                    "values must be a sequence of numbers; use property 'xy' for (x, y) pairs",
                )
            })?;
            vec![(property, values)]
        };
        // Validate every channel first so an invalid y never leaves x attached.
        for (property, values) in &channels {
            SampledSeriesDriver::new(
                times.clone(),
                values.clone(),
                *property,
                interpolation,
                scale,
                offset,
            )
            .map_err(|_| invalid())?;
        }
        for (property, values) in channels {
            drive(
                &self.0,
                times.clone(),
                values,
                property,
                interpolation,
                scale,
                offset,
            )
            .map_err(|_| invalid())?;
        }
        Ok(self.clone())
    }

    pub(crate) fn follow_impl(
        &self,
        source: Bound<'_, PyAny>,
        offset: (f64, f64),
        offset_space: &str,
        delay: f64,
        anchor: Option<PyAnchor>,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !offset.0.is_finite() || !offset.1.is_finite() {
            return Err(PyValueError::new_err("offset must be finite"));
        }
        if !delay.is_finite() || delay < 0.0 {
            return Err(PyValueError::new_err(
                "delay must be a finite non-negative number of seconds",
            ));
        }
        let space = match offset_space {
            "world" => gaanim_animation::FollowOffsetSpace::World,
            "local" => gaanim_animation::FollowOffsetSpace::Local,
            _ => {
                return Err(PyValueError::new_err(
                    "offset_space must be 'world' or 'local'",
                ));
            }
        };
        let endpoint = crate::pycanvas::resolve_endpoint(&source)?;
        let offset = gaanim_core::glam::DVec3::new(offset.0, offset.1, 0.0);
        if let Some(anchor) = anchor {
            if delay > 0.0 {
                return Err(PyValueError::new_err("follow(anchor=...) requires delay=0"));
            }
            return Ok(Self(self.0.follow_from_anchor(
                endpoint,
                offset,
                space,
                Some(anchor.0),
            )));
        }
        if delay > 0.0 && !matches!(endpoint, gaanim_api::canvas::CanvasEndpoint::Entity(_)) {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "follow(delay=...) needs a Drawable to follow",
            ));
        }
        self.0
            .follow_endpoint_delayed(endpoint, offset, space, delay)
            .map(Self)
            .map_err(PyValueError::new_err)
    }

    pub(crate) fn bind_rotation_from_impl(
        &self,
        source: &PyDrawable,
        ratio: f64,
        phase: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !ratio.is_finite() || !phase.is_finite() {
            return Err(PyValueError::new_err("ratio and phase must be finite"));
        }
        Ok(Self(self.0.bind_rotation_from(&source.0, ratio, phase)))
    }

    pub(crate) fn bind_translation_from_rotation_impl(
        &self,
        source: &PyDrawable,
        axis: Option<PyDirection>,
        scale: f64,
    ) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        if !scale.is_finite() {
            return Err(PyValueError::new_err("scale must be finite"));
        }
        let axis = axis
            .map(|value| value.0.to_vector())
            .unwrap_or(gaanim_core::glam::DVec3::X);
        if axis.length_squared() <= 1e-12 {
            return Err(PyValueError::new_err("axis cannot be zero"));
        }
        Ok(Self(
            self.0
                .bind_translation_from_rotation(&source.0, axis, scale),
        ))
    }
}

#[pymethods]
impl PyDrawable {
    /// Scene-space box at the current cursor.
    fn bounds(&self) -> PyResult<PyBounds> {
        crate::custom::ensure_authoring_allowed()?;
        let bounds = self
            .0
            .bounds()
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(PyBounds {
            left: bounds.min.x,
            bottom: bounds.min.y,
            right: bounds.max.x,
            top: bounds.max.y,
        })
    }

    #[pyo3(signature = (anchor=None, *, offset=(0.0, 0.0)))]
    fn anchor_point(
        &self,
        anchor: Option<PyAnchor>,
        offset: (f64, f64),
    ) -> PyResult<PyAnchorPoint> {
        crate::custom::ensure_authoring_allowed()?;
        if !offset.0.is_finite() || !offset.1.is_finite() {
            return Err(PyValueError::new_err("anchor offset must be finite"));
        }
        Ok(PyAnchorPoint(self.0.anchor_point(
            anchor.map(|value| value.0).unwrap_or_default(),
            gaanim_core::glam::DVec3::new(offset.0, offset.1, 0.0),
        )))
    }

    /// Anchor point at pixel `(px, py)` of an image or video source.
    fn pixel(&self, px: f64, py: f64) -> PyResult<PyAnchorPoint> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .pixel(px, py)
            .map(PyAnchorPoint)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }

    #[pyo3(signature = (name, anchor, *, offset=(0.0, 0.0)))]
    fn with_port<'py>(
        slf: PyRef<'py, Self>,
        name: &str,
        anchor: PyAnchor,
        offset: (f64, f64),
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.0
            .clone()
            .with_port(
                name,
                anchor.0,
                gaanim_core::glam::DVec3::new(offset.0, offset.1, 0.0),
            )
            .map_err(PyValueError::new_err)?;
        Ok(slf)
    }

    fn port(&self, name: &str) -> PyResult<PyAnchorPoint> {
        crate::custom::ensure_authoring_allowed()?;
        self.0
            .port(name)
            .map(PyAnchorPoint)
            .map_err(pyo3::exceptions::PyKeyError::new_err)
    }

    #[getter]
    fn left(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::Left,
        ))
    }

    #[getter]
    fn right(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::Right,
        ))
    }

    #[getter]
    fn top(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(&self.0, gaanim_layout::LayoutAttribute::Top))
    }

    #[getter]
    fn bottom(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::Bottom,
        ))
    }

    #[getter]
    fn center_x(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::CenterX,
        ))
    }

    #[getter]
    fn center_y(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::CenterY,
        ))
    }

    #[getter]
    fn width(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::Width,
        ))
    }

    #[getter]
    fn height(&self) -> PyResult<PyLayoutExpression> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(expression_for(
            &self.0,
            gaanim_layout::LayoutAttribute::Height,
        ))
    }

    /// Return a named source group or path from an imported SVG.
    fn part<'py>(slf: &Bound<'py, Self>, id: &str) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().part_impl(id);
        same_drawable(slf, result)
    }

    /// An independent copy declared like this drawable; see `gaanim_core.pyi`.
    fn copy(&self) -> PyResult<Self> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(Self(self.0.copy()))
    }

    fn parts(&self, py: Python<'_>) -> PyResult<Py<PyTuple>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyTuple::new(py, self.0.parts())?.unbind())
    }

    /// The names of the morph targets of a glTF node's mesh, or of every
    /// node of a model; empty for other drawables.
    fn morph_targets(&self, py: Python<'_>) -> PyResult<Py<PyTuple>> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyTuple::new(py, self.0.morph_targets())?.unbind())
    }

    /// Set the weight of the morph target `name` of a glTF node's mesh, or
    /// of every node of a model that has one by that name.
    fn morph<'py>(slf: &Bound<'py, Self>, name: &str, weight: f64) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let result = slf
            .borrow()
            .0
            .morph(name, weight)
            .map(PyDrawable)
            .map_err(morph_target_error);
        same_drawable(slf, result)
    }

    /// The animations of an imported glTF model, in the file's order, with
    /// their durations in seconds; empty for other drawables.
    fn animations(&self, py: Python<'_>) -> PyResult<Py<pyo3::types::PyDict>> {
        crate::custom::ensure_authoring_allowed()?;
        let animations = pyo3::types::PyDict::new(py);
        for (name, duration) in self.0.animations() {
            animations.set_item(name, duration)?;
        }
        Ok(animations.unbind())
    }

    /// Return a fresh, pure animation proxy. Accessing it never schedules work.
    #[getter]
    fn animate(&self) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(PyCanvasAnim {
            inner: self.0.animate(),
        })
    }

    #[pyo3(signature = (name, *, duration=None, speed=1.0, r#loop=false, reverse=false, transition=0.0, start_time=0.0))]
    #[allow(clippy::too_many_arguments)]
    fn animation(
        &self,
        name: &str,
        duration: Option<f64>,
        speed: f64,
        r#loop: bool,
        reverse: bool,
        transition: f64,
        start_time: f64,
    ) -> PyResult<PyCanvasAnim> {
        crate::custom::ensure_authoring_allowed()?;
        let inner = self
            .0
            .animation(
                name, duration, speed, r#loop, reverse, transition, start_time,
            )
            .map_err(|error| match error {
                gaanim_api::canvas::GltfAnimationError::Unknown { .. } => {
                    pyo3::exceptions::PyKeyError::new_err(error.to_string())
                }
                gaanim_api::canvas::GltfAnimationError::NotGltf => {
                    pyo3::exceptions::PyTypeError::new_err(error.to_string())
                }
                _ => pyo3::exceptions::PyValueError::new_err(error.to_string()),
            })?;
        Ok(PyCanvasAnim { inner })
    }

    fn fill<'py>(slf: &Bound<'py, Self>, paint: PyPaint) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().fill_impl(paint);
        same_drawable(slf, result)
    }
    fn no_fill<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().no_fill_impl();
        same_drawable(slf, result)
    }
    #[pyo3(signature = (paint, width, *, align=None, scale_with_object=None))]
    fn stroke<'py>(
        slf: &Bound<'py, Self>,
        paint: PyPaint,
        width: f64,
        align: Option<&str>,
        scale_with_object: Option<bool>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .stroke_impl(paint, width, align, scale_with_object);
        same_drawable(slf, result)
    }
    /// Let the stroke width follow the drawable's scale, or keep it in scene
    /// units with `enabled=False`.
    #[pyo3(signature = (enabled=true))]
    fn scale_stroke_with_object<'py>(
        slf: &Bound<'py, Self>,
        enabled: bool,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let result = Ok(Self(
            slf.borrow().0.clone().scale_stroke_with_object(enabled),
        ));
        same_drawable(slf, result)
    }
    /// Draw the fill and stroke as chalk: the outline trembles by up to
    /// `roughness` scene units and a grain breaks the paint, both from `seed`.
    #[pyo3(signature = (seed=0, roughness=0.01))]
    fn chalk<'py>(
        slf: &Bound<'py, Self>,
        seed: u64,
        roughness: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        if !roughness.is_finite() || roughness < 0.0 {
            return Err(PyValueError::new_err(
                "roughness must be finite and non-negative",
            ));
        }
        let result = Ok(Self(slf.borrow().0.clone().chalk(seed, roughness)));
        same_drawable(slf, result)
    }
    /// Draw the drawable and its descendants through post-process passes;
    /// see `gaanim_core.pyi`.
    #[pyo3(signature = (effect, *, margin=0.25))]
    fn shader_effect<'py>(
        slf: &Bound<'py, Self>,
        effect: Option<Bound<'py, PyAny>>,
        margin: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        if !margin.is_finite() || margin < 0.0 {
            return Err(PyValueError::new_err(
                "margin must be finite and non-negative",
            ));
        }
        let handle = slf.borrow().0.clone();
        // Uniforms must read this drawable's scene. Once that Scene is gone
        // nothing can render it, and only constant uniforms validate.
        let scene = handle
            .owning_scene()
            .unwrap_or_else(|| gaanim_api::canvas::SceneModel::new(16.0, 9.0).into_shared());
        let passes = crate::brush::post_process_passes(effect.as_ref(), &scene)?;
        let result = Ok(Self(handle.shader_effect(passes, margin)));
        same_drawable(slf, result)
    }
    /// Sticker outline traced from the drawable's alpha; see
    /// `gaanim_core.pyi`.
    #[pyo3(signature = (color, width=0.06))]
    fn outline<'py>(
        slf: &Bound<'py, Self>,
        color: Option<PyColor>,
        width: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        if !width.is_finite() || width <= 0.0 {
            return Err(PyValueError::new_err("width must be finite and positive"));
        }
        let outline = color.map(|color| gaanim_api::canvas::OutlineSpec {
            color: color.0,
            width,
        });
        let result = Ok(Self(slf.borrow().0.clone().outline(outline)));
        same_drawable(slf, result)
    }
    /// Frosted glass; see `gaanim_core.pyi`.
    #[pyo3(signature = (blur=0.25, *, saturation=1.4, refraction=0.08, edge=0.3, dispersion=0.0, bevel=0.12, transparency=1.0, twist=0.0))]
    #[allow(clippy::too_many_arguments)]
    fn glass<'py>(
        slf: &Bound<'py, Self>,
        blur: f64,
        saturation: f64,
        refraction: f64,
        edge: f64,
        dispersion: f64,
        bevel: f64,
        transparency: f64,
        twist: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        if !twist.is_finite() || twist.abs() > 2.0 {
            return Err(PyValueError::new_err("twist goes from -2 to 2"));
        }
        let glass = gaanim_api::canvas::Glass {
            blur,
            saturation,
            refraction,
            edge,
            dispersion,
            bevel,
            transparency,
            twist,
        };
        let values = [
            blur,
            saturation,
            refraction,
            edge,
            dispersion,
            bevel,
            transparency,
        ];
        if values
            .iter()
            .any(|value| !value.is_finite() || *value < 0.0)
        {
            return Err(PyValueError::new_err(
                "glass needs finite, non-negative blur, saturation, refraction, edge, dispersion, bevel and transparency",
            ));
        }
        if edge > 1.0 || dispersion > 1.0 || transparency > 1.0 {
            return Err(PyValueError::new_err(
                "edge, dispersion and transparency go from 0 to 1",
            ));
        }
        let handle = slf.borrow().0.clone();
        same_drawable(slf, Ok(Self(handle.glass(Some(glass)))))
    }
    /// Clear lens-like glass; see `gaanim_core.pyi`.
    #[pyo3(signature = (*, refraction=1.0, dispersion=0.12, bevel=0.6, blur=0.04, edge=0.8, saturation=1.4, transparency=0.92, twist=0.6))]
    #[allow(clippy::too_many_arguments)]
    fn liquid_glass<'py>(
        slf: &Bound<'py, Self>,
        refraction: f64,
        dispersion: f64,
        bevel: f64,
        blur: f64,
        edge: f64,
        saturation: f64,
        transparency: f64,
        twist: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        Self::glass(
            slf,
            blur,
            saturation,
            refraction,
            edge,
            dispersion,
            bevel,
            transparency,
            twist,
        )
    }
    /// A plain blur of what is behind; see `gaanim_core.pyi`.
    #[pyo3(signature = (radius=0.25, *, saturation=1.0))]
    fn backdrop_blur<'py>(
        slf: &Bound<'py, Self>,
        radius: f64,
        saturation: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        Self::glass(slf, radius, saturation, 0.0, 0.0, 0.0, 0.12, 1.0, 0.0)
    }
    /// Remove the glass or backdrop blur.
    fn no_glass<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = slf.borrow().0.clone();
        same_drawable(slf, Ok(Self(handle.glass(None))))
    }
    /// Show the drawable only through a track matte; see `gaanim_core.pyi`.
    #[pyo3(signature = (source, mode="alpha"))]
    fn matte<'py>(
        slf: &Bound<'py, Self>,
        source: Option<PyRef<'py, PyDrawable>>,
        mode: &str,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        use gaanim_api::canvas::MatteMode;
        let mode = match mode {
            "alpha" => MatteMode::Alpha,
            "alpha_inverted" => MatteMode::AlphaInverted,
            "luma" => MatteMode::Luma,
            "luma_inverted" => MatteMode::LumaInverted,
            other => {
                return Err(PyValueError::new_err(format!(
                    "unknown matte mode {other:?}; use \"alpha\", \"alpha_inverted\", \"luma\" or \"luma_inverted\""
                )));
            }
        };
        let handle = slf.borrow().0.clone();
        let result = handle
            .matte(source.as_ref().map(|source| &source.0), mode)
            .map(Self)
            .map_err(PyValueError::new_err);
        same_drawable(slf, result)
    }
    /// Apply cap, join, miter, and dash geometry from a reusable StrokeStyle.
    fn stroke_style<'py>(
        slf: &Bound<'py, Self>,
        style: PyStrokeStyle,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().stroke_style_impl(style);
        same_drawable(slf, result)
    }
    fn no_stroke<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().no_stroke_impl();
        same_drawable(slf, result)
    }
    /// Add a theme class; calls may be chained and later classes win.
    fn style_class<'py>(slf: &Bound<'py, Self>, name: &str) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().style_class_impl(name);
        same_drawable(slf, result)
    }
    /// Add a cached soft outer glow.
    #[pyo3(signature = (color, radius=0.16, intensity=1.0))]
    fn glow<'py>(
        slf: &Bound<'py, Self>,
        color: PyColor,
        radius: f64,
        intensity: f32,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().glow_impl(color, radius, intensity);
        same_drawable(slf, result)
    }
    /// Show only part of the drawn path.
    #[pyo3(signature = (start=None, end=None, offset=None, mode=None))]
    fn trim<'py>(
        slf: &Bound<'py, Self>,
        start: Option<f64>,
        end: Option<f64>,
        offset: Option<f64>,
        mode: Option<&str>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().trim_impl(start, end, offset, mode);
        same_drawable(slf, result)
    }
    /// Apply a cached soft vector blur.
    #[pyo3(signature = (sigma=0.04))]
    fn blur<'py>(slf: &Bound<'py, Self>, sigma: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().blur_impl(sigma);
        same_drawable(slf, result)
    }
    /// Add a cached soft shadow behind the drawable.
    #[pyo3(signature = (color, x=0.08, y=-0.08, blur=0.06))]
    fn shadow<'py>(
        slf: &Bound<'py, Self>,
        color: PyColor,
        x: f64,
        y: f64,
        blur: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().shadow_impl(color, x, y, blur);
        same_drawable(slf, result)
    }
    /// Remove glow, blur, and shadow from the drawable.
    fn no_effects<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().no_effects_impl();
        same_drawable(slf, result)
    }
    /// Draw arrowheads or dots on the ends of the path.
    #[pyo3(signature = (end=Some("arrow"), start=None, *, length=None, width=None))]
    fn tip<'py>(
        slf: &Bound<'py, Self>,
        end: Option<&str>,
        start: Option<&str>,
        length: Option<f64>,
        width: Option<f64>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().tip_impl(end, start, length, width);
        same_drawable(slf, result)
    }
    /// Composite the drawable with what is drawn beneath it.
    #[pyo3(signature = (mode="normal"))]
    fn blend<'py>(slf: &Bound<'py, Self>, mode: &str) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().blend_impl(mode);
        same_drawable(slf, result)
    }
    /// Shape the stroke width along the path; None restores the plain pen.
    fn stroke_profile<'py>(
        slf: &Bound<'py, Self>,
        profile: Option<Vec<(f64, f64)>>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().stroke_profile_impl(profile);
        same_drawable(slf, result)
    }
    /// Taper the stroke to a point at its start and end.
    #[pyo3(signature = (start=0.2, end=0.2))]
    fn stroke_taper<'py>(
        slf: &Bound<'py, Self>,
        start: f64,
        end: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().stroke_taper_impl(start, end);
        same_drawable(slf, result)
    }
    /// Emit `count` particles from this particle emitter at the cursor.
    fn burst<'py>(slf: &Bound<'py, Self>, count: u32) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().burst_impl(count);
        same_drawable(slf, result)
    }
    /// Show the first `count` copies of a `repeat` or `duplicate` group.
    fn count<'py>(slf: &Bound<'py, Self>, count: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().count_impl(count);
        same_drawable(slf, result)
    }
    /// Set every vertex of a polygon or polyline at once.
    fn points<'py>(slf: &Bound<'py, Self>, points: Vec<(f64, f64)>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().points_impl(points);
        same_drawable(slf, result)
    }
    /// Stretch the drawable along its velocity and squash it across.
    #[pyo3(signature = (amount=0.1, max_ratio=1.6))]
    fn squash_stretch<'py>(
        slf: &Bound<'py, Self>,
        amount: f64,
        max_ratio: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().squash_stretch_impl(amount, max_ratio);
        same_drawable(slf, result)
    }
    /// Whether the scene's motion blur smears this drawable.
    #[pyo3(signature = (enabled=true))]
    fn motion_blur<'py>(slf: &Bound<'py, Self>, enabled: bool) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().motion_blur_impl(enabled);
        same_drawable(slf, result)
    }
    /// Whether the scene's post-process applies to this drawable.
    #[pyo3(signature = (enabled=true))]
    fn post_process<'py>(slf: &Bound<'py, Self>, enabled: bool) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().post_process_impl(enabled);
        same_drawable(slf, result)
    }
    /// Step this drawable's time like stop-motion, `rate` times a second.
    #[pyo3(signature = (rate))]
    fn step_rate<'py>(slf: &Bound<'py, Self>, rate: Option<f64>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().step_rate_impl(rate);
        same_drawable(slf, result)
    }
    /// Trail the drawable with fading copies of itself as it was earlier.
    #[pyo3(signature = (count=5, *, delay=0.04, decay=0.6, hold=false, start=None, end=None))]
    #[allow(clippy::too_many_arguments)]
    fn echo<'py>(
        slf: &Bound<'py, Self>,
        count: u32,
        delay: f64,
        decay: f64,
        hold: bool,
        start: Option<f64>,
        end: Option<f64>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .echo_impl(count, delay, decay, hold, start, end);
        same_drawable(slf, result)
    }
    /// Reveal this drawable behind an edge that sweeps across it as
    /// `reveal` goes from 0 to 1.
    #[pyo3(signature = (reveal, direction=None))]
    fn wipe<'py>(
        slf: &Bound<'py, Self>,
        reveal: &Bound<'py, PyAny>,
        direction: Option<PyDirection>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().wipe_impl(reveal, direction.as_ref());
        same_drawable(slf, result)
    }
    /// Clip this drawable to another drawable's vector outline.
    #[pyo3(signature = (mask, rule="nonzero", invert=false))]
    fn clip<'py>(
        slf: &Bound<'py, Self>,
        mask: &PyDrawable,
        rule: &str,
        invert: bool,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().clip_impl(mask, rule, invert);
        same_drawable(slf, result)
    }
    /// Remove the clipping mask from this drawable.
    fn no_clip<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().no_clip_impl();
        same_drawable(slf, result)
    }
    /// Show inside this closed shape what a second camera sees.
    #[allow(clippy::too_many_arguments)]
    #[pyo3(signature = (frame=None, *, center=None, zoom=None, fit="contain", background=CameraViewBackgroundArg::Canvas, exclude=Vec::new(), layers=Vec::new()))]
    fn camera_view(
        &self,
        frame: Option<PyDrawable>,
        center: Option<Bound<'_, PyAny>>,
        zoom: Option<Bound<'_, PyAny>>,
        fit: &str,
        background: CameraViewBackgroundArg,
        exclude: Vec<PyDrawable>,
        layers: Vec<String>,
    ) -> PyResult<crate::pycamera_view::PyCameraView> {
        crate::custom::ensure_authoring_allowed()?;
        crate::pycamera_view::camera_view(
            &self.0,
            frame.as_ref(),
            center.as_ref(),
            zoom.as_ref(),
            fit,
            background,
            exclude,
            layers,
        )
    }
    /// Show inside this closed shape the scene's 3D content as a 3D camera
    /// of its own sees it, from `eye` toward `target`.
    #[pyo3(signature = (eye, target, *, fov_y=0.75, up=None, background=CameraViewBackgroundArg::Canvas, exclude=Vec::new()))]
    fn camera_view_3d(
        &self,
        eye: Bound<'_, PyAny>,
        target: Bound<'_, PyAny>,
        fov_y: f64,
        up: Option<(f64, f64, f64)>,
        background: CameraViewBackgroundArg,
        exclude: Vec<PyDrawable>,
    ) -> PyResult<crate::pycamera_view::PyCameraView> {
        crate::custom::ensure_authoring_allowed()?;
        crate::pycamera_view::camera_view_3d(&self.0, &eye, &target, fov_y, up, background, exclude)
    }
    /// Remove the camera view shown inside this drawable.
    fn no_camera_view<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().no_camera_view_impl();
        same_drawable(slf, result)
    }
    /// Put this drawable on a view layer, or back on none with `None`.
    fn view_layer<'py>(
        slf: &Bound<'py, Self>,
        name: Option<String>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().view_layer_impl(name);
        same_drawable(slf, result)
    }
    fn set_fill_level<'py>(
        slf: &Bound<'py, Self>,
        level: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().set_fill_level_impl(level);
        same_drawable(slf, result)
    }
    fn opacity<'py>(slf: &Bound<'py, Self>, op: &Bound<'_, PyAny>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().opacity_impl(op);
        same_drawable(slf, result)
    }
    /// Start hidden until an animation in ``scene.play`` shows it.
    fn hidden<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.0.hidden().map_err(PyValueError::new_err)?;
        Ok(slf)
    }
    /// Name this drawable; names are the default key of ``magic_move``.
    fn named<'py>(slf: PyRef<'py, Self>, name: &str) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        if name.trim().is_empty() {
            return Err(PyValueError::new_err("name must not be empty"));
        }
        slf.0.named(name);
        Ok(slf)
    }

    /// The name given with ``named()``, or ``None``.
    #[getter]
    fn name(&self) -> Option<String> {
        self.0.name()
    }

    fn z_index<'py>(slf: &Bound<'py, Self>, z: i32) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().z_index_impl(z);
        same_drawable(slf, result)
    }

    fn z_layer<'py>(slf: &Bound<'py, Self>, name: &str) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().z_layer_impl(name);
        same_drawable(slf, result)
    }

    fn covers_on_purpose<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().covers_on_purpose_impl();
        same_drawable(slf, result)
    }

    fn outside_safe_on_purpose<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().outside_safe_on_purpose_impl();
        same_drawable(slf, result)
    }

    /// Move this object into a Zone (or onto another drawable's box) without
    /// tying it there: its ``anchor`` meets the same anchor of the target,
    /// inset by ``padding`` and shifted by ``offset``. ``fit`` scales it to
    /// the target (``"contain"``, ``"cover"``, ``"stretch"``,
    /// ``"scale_down"``).
    #[pyo3(signature = (target, *, anchor=None, fit=None, padding=None, offset=None))]
    fn place<'py>(
        slf: PyRef<'py, Self>,
        target: &Bound<'py, PyAny>,
        anchor: Option<&Bound<'py, PyAny>>,
        fit: Option<&str>,
        padding: Option<&Bound<'py, PyAny>>,
        offset: Option<&Bound<'py, PyAny>>,
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        let canvas = crate::pyzones::canvas_of(&slf.0)?;
        let placement = crate::pyzones::Placement::parse(&canvas, anchor, fit, padding, offset)?;
        placement.place(&slf.0, crate::pyzones::target_bounds(target)?)?;
        Ok(slf)
    }

    /// Set how this object sits in the box that holds it, like CSS on the
    /// element: ``grow``, ``shrink``, ``basis``, ``align_self``, ``row``,
    /// ``column``, ``row_span``, ``column_span``, ``margin``, ``fit``,
    /// ``anchor``, ``absolute``, ``offset``, and a layout ``width``/``height``
    /// that replaces the object's own. Inside a box already, the box
    /// reflows (over ``duration`` if given).
    #[pyo3(signature = (*, duration=None, advance=true, **props))]
    fn item<'py>(
        slf: PyRef<'py, Self>,
        py: Python<'py>,
        duration: Option<f64>,
        advance: bool,
        props: Option<&Bound<'py, pyo3::types::PyDict>>,
    ) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        if let Some(props) = props {
            for key in props.keys() {
                let key = key.extract::<String>()?;
                if !crate::pylayout::ITEM_KEYS.contains(&key.as_str())
                    && !crate::pylayout::DRAWABLE_ITEM_KEYS.contains(&key.as_str())
                {
                    return Err(pyo3::exceptions::PyTypeError::new_err(format!(
                        "unknown item property {key:?}"
                    )));
                }
            }
        }
        let empty = pyo3::types::PyDict::new(py);
        let props = props.unwrap_or(&empty);
        let handle = slf.0.clone();
        let units = crate::pylayout::Units::of(&handle)?;
        let mut item = handle.layout_item();
        crate::pylayout::apply_item(&mut item, props, &units)?;
        crate::pylayout::apply_item_size(&mut item, props, &units)?;
        handle.set_layout_item(item);
        let duration = match duration {
            Some(value) if !value.is_finite() || value < 0.0 => {
                return Err(pyo3::exceptions::PyValueError::new_err(
                    "duration must be finite and non-negative",
                ));
            }
            Some(value) if value > 0.0 => Some(value),
            _ => None,
        };
        crate::pylayout::reflow_owner_and_advance(&handle, duration, advance);
        Ok(slf)
    }
    /// Link this drawable to a segment or a web address; see
    /// `gaanim_core.pyi`.
    fn link_to<'py>(
        slf: &Bound<'py, Self>,
        target: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let value_error = |error: gaanim_api::canvas::LinkError| {
            pyo3::exceptions::PyValueError::new_err(error.to_string())
        };
        let handle = slf.borrow().0.clone();
        if let Ok(segment) = target.cast::<crate::pycanvas::PySegment>() {
            handle
                .link_to_segment(&segment.borrow().inner)
                .map_err(value_error)?;
        } else if let Ok(text) = target.extract::<String>() {
            handle.link_to(gaanim_api::canvas::LinkSpec::parse(&text).map_err(value_error)?);
        } else {
            return Err(pyo3::exceptions::PyTypeError::new_err(
                "link_to takes a Segment from scene.segment(...) or a web address",
            ));
        }
        Ok(slf.clone().into_any())
    }
    #[pyo3(signature = (x, y=None, anchor=None))]
    fn move_to<'py>(
        slf: &Bound<'py, Self>,
        x: &Bound<'_, PyAny>,
        y: Option<&Bound<'_, PyAny>>,
        anchor: Option<PyAnchor>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().move_to_impl(x, y, anchor);
        same_drawable(slf, result)
    }
    fn move_to_3d<'py>(
        slf: &Bound<'py, Self>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().move_to_3d_impl(x, y, z);
        same_drawable(slf, result)
    }
    fn shift_by<'py>(slf: &Bound<'py, Self>, dx: f64, dy: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().shift_by_impl(dx, dy);
        same_drawable(slf, result)
    }
    fn shift_by_3d<'py>(
        slf: &Bound<'py, Self>,
        dx: f64,
        dy: f64,
        dz: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().shift_by_3d_impl(dx, dy, dz);
        same_drawable(slf, result)
    }
    #[pyo3(signature = (*, offset=(0.0, 0.0), anchor=None))]
    fn billboard<'py>(
        slf: &Bound<'py, Self>,
        offset: (f64, f64),
        anchor: Option<PyAnchor>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().billboard_impl(offset, anchor);
        same_drawable(slf, result)
    }
    /// Deform this drawable and everything in it by a displacement field
    /// from the cursor on; see `gaanim_core.pyi`.
    #[pyo3(signature = (field, *, amount=None, samples=None, region=None))]
    fn deform<'py>(
        slf: &Bound<'py, Self>,
        py: Python<'py>,
        field: &Bound<'py, PyAny>,
        amount: Option<&Bound<'py, PyAny>>,
        samples: Option<&Bound<'py, PyAny>>,
        region: Option<((f64, f64, f64), (f64, f64, f64))>,
    ) -> PyResult<Bound<'py, PyAny>> {
        crate::custom::ensure_authoring_allowed()?;
        let handle = slf.borrow().0.clone();
        let scale = match amount {
            Some(amount) => extract_scalar_source_for_drawable(amount.clone(), &handle)?,
            None => 1.0.into(),
        };
        let (samples, region) = deform_options(samples, region)?;
        let grid = handle
            .deform_grid(samples, region)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        let values = sampled_field(py, field, &grid)?;
        handle
            .deform(values, scale)
            .map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(slf.clone().into_any())
    }
    #[pyo3(signature = (material=None, *, plane=None, origin=None))]
    fn in_3d<'py>(
        slf: &Bound<'py, Self>,
        material: Option<PyMaterial3D>,
        plane: Option<&Bound<'py, PyAny>>,
        origin: Option<(f64, f64, f64)>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().in_3d_impl(material, plane, origin);
        same_drawable(slf, result)
    }
    fn hud<'py>(slf: &Bound<'py, Self>) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().hud_impl();
        same_drawable(slf, result)
    }
    fn scale_to<'py>(
        slf: &Bound<'py, Self>,
        factor: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().scale_to_impl(factor);
        same_drawable(slf, result)
    }
    fn scale_to_3d<'py>(
        slf: &Bound<'py, Self>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().scale_to_3d_impl(x, y, z);
        same_drawable(slf, result)
    }
    fn scale_by<'py>(slf: &Bound<'py, Self>, factor: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().scale_by_impl(factor);
        same_drawable(slf, result)
    }
    fn scale_by_3d<'py>(
        slf: &Bound<'py, Self>,
        x: f64,
        y: f64,
        z: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().scale_by_3d_impl(x, y, z);
        same_drawable(slf, result)
    }
    fn rotate_to<'py>(
        slf: &Bound<'py, Self>,
        radians: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().rotate_to_impl(radians);
        same_drawable(slf, result)
    }
    fn rotate_to_3d<'py>(
        slf: &Bound<'py, Self>,
        x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().rotate_to_3d_impl(x, y, z);
        same_drawable(slf, result)
    }
    fn orient_3d<'py>(
        slf: &Bound<'py, Self>,
        x_axis: (f64, f64, f64),
        y_axis: (f64, f64, f64),
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().orient_3d_impl(x_axis, y_axis);
        same_drawable(slf, result)
    }
    fn rotate_by<'py>(slf: &Bound<'py, Self>, radians: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().rotate_by_impl(radians);
        same_drawable(slf, result)
    }
    fn skew_to<'py>(slf: &Bound<'py, Self>, x: f64, y: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().skew_to_impl(x, y);
        same_drawable(slf, result)
    }
    fn matrix_to<'py>(
        slf: &Bound<'py, Self>,
        matrix: ((f64, f64), (f64, f64)),
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().matrix_to_impl(matrix);
        same_drawable(slf, result)
    }
    fn rotate_by_3d<'py>(
        slf: &Bound<'py, Self>,
        axis: &str,
        radians: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().rotate_by_3d_impl(axis, radians);
        same_drawable(slf, result)
    }
    fn with_pivot<'py>(slf: &Bound<'py, Self>, x: f64, y: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().with_pivot_impl(x, y);
        same_drawable(slf, result)
    }
    fn with_pivot_3d<'py>(
        slf: &Bound<'py, Self>,
        x: f64,
        y: f64,
        z: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().with_pivot_3d_impl(x, y, z);
        same_drawable(slf, result)
    }
    fn pivot<'py>(slf: &Bound<'py, Self>, x: f64, y: f64) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().pivot_impl(x, y);
        same_drawable(slf, result)
    }
    #[pyo3(signature = (reference, direction, spacing=0.24, aligned_edge=None))]
    fn next_to<'py>(
        slf: &Bound<'py, Self>,
        reference: &PyDrawable,
        direction: &PyDirection,
        spacing: f64,
        aligned_edge: Option<PyAnchor>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .next_to_impl(reference, direction, spacing, aligned_edge);
        same_drawable(slf, result)
    }
    #[pyo3(signature = (reference, target_anchor, reference_anchor=None))]
    fn align_to<'py>(
        slf: &Bound<'py, Self>,
        reference: &PyDrawable,
        target_anchor: PyAnchor,
        reference_anchor: Option<PyAnchor>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .align_to_impl(reference, target_anchor, reference_anchor);
        same_drawable(slf, result)
    }
    #[pyo3(signature = (direction, buff=0.24))]
    fn to_edge<'py>(
        slf: &Bound<'py, Self>,
        direction: &PyDirection,
        buff: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().to_edge_impl(direction, buff);
        same_drawable(slf, result)
    }
    #[pyo3(signature = (corner, buff=0.24))]
    fn to_corner<'py>(
        slf: &Bound<'py, Self>,
        corner: PyAnchor,
        buff: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().to_corner_impl(corner, buff);
        same_drawable(slf, result)
    }
    // -- Reactive methods --

    /// Attach a preset updater that runs every frame.
    fn add_updater(&self, updater: &PyUpdater) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.add_updater(updater.0.clone());
        Ok(())
    }

    /// Attach a generic Python callback updater or deterministic simulation.
    ///
    /// `callback` must be a callable with signature `callback(pos, dt, elapsed) -> (x,y,z)`
    /// where `pos` is the current local `(x,y,z)` position and `dt`/`elapsed` are
    /// seconds. The callback returns the new local position.
    ///
    /// For stateful simulations, pass both `reset` and `fixed_dt`. `reset()` must
    /// restore all Python state captured by `callback`; Gaanim then replays fixed
    /// substeps after timeline seeks and during export.
    ///
    /// Example Lorenz:
    /// ```python
    /// def lorenz(pos, dt, t):
    ///     x,y,z = pos
    ///     dx = 10*(y-x); dy = x*(28-z)-y; dz = x*y - 8/3*z
    ///     # fixed integration step 0.01, repeat 3 substeps per frame for speed
    ///     for _ in range(3):
    ///         x += 0.01*dx; y += 0.01*dy; z += 0.01*dz
    ///         dx = 10*(y-x); dy = x*(28-z)-y; dz = x*y - 8/3*z
    ///     return (x,y,z)
    /// def reset_lorenz():
    ///     pass  # position is restored by Gaanim
    /// dot.add_updater_fn(lorenz, reset=reset_lorenz, fixed_dt=1/600)
    /// ```
    #[pyo3(signature = (callback, *, reset=None, fixed_dt=None))]
    fn add_updater_fn<'py>(
        slf: &Bound<'py, Self>,
        callback: Py<PyAny>,
        reset: Option<Py<PyAny>>,
        fixed_dt: Option<f64>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().add_updater_fn_impl(callback, reset, fixed_dt);
        same_drawable(slf, result)
    }

    /// Remove any updater attached to this entity.
    fn remove_updater(&self) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.remove_updater();
        Ok(())
    }

    /// Drive a property of this drawable along a sampled `(times, values)`
    /// series, evaluated natively as a pure function of timeline time — no
    /// per-frame Python callbacks, and exact under seeks and paused scrubbing.
    ///
    /// `property` selects the driven channel: `"x"`, `"y"`, `"z"`,
    /// `"rotation"` (Z radians), `"scale"` (uniform), `"opacity"`,
    /// `"signal"` (the entity's float signal, composable with expressions),
    /// or `"fill"`, which reads the value in `domain` (the series' range by
    /// default) and picks a color among `colors`.
    /// Translation axes and rotation are relative to the authored pose:
    /// `base + offset + scale * sample`, or with `absolute=True` positions
    /// and angles of their own: `offset + scale * sample`. Scale, opacity, and signal are
    /// absolute: `offset + scale * sample`. `times` are relative to the
    /// timeline cursor where this call is made. Before that cursor the series
    /// leaves the channel to earlier animations (a `fade_in`, an `.animate`
    /// move); past its samples it holds the first/last value. Each property
    /// is an independent channel; driving the same property again takes over
    /// from the new cursor, or replaces the series made at the same cursor.
    ///
    /// ```python
    /// times = [i * 0.02 for i in range(len(accel))]
    /// building.drive_from_samples(times, accel, "x", scale=520.0)
    /// ```
    #[pyo3(signature = (times, values, property = "x", *, interpolation = "linear", scale = 1.0, offset = 0.0, colors = None, domain = None, absolute = false))]
    #[allow(clippy::too_many_arguments)]
    fn drive_from_samples<'py>(
        slf: &Bound<'py, Self>,
        times: Vec<f64>,
        values: &Bound<'_, PyAny>,
        property: &str,
        interpolation: &str,
        scale: f64,
        offset: f64,
        colors: Option<Vec<PyColor>>,
        domain: Option<(f64, f64)>,
        absolute: bool,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().drive_from_samples_impl(
            times,
            values,
            property,
            interpolation,
            scale,
            offset,
            colors,
            domain,
            absolute,
        );
        same_drawable(slf, result)
    }

    /// Copy the source entity's Y position each frame.
    fn bind_y_from(&self, source: &PyDrawable) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.bind_y_from(&source.0);
        Ok(())
    }

    /// Copy the source entity's X position each frame.
    fn bind_x_from(&self, source: &PyDrawable) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.bind_x_from(&source.0);
        Ok(())
    }

    /// Keep this drawable centered on ``source`` each frame.
    fn attach_to(&self, source: &PyDrawable) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.attach_to(&source.0);
        Ok(())
    }

    /// Follow ``source`` while keeping an ``(x, y)`` scene-space offset.
    fn follow_to(&self, source: &PyDrawable, offset: (f64, f64)) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        self.0.follow_to(&source.0, offset.0, offset.1);
        Ok(())
    }

    /// Follow any endpoint and return this drawable for fluent chaining.
    /// With ``delay`` it copies a drawable leader as it was ``delay``
    /// seconds earlier.
    #[pyo3(signature = (source, *, offset=(0.0, 0.0), offset_space="world", delay=0.0, anchor=None))]
    fn follow<'py>(
        slf: &Bound<'py, Self>,
        source: Bound<'_, PyAny>,
        offset: (f64, f64),
        offset_space: &str,
        delay: f64,
        anchor: Option<PyAnchor>,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .follow_impl(source, offset, offset_space, delay, anchor);
        same_drawable(slf, result)
    }

    #[pyo3(signature = (source, *, ratio=1.0, phase=0.0))]
    fn bind_rotation_from<'py>(
        slf: &Bound<'py, Self>,
        source: &PyDrawable,
        ratio: f64,
        phase: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf.borrow().bind_rotation_from_impl(source, ratio, phase);
        same_drawable(slf, result)
    }

    #[pyo3(signature = (source, *, axis=None, scale=1.0))]
    fn bind_translation_from_rotation<'py>(
        slf: &Bound<'py, Self>,
        source: &PyDrawable,
        axis: Option<PyDirection>,
        scale: f64,
    ) -> PyResult<Bound<'py, PyAny>> {
        let result = slf
            .borrow()
            .bind_translation_from_rotation_impl(source, axis, scale);
        same_drawable(slf, result)
    }

    /// Copy selected source axes each frame. ``axes`` accepts ``"x"``,
    /// ``"y"``, ``"xy"`` (the default), or ``"xyz"``.
    #[pyo3(signature = (source, axes="xy"))]
    fn bind_position_from(&self, source: &PyDrawable, axes: &str) -> PyResult<()> {
        crate::custom::ensure_authoring_allowed()?;
        let axes = match axes {
            "x" => gaanim_api::canvas::AxisMask::X,
            "y" => gaanim_api::canvas::AxisMask::Y,
            "xy" => gaanim_api::canvas::AxisMask::XY,
            "xyz" => gaanim_api::canvas::AxisMask::XYZ,
            _ => {
                return Err(PyValueError::new_err(
                    "axes must be one of: 'x', 'y', 'xy', or 'xyz'",
                ));
            }
        };
        self.0.bind_position_from(&source.0, axes);
        Ok(())
    }
}

#[pyclass(name = "Image", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyImage {
    pub(crate) inner: gaanim_api::canvas::DrawableHandle,
}
impl PyImage {
    pub(crate) fn initializer(
        inner: gaanim_api::canvas::DrawableHandle,
    ) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(inner.clone())).add_subclass(Self { inner })
    }
    fn handle(&self) -> gaanim_api::canvas::DrawableHandle {
        self.inner.clone()
    }
}
#[pyclass(name = "Video", module = "gaanim_core", extends = PyDrawable, from_py_object)]
#[derive(Clone, Debug)]
pub struct PyVideo {
    pub(crate) inner: gaanim_api::canvas::VideoClip,
}
impl PyVideo {
    pub(crate) fn initializer(inner: gaanim_api::canvas::VideoClip) -> PyClassInitializer<Self> {
        PyClassInitializer::from(PyDrawable(inner.drawable.clone())).add_subclass(Self { inner })
    }
    fn handle(&self) -> gaanim_api::canvas::DrawableHandle {
        self.inner.drawable.clone()
    }
}
#[pyclass(name = "VideoSegment", module = "gaanim_core", from_py_object)]
#[derive(Clone, Debug)]
pub struct PyVideoSegment {
    pub(crate) inner: gaanim_api::canvas::VideoSegment,
}

// Override fluent base setters once for both classes, retaining the Python identity.
macro_rules! media_drawable_methods {
    ($class:ident, $($extra:item),* $(,)?) => {
        #[pymethods]
        impl $class {

    #[pyo3(signature = (width, height, fit="contain"))]
    fn frame<'py>(slf: PyRef<'py, Self>, width: f64, height: f64, fit: &str) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        let fit = match fit { "contain" => gaanim_api::canvas::ImageFit::Contain, "cover" => gaanim_api::canvas::ImageFit::Cover, "stretch" => gaanim_api::canvas::ImageFit::Stretch, _ => return Err(PyValueError::new_err("fit must be 'contain', 'cover', or 'stretch'")) };
        slf.handle().frame(width, height, fit).map_err(PyValueError::new_err)?;
        Ok(slf)
    }
    #[pyo3(signature = (x, y, width, height, *, normalized=false))]
    fn crop<'py>(slf: PyRef<'py, Self>, x: f64, y: f64, width: f64, height: f64, normalized: bool) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.handle().crop(x, y, width, height, normalized).map_err(PyValueError::new_err)?;
        Ok(slf)
    }
    fn quality<'py>(slf: PyRef<'py, Self>, value: &str) -> PyResult<PyRef<'py, Self>> {
        crate::custom::ensure_authoring_allowed()?;
        slf.handle().quality(crate::pycanvas::image_quality(value)?).map_err(PyValueError::new_err)?;
        Ok(slf)
    }
    /// A point at a source pixel that follows the frame, crop and transforms.
    #[pyo3(signature = (x, y, *, normalized=false))]
    fn point_ref(&self, x: f64, y: f64, normalized: bool) -> PyResult<crate::pycanvas::PyPointRef> {
        crate::custom::ensure_authoring_allowed()?;
        self.handle()
            .media_point(x, y, normalized)
            .map(crate::pycanvas::PyPointRef)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }
    /// An invisible drawable over source pixels that follows the frame, crop and transforms.
    #[pyo3(signature = (x, y, width, height, *, normalized=false))]
    fn region(&self, x: f64, y: f64, width: f64, height: f64, normalized: bool) -> PyResult<PyDrawable> {
        crate::custom::ensure_authoring_allowed()?;
        self.handle()
            .media_region(x, y, width, height, normalized)
            .map(PyDrawable)
            .map_err(|error| PyValueError::new_err(error.to_string()))
    }
    #[getter]
    fn source_width(&self) -> PyResult<u32> { crate::custom::ensure_authoring_allowed()?; self.handle().source_width().map_err(PyValueError::new_err) }
    #[getter]
    fn source_height(&self) -> PyResult<u32> { crate::custom::ensure_authoring_allowed()?; self.handle().source_height().map_err(PyValueError::new_err) }

    fn fill<'py>(slf: PyRef<'py, Self>, paint: PyPaint) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).fill_impl(paint)?;
        Ok(slf)
    }

    fn no_fill<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).no_fill_impl()?;
        Ok(slf)
    }

    #[pyo3(signature = (paint, width, *, align=None, scale_with_object=None))]
    fn stroke<'py>(
        slf: PyRef<'py, Self>,
        paint: PyPaint,
        width: f64,
        align: Option<&str>,
        scale_with_object: Option<bool>,
    ) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).stroke_impl(paint, width, align, scale_with_object)?;
        Ok(slf)
    }

    fn stroke_style<'py>(slf: PyRef<'py, Self>, style: PyStrokeStyle) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).stroke_style_impl(style)?;
        Ok(slf)
    }

    fn no_stroke<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).no_stroke_impl()?;
        Ok(slf)
    }

    fn style_class<'py>(slf: PyRef<'py, Self>, name: &str) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).style_class_impl(name)?;
        Ok(slf)
    }
    #[pyo3(signature = (color, radius=0.16, intensity=1.0))]
    fn glow<'py>(slf: PyRef<'py, Self>, color: PyColor, radius: f64, intensity: f32) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).glow_impl(color, radius, intensity)?;
        Ok(slf)
    }
    #[pyo3(signature = (sigma=0.04))]
    fn blur<'py>(slf: PyRef<'py, Self>, sigma: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).blur_impl(sigma)?;
        Ok(slf)
    }
    #[pyo3(signature = (color, x=0.08, y=-0.08, blur=0.06))]
    fn shadow<'py>(slf: PyRef<'py, Self>, color: PyColor, x: f64, y: f64, blur: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).shadow_impl(color, x, y, blur)?;
        Ok(slf)
    }

    fn no_effects<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).no_effects_impl()?;
        Ok(slf)
    }
    #[pyo3(signature = (mode="normal"))]
    fn blend<'py>(slf: PyRef<'py, Self>, mode: &str) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).blend_impl(mode)?;
        Ok(slf)
    }
    #[pyo3(signature = (reveal, direction=None))]
    fn wipe<'py>(slf: PyRef<'py, Self>, reveal: Bound<'py, PyAny>, direction: Option<PyDirection>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).wipe_impl(&reveal, direction.as_ref())?;
        Ok(slf)
    }

    #[pyo3(signature = (mask, rule="nonzero", invert=false))]
    fn clip<'py>(slf: PyRef<'py, Self>, mask: &PyDrawable, rule: &str, invert: bool) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).clip_impl(mask, rule, invert)?;
        Ok(slf)
    }

    fn no_clip<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).no_clip_impl()?;
        Ok(slf)
    }

    fn set_fill_level<'py>(slf: PyRef<'py, Self>, level: &Bound<'py, PyAny>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).set_fill_level_impl(level)?;
        Ok(slf)
    }

    fn opacity<'py>(slf: PyRef<'py, Self>, op: &Bound<'_, PyAny>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).opacity_impl(op)?;
        Ok(slf)
    }

    fn z_index<'py>(slf: PyRef<'py, Self>, z: i32) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).z_index_impl(z)?;
        Ok(slf)
    }
    #[pyo3(signature = (x, y=None, anchor=None))]
    fn move_to<'py>(slf: PyRef<'py, Self>, x: &Bound<'_, PyAny>,
        y: Option<&Bound<'_, PyAny>>,
        anchor: Option<PyAnchor>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).move_to_impl(x, y, anchor)?;
        Ok(slf)
    }

    fn move_to_3d<'py>(slf: PyRef<'py, Self>, x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).move_to_3d_impl(x, y, z)?;
        Ok(slf)
    }

    fn shift_by<'py>(slf: PyRef<'py, Self>, dx: f64, dy: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).shift_by_impl(dx, dy)?;
        Ok(slf)
    }

    fn shift_by_3d<'py>(slf: PyRef<'py, Self>, dx: f64, dy: f64, dz: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).shift_by_3d_impl(dx, dy, dz)?;
        Ok(slf)
    }

    #[pyo3(signature = (*, offset=(0.0, 0.0), anchor=None))]
    fn billboard<'py>(
        slf: PyRef<'py, Self>,
        offset: (f64, f64),
        anchor: Option<PyAnchor>,
    ) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).billboard_impl(offset, anchor)?;
        Ok(slf)
    }

    #[pyo3(signature = (material=None, *, plane=None, origin=None))]
    fn in_3d<'py>(
        slf: PyRef<'py, Self>,
        material: Option<PyMaterial3D>,
        plane: Option<&Bound<'py, PyAny>>,
        origin: Option<(f64, f64, f64)>,
    ) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).in_3d_impl(material, plane, origin)?;
        Ok(slf)
    }

    fn hud<'py>(slf: PyRef<'py, Self>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).hud_impl()?;
        Ok(slf)
    }

    fn scale_to<'py>(slf: PyRef<'py, Self>, factor: &Bound<'_, PyAny>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).scale_to_impl(factor)?;
        Ok(slf)
    }

    fn scale_to_3d<'py>(slf: PyRef<'py, Self>, x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).scale_to_3d_impl(x, y, z)?;
        Ok(slf)
    }

    fn scale_by<'py>(slf: PyRef<'py, Self>, factor: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).scale_by_impl(factor)?;
        Ok(slf)
    }

    fn scale_by_3d<'py>(slf: PyRef<'py, Self>, x: f64, y: f64, z: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).scale_by_3d_impl(x, y, z)?;
        Ok(slf)
    }

    fn rotate_to<'py>(slf: PyRef<'py, Self>, radians: &Bound<'_, PyAny>) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).rotate_to_impl(radians)?;
        Ok(slf)
    }

    fn rotate_to_3d<'py>(slf: PyRef<'py, Self>, x: &Bound<'_, PyAny>,
        y: &Bound<'_, PyAny>,
        z: &Bound<'_, PyAny>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).rotate_to_3d_impl(x, y, z)?;
        Ok(slf)
    }

    fn rotate_by<'py>(slf: PyRef<'py, Self>, radians: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).rotate_by_impl(radians)?;
        Ok(slf)
    }

    fn skew_to<'py>(slf: PyRef<'py, Self>, x: f64, y: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).skew_to_impl(x, y)?;
        Ok(slf)
    }

    fn matrix_to<'py>(slf: PyRef<'py, Self>, matrix: ((f64, f64), (f64, f64))) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).matrix_to_impl(matrix)?;
        Ok(slf)
    }

    fn rotate_by_3d<'py>(slf: PyRef<'py, Self>, axis: &str, radians: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).rotate_by_3d_impl(axis, radians)?;
        Ok(slf)
    }

    fn with_pivot<'py>(slf: PyRef<'py, Self>, x: f64, y: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).with_pivot_impl(x, y)?;
        Ok(slf)
    }

    fn with_pivot_3d<'py>(slf: PyRef<'py, Self>, x: f64, y: f64, z: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).with_pivot_3d_impl(x, y, z)?;
        Ok(slf)
    }

    fn pivot<'py>(slf: PyRef<'py, Self>, x: f64, y: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).pivot_impl(x, y)?;
        Ok(slf)
    }
    #[pyo3(signature = (reference, direction, spacing=0.24, aligned_edge=None))]
    fn next_to<'py>(slf: PyRef<'py, Self>, reference: &PyDrawable,
        direction: &PyDirection,
        spacing: f64,
        aligned_edge: Option<PyAnchor>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).next_to_impl(reference, direction, spacing, aligned_edge)?;
        Ok(slf)
    }
    #[pyo3(signature = (reference, target_anchor, reference_anchor=None))]
    fn align_to<'py>(slf: PyRef<'py, Self>, reference: &PyDrawable,
        target_anchor: PyAnchor,
        reference_anchor: Option<PyAnchor>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).align_to_impl(reference, target_anchor, reference_anchor)?;
        Ok(slf)
    }
    #[pyo3(signature = (direction, buff=0.24))]
    fn to_edge<'py>(slf: PyRef<'py, Self>, direction: &PyDirection, buff: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).to_edge_impl(direction, buff)?;
        Ok(slf)
    }
    #[pyo3(signature = (corner, buff=0.24))]
    fn to_corner<'py>(slf: PyRef<'py, Self>, corner: PyAnchor, buff: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).to_corner_impl(corner, buff)?;
        Ok(slf)
    }
    #[pyo3(signature = (callback, *, reset=None, fixed_dt=None))]
    fn add_updater_fn<'py>(slf: PyRef<'py, Self>, callback: Py<PyAny>,
        reset: Option<Py<PyAny>>,
        fixed_dt: Option<f64>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).add_updater_fn_impl(callback, reset, fixed_dt)?;
        Ok(slf)
    }
    #[pyo3(signature = (times, values, property = "x", *, interpolation = "linear", scale = 1.0, offset = 0.0, colors = None, domain = None, absolute = false))]
    #[allow(clippy::too_many_arguments)]
    fn drive_from_samples<'py>(slf: PyRef<'py, Self>, times: Vec<f64>,
        values: Bound<'py, PyAny>,
        property: &str,
        interpolation: &str,
        scale: f64,
        offset: f64,
        colors: Option<Vec<PyColor>>,
        domain: Option<(f64, f64)>,
        absolute: bool,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).drive_from_samples_impl(times, &values, property, interpolation, scale, offset, colors, domain, absolute)?;
        Ok(slf)
    }
    #[pyo3(signature = (source, *, offset=(0.0, 0.0), offset_space="world", delay=0.0, anchor=None))]
    fn follow<'py>(slf: PyRef<'py, Self>, source: Bound<'_, PyAny>,
        offset: (f64, f64),
        offset_space: &str,
        delay: f64,
        anchor: Option<PyAnchor>,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).follow_impl(source, offset, offset_space, delay, anchor)?;
        Ok(slf)
    }
    #[pyo3(signature = (source, *, ratio=1.0, phase=0.0))]
    fn bind_rotation_from<'py>(slf: PyRef<'py, Self>, source: &PyDrawable, ratio: f64, phase: f64) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).bind_rotation_from_impl(source, ratio, phase)?;
        Ok(slf)
    }
    #[pyo3(signature = (source, *, axis=None, scale=1.0))]
    fn bind_translation_from_rotation<'py>(slf: PyRef<'py, Self>, source: &PyDrawable,
        axis: Option<PyDirection>,
        scale: f64,) -> PyResult<PyRef<'py, Self>> {
        PyDrawable(slf.handle()).bind_translation_from_rotation_impl(source, axis, scale)?;
        Ok(slf)
    }
            $($extra)*
        }
    };
}
media_drawable_methods!(PyImage,);
media_drawable_methods!(
    PyVideo,
    #[getter]
    fn source_duration(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.source_duration())
    },
    #[getter]
    fn frame_rate(&self) -> PyResult<f64> {
        crate::custom::ensure_authoring_allowed()?;
        Ok(self.inner.frame_rate())
    },
    #[pyo3(signature = (*, start, end, speed=None, audio=None, volume=None))]
    fn segment(
        &self,
        start: f64,
        end: f64,
        speed: Option<f64>,
        audio: Option<bool>,
        volume: Option<f64>,
    ) -> PyResult<PyVideoSegment> {
        crate::custom::ensure_authoring_allowed()?;
        self.inner
            .segment(start, end, speed, audio, volume)
            .map(|inner| PyVideoSegment { inner })
            .map_err(|error| match error {
                gaanim_api::canvas::VideoLoadError::Media(_) => {
                    pyo3::exceptions::PyRuntimeError::new_err(error.to_string())
                }
                _ => PyValueError::new_err(error.to_string()),
            })
    }
);
