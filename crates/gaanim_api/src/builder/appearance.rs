//! Paired entrances and exits. Resolve the resting pose at play time so a
//! preceding layout or move, and a later re-entry, use the same geometry.
use super::*;
use crate::anim::Appearance;
use crate::effect_lens::{EffectLens, EffectState};
use gaanim_animation::{AnimatableLens, tween::DynamicLens};
use gaanim_renderer::effects::{ClipMask, GaussianBlur};
use std::sync::Arc;

mod digital;

/// Distance along a ray until the trailing edge clears the scene frame.
fn flight(frame: Bounds3D, bounds: Bounds3D, direction: DVec3) -> DVec3 {
    let mut distance = f64::INFINITY;
    for axis in 0..2 {
        let d = direction[axis];
        if d.abs() > 1e-9 {
            let gap = if d > 0.0 {
                frame.max[axis] - bounds.min[axis]
            } else {
                bounds.max[axis] - frame.min[axis]
            };
            distance = distance.min((gap + 0.02) / d.abs());
        }
    }
    if distance.is_finite() {
        direction * distance.max(0.0)
    } else {
        DVec3::ZERO
    }
}

/// A single aperture in scene coordinates, mapped to each leaf's local
/// space once at scheduling so it follows subsequent transforms.
#[derive(Clone, Debug)]
enum Aperture {
    Wipe(f64),
    Iris(f64),
    Strips { width: f64, height: f64, count: u8 },
}

impl Aperture {
    fn path(&self, progress: f64, exit: bool) -> kurbo::BezPath {
        let t = progress.clamp(0.0, 1.0);
        let open = if exit { 1.0 - t } else { t };
        match *self {
            Self::Wipe(reach) => {
                let edge = reach * (2.0 * t - 1.0);
                let (left, right) = if exit { (edge, reach) } else { (-reach, edge) };
                kurbo::Rect::new(left, -reach, right, reach).to_path(0.1)
            }
            Self::Iris(radius) => kurbo::Circle::new((0.0, 0.0), radius * open).to_path(0.001),
            Self::Strips {
                width,
                height,
                count,
            } => {
                let mut path = kurbo::BezPath::new();
                let step = width / f64::from(count);
                let half = step * open * 0.5;
                for index in 0..count {
                    let x = (f64::from(index) + 0.5) * step - width * 0.5;
                    let strip = kurbo::Rect::new(x - half, -height * 0.5, x + half, height * 0.5);
                    path.extend(strip.path_elements(0.1));
                }
                path
            }
        }
    }
}

#[derive(Clone, Debug)]
struct ApertureLens {
    local: kurbo::Affine,
    aperture: Aperture,
    exit: bool,
}

impl AnimatableLens for ApertureLens {
    fn interpolate(&self, world: &mut bevy::prelude::World, entity: Entity, t: f64) {
        let Ok(mut target) = world.get_entity_mut(entity) else {
            return;
        };
        // Opacity owns the hidden endpoint. Release the mask at rest.
        if t >= 1.0 || (self.exit && t <= 0.0) {
            target.remove::<ClipMask>();
            return;
        }
        let mut path = self.aperture.path(t, self.exit);
        path.apply_affine(self.local);
        target.insert(ClipMask {
            path,
            rule: gaanim_core::peniko::Fill::NonZero,
            sources: Vec::new(),
            invert: false,
        });
    }
    fn clone_box(&self) -> Box<dyn AnimatableLens> {
        Box::new(self.clone())
    }
    fn type_name(&self) -> &'static str {
        "Aperture"
    }
    fn history_free(&self) -> bool {
        true
    }
    fn hold_channel(&self) -> Option<&'static str> {
        Some("ClipMask")
    }
}

/// Rotate the original anchor around the chosen pivot. Position and angle
/// share one clock, including on backward seeks and for turns beyond π.
#[derive(Clone, Debug)]
struct TurnLens {
    rest: SpatialTransform,
    pivot: DVec3,
    offset: DVec3,
    angle: f64,
    exit: bool,
}

