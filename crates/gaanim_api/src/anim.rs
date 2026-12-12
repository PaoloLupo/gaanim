use gaanim_core::ObjectId;
use gaanim_core::glam::{DQuat, DVec2, DVec3};
use gaanim_core::peniko::Color;
use gaanim_layout::Anchor;
use gaanim_math::RateFunc;

use crate::canvas::CanvasEndpoint;

#[derive(Debug, Clone)]
pub struct PropertySourceTarget {
    pub sources: gaanim_animation::PropertySources,
    pub parameters: Vec<(ObjectId, ObjectId)>,
}

impl PropertySourceTarget {
    pub fn new(sources: gaanim_animation::PropertySources) -> Self {
        let mut parameters = Vec::new();
        for id in sources
            .sources()
            .iter()
            .flat_map(|source| source.parameter_ids())
        {
            if !parameters.iter().any(|(logical, _)| *logical == id) {
                parameters.push((id, id));
            }
        }
        Self {
            sources,
            parameters,
        }
    }
}

/// An authored source whose live visual bounds can drive derived geometry.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BoundsTarget {
    Drawable(ObjectId),
    TextSelection {
        target: ObjectId,
        fragment: String,
        occurrence: Option<usize>,
    },
}

/// How far, in scene units, `wiggle` shakes its target each way by default.
pub const DEFAULT_WIGGLE_AMPLITUDE: f64 = 0.1;
/// Swings right and left of a default `wiggle`.
pub const DEFAULT_WIGGLE_COUNT: u32 = 3;
/// How much `indicate` grows its target by default.
pub const DEFAULT_INDICATE_SCALE: f64 = 1.2;

/// Order in which the items or groups of a staggered draw animation start.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum DrawOrder {
    #[default]
    Forward,
    Reverse,
    /// Middle first, then outward; groups equally far from the middle start
    /// together.
    Center,
    /// A pseudo-random permutation fixed by the number of groups and the
    /// seed, so seeks, snapshots, and exports agree.
    Random,
}

#[derive(Debug, Clone, Default)]
pub struct DrawAnimationConfig {
    pub stroke_width: Option<f64>,
    pub lag_ratio: Option<f64>,
    pub pen_tip: bool,
    /// Text unit whose glyphs start together (`write(by=...)`).
    pub reveal_unit: gaanim_text::prelude::TextRevealUnit,
    pub order: DrawOrder,
    /// Seed of the `Random` order's permutation.
    pub seed: u64,
    /// Glyph groups in reading order, resolved from `reveal_unit` when the
    /// scene is compiled. `None` staggers every drawn item on its own.
    pub groups: Option<Vec<Vec<ObjectId>>>,
}

/// How `move_along` travels its path.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct PathFollowOptions {
    /// Turn the object along the path tangent, plus this offset in radians.
    pub orient: Option<f64>,
    /// Portion of the path to travel, as arc-length fractions; `start > end`
    /// travels it backwards.
    pub start: f64,
    pub end: f64,
}

impl Default for PathFollowOptions {
    fn default() -> Self {
        Self {
            orient: None,
            start: 0.0,
            end: 1.0,
        }
    }
}

/// Typed targets collected by `DrawableHandle::animate()`.
///
/// Each populated channel is expanded into an ordinary timeline animation at
/// compile time, so compound animations retain deterministic seek behavior.
#[derive(Debug, Clone, Default)]
pub struct PropertyAnimation {
    pub source_targets: Vec<PropertySourceTarget>,
    pub translation: Option<PropertyTranslation>,
    pub rotation: Option<PropertyRotation>,
    pub scale: Option<PropertyScale>,
    /// Absolute 2D shear factors.
    pub skew: Option<DVec2>,
    pub opacity: Option<f32>,
    pub fill: Option<gaanim_core::peniko::Brush>,
    pub stroke_color: Option<gaanim_core::peniko::Brush>,
    pub stroke_width: Option<f64>,
    /// Manim-style color shortcut for currently visible vector paints.
    pub visible_color: Option<Color>,
    pub material: Option<(gaanim_scene::Material3D, gaanim_scene::Material3D)>,
    pub fill_level: Option<(f64, f64)>,
    pub media_frame: Option<(gaanim_scene::MediaFrame, gaanim_scene::MediaFrame)>,
    /// Travel the translation along a circular arc turning by this angle.
    pub path_arc: Option<f64>,
    /// Target glow (`Some(None)` removes it).
    pub glow: Option<Option<gaanim_renderer::effects::Glow>>,
    /// Target blur (`Some(None)` removes it).
    pub blur: Option<Option<gaanim_renderer::effects::GaussianBlur>>,
    /// Target drop shadow (`Some(None)` removes it).
    pub shadow: Option<Option<gaanim_renderer::effects::DropShadow>>,
    /// Target dash offset of every stroke, in scene units.
    pub dash_offset: Option<f64>,
    /// Target vertices of a polygon or polyline, reached vertex by vertex
    /// along the path.
    pub points: Option<(Vec<(f64, f64)>, crate::stroke_lens::VertexPath)>,
    /// Copies of a repeater shown, `(from, to)`; a fraction fades the last.
    pub count: Option<(f64, f64)>,
    /// Weights morph targets of imported models' primitives reach: each
    /// primitive, the index of its target and the weight.
    pub morph: Vec<(ObjectId, usize, f32)>,
}

impl PropertyAnimation {
    pub(crate) fn has_effects(&self) -> bool {
        self.glow.is_some() || self.blur.is_some() || self.shadow.is_some()
    }
}

impl PropertyAnimation {
    pub fn is_empty(&self) -> bool {
        self.source_targets.is_empty()
            && self.translation.is_none()
            && self.rotation.is_none()
            && self.scale.is_none()
            && self.skew.is_none()
            && self.opacity.is_none()
            && self.fill.is_none()
            && self.stroke_color.is_none()
            && self.stroke_width.is_none()
            && self.visible_color.is_none()
            && self.material.is_none()
            && self.fill_level.is_none()
            && self.media_frame.is_none()
            && self.dash_offset.is_none()
            && self.points.is_none()
            && self.count.is_none()
            && self.morph.is_empty()
            && !self.has_effects()
    }

