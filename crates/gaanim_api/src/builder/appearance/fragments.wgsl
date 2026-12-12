// All positions are in scene units around the input image's center, y down.
// The clock is the clip's eased hidden fraction. No frame history is needed.
fn mix_bits(x: u32) -> u32 {
    var h = x ^ (u32(gaanim_uniforms.lo) | (u32(gaanim_uniforms.hi) << 16u));
    h = (h ^ (h >> 16u)) * 0x7feb352du;
    h = (h ^ (h >> 15u)) * 0x846ca68bu;
    return h ^ (h >> 16u);
}

fn random01(key: u32) -> f32 {
    return f32(mix_bits(key) >> 8u) / 16777216.0;
}

fn cell_key(cell: vec2<i32>) -> u32 {
    return bitcast<u32>(cell.x) * 0x9e3779b9u + bitcast<u32>(cell.y) * 0x85ebca6bu;
}

// Accumulate in premultiplied alpha. The post-process interface expects
// straight color both when sampling and when returning the result.
fn add_ink(acc: vec4<f32>, color: vec4<f32>, opacity: f32) -> vec4<f32> {
    let a = color.a * opacity;
    return acc * (1.0 - a) + vec4<f32>(color.rgb * a, a);
}

fn straight(acc: vec4<f32>) -> vec4<f32> {
    return vec4<f32>(acc.rgb / max(acc.a, 0.000001), acc.a);
}

fn pieces(p: vec2<f32>, frame: vec2<f32>, extent: vec2<f32>, t: f32) -> vec4<f32> {
    let shards = gaanim_uniforms.mode < 0.5;
    let cols = u32(gaanim_uniforms.cols);
    let rows = u32(gaanim_uniforms.rows);
    let parts = select(1u, 2u, shards);
    let tile = extent / vec2<f32>(f32(cols), f32(rows));
    let spread = gaanim_uniforms.amount;
    let half_size = 0.5 * extent;
    var acc = vec4<f32>(0.0);
    // Invert each rigid motion. Only sample the texture inside the source
    // polygon, so the edges of a glyph travel with their original piece.
    for (var i = 0u; i < cols * rows * parts; i++) {
        let cell = i / parts;
        let index = vec2<f32>(f32(cell % cols), f32(cell / cols));
        let key = 7u * i;
        let r = random01(key);
        let s = random01(key + 1u);
        let v = random01(key + 2u);
        let flip = (mix_bits(cell + 901u) & 1u) != 0u;
        let lower = (i & 1u) != 0u;
        var center = vec2<f32>(0.5);
        if (shards) {
            center = vec2<f32>(select(1.0, 2.0, lower) / 3.0);
            if (flip) { center.x = 1.0 - center.x; }
        }
        let pivot = (index + center) * tile - half_size;
        var local = t;
        var source: vec2<f32>;
        let angle = 6.2831853 * s;
        let axis = vec2<f32>(cos(angle), sin(angle));
        if (shards) {
            let radial = pivot / max(length(pivot), 0.0001);
            let velocity = (radial * 0.58 + axis * 0.42) * (0.45 + 0.55 * r);
            let drift = spread * t * (velocity + vec2<f32>(0.0, 0.35 * t));
            let q = p - pivot - drift;
            if (dot(q, q) > dot(tile, tile)) { continue; }
            let spin = (v - 0.5) * 5.6 * t;
            let cs = cos(spin);
            let sn = sin(spin);
            source = pivot + vec2<f32>(cs * q.x - sn * q.y, sn * q.x + cs * q.y);
        } else {
            // Tiles leave at staggered instants and snap into place in reverse.
            local = smoothstep(0.45 * v, 0.55 + 0.45 * v, t);
            let drift = spread * local * (0.4 + 0.6 * r) * axis;
            source = pivot + (p - pivot - drift) / (1.0 - 0.65 * local);
        }
        let grid = (source + half_size) / tile;
        // Assign any extra antialias or stroke padding to the outer cells.
        let owner = clamp(floor(grid), vec2<f32>(0.0), vec2<f32>(f32(cols - 1u), f32(rows - 1u)));
        if (any(owner != index)) { continue; }
        if (shards) {
            let f = grid - index;
            let diagonal = select(f.x, 1.0 - f.x, flip) + f.y;
            if ((diagonal >= 1.0) != lower) { continue; }
        }
        let ink = gaanim_scene(source / frame + 0.5);
        acc = add_ink(acc, ink, 1.0 - smoothstep(0.3, 1.0, local));
    }
    return straight(acc);
}

