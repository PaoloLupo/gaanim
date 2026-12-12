"""Entrances and exits: every built-in way to bring a drawable in and take it out.

Each row plays one animation of ``drawable.animate`` and is labelled with the
call. Entrances keep the drawable hidden until they start; exits leave it
hidden when they end. The final segments pair entrances with their matching exits.
"""

import os

from gaanim import Direction, Scene, Zones

LEFT, RIGHT = Direction.LEFT, Direction.RIGHT

DURATION = 1.2
HOLD = 0.5

scene = Scene()
foreground = scene.colors.foreground
rule = scene.colors.rule


def card(zone):
    """An outlined card in the middle of ``zone``."""
    return scene.geometry.rounded_rect(1.8, 0.56, 0.1).stroke(foreground, 0.03).move_to(*zone.center)


def star(zone):
    """An outlined star in the middle of ``zone``."""
    return scene.geometry.star(5, 0.36, 0.16).stroke(foreground, 0.03).move_to(*zone.center)


def word(zone):
    """A word of text in the middle of ``zone``."""
    return scene.text("Hello").move_to(*zone.center)


def arrow(zone):
    """An arrow that bends across the middle of ``zone``."""
    (x, y), half = zone.center, 1.2
    return scene.geometry.curved_arrow(x - half, y - 0.15, x + half, y - 0.15, 0.8)


def trio(zone):
    """Three dots grouped in the middle of ``zone``."""
    x, y = zone.center
    return scene.geometry.group([scene.geometry.circle(0.2).move_to(x + dx, y) for dx in (-0.7, 0, 0.7)])


def rows(count):
    """``count`` rows of a label column and a stage column, padded from the frame."""
    return scene.layout.zones(Zones.grid(rows=count, columns=["4fr", "3fr"], column_gap="48px", padding="page_padding"))


def table(entries, hold_first=False):
    """Play one animation per row, its code to the left of the drawable it animates.

    ``entries`` are (label, make, animation): ``make(zone)`` builds the drawable
    in the row's stage and ``animation(drawable.animate)`` returns its
    animation. With ``hold_first`` the drawables show for a moment first, as exits need.
    """
    grid = rows(len(entries))
    moves = []
    for index, (label, make, animation) in enumerate(entries):
        scene.text(label, role="code").place(grid[2 * index], anchor="right")
        moves.append(animation(make(grid[2 * index + 1]).animate).duration(DURATION))
    if hold_first:
        scene.wait(HOLD)
    scene.play(moves)
    scene.wait(HOLD)


# Fades change opacity; fade_in_from also slides in from a side, 0.48 units by default.
scene.segment("fades")
table([
    ("fade_in()", card, lambda a: a.fade_in()),
    ("fade_in_from(Direction.UP)", card, lambda a: a.fade_in_from(Direction.UP)),
    ("fade_in_from(Direction.DOWN)", card, lambda a: a.fade_in_from(Direction.DOWN)),
    ("fade_in_from(Direction.LEFT)", card, lambda a: a.fade_in_from(Direction.LEFT)),
    ("fade_in_from(Direction.RIGHT)", card, lambda a: a.fade_in_from(Direction.RIGHT)),
    ("fade_in_from(Direction.UP_LEFT)", card, lambda a: a.fade_in_from(Direction.UP_LEFT)),
    ("fade_in_from(Direction.DOWN_RIGHT)", card, lambda a: a.fade_in_from(Direction.DOWN_RIGHT)),
    ("fade_in_from(Direction.LEFT, 2.0)", card, lambda a: a.fade_in_from(Direction.LEFT, 2.0)),
])

# Stroke entrances trace the outline, then fill it. stroke_width sets the
# traced width, with_pen_tip rides a dot on the drawing end, and lag_ratio
# staggers the members of a group.
scene.segment("strokes")
table([
    ("create()", star, lambda a: a.create()),
    ("create().stroke_width(0.08)", star, lambda a: a.create().stroke_width(0.08)),
    ("create().with_pen_tip()", star, lambda a: a.create().with_pen_tip()),
    ("draw_border_then_fill()", star, lambda a: a.draw_border_then_fill()),
    ("write()", word, lambda a: a.write()),
    ('write(brush="chalk", seed=3)', word, lambda a: a.write(brush="chalk", seed=3)),
    ("create().lag_ratio(0.0)", trio, lambda a: a.create().lag_ratio(0.0)),
    ("create().lag_ratio(1.0)", trio, lambda a: a.create().lag_ratio(1.0)),
])