    pub(crate) fn is_transform_only(&self) -> bool {
        self.source_targets.is_empty()
            && (self.translation.is_some()
                || self.rotation.is_some()
                || self.scale.is_some()
                || self.skew.is_some())
            && self.opacity.is_none()
            && self.fill.is_none()
            && self.stroke_color.is_none()
            && self.stroke_width.is_none()
            && self.visible_color.is_none()
            && self.material.is_none()
            && self.fill_level.is_none()
            && self.media_frame.is_none()
            && self.dash_offset.is_none()
            && self.points.is_none()
            && self.count.is_none()
            && self.morph.is_empty()
            && !self.has_effects()
    }
}

#[derive(Debug, Clone, Copy)]
pub enum PropertyTranslation {
    To(DVec3),
    ToAnchor {
        to: DVec3,
        anchor: Anchor,
    },
    /// A text placed as `Text.move_to` places it: the first baseline at
    /// `horizontal` (-1 left, 0 center, 1 right) of its bounds, or the
    /// visual center of a multiline block when `center_multiline`.
    ToTextAnchor {
        to: DVec3,
        horizontal: f64,
        center_multiline: bool,
    },
    By(DVec3),
    ToAnchorPoint(crate::canvas::AnchorPoint),
}

#[derive(Debug, Clone, Copy)]
pub enum PropertyRotation {
    To(DQuat),
    By2D { radians: f64, pivot: Option<DVec3> },
    By3D(DQuat),
}

#[derive(Debug, Clone, Copy)]
pub enum PropertyScale {
    To(DVec3),
    Uniform(f64),
    By(DVec3),
}

/// The pose or effect at the hidden end of an entrance or exit.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum Appearance {
    FadeShift(DVec3),
    Slide(DVec3),
    Fly(DVec3),
    Zoom,
    Pop,
    Bounce,
    Spin,
    /// Scale from (or to) zero around a point of the bounding box.
    Elastic {
        amplitude: f64,
        period: f64,
        pivot: DVec3,
    },
    /// Travel to an offset while turning by the signed angle in radians.
    Roll {
        offset: DVec3,
        angle: f64,
    },
    /// Turn about a side or corner, fading at the displaced end.
    Swing {
        pivot: DVec3,
        angle: f64,
    },
    /// Perspective projection of a quarter turn about the x or y axis.
    Flip {
        around_y: bool,
        perspective: f64,
        pivot: DVec3,
    },
    /// A horizontal RGB glitch, strongest at the hidden end.
    Glitch {
        intensity: f64,
        seed: u32,
    },
    /// Largest cell in pixels at a target texture height of 1080.
    Pixelate(f64),
    /// Reveal cells in a fixed, seeded order. Same units as Pixelate.
    Dissolve {
        grain: f64,
        seed: u32,
    },
    /// Each cell splits into two independently spinning triangular shards.
    Shatter {
        columns: u8,
        rows: u8,
        spread: f64,
        seed: u32,
    },
    /// Staggered rectangular tiles approach from scattered positions.
    Assemble {
        columns: u8,
        rows: u8,
        spread: f64,
        seed: u32,
    },
    /// Grains of the original ink drift along this scene-space offset.
    Dust {
        offset: DVec3,
        grain: f64,
        seed: u32,
    },
    /// A wave of four-point glints over the ink, sized in scene units.
    Sparkle {
        size: f64,
        seed: u32,
    },
    /// Short seeded pulses of the drawable's authored opacity.
    Flicker {
        flashes: u8,
        seed: u32,
    },
    Blur(f64),
    ShrinkPoint(DVec3),
    ShrinkEdge(DVec3),
    Wipe(DVec3),
    Iris,
    /// Open from the center along the y axis when vertical, otherwise x.
    Split {
        vertical: bool,
    },
    /// Open each of the equally spaced strips around its own center.
    Blinds {
        vertical: bool,
        bands: u8,
    },
}

impl Appearance {
    pub fn uses_clip(self) -> bool {
        matches!(
            self,
            Self::Wipe(_) | Self::Iris | Self::Split { .. } | Self::Blinds { .. }
        )
    }
}

