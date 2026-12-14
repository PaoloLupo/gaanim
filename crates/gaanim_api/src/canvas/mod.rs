pub mod ops;
mod segment;
pub use crate::anim::BoundsTarget;
pub use crate::stroke_lens::VertexPath;
pub use gaanim_animation::AxisMask;
pub use gaanim_animation::{RollingMode, RollingNumberOptions};
pub use gaanim_renderer::background::{BackgroundPaint, ShaderBackground, ShaderBackgroundError};
pub use gaanim_renderer::background_presets;
pub use gaanim_renderer::effects::{
    CameraViewBackground, CameraViewFit, ConnectMode, DropShadow, GaussianBlur, Glow, MotionBlur,
    StrokeAlign, StrokeProfile,
};
pub use gaanim_renderer::post_presets::{
    CubeLut, ImageOverlay, MAX_OVERLAY_SIDE, OverlayBlend, PostPreset,
};
pub use gaanim_renderer::post_process::{
    PostProcessError, PostProcessOverride, PostProcessPass, PostProcessShader,
};
pub use gaanim_renderer::transition_presets::{
    LUMA_MAP_MAX, LumaMap, TransitionPreset, luma_map, luma_map_from_file,
};
pub use ops::{
    AnchorPoint, CanvasEndpoint, CanvasRadius, CanvasRay, FragmentRevealStyle, PointRef,
    UpdaterPreset,
};
mod types;
pub use gaanim_layout::{Anchor, Direction};
pub use gaanim_renderer::object_effects::{Glass, MatteMode};
pub use gaanim_text::prelude::TextAnchor;
pub use segment::SceneMarker;
pub use segment::{
    PresentationBrand, SegmentError, SegmentHandle, SegmentId, SegmentManifest, SegmentSpec,
    SegmentStop,
};
pub use segment::{segment_step_rate, segment_target};
pub use types::{
    Anim, AxesConfig, BooleanOperation, BooleanRule, CurveControl, CurveElement, EchoSpec,
    FillLevelDirection, ImageCrop, ImageFit, ImageOptions, ImageOptionsError, LayoutMemberSpec,
    LayoutOp, LayoutSpec, LayoutTreeSnapshot, LayoutWithin, LinearMap2D, LinearMapError,
    LottieOptions, MAX_ECHO_COUNT, Margin, ObjectSpec, OptDuration, OutlineSpec, SceneFrame,
    ShaderEffectSpec, SpawnKind, SurfaceColor, VideoOptions,
};
/// Raster image handle; remains compatible with every DrawableHandle consumer.
pub type ImageHandle = DrawableHandle;

