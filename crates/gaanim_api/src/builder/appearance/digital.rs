//! Temporary post-processing for one drawable and its descendants.
use super::*;
use gaanim_renderer::object_effects::ShaderEffect;
use gaanim_renderer::post_presets::PostPreset;
use gaanim_renderer::post_process::{PostProcessPass, PostProcessShader};
use std::sync::OnceLock;

// A fixed threshold per cell gives the same pattern on every frame and
// makes an exit retrace an entrance with the same seed. Keep the two
// halves of the seed exact when passing them through f32 uniforms.
const DISSOLVE: &str = r#"
fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {
    let size = max(1.0, gaanim_uniforms.grain * resolution.y / 1080.0);
    let cell = vec2<u32>(floor(uv * resolution / size));
    let seed = u32(gaanim_uniforms.lo) | (u32(gaanim_uniforms.hi) << 16u);
    var h = (cell.x * 0x9e3779b9u + cell.y * 0x85ebca6bu) ^ seed;
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    h = (h ^ (h >> 15u)) * 0x846ca68bu;
    h = h ^ (h >> 16u);
    let threshold = (f32(h >> 9u) + 0.5) / 8388608.0;
    let color = gaanim_scene(uv);
    return vec4<f32>(color.rgb, color.a * step(gaanim_uniforms.hidden, threshold));
}
"#;

fn dissolve_shader() -> PostProcessShader {
    static SHADER: OnceLock<PostProcessShader> = OnceLock::new();
    SHADER
        .get_or_init(|| {
            PostProcessShader::with_uniforms(DISSOLVE, ["hidden", "grain", "lo", "hi"])
                .expect("valid dissolve shader")
        })
        .clone()
}

/// The shader works in scene units around the center of the input texture.
/// Give it transparent space for the moving ink, including a rotating corner.
fn fragments(style: Appearance, size: DVec3, exit: bool) -> DigitalLens {
    static SHADER: OnceLock<PostProcessShader> = OnceLock::new();
    let shader = SHADER.get_or_init(|| {
        PostProcessShader::with_uniforms(
            include_str!("fragments.wgsl"),
            [
                "hidden", "lo", "hi", "mode", "width", "height", "padding", "cols", "rows",
                "amount", "dx", "dy",
            ],
        )
        .expect("valid fragment shader")
    });
    let (mode, seed, margin, params) = match style {
        Appearance::Shatter {
            columns,
            rows,
            spread,
            seed,
        }
        | Appearance::Assemble {
            columns,
            rows,
            spread,
            seed,
        } => {
            let shards = matches!(style, Appearance::Shatter { .. });
            let cols = f64::from(columns.max(1));
            let rows = f64::from(rows.max(1));
            let corner = (size.x / cols).hypot(size.y / rows);
            let reach = if shards {
                spread * 1.35 + corner * 0.75
            } else {
                spread
            };
            (
                if shards { 0.0 } else { 1.0 },
                seed,
                reach,
                [cols, rows, spread, 0.0, 0.0],
            )
        }
        Appearance::Dust {
            offset,
            grain,
            seed,
        } => {
            // Image coordinates run downwards.
            (
                2.0,
                seed,
                offset.length() * 1.25 + grain,
                [0.0, 0.0, grain, offset.x, -offset.y],
            )
        }
        Appearance::Sparkle { size, seed } => (3.0, seed, size, [0.0, 0.0, size, 0.0, 0.0]),
        _ => unreachable!("expected fragments or particles"),
    };
    let mut values = vec![
        0.0,
        (seed & 65535) as f64,
        (seed >> 16) as f64,
        mode,
        size.x.max(1e-6),
        size.y.max(1e-6),
        margin,
    ];
    values.extend(params);
    DigitalLens {
        pass: PostProcessPass::constant(shader.clone(), &values).expect("fragment uniforms match"),
        from: 0.0,
        to: 1.0,
        exit,
        margin,
    }
}

// The authored chain is installed after scheduling, so save it on the
// first active frame. Never append a pass to a previous sample's chain.
#[derive(bevy::prelude::Component)]
struct RestingShader(Option<ShaderEffect>);

#[derive(Debug, Clone)]
pub(super) struct DigitalLens {
    pass: PostProcessPass,
    from: f64,
    to: f64,
    exit: bool,
    margin: f64,
}

impl DigitalLens {
    pub(super) fn new(style: Appearance, exit: bool, size: DVec3) -> Self {
        let (pass, from, to) = match style {
            Appearance::Glitch { intensity, seed } => {
                // Keep the preset's floating-point hash in a small range
                // even when the user supplies a large seed.
                let key = gaanim_math::SeededRng::new(seed.into()).uniform(0.0, 100.0);
                (
                    PostProcessPass::constant(PostPreset::Glitch.shader(), &[0.0, key]),
                    0.0,
                    intensity,
                )
            }
            Appearance::Pixelate(size) => (
                PostProcessPass::constant(PostPreset::Pixelate.shader(), &[1.0]),
                1.0,
                size,
            ),
            Appearance::Dissolve { grain, seed } => (
                PostProcessPass::constant(
                    dissolve_shader(),
                    &[0.0, grain, (seed & 65535) as f64, (seed >> 16) as f64],
                ),
                0.0,
                1.0,
            ),
            _ => return fragments(style, size, exit),
        };
        Self {
            pass: pass.expect("preset uniforms match"),
            from,
            to,
            exit,
            margin: 0.0,
        }
    }
}