/// High-level, developer-friendly animation types that do not require explicitly defining
/// the initial "from" properties (resolved dynamically at timeline playback scheduling).
#[derive(Debug, Clone)]
pub enum AnimationType {
    PropertySource(PropertySourceTarget),
    /// Typewriter, backspace, retype or scramble motion of a Text
    /// (see [`crate::text_motion`]).
    TextMotion(crate::text_motion::TextMotion),
    /// Pure extension callback with explicitly owned property channels.
    CustomProperties(gaanim_animation::CustomAnimation),
    /// Keyframes, a throw or an inertial glide, played from the target's
    /// state when it starts (see [`gaanim_animation::motion`]).
    Motion(gaanim_animation::motion::Motion),
    /// Several typed property targets evaluated concurrently.
    Properties(PropertyAnimation),
    /// Fill/opacity targets applied only to glyphs resolved by a text selection.
    TextSelectionProperties {
        fragment: String,
        occurrence: Option<usize>,
        properties: PropertyAnimation,
    },
    CameraState {
        from: gaanim_animation::CameraStateSource,
        to: gaanim_animation::CameraStateSource,
        /// Turn about the target rather than ease the eye straight.
        orbit: bool,
    },
    CameraPosition {
        to: DVec3,
    },
    CameraPositionSource {
        target: CanvasEndpoint,
    },
    CameraZoom {
        to: f64,
        interpolation: gaanim_math::ZoomInterpolation,
    },
    CameraZoomSource {
        to: gaanim_animation::ScalarSource,
        interpolation: gaanim_math::ZoomInterpolation,
    },
    CameraRotation {
        to: DQuat,
    },
    CameraRotationSource {
        to: gaanim_animation::ScalarSource,
    },
    CameraFrame {
        target: ObjectId,
        margin: f64,
        interpolation: gaanim_math::ZoomInterpolation,
    },
    CameraFrameMany {
        targets: Vec<ObjectId>,
        margins: [f64; 4],
        dynamic: bool,
        interpolation: gaanim_math::ZoomInterpolation,
    },
    CameraFollow {
        target: ObjectId,
    },
    CameraFollowEndpoint {
        target: CanvasEndpoint,
        offset: DVec3,
        offset_space: gaanim_animation::FollowOffsetSpace,
        lag: f64,
        /// Turn the camera toward the endpoint where it stands, instead of
        /// moving it.
        turn: bool,
    },
    CameraShake {
        amplitude: f64,
        frequency: f64,
        /// Trauma/noise model; `None` keeps the legacy sine shake.
        trauma: Option<gaanim_math::TraumaShake>,
    },
    CameraLookAt {
        eye: DVec3,
        target: DVec3,
        up: DVec3,
    },
    /// Aim the camera at `target` from `eye`, or from where it stands.
    CameraLookAtSource {
        eye: Option<CanvasEndpoint>,
        target: CanvasEndpoint,
        up: DVec3,
    },
    CameraOrbit {
        delta_yaw: f64,
        delta_pitch: f64,
        /// Factor on the eye's distance from the target, reached along the orbit.
        dolly: f64,
    },
    CameraPerspective {
        fov_y: f64,
        near: f64,
        far: f64,
    },
    CameraOrthographic {
        zoom: f64,
    },
    CameraReset,
    CameraDolly {
        factor: f64,
    },
    /// Move the 2D camera along the path of `route`, as `move_along` moves a
    /// drawable; `follow.orient` turns the view with the path.
    CameraFollowPath {
        route: ObjectId,
        follow: PathFollowOptions,
    },
    /// A fast pan to `target`, eased hard at both ends; `blur` gives its
    /// frames a motion blur window.
    CameraWhipPan {
        target: CanvasEndpoint,
        blur: bool,
    },
    /// Move where a perspective camera draws the center of its view, in
    /// scene units of the frame (`gaanim_math::Camera::lens_shift`).
    CameraLensShift {
        to: DVec2,
    },
    /// Change the depth of field of parallax layers; `None` keeps a value.
    CameraDepthOfField {
        focus: Option<f64>,
        aperture: Option<f64>,
        max_blur: Option<f64>,
    },
    /// Dolly to `factor` times the distance from the look-at target while
    /// the field of view keeps the target's plane the same size.
    CameraDollyZoom {
        factor: f64,
    },
    /// An animation of an imported glTF model (`DrawableHandle::animation`):
    /// a play of clip `clip` that its lens evaluates from time alone.
    GltfAnimation {
        animations: std::sync::Arc<gaanim_objects::gltf::GltfAnimations>,
        clip: usize,
        speed: f64,
        looped: bool,
        reverse: bool,
        transition: f64,
        start_time: f64,
    },
    TranslateTo {
        to: DVec3,
    },
    /// Translate so a selected local bounds anchor reaches a scene-space point.
    TranslateAnchorTo {
        to: DVec3,
        anchor: Anchor,
    },
    /// Translate the center to an anchor point on another drawable.
    TranslateToAnchorPoint {
        point: crate::canvas::AnchorPoint,
    },
    TranslateBy {
        delta: DVec3,
    },
    RotateTo {
        to: DQuat,
    },
    RotateBy {
        angle_radians: f64,
        pivot: Option<DVec3>,
    },
    RotateBy3D {
        delta: DQuat,
    },
    ScaleTo {
        to: DVec3,
    },
    ScaleUniform {
        factor: f64,
    },
    ScaleBy3D {
        factor: DVec3,
    },
    /// Absolute 2D shear factors; see `SpatialTransform::skew`.
    SkewTo {
        to: DVec2,
    },
    FadeTo {
        to: f32,
    },
    Appearance {
        style: Appearance,
        exit: bool,
    },
    FadeIn,
    FadeOut,
    /// Fade in while translating from an offset to the drawable's position.
    FadeInFrom {
        offset: DVec3,
    },
    FillColorTo {
        to: Color,
    },
    FillPaintTo {
        to: gaanim_core::peniko::Brush,
    },
    StrokePaintTo {
        to: gaanim_core::peniko::Brush,
    },
    StrokeColorTo {
        to: Color,
    },
    StrokeWidthTo {
        to: f64,
    },
    Material3DTo {
        from: gaanim_scene::Material3D,
        to: gaanim_scene::Material3D,
    },
    /// Interpolate a Scene.fill_level normalized amount.
    MediaFrameTo {
        from: gaanim_scene::MediaFrame,
        to: gaanim_scene::MediaFrame,
    },
    FillLevelTo {
        from: f64,
        to: f64,
    },
    /// Sweep a chart's pie or donut slice from `from` to `to`, angles and
    /// radii interpolated; see [`gaanim_math::ArcSlice`].
    ArcSweepTo {
        from: gaanim_math::ArcSlice,
        to: gaanim_math::ArcSlice,
    },
    /// Interpolate renderer effects; `None` leaves an effect unchanged and
    /// `Some(None)` fades it out.
    EffectsTo {
        glow: Option<Option<gaanim_renderer::effects::Glow>>,
        blur: Option<Option<gaanim_renderer::effects::GaussianBlur>>,
        shadow: Option<Option<gaanim_renderer::effects::DropShadow>>,
    },
    /// Move the weights of imported models' morph targets: each primitive,
    /// the index of its target and the weight it reaches.
    MorphWeightsTo {
        weights: Vec<(ObjectId, usize, f32)>,
    },
    /// Move each vertex of a polygon or polyline along `path` to its new
    /// position, in the coordinates the shape was declared in.
    PathPointsTo {
        points: Vec<(f64, f64)>,
        path: crate::stroke_lens::VertexPath,
    },
    /// Rotate, scale and skew about the scene point `pivot` from now on,
    /// without moving the drawable.
    PivotTo {
        pivot: DVec3,
    },
    /// Show `to` copies of a repeater group instead of `from`; the
    /// fractional part fades the next copy.
    CountTo {
        from: f64,
        to: f64,
    },
    /// Emit `count` particles at once from a particle emitter, at the start
    /// of the animation; its duration only holds the cursor.
    ParticleBurst {
        count: u32,
    },
    /// Move the dash pattern of every drawn stroke to `to` (scene units).
    DashOffsetTo {
        to: f64,
    },
    /// Trim the drawn path (and its descendants') to `[start, end]` shifted
    /// by `offset`; `None` keeps the current value. `sequential` measures
    /// the window over all sub-paths instead of within each.
    PathTrim {
        start: Option<f64>,
        end: Option<f64>,
        offset: Option<f64>,
        sequential: Option<bool>,
    },
    /// Move and resize a live surrounding rectangle between object sets.
    SurroundingRectRetarget {
        from: Vec<BoundsTarget>,
        to: Vec<BoundsTarget>,
    },
    /// Manim-style `Write`: progressively draw the target's path(s) along
    /// their arc length, then cross-fade the fill in once the outline is
    /// complete. This produces the characteristic "pen draws the object,
    /// then ink fills it" effect that Manim's `Write` is known for.
    ///
    /// Internally, each item gets a triplet of clips scheduled on the
    /// default track:
    ///
    /// 1. A `FillDrawProgress` hold (`0 -> 0`) spanning the draw phase.
    ///    This is the authoritative reset that guarantees the fill is
    ///    hidden from the very first frame of every Write — even if a
    ///    previous Write left the component at 1.0, the hold lens runs
    ///    at `item_start` and overwrites it to 0.0.
    /// 2. A `PathCompletion` (`0 -> 1`) over the draw phase. The lens
    ///    trims the cached `PathSource` along its arc length, producing
    ///    the progressive pen-stroke effect.
    /// 3. A `FillDrawProgress` cross-fade (`0 -> 1`) over the fade
    ///    phase, starting right after the draw completes. The renderer
    ///    reads this component and modulates the fill brush's color
    ///    alpha uniformly (works for Solid / Gradient / Image brushes).
    ///
    /// - If the target has children (text root, equation root, group),
    ///   each child gets its own staggered sub-clip triplet. The
    ///   per-item timeline math is
    ///   `item_duration = duration / (1 + (n - 1) * lag_ratio)` and the
    ///   lag step is `item_duration * lag_ratio`, so the next child
    ///   starts when the previous one is `lag_ratio` (default 0.5)
    ///   through its total duration.
    /// - If the target has no children, a single sub-clip triplet is
    ///   scheduled on the target itself.
    /// - The draw phase occupies ~70% of each item's duration; the
    ///   fill cross-fade occupies the remaining ~30%.
    /// - The `stroke_width` controls the outline thickness used during the
    ///   draw phase (defaults to the target's existing stroke width).
    Write {
        config: DrawAnimationConfig,
    },
    Create {
        config: DrawAnimationConfig,
    },
    /// Mesh-friendly creation: fade and grow from zero scale in parallel.
    Create3D,
    Uncreate {
        config: DrawAnimationConfig,
    },
    Unwrite {
        config: DrawAnimationConfig,
    },
    GrowFromCenter,
    ShrinkToCenter,
    SpinInFromNothing,
    Indicate {
        color: Option<Color>,
        scale_factor: f64,
    },
    /// Structured transition between complete Text objects.
    TextTransition {
        target: ObjectId,
        copy: bool,
        semantic_pairs: Vec<(String, Option<usize>, String, Option<usize>)>,
    },
    /// Deferred operation over selected glyphs without changing hierarchy.
    TextSelection {
        fragment: String,
        occurrence: Option<usize>,
        effect: TextSelectionEffect,
    },
    /// Morph or copy between two local selections.
    TextSelectionTransform {
        target: ObjectId,
        source_fragment: String,
        source_occurrence: Option<usize>,
        target_fragment: String,
        target_occurrence: Option<usize>,
        copy: bool,
    },
    /// Edit the body of a code block into `target`, the body of its next
    /// source: the tokens that `from` and `to` share slide to their new
    /// places, the others leave or enter (see [`gaanim_text::code_diff`]),
    /// and `target` takes over at the end.
    CodeEdit {
        target: ObjectId,
        from: std::sync::Arc<str>,
        to: std::sync::Arc<str>,
    },
    /// An effect on the glyphs of a code block's body that draw `ranges`,
    /// byte ranges of `source`, the code the body shows.
    CodeSelection {
        source: std::sync::Arc<str>,
        ranges: Vec<std::ops::Range<usize>>,
        effect: CodeSelectionEffect,
    },
    /// Fade out the source and fade in the target concurrently.
    FadeTransform {
        target: ObjectId,
    },
    /// Morph the source into the target's visual state while preserving the
    /// source ObjectId, so later animations continue from the morphed result.
    /// Between hierarchies, `pairs` are the `(source, target)` parts that
    /// share a name or SVG id; the scene fills them in when it compiles.
    Transform {
        target: ObjectId,
        pairs: Vec<(ObjectId, ObjectId)>,
    },
    /// Morph the source into the target, then hide the source and reveal the
    /// actual target object at the end of the animation.
    ReplacementTransform {
        target: ObjectId,
    },
    /// Keyed "magic move" from the source hierarchy to `target`: each
    /// `(source, target)` pair morphs position, size, color and shape, other
    /// visual leaves appear or disappear as `unmatched` says, and the target
    /// hierarchy takes over at the end.
    MagicMove {
        target: ObjectId,
        pairs: Vec<(ObjectId, ObjectId)>,
        unmatched: crate::canvas::MagicMoveUnmatched,
    },
    /// A sideways shake: `count` swings right and left, `amplitude` scene
    /// units each way, back at rest at the end.
    Wiggle {
        amplitude: f64,
        count: u32,
    },
    /// Scale from 0 at a specific anchor point, growing to full size.
    GrowFromPoint {
        px: f64,
        py: f64,
    },
    /// Scale from 0 while the bounding-box point in `direction` stays fixed.
    /// Axis directions pin an edge midpoint, diagonals pin a corner.
    GrowFromEdge {
        direction: gaanim_core::glam::DVec3,
    },
    /// Scale a camera view's frame so the view it frames on `screen` reaches
    /// `zoom`, measured with `fit` against both sizes at the cursor.
    CameraViewZoomTo {
        screen: ObjectId,
        zoom: f64,
        fit: gaanim_renderer::effects::CameraViewFit,
    },
    /// Grow a camera view screen out of the region its camera sees (`out`), or
    /// shrink it back into that region. `zoom` names the parameter holding the
    /// view's explicit zoom and whether it holds its natural logarithm; without
    /// it the region is `frame`'s bounds. `focus` is the anchor the frame
    /// follows (object, normalized bounds point, local offset), which sets the
    /// region's center instead of the frame's authored place. `companions`
    /// (an inset's frame and connectors) enter and leave with the screen.
    CameraViewPop {
        frame: ObjectId,
        focus: Option<(ObjectId, DVec3, DVec3)>,
        zoom: Option<(ObjectId, bool)>,
        out: bool,
        companions: Vec<ObjectId>,
    },
    /// Draw the outline first (like Write) then fill in.
    DrawBorderThenFill {
        config: DrawAnimationConfig,
    },
    /// Move the target's translation along a Bézier path. The path is
    /// sampled at the rate-function-eased `t` and the target's world
    /// translation is set to the sampled point. Rotation and scale
    /// are unaffected.
    MoveAlongPath {
        path: gaanim_core::kurbo::BezPath,
        path_target: Option<ObjectId>,
        follow: PathFollowOptions,
    },
    /// Move the target along a retained 3D polyline at normalized arc length.
    MoveAlongPath3D {
        points: Vec<DVec3>,
    },
    /// Follow a visible 3D line strip over an arc-length interval.
    MoveAlongPolyline3D {
        path_target: ObjectId,
        points: Vec<[f32; 3]>,
        start: f64,
        end: f64,
    },
    /// Grow a solid arrow from its tail. The tip travels along the straight
    /// or curved spine while the head keeps its authored proportions and the
    /// stroke width stays constant. Non-arrow targets fall back to `Create`.
    GrowArrow,
    /// Interpolate a float signal value to a target.
    SignalFloat {
        to: f64,
    },
    /// Move a float signal through several stops.
    SignalKeyframes(gaanim_animation::motion::ScalarKeyframes),
    /// ShowPassingFlash progressively draws a sliding window of the path.
    ShowPassingFlash {
        time_width: f64,
    },
    /// Turn the target off and on `count` times.
    Blink {
        count: u32,
    },
    /// Ripples spreading from `source`: each ghost (a copy of it, placed where
    /// it is when the animation starts) grows to `max_scale` times its size
    /// while it fades out, `lag` of a ripple after the previous one.
    Broadcast {
        source: ObjectId,
        ghosts: Vec<ObjectId>,
        max_scale: f64,
        lag: f64,
    },
    /// Fade a dimming overlay in to `dim` opacity. Its rate function shapes the
    /// cycle: the default goes there and back.
    Spotlight {
        dim: f64,
    },
    /// Per-unit text range animation (sweep, reveal presets, tracking); see
    /// [`crate::canvas::text_animator`].
    TextAnimator(Box<crate::canvas::text_animator::TextAnimatorSpec>),
    /// Shift a Text laid on a path to `to` along it, as a fraction of the
    /// path's length; see [`crate::canvas::text_path`].
    TextPathOffset {
        to: f64,
    },
}