mod audio_signals;
mod authored;
mod inspection;
pub use audio_signals::{AUDIO_SHADER_FUNCTIONS, AUDIO_TIME_UNIFORM, AudioGrid, SpectrumScale};
pub use gaanim_media::analysis::AnalysisError as AudioAnalysisError;
pub use gaanim_media::analysis::{AudioAnalysis, TempoEstimate};
mod bar_race;
pub use bar_race::{BarRace, BarRaceBar, BarRaceLabels, BarRaceOptions, MAX_AUTO_FONT_FRACTION};
pub use gaanim_visualization::{BarRaceModel, ValueFormat};
mod graph;
pub use gaanim_visualization::GraphLayout;
pub use graph::{GraphEdge, GraphError, GraphHandle, GraphNode, GraphOptions};
mod camera_view;
mod drawable;
mod duplicate;
mod emphasis;
pub use duplicate::{Distribution, MAX_COPIES, RepeatStep};
mod particles;
mod path_modifiers;
pub use path_modifiers::{
    MAX_DETAIL, MAX_OFFSET_COPIES, MAX_RIDGES, OffsetJoin, PathModifierHandle,
};
mod property_bindings;
pub use camera_view::{
    CameraInsetOptions, CameraInsetPlacement, CameraInsetShape, CameraViewError, CameraViewHandle,
    CameraViewOptions, CameraViewZoom,
};
pub use drawable::{
    ClipOptions, DrawableHandle, FragmentSelection, GltfAnimationError, ImagePixelError,
    InvalidOrientation, InvalidWipe, LayoutOwnershipError, MatchingModeError, MorphTargetError,
    Primitive3DHandleError, RotationAxisError, SvgPartError,
};
pub use particles::{
    Emitter, EmitterShape, GRADIENT_PARTICLE_COLORS, MAX_BURST, MAX_LIVE_PARTICLES,
    MAX_PARTICLE_COLORS, ParticleColors, ParticleOptions, ParticleShape, ParticleSpawn,
    confetti_palette,
};
mod editorial;
pub use editorial::{
    BadgeSpec, BannerPosition, BannerSpec, CardSpec, ChipSpec, EditorialAlign, EditorialAppearance,
    EditorialError, EditorialStyle, EditorialVariant, LowerThirdSide, LowerThirdSpec,
    QuoteCardSpec, SectionHeaderSpec, StatCardSpec,
};
mod magic_move;
pub use magic_move::{
    KeyedPairs, MagicMoveError, MagicMoveFailure, MagicMoveKey, MagicMoveUnmatched, pair_by_key,
};
mod geo_map;
mod view_ticks;
mod visualization;
pub use gaanim_visualization::{
    Cartesian3DVisibility, CartesianVisibility, GeoError, GeoLine, GeoPolygon, GraticuleOptions,
    Longitudes, MapSide, MapView, NumberLineVisibility, PolarVisibility, Projection,
};
pub use geo_map::{GeoMapError, GeoMapHandle, MapFeature, MapFeatures, MapGraticule};
pub use visualization::{
    ArrowFieldOptions, ArrowVectorFieldHandle, ChartHandle, CoordinateRef, CoordinateSpace3DHandle,
    CoordinateSpaceHandle, FlowParticleOptions, FlowParticlesHandle, NumberLineHandle, Parameter,
    PolarSpaceHandle, ProgressLabel, ProgressRing, ProgressRingOptions, StreamLinesHandle,
    StreamLinesStyle, VectorField2DHandle, VectorField3DHandle, VisualizationError,
};
mod sankey;
mod treemap;
pub use gaanim_visualization::{SankeyAlign, SankeyError, SankeyOptions, TreemapError};
pub use sankey::{
    SankeyChartOptions, SankeyFlowPart, SankeyHandle, SankeyNodePart, sankey_flow_key,
};
pub use treemap::{TreemapHandle, TreemapOptions, TreemapPart};
mod canvas_impl;
mod narration;
pub use crate::export::{AudioTrack, AudioTrackError};
pub use crate::mesh_copies::{InstancesError, linear as linear_color};
pub use canvas_impl::{
    AngleDimensionHandle, AngleDimensionOptions, AssetPreloadError, AssetRootError, AudioClip,
    BooleanError, CameraBindingError, CameraConstraintHandle, CameraStateError, CameraStateHandle,
    CodeThemeError, Composition, DEFAULT_REACTIVE_TEXT_SIZE, DimensionExtensionStyle,
    DimensionHandle, DimensionOptions, ForceVectorHandle, ImageLoadError, Line3DError, LottieClip,
    LottieLoadError, OrbitReach, PlayError, PlayItem, SceneModel, SceneObjectError, Schedule,
    ScheduleEntry, StaggerLayout, StaggerOrigin, StopLoopError, SupportHandle,
    SurroundingRectError, SurroundingRectHandle, ThemeError, TypstAssetError, VideoClip,
    VideoLoadError, VideoSegment, stagger_weights,
};
pub use canvas_impl::{InsertPosition, ScheduleLabel};
pub use canvas_impl::{background_image, clear_asset_caches, forget_assets, image_overlay};
pub use gaanim_media::frames::{FramesError, MAX_ANIMATED_BYTES, VideoFrames};
pub use gaanim_media::narration::{MarkerSource, NARRATION_DIR, ScriptSection, TakeFiles};
pub use narration::{
    LiveTakeSpec, MarkerSpec, NarrationManifest, ScriptSpec, TextSource, VoiceoverError,
    VoiceoverHandle, VoiceoverSpec, live_take_recording, set_live_take_recording,
};
mod character;
pub use character::{CharacterError, CharacterHandle};
mod code;
pub use code::{CodeError, CodeHandle, CodeStyle};
mod timeline_index;
pub use timeline_index::{IndexedMarker, IndexedSegment, IndexedSpan, IndexedStop, TimelineIndex};
mod construct;
pub use construct::ConstructionError;
mod links;
pub use links::{LinkError, LinkSpec};
mod live;
pub use gaanim_animation::live::{
    LiveZone, Motion as LiveMotion, Program as LiveProgram, ProgramError as LiveProgramError,
    ZoneNames as LiveZoneNames, ZoneState as LiveZoneState,
};
pub use gaanim_objects::character::Character;
pub use gaanim_objects::primitives3d::ArrowSizes;
pub use live::{LiveZoneError, LiveZoneHandle, check_behavior};
mod poll;
pub use gaanim_animation::polls::{BarDirection, BarScale, TextAlign};
pub use poll::{
    ANSWER_COLORS, AudienceHandle, GateCondition, LeaderboardHandle, LiveTextOptions,
    MAX_POLL_OPTIONS, MAX_TEAMS, POLL_IMAGE_SIZE, PlayerFact, PollBarOptions, PollError,
    PollHandle, PollImage, PollSession, PollStyle, QUIZ_POINTS, QUIZ_TIME, REVEAL_AFTER,
    TEAM_COLORS, TeamsHandle, poll_image,
};
mod theme;
pub use gaanim_objects::prelude::SvgLoadError;
pub use theme::{
    CanvasTheme, LayoutTokens, ThemeFont, ThemePaint, ThemePalette, ThemeStrokeStyle, ThemeStyle,
};
mod axonometric;
mod compile;
mod coverage;
pub use axonometric::{Axonometric, AxonometricView};
pub(crate) use compile::{
    CompileCheckpoint, Compiled, SegmentMarker, split_text_math, take_segment_times,
    text_inline_typst_source, time_segments,
};
mod incremental;
mod measure;
pub use measure::{BoundsError, ScatterLayoutError, avoid_boxes, scatter};
mod profile;
pub use profile::{
    reload_profile_enabled, set_call_site_provider, track_script_lines, tracks_script_lines,
};
mod text_motion;
pub(crate) use incremental::SceneFingerprints;
pub(crate) use inspection::deferred_index;
pub(crate) mod deform;
pub use deform::{
    DEFAULT_DEFORM_SAMPLES, DeformError, DeformGrid, DeformSamples, MAX_DEFORM_SAMPLES,
};
mod extrude;
pub mod text_animator;
pub mod text_path;
pub use extrude::ExtrusionSpec;
pub use text_animator::{
    SelectorShape, TextAnimator, TextAnimatorError, TextAnimatorOut, TextRevealStyle,
};
pub use text_path::{TextPathAlign, TextPathSpec};

/// dotLottie selectors and typed inputs.
pub use gaanim_renderer::lottie::{LottieInput, LottiePackageOptions};