# Growth scales up from zero about a fixed point: the center, a scene point,
# an edge or corner of the bounds, or an arrow's tail.
scene.segment("growth")
# The pinned point of grow_from_point: the left end of its row's stage.
px, py = rows(7)[5].point("left")
scene.geometry.dot(0.05).fill(rule).move_to(px, py)
table([
    ("grow_from_center()", card, lambda a: a.grow_from_center()),
    ("spin_in_from_nothing()", star, lambda a: a.spin_in_from_nothing()),
    (f"grow_from_point({px:.2f}, {py:.2f})", card, lambda a: a.grow_from_point(px, py)),
    ("grow_from_edge(Direction.DOWN)", card, lambda a: a.grow_from_edge(Direction.DOWN)),
    ("grow_from_edge(Direction.LEFT)", card, lambda a: a.grow_from_edge(Direction.LEFT)),
    ("grow_from_edge(Direction.UP_RIGHT)", card, lambda a: a.grow_from_edge(Direction.UP_RIGHT)),
    ("grow_arrow()", arrow, lambda a: a.grow_arrow()),
])

# Exits leave the drawable hidden: fade_out, the reverse of create and write,
# and a shrink to the center.
scene.segment("exits")
table([
    ("fade_out()", card, lambda a: a.fade_out()),
    ("uncreate()", star, lambda a: a.uncreate()),
    ("uncreate().stroke_width(0.08)", star, lambda a: a.uncreate().stroke_width(0.08)),
    ("unwrite()", word, lambda a: a.unwrite()),
    ("shrink_to_center()", card, lambda a: a.shrink_to_center()),
], hold_first=True)


# The same object enters and leaves. Fly crosses the frame boundary;
# slide uses a short travel distance and keeps the original opacity.
def pair_grid(count):
    return scene.layout.zones(
        Zones.grid(rows=count, columns=["5fr", "2fr"], column_gap="48px", padding="page_padding")
    )


def pairs(entries):
    """Play the two calls on each row, with a pause at the resting pose."""
    grid = pair_grid(len(entries))
    incoming, outgoing = [], []
    for index, (label, make, enter, leave) in enumerate(entries):
        scene.text(label, role="code").place(grid[2 * index], anchor="right")
        item = make(grid[2 * index + 1])
        incoming.append(enter(item.animate).duration(DURATION))
        outgoing.append(leave(item.animate).duration(DURATION))
    scene.play(incoming)
    scene.wait(HOLD)
    scene.play(outgoing)
    scene.wait(HOLD)


scene.segment("travel")
pairs([
    ("fade_in_from(LEFT) / fade_out_to(RIGHT)", card,
     lambda a: a.fade_in_from(LEFT), lambda a: a.fade_out_to(RIGHT)),
    ("slide_in(LEFT) / slide_out(RIGHT)", word,
     lambda a: a.slide_in(LEFT), lambda a: a.slide_out(RIGHT)),
    ("fly_in(RIGHT) / fly_out(RIGHT)", star,
     lambda a: a.fly_in(RIGHT), lambda a: a.fly_out(RIGHT)),
    ("wipe_in() / wipe_out()", word, lambda a: a.wipe_in(), lambda a: a.wipe_out()),
    ("blur_in() / blur_out()", trio, lambda a: a.blur_in(), lambda a: a.blur_out()),
])

scene.segment("scale")
px, py = pair_grid(6)[11].point("left")
scene.geometry.dot(0.05).fill(rule).move_to(px, py)
pairs([
    ("zoom_in() / zoom_out()", word, lambda a: a.zoom_in(), lambda a: a.zoom_out()),
    ("pop_in() / pop_out()", card, lambda a: a.pop_in(), lambda a: a.pop_out()),
    ("bounce_in() / bounce_out()", trio, lambda a: a.bounce_in(), lambda a: a.bounce_out()),
    ("spin_in() / spin_out()", star, lambda a: a.spin_in(), lambda a: a.spin_out()),
    ("grow_from_edge(LEFT) / shrink_to_edge(LEFT)", card,
     lambda a: a.grow_from_edge(LEFT), lambda a: a.shrink_to_edge(LEFT)),
    ("grow_from_point(px, py) / shrink_to_point(px, py)", star,
     lambda a: a.grow_from_point(px, py), lambda a: a.shrink_to_point(px, py)),
])

# One mask spans all the children of each word or group.
def lettering(zone):
    return scene.text("Open", size=0.78).move_to(*zone.center)


scene.segment("masks")
pairs([
    ("iris_in() / iris_out()", lettering, lambda a: a.iris_in(), lambda a: a.iris_out()),
    ('split_in("x") / split_out("x")', trio, lambda a: a.split_in("x"), lambda a: a.split_out("x")),
    ('split_in("y") / split_out("y")', lettering, lambda a: a.split_in("y"), lambda a: a.split_out("y")),
    ("blinds_in(4) / blinds_out(4)", lettering, lambda a: a.blinds_in(4), lambda a: a.blinds_out(4)),
    ('blinds_in(6, axis="x") / blinds_out(6, axis="x")', card,
     lambda a: a.blinds_in(6, axis="x"), lambda a: a.blinds_out(6, axis="x")),
])