/// What a selection of a code block does to the glyphs it selects.
#[derive(Debug, Clone)]
pub enum CodeSelectionEffect {
    /// The selected glyphs become opaque and the others fade to `dim`.
    Select { dim: f32 },
    /// A text selection effect on the selected glyphs.
    Text(TextSelectionEffect),
}

#[derive(Debug, Clone)]
pub enum TextSelectionEffect {
    Indicate,
    Pulse,
    Wiggle,
    Wave,
    Highlight,
    Focus,
    Cancel,
    RevealFade,
    RevealWipe,
    RevealFromBelow,
    ConcealFade,
    ConcealWipe,
    ConcealFromBelow,
    ColorTo(Color),
    OpacityTo(f32),
    Brace { label: String, above: bool },
    Annotate { label: String, offset: DVec3 },
    Marker(TextMarkerStyle),
}

pub use crate::builder::text_marker::{MarkerBlend, TextMarkerStyle};

/// A fluent builder for an animation tween clip.
#[derive(Debug, Clone)]
pub struct AnimationBuilder {
    pub target: ObjectId,
    pub anim_type: AnimationType,
    pub duration: f64,
    pub delay: f64,
    pub rate_func: RateFunc,
}

impl AnimationBuilder {
    /// Sets the animation duration in seconds.
    pub fn duration(mut self, sec: f64) -> Self {
        self.duration = sec;
        self
    }