impl TurnLens {
    fn pose(&self, t: f64) -> (DVec3, gaanim_core::glam::DQuat) {
        let amount = if self.exit { t } else { 1.0 - t };
        if amount == 0.0 {
            return (self.rest.translation, self.rest.rotation);
        }
        let turn = gaanim_core::glam::DQuat::from_rotation_z(self.angle * amount);
        let arm = self.rest.translation + self.rest.anchor - self.pivot;
        (
            self.rest.translation + self.offset * amount + (turn * arm - arm),
            turn * self.rest.rotation,
        )
    }
}

impl AnimatableLens for TurnLens {
    fn interpolate(&self, world: &mut bevy::prelude::World, entity: Entity, t: f64) {
        if let Some(mut pose) = world.get_mut::<SpatialTransform>(entity) {
            (pose.translation, pose.rotation) = self.pose(t);
        }
    }
    fn clone_box(&self) -> Box<dyn AnimatableLens> {
        Box::new(self.clone())
    }
    fn type_name(&self) -> &'static str {
        "AppearanceTurn"
    }
    fn history_free(&self) -> bool {
        true
    }
}

/// All leaves rotate in one plane. Project the Bézier control points
/// from the authored path every time, never from an earlier frame.
#[derive(Clone, Debug)]
struct FlipLens {
    path: Arc<kurbo::BezPath>,
    to_plane: kurbo::Affine,
    from_plane: kurbo::Affine,
    depth: f64,
    exit: bool,
}

impl FlipLens {
    fn projected(&self, t: f64) -> Arc<kurbo::BezPath> {
        let amount = if self.exit { t } else { 1.0 - t };
        if amount == 0.0 {
            return self.path.clone();
        }
        let (sin, cos) = (std::f64::consts::FRAC_PI_2 * amount).sin_cos();
        let project = |point: kurbo::Point| {
            let p: kurbo::Point = self.to_plane * point;
            // X measures distance perpendicular to the hinge. Control
            // points can lie beyond the ink bounds, so guard the near plane.
            let w = (1.0 + p.x * self.depth * sin).max(0.05);
            self.from_plane * kurbo::Point::new(p.x * cos / w, p.y / w)
        };
        use kurbo::PathEl::*;
        Arc::new(
            self.path
                .elements()
                .iter()
                .map(|el| match *el {
                    MoveTo(a) => MoveTo(project(a)),
                    LineTo(a) => LineTo(project(a)),
                    QuadTo(a, b) => QuadTo(project(a), project(b)),
                    CurveTo(a, b, c) => CurveTo(project(a), project(b), project(c)),
                    ClosePath => ClosePath,
                })
                .collect(),
        )
    }
}

impl AnimatableLens for FlipLens {
    fn interpolate(&self, world: &mut bevy::prelude::World, entity: Entity, t: f64) {
        if let Ok(mut leaf) = world.get_entity_mut(entity) {
            let path = self.projected(t);
            leaf.insert((
                gaanim_scene::Path2D(path.clone()),
                gaanim_scene::PathSource(path),
            ));
        }
    }
    fn clone_box(&self) -> Box<dyn AnimatableLens> {
        Box::new(self.clone())
    }
    fn type_name(&self) -> &'static str {
        "AppearanceFlip"
    }
    fn history_free(&self) -> bool {
        true
    }
}