impl AnimatableLens for DigitalLens {
    fn interpolate(&self, world: &mut bevy::prelude::World, entity: Entity, t: f64) {
        let Ok(mut target) = world.get_entity_mut(entity) else {
            return;
        };
        // At either endpoint opacity alone owns visibility. Release the
        // temporary texture also when seeking back before the first clip.
        if t <= 0.0 || t >= 1.0 {
            if let Some(RestingShader(base)) = target.take::<RestingShader>() {
                if let Some(effect) = base {
                    target.insert(effect);
                } else {
                    target.remove::<ShaderEffect>();
                }
            }
            return;
        }
        let base = if let Some(saved) = target.get::<RestingShader>() {
            saved.0.clone()
        } else {
            let base = target.get::<ShaderEffect>().cloned();
            target.insert(RestingShader(base.clone()));
            base
        };
        let mut effect = base.unwrap_or_else(|| ShaderEffect {
            post: Default::default(),
            margin: 0.0,
        });
        let hidden = if self.exit { t } else { 1.0 - t };
        let mut pass = self.pass.clone();
        pass.values[0] =
            gaanim_animation::ScalarSource::constant(self.from + (self.to - self.from) * hidden);
        if self.margin > 0.0 {
            // An existing glow or outline belongs to the fragment, too.
            if effect.margin > 0.0 {
                for side in &mut pass.values[4..6] {
                    *side = gaanim_animation::ScalarSource::constant(
                        side.constant_value().unwrap() + 2.0 * effect.margin,
                    );
                }
            }
            effect.margin += self.margin;
        }
        effect.post.passes.push(pass);
        target.insert(effect);
    }

    fn clone_box(&self) -> Box<dyn AnimatableLens> {
        Box::new(self.clone())
    }
    fn type_name(&self) -> &'static str {
        "AppearanceShader"
    }
    fn hold_channel(&self) -> Option<&'static str> {
        Some("AppearanceShader")
    }
    fn history_free(&self) -> bool {
        true
    }
}

/// Alternate short flashes and dim intervals, followed by steady light.
/// Sample once so seeking and frame rate cannot affect the sequence.
pub(super) fn flicker(rate: &RateFunc, flashes: u8, seed: u32, exit: bool) -> RateFunc {
    let mut rng = gaanim_math::SeededRng::new(seed.into());
    let count = flashes.max(1) as usize;
    let pulses: Vec<_> = (0..count)
        .map(|_| {
            (
                rng.uniform(0.3, 0.7),
                rng.uniform(0.55, 1.0),
                rng.uniform(0.02, 0.22),
            )
        })
        .collect();
    let samples = (count + 1) * 32;
    let values = (0..=samples)
        .map(|i| {
            let t = rate.evaluate(i as f64 / samples as f64).clamp(0.0, 1.0);
            let phase = (if exit { 1.0 - t } else { t }) * (count + 1) as f64;
            // Join each pulse at the previous low. A backward sample a
            // fraction below a boundary must see the same brightness.
            let index = (phase as usize).min(count);
            let start = if index == 0 { 0.0 } else { pulses[index - 1].2 };
            let x = phase - index as f64;
            let opacity = if let Some(&(width, peak, low)) = pulses.get(index) {
                let rise = (x * 12.0).min(1.0);
                let fall = ((x - width) * 12.0).clamp(0.0, 1.0);
                start + (peak - start) * rise + (low - peak) * fall
            } else {
                start + (1.0 - start) * (x * 4.0).min(1.0)
            };
            if exit { 1.0 - opacity } else { opacity }
        })
        .collect::<Vec<_>>();
    RateFunc::Sampled(values.into())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn flicker_retraces_seeded_pulses() {
        let entrance = flicker(&RateFunc::Linear, 4, 7, false);
        let exit = flicker(&RateFunc::Linear, 4, 7, true);
        let other = flicker(&RateFunc::Linear, 4, 9, false);
        assert_eq!(entrance.evaluate(0.0), 0.0);
        assert_eq!(entrance.evaluate(1.0), 1.0);
        assert_ne!(entrance.evaluate(0.05), other.evaluate(0.05));
        for i in 0..=200 {
            let t = i as f64 / 200.0;
            assert!((entrance.evaluate(t) + exit.evaluate(1.0 - t) - 1.0).abs() < 1e-10);
        }
    }
}