    /// Configures the pacing curve or rate function.
    pub fn rate_func(mut self, f: RateFunc) -> Self {
        self.rate_func = f;
        self
    }

    /// Sets ease curve to a fluid, premium physical Spring simulation.
    pub fn spring(self) -> Self {
        self.rate_func(RateFunc::Spring {
            stiffness: 90.0,
            damping: 12.0,
        })
    }

    /// Sets ease curve to standard cubic-bezier Double Smooth.
    pub fn smooth(self) -> Self {
        self.rate_func(RateFunc::Smooth)
    }

    /// Sets pacing to flat Linear.
    pub fn linear(self) -> Self {
        self.rate_func(RateFunc::Linear)
    }

    pub fn lag_ratio(mut self, lag_ratio: f64) -> Self {
        let lag_ratio = lag_ratio.max(0.0);
        match &mut self.anim_type {
            AnimationType::Write { config }
            | AnimationType::Create { config }
            | AnimationType::Uncreate { config }
            | AnimationType::Unwrite { config }
            | AnimationType::DrawBorderThenFill { config } => {
                config.lag_ratio = Some(lag_ratio);
            }
            _ => {}
        }
        self
    }

    /// Starts the glyphs of each text unit together in a `Write`.
    pub fn reveal_unit(mut self, unit: gaanim_text::prelude::TextRevealUnit) -> Self {
        if let AnimationType::Write { config } = &mut self.anim_type {
            config.reveal_unit = unit;
        }
        self
    }