impl SceneBuilder<'_, '_, '_> {
    pub(super) fn play_appearance(
        &mut self,
        anim: AnimationBuilder,
        track: TrackId,
        style: Appearance,
        exit: bool,
    ) {
        let id = anim.target;
        let Some(state) = self.states.get(id) else {
            return;
        };
        let rest = state.transform;
        let bounds = gaanim_layout::transform_bounds(state.bounds, &self.get_world_transform(id));
        let center = bounds.center();
        let mut offset = DVec3::ZERO;
        let mut scale = 1.0;
        let mut pin = center;
        let mut lenses = Vec::new();
        match style {
            Appearance::FadeShift(delta) | Appearance::Slide(delta) => offset = delta,
            Appearance::Fly(dir) => offset = flight(self.scene_frame, bounds, dir),
            Appearance::Zoom => scale = 0.6,
            Appearance::Pop | Appearance::Bounce => scale = 0.0,
            Appearance::Elastic { pivot, .. } => {
                scale = 0.0;
                pin = bounds_edge_point(bounds, pivot);
            }
            Appearance::Roll { .. } | Appearance::Swing { .. } => {
                let (pivot, travel, angle) = match style {
                    Appearance::Roll { offset, angle } => {
                        (center, offset, if exit { angle } else { -angle })
                    }
                    Appearance::Swing { pivot, angle } => {
                        (bounds_edge_point(bounds, pivot), DVec3::ZERO, angle)
                    }
                    _ => unreachable!(),
                };
                let turn = TurnLens {
                    rest,
                    pivot: self.scene_to_parent(id, pivot),
                    offset: self.scene_to_parent(id, travel)
                        - self.scene_to_parent(id, DVec3::ZERO),
                    angle,
                    exit,
                };
                lenses.push((id, PropertyLensSpec::Dynamic(DynamicLens(Arc::new(turn)))));
            }
            Appearance::Flip {
                around_y,
                perspective,
                pivot,
            } => {
                let hinge = bounds_edge_point(bounds, pivot);
                let axis = if around_y { 0 } else { 1 };
                let reach = (bounds.max[axis] - hinge[axis]).max(hinge[axis] - bounds.min[axis]);
                // Align either hinge with the vertical axis of the projection.
                let to_hinge = kurbo::Affine::rotate(if around_y {
                    0.0
                } else {
                    std::f64::consts::FRAC_PI_2
                }) * kurbo::Affine::translate((-hinge.x, -hinge.y));
                for leaf in self.effect_targets(id) {
                    let Some(glyph) = self.states.get(leaf) else {
                        continue;
                    };
                    let to_plane = to_hinge * self.get_world_transform(leaf).to_affine_2d();
                    if glyph.path.elements().is_empty() || to_plane.determinant().abs() <= 1.0e-12 {
                        continue;
                    }
                    let lens = FlipLens {
                        path: glyph.path.clone(),
                        to_plane,
                        from_plane: to_plane.inverse(),
                        depth: perspective / reach.max(1.0e-9),
                        exit,
                    };
                    lenses.push((leaf, PropertyLensSpec::Dynamic(DynamicLens(Arc::new(lens)))));
                }
            }
            Appearance::Spin => {
                scale = 0.0;
                lenses.push((
                    id,
                    PropertyLensSpec::RotationZ {
                        from: rest.rotation,
                        radians: std::f64::consts::TAU,
                    },
                ));
            }
            Appearance::ShrinkPoint(point) => {
                pin = point;
                scale = 0.0;
            }
            Appearance::ShrinkEdge(dir) => {
                pin = bounds_edge_point(bounds, dir);
                scale = 0.0;
            }
            Appearance::Glitch { .. }
            | Appearance::Pixelate(_)
            | Appearance::Dissolve { .. }
            | Appearance::Shatter { .. }
            | Appearance::Assemble { .. }
            | Appearance::Dust { .. }
            | Appearance::Sparkle { .. } => {
                let lens = digital::DigitalLens::new(style, exit, bounds.size());
                lenses.push((id, PropertyLensSpec::Dynamic(DynamicLens(Arc::new(lens)))));
            }
            Appearance::Flicker { .. } => {} // Changes only the opacity curve below.
            Appearance::Blur(sigma) => {
                for leaf in self.effect_targets(id) {
                    let normal = self.effects.get(&leaf).cloned().unwrap_or_default();
                    let blurred = EffectState {
                        blur: (sigma > 0.0).then_some(GaussianBlur { sigma }),
                        ..normal.clone()
                    };
                    let (from, to) = if exit {
                        (normal, blurred)
                    } else {
                        (blurred, normal)
                    };
                    lenses.push((
                        leaf,
                        PropertyLensSpec::Dynamic(DynamicLens(Arc::new(EffectLens { from, to }))),
                    ));
                }
            }
            Appearance::Wipe(_)
            | Appearance::Iris
            | Appearance::Split { .. }
            | Appearance::Blinds { .. } => {
                let size = bounds.size().truncate();
                let reach = size.length() * 0.51 + 0.01;
                let (angle, aperture) = match style {
                    Appearance::Wipe(dir) => (dir.y.atan2(dir.x), Aperture::Wipe(reach)),
                    Appearance::Iris => (0.0, Aperture::Iris(reach)),
                    Appearance::Split { vertical } | Appearance::Blinds { vertical, .. } => {
                        let count = match style {
                            Appearance::Blinds { bands, .. } => bands.max(1),
                            _ => 1,
                        };
                        let (angle, width, height) = if vertical {
                            (std::f64::consts::FRAC_PI_2, size.y, size.x)
                        } else {
                            (0.0, size.x, size.y)
                        };
                        (
                            angle,
                            Aperture::Strips {
                                width: width + 0.02,
                                height: height + 0.02,
                                count,
                            },
                        )
                    }
                    _ => unreachable!(),
                };
                let axis =
                    kurbo::Affine::translate((center.x, center.y)) * kurbo::Affine::rotate(angle);
                for leaf in self.effect_targets(id) {
                    let world = self.get_world_transform(leaf).to_affine_2d();
                    if world.determinant().abs() > 1e-12 {
                        let lens = ApertureLens {
                            local: world.inverse() * axis,
                            aperture: aperture.clone(),
                            exit,
                        };
                        lenses.push((leaf, PropertyLensSpec::Dynamic(DynamicLens(Arc::new(lens)))));
                    }
                }
            }
        }
        let endpoints = |normal, out| if exit { (normal, out) } else { (out, normal) };
        let mut delta = self.scene_to_parent(id, offset) - self.scene_to_parent(id, DVec3::ZERO);
        if scale != 1.0 {
            let (from, to) = endpoints(rest.scale, rest.scale * scale);
            lenses.push((id, PropertyLensSpec::Scale { from, to }));
            if !matches!(style, Appearance::Spin) {
                delta = (self.scene_to_parent(id, pin) - rest.translation - rest.anchor)
                    * (1.0 - scale);
                delta.z = 0.0;
            }
        }
        if delta.length_squared() > 1e-20 {
            let (from, to) = endpoints(rest.translation, rest.translation + delta);
            lenses.push((id, PropertyLensSpec::Translation { from, to }));
        }
        let start = self.current_time + anim.delay;
        for (target, lens) in lenses {
            let payload = |rate_func| {
                ClipPayload::Animation(AnimationSpec {
                    target,
                    lens: lens.clone(),
                    rate_func,
                    delay: 0.0,
                    label: self.current_label.clone(),
                })
            };
            self.timeline
                .add_clip(track, start, anim.duration, payload(anim.rate_func.clone()));
            // Once invisible, return to the authored pose without changing
            // the builder's resting state. A later entrance can use any style.
            if exit && !style.uses_clip() {
                self.timeline.add_clip(
                    track,
                    start + anim.duration,
                    0.0,
                    payload(RateFunc::Sampled(Arc::from([0.0]))),
                );
            }
        }
        let rate_func = match style {
            Appearance::FadeShift(_)
            | Appearance::Glitch { .. }
            | Appearance::Pixelate(_)
            | Appearance::Zoom
            | Appearance::Blur(_)
            | Appearance::Flip { .. }
            | Appearance::Roll { .. }
            | Appearance::Swing { .. } => anim.rate_func.clone(),
            Appearance::Flicker { flashes, seed } => {
                digital::flicker(&anim.rate_func, flashes, seed, exit)
            }
            _ if exit => RateFunc::Steps(1),
            _ => RateFunc::SteppedJump {
                count: 1,
                jump: gaanim_math::StepJump::Start,
            },
        };
        self.play_internal(AnimationBuilder {
            anim_type: if exit {
                AnimationType::FadeOut
            } else {
                AnimationType::FadeIn
            },
            rate_func,
            ..anim
        });
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn flip_foreshortens_the_far_edge_and_restores_exactly() {
        let path = Arc::new(kurbo::Rect::new(-1.0, -1.0, 1.0, 1.0).to_path(0.01));
        let mut lens = FlipLens {
            path: path.clone(),
            to_plane: kurbo::Affine::IDENTITY,
            from_plane: kurbo::Affine::IDENTITY,
            depth: 0.5,
            exit: false,
        };
        assert!(Arc::ptr_eq(&lens.projected(1.0), &path));
        let partial = lens.projected(0.25);
        let bounds = partial.bounding_box();
        assert!(bounds.width() < 2.0 && -bounds.x0 > bounds.x1);
        assert!(lens.projected(0.0).bounding_box().width() < 1.0e-9);
        lens.exit = true;
        assert_eq!(*partial, *lens.projected(0.75));
        assert!(Arc::ptr_eq(&lens.projected(0.0), &path));
    }

    #[test]
    fn swing_fixes_the_hinge_and_roll_moves_it_without_losing_full_turns() {
        let rest = SpatialTransform::new_2d(2.0, 3.0).with_anchor(DVec3::X);
        let mut lens = TurnLens {
            rest,
            pivot: DVec3::new(3.0, 4.0, 0.0),
            offset: DVec3::ZERO,
            angle: std::f64::consts::TAU,
            exit: true,
        };
        let (translation, rotation) = lens.pose(0.25);
        let at = SpatialTransform {
            translation,
            rotation,
            ..rest
        };
        assert!(
            at.to_mat4()
                .transform_point3(DVec3::new(1.0, 1.0, 0.0))
                .abs_diff_eq(lens.pivot, 1e-9)
        );
        assert!((at.z_angle() - std::f64::consts::FRAC_PI_2).abs() < 1e-9);
        lens.offset = DVec3::X * 4.0;
        assert!(lens.pose(0.25).0.abs_diff_eq(translation + DVec3::X, 1e-9));
        lens.exit = false;
        assert!(lens.pose(0.75).0.abs_diff_eq(translation + DVec3::X, 1e-9));
        assert_eq!(lens.pose(1.0), (rest.translation, rest.rotation));
    }

    #[test]
    fn elastic_presets_overshoot_and_reverse() {
        let style = Appearance::Elastic {
            amplitude: 1.0,
            period: 0.3,
            pivot: DVec3::ZERO,
        };
        let entry = AnimationType::Appearance { style, exit: false }.default_rate_func();
        let exit = AnimationType::Appearance { style, exit: true }.default_rate_func();
        assert!(entry.evaluate(0.15) > 1.0);
        assert!((entry.evaluate(0.15) + exit.evaluate(0.85) - 1.0).abs() < 1e-9);
    }

    #[test]
    fn apertures_open_and_close_symmetrically() {
        for aperture in [
            Aperture::Iris(2.0),
            Aperture::Strips {
                width: 4.0,
                height: 2.0,
                count: 1,
            },
            Aperture::Strips {
                width: 4.0,
                height: 2.0,
                count: 4,
            },
        ] {
            let partial = aperture.path(0.25, false);
            assert_eq!(partial, aperture.path(0.75, true));
            assert!(partial.area() > 0.0);
            assert!(partial.area() < aperture.path(0.5, false).area());
        }
        let blinds = Aperture::Strips {
            width: 4.0,
            height: 2.0,
            count: 4,
        };
        let half = blinds.path(0.5, false);
        assert!((half.area() - 4.0).abs() < 1e-9);
        assert!(half.contains((0.5, 0.0).into()));
        assert!(!half.contains((1.0, 0.0).into()));
    }

    #[test]
    fn flight_clears_the_trailing_edge_in_any_frame() {
        let frame = Bounds3D::new_2d(-3.0, -6.0, 3.0, 6.0);
        let object = Bounds3D::new_2d(0.5, -1.0, 2.0, 1.0);
        for dir in [
            Direction::Right,
            Direction::Left,
            Direction::Up,
            Direction::Down,
            Direction::DownLeft,
        ] {
            let delta = flight(frame, object, dir.to_vector());
            assert!(
                object.max.x + delta.x < frame.min.x
                    || object.min.x + delta.x > frame.max.x
                    || object.max.y + delta.y < frame.min.y
                    || object.min.y + delta.y > frame.max.y
            );
        }
    }
}