fn dust(p: vec2<f32>, frame: vec2<f32>, t: f32) -> vec4<f32> {
    let drift = vec2<f32>(gaanim_uniforms.dx, gaanim_uniforms.dy);
    let normal = vec2<f32>(-drift.y, drift.x);
    let grain = gaanim_uniforms.amount;
    var acc = vec4<f32>(0.0);
    // Every grain belongs to exactly one stream. Inverse sampling keeps
    // the cost bounded independently of the number of grains on the ink.
    for (var i = 0u; i < 24u; i++) {
        let r = random01(3u * i);
        let s = random01(3u * i + 1u);
        let v = random01(3u * i + 2u);
        let age = clamp((t - 0.42 * v) / 0.58, 0.0, 1.0);
        let curl = (s - 0.5) * 0.84 + 0.16 * sin(age * 5.0 + 6.28 * r);
        let source = p - age * (drift * (0.38 + 0.62 * r) + normal * curl);
        let grid = source / grain;
        let key = cell_key(vec2<i32>(floor(grid)));
        if (mix_bits(key) % 24u != i) { continue; }
        let d = length(fract(grid) - 0.5);
        let radius = 0.76 - age * 0.52;
        let mask = 1.0 - smoothstep(radius - 0.04, radius + 0.04, d);
        let ink = gaanim_scene(source / frame + 0.5);
        acc = add_ink(acc, ink, mask * (1.0 - smoothstep(0.15, 1.0, age)));
    }
    return straight(acc);
}

fn sparkle(p: vec2<f32>, frame: vec2<f32>, extent: vec2<f32>, t: f32) -> vec4<f32> {
    let radius = gaanim_uniforms.amount;
    let front = mix(-0.35, 1.35, 1.0 - t);
    let x = p.x / extent.x + 0.5;
    let ink = gaanim_scene(p / frame + 0.5);
    let cover = smoothstep(-0.13, 0.13, front - x);
    var acc = add_ink(vec4<f32>(0.0), ink, cover);
    let base = vec2<i32>(floor(p / radius));
    // A glint is anchored to an actual ink sample, never a text box.
    for (var i = 0; i < 9; i++) {
        let cell = base + vec2<i32>(i % 3 - 1, i / 3 - 1);
        let key = cell_key(cell);
        let jitter = vec2<f32>(random01(key), random01(key + 1u));
        let center = (vec2<f32>(cell) + jitter) * radius;
        let delta = abs(p - center) / radius;
        let d = length(delta);
        if (d >= 1.0) { continue; }
        let peak = center.x / extent.x + 0.5 + 0.22 * (random01(key + 2u) - 0.5);
        let pulse = 1.0 - smoothstep(0.0, 0.21, abs(front - peak));
        if (pulse <= 0.0) { continue; }
        let tint = gaanim_scene(center / frame + 0.5);
        let rays = exp(-24.0 * min(delta.x, delta.y)) * (1.0 - d);
        let core = exp(-9.0 * d * d);
        let light = vec4<f32>(mix(tint.rgb, vec3<f32>(1.0), 0.86), tint.a);
        acc = add_ink(acc, light, pulse * min(1.0, 1.6 * rays + core));
    }
    return straight(acc);
}

fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {
    let t = gaanim_uniforms.hidden;
    let extent = vec2<f32>(gaanim_uniforms.width, gaanim_uniforms.height);
    let frame = extent + 2.0 * gaanim_uniforms.padding;
    let p = (uv - 0.5) * frame;
    if (gaanim_uniforms.mode < 1.5) { return pieces(p, frame, extent, t); }
    if (gaanim_uniforms.mode < 2.5) { return dust(p, frame, t); }
    return sparkle(p, frame, extent, t);
}