    pub fn draw_order(mut self, order: DrawOrder) -> Self {
        match &mut self.anim_type {
            AnimationType::Write { config }
            | AnimationType::Create { config }
            | AnimationType::Uncreate { config }
            | AnimationType::Unwrite { config }
            | AnimationType::DrawBorderThenFill { config } => {
                config.order = order;
            }
            AnimationType::TextAnimator(spec) => spec.order = order,
            _ => {}
        }
        self
    }

    /// Seed of the permutation a `Random` draw order follows.
    pub fn draw_seed(mut self, seed: u64) -> Self {
        match &mut self.anim_type {
            AnimationType::Write { config }
            | AnimationType::Create { config }
            | AnimationType::Uncreate { config }
            | AnimationType::Unwrite { config }
            | AnimationType::DrawBorderThenFill { config } => {
                config.seed = seed;
            }
            AnimationType::TextAnimator(spec) => spec.seed = seed,
            _ => {}
        }
        self
    }

    pub fn stroke_width(mut self, stroke_width: f64) -> Self {
        let stroke_width = stroke_width.max(0.0);
        match &mut self.anim_type {
            AnimationType::Write { config }
            | AnimationType::Create { config }
            | AnimationType::Uncreate { config }
            | AnimationType::Unwrite { config }
            | AnimationType::DrawBorderThenFill { config } => {
                config.stroke_width = Some(stroke_width);
            }
            _ => {}
        }
        self
    }

    pub fn with_pen_tip(mut self) -> Self {
        match &mut self.anim_type {
            AnimationType::Write { config }
            | AnimationType::Create { config }
            | AnimationType::Uncreate { config }
            | AnimationType::Unwrite { config }
            | AnimationType::DrawBorderThenFill { config } => {
                config.pen_tip = true;
            }
            _ => {}
        }
        self
    }

    /// Sets the scene-space point a 2D `rotate_by` turns about.
    ///
    /// Applies to a standalone rotation and to the `rotate_by` channel of a
    /// compound `animate` chain; other animations are left unchanged.
    pub fn pivot(mut self, x: f64, y: f64) -> Self {
        let point = Some(DVec3::new(x, y, 0.0));
        match &mut self.anim_type {
            AnimationType::RotateBy { pivot, .. } => *pivot = point,
            AnimationType::Properties(properties)
            | AnimationType::TextSelectionProperties { properties, .. } => {
                if let Some(PropertyRotation::By2D { pivot, .. }) = &mut properties.rotation {
                    *pivot = point;
                }
            }
            _ => {}
        }
        self
    }

    pub fn about_point(self, x: f64, y: f64) -> Self {
        self.pivot(x, y)
    }
}

impl AnimationType {
    pub fn is_empty_properties(&self) -> bool {
        matches!(self, Self::Properties(properties) if properties.is_empty())
            || matches!(self, Self::TextSelectionProperties { properties, .. } if properties.is_empty())
    }

    /// An entry that owns the target's opacity, including during a delay.
    pub(crate) fn fades_in(&self) -> bool {
        matches!(
            self,
            Self::FadeIn | Self::FadeInFrom { .. } | Self::Appearance { exit: false, .. }
        )
    }

    /// Whether this animation shows its target or changes how opaque it
    /// is: once one has played, a later fade-in is no longer the target's
    /// entry, which hides it until then.
    pub(crate) fn shows_target(&self) -> bool {
        match self {
            Self::Write { .. }
            | Self::Create { .. }
            | Self::Create3D
            | Self::Uncreate { .. }
            | Self::Unwrite { .. }
            | Self::GrowFromCenter
            | Self::ShrinkToCenter
            | Self::SpinInFromNothing
            | Self::GrowFromPoint { .. }
            | Self::GrowFromEdge { .. }
            | Self::DrawBorderThenFill { .. }
            | Self::GrowArrow
            | Self::FadeTo { .. }
            | Self::FadeIn
            | Self::Appearance { .. }
            | Self::FadeInFrom { .. }
            | Self::FadeOut
            | Self::TextMotion(_)
            | Self::TextAnimator(_)
            | Self::TextSelection { .. }
            | Self::CodeSelection { .. } => true,
            Self::Properties(properties) => properties.opacity.is_some(),
            _ => false,
        }
    }

    /// Effects whose clips are laid out from the builder's cursor rather
    /// than from the animation's delay.
    pub(crate) fn schedules_from_the_cursor(&self) -> bool {
        matches!(
            self,
            Self::SpinInFromNothing
                | Self::Indicate { .. }
                | Self::Wiggle { .. }
                | Self::GrowFromPoint { .. }
                | Self::GrowFromEdge { .. }
                | Self::GrowFromCenter
                | Self::CameraViewPop { .. }
                | Self::Blink { .. }
                | Self::Broadcast { .. }
                | Self::Spotlight { .. }
        )
    }

    pub(crate) fn is_camera(&self) -> bool {
        matches!(
            self,
            Self::CameraState { .. }
                | Self::CameraPosition { .. }
                | Self::CameraPositionSource { .. }
                | Self::CameraZoom { .. }
                | Self::CameraZoomSource { .. }
                | Self::CameraRotation { .. }
                | Self::CameraRotationSource { .. }
                | Self::CameraFrame { .. }
                | Self::CameraFrameMany { .. }
                | Self::CameraFollow { .. }
                | Self::CameraFollowEndpoint { .. }
                | Self::CameraShake { .. }
                | Self::CameraLookAt { .. }
                | Self::CameraLookAtSource { .. }
                | Self::CameraOrbit { .. }
                | Self::CameraPerspective { .. }
                | Self::CameraOrthographic { .. }
                | Self::CameraReset
                | Self::CameraDolly { .. }
                | Self::CameraFollowPath { .. }
                | Self::CameraWhipPan { .. }
                | Self::CameraDollyZoom { .. }
                | Self::CameraDepthOfField { .. }
                | Self::CameraLensShift { .. }
        )
    }