# A shared axis turns the entire word. A negative perspective brings
# the opposite side of the card closer to the viewer.
scene.segment("turns")
pairs([
    ('flip_in("y") / flip_out("y")', lettering, lambda a: a.flip_in("y"), lambda a: a.flip_out("y")),
    ('flip_in("x") / flip_out("x")', card, lambda a: a.flip_in("x"), lambda a: a.flip_out("x")),
    ("elastic_in() / elastic_out()", trio, lambda a: a.elastic_in(), lambda a: a.elastic_out()),
    ("roll_in() / roll_out()", star, lambda a: a.roll_in(), lambda a: a.roll_out()),
    ("swing_in() / swing_out()", lettering, lambda a: a.swing_in(), lambda a: a.swing_out()),
])

scene.segment("pivots")
pairs([
    ('flip_in(pivot=LEFT) / flip_out(pivot=LEFT)', lettering,
     lambda a: a.flip_in(pivot=LEFT), lambda a: a.flip_out(pivot=LEFT)),
    ("flip_in(perspective=-0.6) / flip_out()", card,
     lambda a: a.flip_in(perspective=-0.6), lambda a: a.flip_out()),
    ("elastic_in(1.2, 0.5, pivot=LEFT) / elastic_out()", trio,
     lambda a: a.elastic_in(1.2, 0.5, pivot=LEFT), lambda a: a.elastic_out()),
    ("roll_in(RIGHT, 1.5, angle=4.0) / roll_out(LEFT)", star,
     lambda a: a.roll_in(RIGHT, 1.5, angle=4.0), lambda a: a.roll_out(LEFT)),
    ("swing_in(LEFT, angle=-0.7) / swing_out(RIGHT)", lettering,
     lambda a: a.swing_in(LEFT, angle=-0.7), lambda a: a.swing_out(RIGHT)),
])

# Each effect belongs to one drawable. The labels remain sharp.
scene.segment("digital")
pairs([
    ("glitch_in() / glitch_out()", lettering, lambda a: a.glitch_in(), lambda a: a.glitch_out()),
    ("pixelate_in() / pixelate_out()", lettering, lambda a: a.pixelate_in(), lambda a: a.pixelate_out()),
    ("dissolve_in(seed=7) / dissolve_out(seed=7)", card,
     lambda a: a.dissolve_in(seed=7), lambda a: a.dissolve_out(seed=7)),
    ("flicker_in(2, seed=5) / flicker_out(2, seed=5)", trio,
     lambda a: a.flicker_in(2, seed=5), lambda a: a.flicker_out(2, seed=5)),
])

scene.segment("digital_settings")
pairs([
    ("glitch_in(1, seed=4) / glitch_out(0.5)", card,
     lambda a: a.glitch_in(1, seed=4), lambda a: a.glitch_out(0.5)),
    ("pixelate_in(320) / pixelate_out(140)", star,
     lambda a: a.pixelate_in(320), lambda a: a.pixelate_out(140)),
    ("dissolve_in(100) / dissolve_out(24)", lettering,
     lambda a: a.dissolve_in(100), lambda a: a.dissolve_out(24)),
    ("flicker_in() / flicker_out()", lettering, lambda a: a.flicker_in(), lambda a: a.flicker_out()),
])

# Compare rotating shards with tiles that move at staggered times.
scene.segment("fragments")
pairs([
    ("shatter_in() / shatter_out()", lettering,
     lambda a: a.shatter_in(), lambda a: a.shatter_out()),
    ("shatter_in(3, 2, seed=4) / shatter_out(3, 2)", card,
     lambda a: a.shatter_in(3, 2, seed=4), lambda a: a.shatter_out(3, 2)),
    ("assemble_in() / assemble_out()", lettering,
     lambda a: a.assemble_in(), lambda a: a.assemble_out()),
    ("assemble_in(4, 2) / assemble_out(4, 2)", card,
     lambda a: a.assemble_in(4, 2), lambda a: a.assemble_out(4, 2)),
])

scene.segment("particles")
pairs([
    ("dust_in(LEFT) / dust_out(RIGHT)", lettering,
     lambda a: a.dust_in(LEFT), lambda a: a.dust_out(RIGHT)),
    ("dust_in(grain=0.08) / dust_out(grain=0.08)", card,
     lambda a: a.dust_in(grain=0.08), lambda a: a.dust_out(grain=0.08)),
    ("sparkle_in() / sparkle_out()", lettering,
     lambda a: a.sparkle_in(), lambda a: a.sparkle_out()),
    ("sparkle_in(0.24, seed=3) / sparkle_out(0.12)", trio,
     lambda a: a.sparkle_in(0.24, seed=3), lambda a: a.sparkle_out(0.12)),
])

if snapshots := os.environ.get("GAANIM_SNAPSHOTS"):
    # Early, mid-way and settled in the three entrance segments, then the
    # exits held, mid-way and gone.
    scene.snapshots(
        snapshots,
        [(DURATION + HOLD) * index + t for index in range(3) for t in (0.3, 0.7, 1.4)]
        + [3 * (DURATION + HOLD) + t for t in (0.3, 1.0, 1.4, 2.0)],
    )
else:
    scene.render()