    pub fn default_rate_func(&self) -> RateFunc {
        match self {
            Self::Appearance { style, exit } => {
                use gaanim_math::EasingCurve;
                let curve = match style {
                    Appearance::Elastic {
                        amplitude, period, ..
                    } => {
                        return RateFunc::Elastic {
                            amplitude: *amplitude,
                            period: *period,
                            mode: if *exit {
                                gaanim_math::EaseMode::In
                            } else {
                                gaanim_math::EaseMode::Out
                            },
                        };
                    }
                    Appearance::Glitch { .. }
                    | Appearance::Pixelate(_)
                    | Appearance::Dissolve { .. }
                    | Appearance::Shatter { .. }
                    | Appearance::Assemble { .. }
                    | Appearance::Dust { .. }
                    | Appearance::Sparkle { .. }
                    | Appearance::Flicker { .. } => return RateFunc::Linear,
                    Appearance::Pop | Appearance::Swing { .. } => EasingCurve::Back,
                    Appearance::Bounce => EasingCurve::Bounce,
                    _ => EasingCurve::Cubic,
                };
                if *exit {
                    RateFunc::EaseIn(curve)
                } else {
                    RateFunc::EaseOut(curve)
                }
            }
            Self::CameraFollow { .. }
            | Self::CameraFollowEndpoint { .. }
            | Self::CameraShake { .. }
            | Self::GltfAnimation { .. }
            | Self::Write { .. }
            | Self::Unwrite { .. }
            | Self::Uncreate { .. }
            | Self::ShowPassingFlash { .. }
            | Self::Blink { .. }
            | Self::Broadcast { .. }
            | Self::TextMotion(_)
            | Self::Motion(_)
            | Self::SignalKeyframes(_)
            | Self::Wiggle { .. } => RateFunc::Linear,
            Self::Create { .. } | Self::DrawBorderThenFill { .. } => RateFunc::DoubleSmooth,
            // Most of a whip pan happens in a blink around its middle.
            Self::CameraWhipPan { .. } => {
                RateFunc::EaseInOut(gaanim_math::EasingCurve::Exponential)
            }
            Self::Indicate { .. } | Self::Spotlight { .. } => RateFunc::ThereAndBack,
            _ => RateFunc::Smooth,
        }
    }
}

use crate::builder::MobjectRef;

impl MobjectRef {
    pub fn translate_to(self, to: DVec3) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::TranslateTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn translate_to_2d(self, x: f64, y: f64) -> AnimationBuilder {
        self.translate_to(DVec3::new(x, y, 0.0))
    }

    pub fn shift(self, delta: DVec3) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::TranslateBy { delta },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn shift_2d(self, x: f64, y: f64) -> AnimationBuilder {
        self.shift(DVec3::new(x, y, 0.0))
    }

    pub fn rotate_to(self, to: DQuat) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::RotateTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn rotate_to_2d(self, angle_radians: f64) -> AnimationBuilder {
        self.rotate_to(DQuat::from_rotation_z(angle_radians))
    }

    pub fn rotate_by(self, angle_radians: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::RotateBy {
                angle_radians,
                pivot: None,
            },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn scale_to(self, to: DVec3) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::ScaleTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn scale_uniform(self, factor: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::ScaleUniform { factor },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn fade_to(self, to: f32) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::FadeTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn fade_in(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::FadeIn,
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn fade_out(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::FadeOut,
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn fill_color_to(self, to: Color) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::FillColorTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn stroke_color_to(self, to: Color) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::StrokeColorTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn stroke_width_to(self, to: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::StrokeWidthTo { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    /// Manim-style **Write**: progressively draws the Mobject's path(s) along
    /// their arc length, then cross-fades from the outline to the final
    /// fill/stroke. If the Mobject has children (e.g. a text root or an
    /// equation), each child is drawn in a staggered sequence.
    pub fn write(self, duration: f64) -> AnimationBuilder {
        self.write_with_stroke_width(duration, None)
    }

    /// Same as [`write`](Self::write) but with an explicit outline stroke
    /// width used during the draw phase.
    pub fn write_with_stroke_width(
        self,
        duration: f64,
        stroke_width: Option<f64>,
    ) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Write {
                config: DrawAnimationConfig {
                    stroke_width,
                    ..Default::default()
                },
            },
            duration,
            rate_func: AnimationType::Write {
                config: DrawAnimationConfig::default(),
            }
            .default_rate_func(),
            delay: 0.0,
        }
    }

    /// Manim-style **Create**: progressively draws the Mobject's path(s) along
    /// their arc length, then smoothly fades an authored fill over the final
    /// 30% of the animation. The stroke keeps its authored logical width; a
    /// missing outline uses a temporary 0.03-unit stroke during the trace.
    /// The default rate function is [`RateFunc::DoubleSmooth`].
    pub fn create(self, duration: f64) -> AnimationBuilder {
        self.create_with_stroke_width(duration, None)
    }

    /// Same as [`create`](Self::create) but with an explicit outline stroke width.
    pub fn create_with_stroke_width(
        self,
        duration: f64,
        stroke_width: Option<f64>,
    ) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Create {
                config: DrawAnimationConfig {
                    stroke_width,
                    ..Default::default()
                },
            },
            duration,
            rate_func: AnimationType::Create {
                config: DrawAnimationConfig::default(),
            }
            .default_rate_func(),
            delay: 0.0,
        }
    }

    /// Progressive erasure of the Mobject's path(s) and fill in parallel.
    pub fn uncreate(self, duration: f64) -> AnimationBuilder {
        self.uncreate_with_stroke_width(duration, None)
    }

    /// Same as [`uncreate`](Self::uncreate) but with an explicit outline stroke width.
    pub fn uncreate_with_stroke_width(
        self,
        duration: f64,
        stroke_width: Option<f64>,
    ) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Uncreate {
                config: DrawAnimationConfig {
                    stroke_width,
                    ..Default::default()
                },
            },
            duration,
            rate_func: AnimationType::Uncreate {
                config: DrawAnimationConfig::default(),
            }
            .default_rate_func(),
            delay: 0.0,
        }
    }

    /// Staggered sequential erasure of the Mobject's path(s) and fill in reverse order (e.g. right-to-left).
    pub fn unwrite(self, duration: f64) -> AnimationBuilder {
        self.unwrite_with_stroke_width(duration, None)
    }

    /// Same as [`unwrite`](Self::unwrite) but with an explicit outline stroke width.
    pub fn unwrite_with_stroke_width(
        self,
        duration: f64,
        stroke_width: Option<f64>,
    ) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Unwrite {
                config: DrawAnimationConfig {
                    stroke_width,
                    ..Default::default()
                },
            },
            duration,
            rate_func: AnimationType::Unwrite {
                config: DrawAnimationConfig::default(),
            }
            .default_rate_func(),
            delay: 0.0,
        }
    }

    /// Scale up from 0.0 to original size centered at current local position.
    pub fn grow_from_center(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::GrowFromCenter,
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    /// Scale down from current size to 0.0 centered at current local position.
    pub fn shrink_to_center(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::ShrinkToCenter,
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    /// Scale up from 0.0 and rotate 360 degrees concurrently.
    pub fn spin_in_from_nothing(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::SpinInFromNothing,
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    /// Make a subtle upward hop, pulse around the visual center, and highlight with GOLD.
    pub fn indicate(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Indicate {
                color: Some(Color::from_rgb8(255, 215, 0)),
                scale_factor: 1.1,
            },
            duration: 1.0,
            rate_func: RateFunc::ThereAndBack,
            delay: 0.0,
        }
    }

    /// Temporarily scale up and highlight with custom parameters before returning to baseline.
    pub fn indicate_with_color_and_scale(
        self,
        color: Option<Color>,
        scale_factor: f64,
    ) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Indicate {
                color,
                scale_factor,
            },
            duration: 1.0,
            rate_func: RateFunc::ThereAndBack,
            delay: 0.0,
        }
    }

    pub fn fade_transform(self, target: ObjectId) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::FadeTransform { target },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn wiggle(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::Wiggle {
                amplitude: DEFAULT_WIGGLE_AMPLITUDE,
                count: DEFAULT_WIGGLE_COUNT,
            },
            duration: 1.0,
            rate_func: RateFunc::Linear,
            delay: 0.0,
        }
    }

    pub fn grow_from_point(self, px: f64, py: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::GrowFromPoint { px, py },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn grow_from_edge(self, direction: gaanim_layout::Direction) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::GrowFromEdge {
                direction: direction.to_vector(),
            },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    pub fn draw_border_then_fill(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::DrawBorderThenFill {
                config: DrawAnimationConfig::default(),
            },
            duration: 1.5,
            rate_func: AnimationType::DrawBorderThenFill {
                config: DrawAnimationConfig::default(),
            }
            .default_rate_func(),
            delay: 0.0,
        }
    }

    /// Move the target along a Bézier path. The path is sampled at the
    /// rate-function-eased `t` (use `.linear()` for uniform parametric
    /// motion, or a smooth easing for an accelerated start/end).
    pub fn move_along_path(self, path: gaanim_core::kurbo::BezPath) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::MoveAlongPath {
                path,
                path_target: None,
                follow: PathFollowOptions::default(),
            },
            duration: 2.0,
            rate_func: RateFunc::Linear,
            delay: 0.0,
        }
    }

    pub fn move_along_path_3d(self, points: Vec<DVec3>) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::MoveAlongPath3D { points },
            duration: 2.0,
            delay: 0.0,
            rate_func: RateFunc::Linear,
        }
    }

    /// Grow an arrow from its tail with an undistorted, travelling head.
    pub fn grow_arrow(self) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::GrowArrow,
            duration: 1.5,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }

    /// Manim-style ShowPassingFlash: progressively draws a sliding window of the path
    /// along its arc length.
    pub fn show_passing_flash(self, duration: f64, time_width: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.id,
            anim_type: AnimationType::ShowPassingFlash { time_width },
            duration,
            rate_func: RateFunc::Linear,
            delay: 0.0,
        }
    }
}

/// Handle reference to a ValueTracker signal in the Scene.
#[derive(Clone, Copy, Debug)]
pub struct ValueTrackerRef {
    pub id: ObjectId,
}

impl ValueTrackerRef {
    /// Start a pure animation description for this signal.
    pub fn animate(self) -> ValueTrackerAnimationRef {
        ValueTrackerAnimationRef { target: self.id }
    }
}

/// Pure animation proxy for the lower-level [`ValueTrackerRef`] API.
#[derive(Clone, Copy, Debug)]
pub struct ValueTrackerAnimationRef {
    target: ObjectId,
}

impl ValueTrackerAnimationRef {
    /// Animate the signal to a target value.
    pub fn set(self, to: f64) -> AnimationBuilder {
        AnimationBuilder {
            target: self.target,
            anim_type: AnimationType::SignalFloat { to },
            duration: 1.0,
            rate_func: RateFunc::Smooth,
            delay: 0.0,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn draw_animation_defaults_are_explicit() {
        assert!(matches!(
            AnimationType::Write {
                config: DrawAnimationConfig::default()
            }
            .default_rate_func(),
            RateFunc::Linear
        ));
        assert!(matches!(
            AnimationType::Create {
                config: DrawAnimationConfig::default()
            }
            .default_rate_func(),
            RateFunc::DoubleSmooth
        ));
        assert!(matches!(
            AnimationType::DrawBorderThenFill {
                config: DrawAnimationConfig::default()
            }
            .default_rate_func(),
            RateFunc::DoubleSmooth
        ));
    }

    #[test]
    fn animation_builder_updates_draw_config_fields() {
        let builder = AnimationBuilder {
            target: ObjectId::from_parts(1, 1),
            anim_type: AnimationType::Write {
                config: DrawAnimationConfig::default(),
            },
            duration: 1.0,
            delay: 0.0,
            rate_func: RateFunc::Linear,
        }
        .lag_ratio(0.15)
        .stroke_width(3.5)
        .with_pen_tip();

        let AnimationType::Write { config } = builder.anim_type else {
            panic!("expected write animation");
        };
        assert_eq!(config.lag_ratio, Some(0.15));
        assert_eq!(config.stroke_width, Some(3.5));
        assert!(config.pen_tip);
    }
}
