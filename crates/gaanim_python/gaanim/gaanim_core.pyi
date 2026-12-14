"""Typed public API for Gaanim.

The examples in these stubs are intended to be copied into a small Scene
script. All camera durations are in seconds; 3D angles are in radians.
"""

from __future__ import annotations

import os
from typing import Any, Callable, ClassVar, Iterator, Literal, Mapping, Optional, Self, Sequence, TypeAlias, overload
from .live import Player, Pose, State
from .questions import Question
from .matrix import Matrix
from .data_structures import Array, LinkedList, Queue, Stack
from .pointer import Pointer
from .timeline import Timeline
from .sections import SceneSections
from .animation_types import AnimationChannel, CustomAnimationValues

CurvePoint: TypeAlias = tuple[float, float]
"""A coordinate pair used by :meth:`Scene.path` and :meth:`Scene.curve`."""

CurveControl: TypeAlias = CurvePoint | Literal["auto"] | None
"""A Bézier control point, an automatically reflected handle, or a collapsed handle."""

CurveCommand: TypeAlias = tuple[str, Sequence[CurvePoint | CurveControl]]
"""A ``Scene.path`` or ``Scene.curve`` command and its arguments."""

BlendModeName: TypeAlias = Literal[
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
]
"""A ``Drawable.blend`` mode: a separable or non-separable mix, or ``"add"``."""

ThemeName: TypeAlias = Literal[
    "technical",
    "presentation",
    "paper",
    "dracula",
    "nord",
    "solarized-dark",
    "solarized-light",
    "gruvbox-dark",
    "tokyo-night",
    "catppuccin-mocha",
    "catppuccin-latte",
    "gaanim",
    "scientific",
    "deck",
    "light",
    "gruvbox",
    "tokyo",
    "catppuccin",
    "mocha",
    "latte",
]
"""A built-in theme name or alias accepted by ``Scene(theme=...)``,
``Canvas.set_theme`` and ``Theme(base)``. Matching ignores case.

Aliases: ``scientific`` → ``technical``, ``deck`` → ``presentation``,
``light`` → ``paper``, ``gruvbox`` → ``gruvbox-dark``, ``tokyo`` →
``tokyo-night``, ``catppuccin``/``mocha`` → ``catppuccin-mocha`` and
``latte`` → ``catppuccin-latte``. ``Theme.schemes()`` lists the canonical names.
"""

class EasingCurve:
    """A discoverable curve family used by the typed ``Easing`` factories."""
    QUADRATIC: ClassVar[EasingCurve]
    CUBIC: ClassVar[EasingCurve]
    QUARTIC: ClassVar[EasingCurve]
    QUINTIC: ClassVar[EasingCurve]
    EXPONENTIAL: ClassVar[EasingCurve]
    SINE: ClassVar[EasingCurve]
    CIRCULAR: ClassVar[EasingCurve]
    BACK: ClassVar[EasingCurve]
    ELASTIC: ClassVar[EasingCurve]
    BOUNCE: ClassVar[EasingCurve]

class Easing:
    """An immutable, IDE-discoverable animation timing function.

    Use a preset such as ``Easing.SMOOTH`` or a validated factory such as
    ``Easing.spring(stiffness=90, damping=12)``. Instances only describe
    interpolation and never mutate an animation or timeline.
    """
    LINEAR: ClassVar[Easing]
    SMOOTH: ClassVar[Easing]
    DOUBLE_SMOOTH: ClassVar[Easing]
    THERE_AND_BACK: ClassVar[Easing]
    LINGERING: ClassVar[Easing]
    RUNNING_START: ClassVar[Easing]
    EXPONENTIAL_DECAY: ClassVar[Easing]
    NOT_QUITE_THERE: ClassVar[Easing]
    SMOOTH_SPRING: ClassVar[Easing]
    """Critically damped spring: fastest settle without overshoot."""
    GENTLE: ClassVar[Easing]
    """Soft, unhurried spring with a barely visible overshoot."""
    QUICK: ClassVar[Easing]
    """Brisk spring with a small overshoot that settles early."""
    SNAPPY: ClassVar[Easing]
    """Fast spring with a crisp 20% overshoot."""
    BOUNCY: ClassVar[Easing]
    """Playful spring with a 45% overshoot and visible rebounds."""
    @staticmethod
    def ease_in(curve: EasingCurve) -> Easing: ...
    @staticmethod
    def ease_out(curve: EasingCurve) -> Easing: ...
    @staticmethod
    def ease_in_out(curve: EasingCurve) -> Easing: ...
    @staticmethod
    def spring(
        stiffness: Optional[float] = None,
        damping: Optional[float] = None,
        *,
        mass: float = 1.0,
        velocity: float = 0.0,
        bounce: Optional[float] = None,
    ) -> Easing:
        """Create a spring, physically or perceptually.

        With ``bounce`` in ``[0, 1)`` the spring is perceptual: its peak
        overshoot is ``bounce`` of the distance travelled (0 is critically
        damped) and it settles within the animation's duration, so
        ``duration`` alone sets the pace. Otherwise ``stiffness`` (default 90)
        must be positive, ``damping`` (default 12) non-negative, and ``mass``
        positive; the clip spans five physical seconds as before.
        ``velocity`` is the initial speed in distances per clip duration.
        Every spring ends exactly on its target. Invalid values, or
        ``bounce`` combined with physical parameters, raise ``ValueError``.

        Example:
            logo.animate.scale_to(1.0).duration(0.6).easing(Easing.spring(bounce=0.35))
        """
        ...
    @staticmethod
    def back(overshoot: float = 1.70158, *, mode: Literal["in", "out", "in_out"] = "out") -> Easing:
        """Pull back (``in``) or overshoot (``out``) by a non-negative ``overshoot``."""
        ...
    @staticmethod
    def elastic(amplitude: float = 1.0, period: float = 0.3, *, mode: Literal["in", "out", "in_out"] = "out") -> Easing:
        """Oscillate like a plucked band; ``amplitude >= 1``, ``period > 0`` in clip fractions."""
        ...
    @staticmethod
    def bounce(strength: float = 1.0, *, mode: Literal["in", "out", "in_out"] = "out") -> Easing:
        """Bounce on arrival; ``strength`` blends from a cubic ease (0) to the classic bounce (1)."""
        ...
    @staticmethod
    def slow_mo(linear_ratio: float = 0.7, power: float = 0.7) -> Easing:
        """Rush in, glide through a slow linear middle, rush out (both arguments in ``[0, 1]``)."""
        ...
    @staticmethod
    def rough(strength: float = 1.0, points: int = 20, seed: int = 0) -> Easing:
        """Deterministic jittery ramp through ``points`` random knots, for flicker and glitches."""
        ...
    @staticmethod
    def squish(easing: Easing, start: float, end: float) -> Easing:
        """Run ``easing`` only between ``start`` and ``end`` (``0 <= start < end <= 1``), holding its ends outside."""
        ...
    @staticmethod
    def from_svg(path: str, samples: int = 256) -> Easing:
        """Sample an SVG path drawn in the unit square (x = time, y = progress).

        The path must run from x = 0 to x = 1 without moving backwards in x
        and stay within y in ``[-1, 2]``; otherwise ``ValueError`` is raised.

        Example:
            Easing.from_svg("M0,0 C0.3,0 0.2,1.2 1,1")
        """
        ...
    @staticmethod
    def steps(count: int, jump: Literal["start", "end", "none", "both"] = "end") -> Easing:
        """Create a discrete easing with CSS ``steps()`` jump positions."""
        ...
    @staticmethod
    def mirror(easing: Easing) -> Easing: ...
    @staticmethod
    def there_and_back(pause: float = 0.0) -> Easing:
        """Rise and return, optionally pausing at the peak for a fraction in ``[0, 1]``."""
        ...
    @staticmethod
    def cubic_bezier(x1: float, y1: float, x2: float, y2: float) -> Easing:
        """Create a finite CSS-style cubic Bézier; both X controls must be in ``[0, 1]``."""
        ...
    @staticmethod
    def custom(function: Callable[[float], float], samples: int = 256) -> Easing:
        """Sample ``function`` once into a lookup table interpolated linearly.

        ``function`` is called ``samples`` times, at evenly spaced ``t`` from
        0 to 1, when the easing is created; rendering never calls back into
        Python, so previews, seeks and exports agree. Values must be finite
        and within ``[-1, 2]`` (overshoot is allowed); otherwise, or when
        ``samples`` is outside ``[2, 65536]``, ``ValueError`` is raised.

        Example:
            Easing.custom(lambda t: 1 - (1 - t) ** 4, samples=256)
        """
        ...

class Color:
    @overload
    def __init__(self, value: ColorLike) -> None: ...
    @overload
    def __init__(self, r: int, g: int, b: int, a: int = 255) -> None: ...
    @staticmethod
    def from_hex(value: str) -> Color: ...
    @staticmethod
    def from_rgb(r: int, g: int, b: int) -> Color: ...
    @staticmethod
    def from_rgba(r: int, g: int, b: int, a: int) -> Color: ...
    @staticmethod
    def from_hsl(h: float, s: float, l: float, a: float = 1.0) -> Color:
        """Create HSL color; saturation, lightness, and alpha use 0..1."""
        ...
    @staticmethod
    def from_oklch(l: float, c: float, h: float, a: float = 1.0) -> Color:
        """Create perceptual OKLCH color; lightness and alpha use 0..1."""
        ...
    @property
    def r(self) -> int:
        """Red channel as an 8-bit sRGB integer (0..255)."""
        ...
    @property
    def g(self) -> int:
        """Green channel as an 8-bit sRGB integer (0..255)."""
        ...
    @property
    def b(self) -> int:
        """Blue channel as an 8-bit sRGB integer (0..255)."""
        ...
    @property
    def a(self) -> int:
        """Alpha channel as an 8-bit integer (0..255)."""
        ...

    """A CSS Color 4 or explicit RGBA color.

    Examples include ``Color("#0f172a")``, ``Color("oklch(62% .2 260)")``
    and ``Color(15, 23, 42)``. Any other color value, such as ``Color(GOLD)``
    or ``Color((15, 23, 42))``, returns that color. Invalid syntax or
    component ranges raise ``ValueError``.
    """

ColorLike: TypeAlias = Color | str | tuple[int, int, int] | tuple[int, int, int, int]

class ColorMap:
    """A continuous or categorical map from normalized values to colors.

    Built-ins include the canonical Matplotlib and Scientific Colour Maps.
    Names are case-insensitive.
    """
    def __init__(self, name: str) -> None: ...
    @staticmethod
    def named(name: str) -> ColorMap: ...
    @staticmethod
    def from_colors(colors: Sequence[ColorLike], positions: Optional[Sequence[float]] = None) -> ColorMap: ...
    @staticmethod
    def names(category: Optional[Literal["matplotlib", "scientific"]] = None) -> list[str]: ...
    @property
    def name(self) -> Optional[str]: ...
    @property
    def category(self) -> Optional[str]: ...
    @property
    def categorical(self) -> bool: ...
    def sample(self, position: float) -> Color: ...
    def colors(self, count: int) -> list[Color]: ...
    def reversed(self) -> ColorMap: ...
    def with_alpha(self, alpha: float) -> ColorMap: ...

ColorMapLike: TypeAlias = ColorMap | str

class Palette:
    """Categorical colors handed to categories in turn: legends, chart series, slices, bar races.

    ``Palette("okabe_ito")`` takes a built-in palette (``Palette.names()``:
    ``gaanim``, the default, ``tableau10``, ``okabe_ito``, which suits
    color-blind viewers, ``set2``, ``dark2``, ``paired`` and the categorical
    colormaps ``tab10``, ``tab20``, ``tab20b`` and ``tab20c``);
    ``Palette([RED, "#22c55e", (40, 90, 200)])`` takes your own colors.
    When categories outnumber the colors, the palette goes round again, each
    lap a little lighter or darker, so no two categories share a color. An
    unknown name or an empty list raises ``ValueError``.

    Example:
        theme = Theme("gaanim", palette=Palette("okabe_ito").rotate(2))
    """
    def __init__(self, colors: PaletteLike) -> None: ...
    @staticmethod
    def names() -> list[str]:
        """The built-in palette names."""
        ...
    @staticmethod
    def from_colormap(colormap: ColorMapLike, count: int) -> Palette:
        """``count`` colors spread evenly along ``colormap``, end to end."""
        ...
    @property
    def name(self) -> Optional[str]:
        """The built-in name, or ``None`` for custom or derived palettes."""
        ...
    def colors(self, count: Optional[int] = None) -> list[Color]:
        """The palette's own colors, or those of the first ``count`` categories, laps included."""
        ...
    def color(self, index: int) -> Color:
        """The color of the category at ``index``, laps included."""
        ...
    def __getitem__(self, index: int) -> Color: ...
    def __len__(self) -> int: ...
    def reversed(self) -> Palette:
        """The same colors in the opposite order."""
        ...
    def rotate(self, steps: int) -> Palette:
        """The same colors starting ``steps`` later; negative steps turn the other way."""
        ...

PaletteLike: TypeAlias = Palette | str | Sequence[ColorLike]

class ThemeColors:
    """The colors of the scene's active theme by role, from ``scene.colors``.

    Every role is an attribute, so an editor completes it and a type checker
    catches a misspelled one: ``scene.colors.accent`` instead of
    ``scene.canvas.color("accent")``. Each read resolves the theme active at
    that moment, so after ``scene.canvas.set_theme`` the same expression gives
    the new theme's color, and a drawable keeps the color it was given.
    Roles a theme adds with ``Theme(colors={"brand": ...})``, or a role named
    in a variable, are read by subscript: ``scene.colors["brand"]``. ``in``,
    ``len`` and iteration list the theme's roles. A scene without a theme
    (``Scene(theme=None)``) raises ``ValueError`` on every read, and an
    unknown role ``KeyError``.

    Example:
        colors = scene.colors
        card = scene.geometry.rounded_rect(4, 2, 0.2).fill(colors.panel).stroke(colors.rule, 0.02)
        scene.play([card.animate.stroke(colors.accent, 0.04)])
    """
    @property
    def background(self) -> Color:
        """The frame's background."""
        ...
    @property
    def foreground(self) -> Color:
        """Text and the default ink."""
        ...
    @property
    def primary(self) -> Color:
        """The same color as ``foreground``."""
        ...
    @property
    def body(self) -> Color:
        """The same color as ``foreground``."""
        ...
    @property
    def muted(self) -> Color:
        """Secondary text and quiet marks."""
        ...
    @property
    def secondary(self) -> Color:
        """The same color as ``muted``."""
        ...
    @property
    def title(self) -> Color:
        """Titles."""
        ...
    @property
    def accent(self) -> Color:
        """The color that draws the eye."""
        ...
    @property
    def chart(self) -> Color:
        """Chart marks without a color of their own."""
        ...
    @property
    def panel(self) -> Color:
        """Panels and cards behind content."""
        ...
    @property
    def header(self) -> Color:
        """Headers of tables and panels."""
        ...
    @property
    def rule(self) -> Color:
        """Rules, grids and borders."""
        ...
    @property
    def border(self) -> Color:
        """The same color as ``rule``."""
        ...
    @property
    def success(self) -> Color:
        """Good news."""
        ...
    @property
    def warning(self) -> Color:
        """Caution."""
        ...
    @property
    def danger(self) -> Color:
        """Bad news and errors."""
        ...
    @property
    def shadow(self) -> Color:
        """Drop shadows."""
        ...
    @property
    def palette(self) -> Palette:
        """The categorical palette that colors chart categories, as ``scene.canvas.palette()``."""
        ...
    def __getitem__(self, role: str) -> Color:
        """The color of any role, the theme's own included; an unknown one raises ``KeyError``."""
        ...
    def __contains__(self, role: str) -> bool: ...
    def __iter__(self) -> Iterator[str]: ...
    def __len__(self) -> int: ...

class Brush:
    @staticmethod
    def solid(color: ColorLike) -> Brush:
        """A brush of one color, the same as passing ``color`` to ``fill`` or ``stroke``.

        Example:
            card.fill(Brush.solid(BLUE))
        """
        ...
    @staticmethod
    def linear(
        colors: Sequence[ColorLike],
        *,
        start: tuple[float, float],
        end: tuple[float, float],
        extend: Literal["pad", "repeat", "reflect"] = "pad",
    ) -> Brush:
        """A linear gradient from ``start`` to ``end``, with ``colors`` spread evenly.

        ``start`` and ``end`` are in the local units of the object painted,
        whose origin is usually its center, so the gradient moves, turns and
        scales with it. At least two colors are needed. ``extend`` sets what
        lies past the ends: ``"pad"`` holds the end colors, ``"repeat"``
        repeats the ramp and ``"reflect"`` mirrors it.

        A group passes the brush to each member, which paints it in its own
        local units: a gradient does not run across the group. For one
        gradient over several shapes, join them with
        ``scene.geometry.union(...)`` or give each member a brush shifted by
        its position.

        Example:
            card = scene.geometry.rounded_rect(6, 2.75, 0.35)
            card.fill(Brush.linear([BLUE, GOLD], start=(-3, 0), end=(3, 0)))
        """
        ...
    @staticmethod
    def radial(
        colors: Sequence[ColorLike],
        *,
        center: tuple[float, float] = (0.0, 0.0),
        radius: float,
        extend: Literal["pad", "repeat", "reflect"] = "pad",
    ) -> Brush:
        """A radial gradient from ``center`` out to ``radius``, with ``colors`` spread evenly.

        ``center`` and ``radius`` are in the local units of the object
        painted, whose origin is usually its center. At least two colors are
        needed; ``extend`` works as in ``linear``. A group passes the brush to
        each member, which paints it around its own origin.

        Example:
            orb = scene.geometry.circle(1.5)
            orb.fill(Brush.radial(["white", BLUE], center=(-0.4, 0.4), radius=1.9))
        """
        ...
    @staticmethod
    def sweep(
        colors: Sequence[ColorLike],
        *,
        center: tuple[float, float] = (0.0, 0.0),
        start_angle: float = 0.0,
        end_angle: float = 360.0,
        extend: Literal["pad", "repeat", "reflect"] = "pad",
    ) -> Brush:
        """An angular gradient around ``center``, from ``start_angle`` to ``end_angle`` in degrees.

        ``center`` is in the local units of the object painted, whose origin
        is usually its center. At least two colors are needed; repeat the
        first one last for a seamless ring. ``extend`` works as in
        ``linear``. A group passes the brush to each member, which sweeps it
        around its own origin.

        Example:
            ring = scene.geometry.circle(1.4).no_fill()
            ring.stroke(Brush.sweep([BLUE, GOLD, RED, BLUE]), 0.25)
        """
        ...

Paint: TypeAlias = ColorLike | Brush

class Background:
    def __init__(self, paint: Paint) -> None:
        """Wrap a solid or gradient Brush for use inside the full scene bounds."""
        ...
    @staticmethod
    def image(path: str | os.PathLike[str]) -> Background:
        """Cover the scene frame with the image at ``path``, such as a paper texture.

        The image is centered and scaled to cover the frame, cropping what
        does not fit, like CSS ``background-size: cover``. Its average color
        is the fallback (the window's clear color and text contrast). A
        relative path is found in the working directory, then in the
        calling script's ``assets`` folder, then beside the script. The image
        is read immediately; an unreadable file raises ``RuntimeError``.

        Example:
            scene.segment("collage", background=Background.image("assets/paper.png"))
        """
        ...
    @staticmethod
    def shader(
        source: str | os.PathLike[str],
        *,
        fallback: Optional[ColorLike] = None,
        uniforms: Optional[Mapping[str, float | Parameter | Variable | Computed | TimeInput]] = None,
        audio: Optional[Audio] = None,
    ) -> Background:
        """Create a timeline-driven WGSL scene background.

        A string is inline WGSL. An ``os.PathLike`` value loads a WGSL asset
        immediately. A relative path is found in the working directory, then in
        the calling script's ``assets`` folder, then beside the script. ``source`` must define ``gaanim_background(uv, resolution,
        time)`` returning ``vec4<f32>``. ``time`` is the absolute timeline
        position in seconds, so preview, seeks, snapshots, and exports are deterministic.
        UV coordinates are normalized from the top-left and the shader covers
        the authored scene bounds at their effective viewport resolution.
        Legacy two-argument shaders remain accepted as static backgrounds.
        Invalid WGSL raises ``ValueError`` and an unreadable asset raises
        ``RuntimeError``. ``fallback`` is used outside the scene bounds and if
        rasterization is unavailable. The shader may
        call ``gaanim_frame_size(resolution)`` for the scene frame size in
        world units, e.g. to draw a grid in scene units.

        ``uniforms`` maps names to values the shader reads as ``f32`` fields
        of ``gaanim_uniforms``, as in ``PostProcess.shader``: numbers or a
        ``Parameter``, ``Variable``, ``Computed``, ``scene.time`` or audio
        signal, evaluated every frame, so the background reacts to the
        music. ``audio`` gives it the track's spectrogram through
        ``gaanim_audio_spectrum(x, ago)`` and the other ``gaanim_audio_*``
        functions (see ``PostProcess.shader``). ``.gaanim`` bundles record
        the values of every frame. Names must be WGSL identifiers (at most
        32); a bad name or ``gaanim_audio_time`` with ``audio`` raises
        ``ValueError``.

        Example:
            bass = music.band(30, 120, smoothing=0.4)
            scene.canvas.background = Background.shader(src, uniforms={"bass": bass})
        """
        ...
    @staticmethod
    def mesh_gradient(colors: Sequence[ColorLike], *, speed: float = 0.1, seed: int = 0) -> Background:
        """Soft blobs of 2-8 ``colors`` drifting on seeded orbits, blended like a mesh gradient.

        ``speed`` scales the drift (0 freezes it); ``seed`` picks another
        deterministic layout. Colors blend in linear light.
        """
        ...
    @staticmethod
    def noise_gradient(colors: Sequence[ColorLike], *, scale: float = 1.5, speed: float = 0.05, seed: int = 0) -> Background:
        """Domain-warped noise mapped across a ramp of 2-8 ``colors``.

        ``scale`` is the number of noise features per frame height; ``speed``
        animates the warp and ``seed`` picks another deterministic pattern.
        """
        ...
    @staticmethod
    def aurora(colors: Sequence[ColorLike], *, sky: Optional[ColorLike] = None, speed: float = 0.2, seed: int = 0) -> Background:
        """Northern-lights curtains, one per color (1-8), over a dark ``sky``.

        ``sky`` defaults to a deep night blue. ``speed`` animates the folds and
        ``seed`` picks other curtain positions.
        """
        ...
    @staticmethod
    def dot_grid(
        spacing: float = 0.4,
        *,
        radius: float = 0.03,
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        drift: tuple[float, float] = (0.0, 0.0),
    ) -> Background:
        """Round dots every ``spacing`` scene units, one on the origin.

        ``radius`` is in scene units and at most half the spacing. ``color``
        defaults to translucent white (its alpha is honored) over a dark
        ``background``; ``drift`` scrolls the grid in units per second.
        """
        ...
    @property
    def fallback(self) -> Color:
        """Return the representative clear and contrast color."""
        ...

BackgroundLike: TypeAlias = Paint | Background

class Emitter:
    """Where ``scene.fx.particles`` releases its particles: a shape at a point or on a drawable.

    Every factory raises ``ValueError`` for negative or non-finite dimensions.
    """
    @staticmethod
    def point() -> Emitter:
        """Every particle leaves from one point, the origin until ``at`` moves it.

        Example:
            emitter = Emitter.point().at((0, -2))
        """
        ...
    @staticmethod
    def circle(radius: float, *, edge: bool = False) -> Emitter:
        """Particles leave from uniform points inside a disc of ``radius``, or on its rim with ``edge``.

        Example:
            emitter = Emitter.circle(radius=0.2).at(logo)
        """
        ...
    @staticmethod
    def rect(width: float, height: float) -> Emitter:
        """Particles leave from uniform points inside a ``width`` x ``height`` rectangle.

        Example:
            snow = scene.fx.particles(Emitter.rect(16, 0.1).at((0, 4.6)), direction=-math.pi / 2, spread=0.3)
        """
        ...
    @staticmethod
    def line(length: float, angle: float = 0.0) -> Emitter:
        """Particles leave from uniform points along a segment of ``length`` turned by ``angle`` radians.

        Example:
            emitter = Emitter.line(6.0).at((0, -3))
        """
        ...
    def at(self, target: tuple[float, float] | Drawable, *, offset: tuple[float, float] = (0.0, 0.0)) -> Emitter:
        """The same emitter centred on a scene point, or following a drawable, shifted by ``offset``.

        With a drawable, each particle leaves from where the drawable's
        position was at the particle's birth, following its animations; the
        drawable must belong to the same scene as the emitter. Returns a new
        ``Emitter``. A non-finite point raises ``ValueError``; any other target
        raises ``TypeError``.

        Example:
            sparks = scene.fx.particles(Emitter.circle(0.2).at(logo, offset=(0, 0.5)))
        """
        ...

class Distribution:
    """Where ``Geometry.duplicate`` places copies: a grid, circle, path, random cloud or spiral.

    Every factory raises ``ValueError`` for fewer than 1 or more than 10000
    points or non-finite values.
    """
    @staticmethod
    def grid(columns: int, rows: int, spacing: float | tuple[float, float] | None = None, *, center: tuple[float, float] = (0.0, 0.0)) -> Distribution:
        """``columns`` x ``rows`` points ``spacing`` apart (0.5 by default), centered on ``center``, row by row from the top left.

        Example:
            dots = scene.geometry.duplicate(scene.geometry.dot(0.05), Distribution.grid(12, 7, 0.5))
        """
        ...
    @staticmethod
    def circle(count: int, radius: float = 2.0, *, center: tuple[float, float] = (0.0, 0.0), start: float = 0.0, orient: bool = False) -> Distribution:
        """``count`` points on a circle, counter-clockwise from ``start`` radians.

        With ``orient`` each copy turns by its angle, so it faces outward.

        Example:
            ring = scene.geometry.duplicate(icon, Distribution.circle(16, 2.5, orient=True))
        """
        ...
    @staticmethod
    def along(points: Sequence[tuple[float, float]], count: int, *, orient: bool = False) -> Distribution:
        """``count`` points evenly spaced by length along a polyline, both ends included.

        With ``orient`` each copy turns to follow the direction of its segment.

        Example:
            trail = scene.geometry.duplicate(chevron, Distribution.along([(-6, 0), (0, 2), (6, 0)], 20, orient=True))
        """
        ...
    @staticmethod
    def random(count: int, bounds: tuple[float, float, float, float] = (-6.0, -3.0, 6.0, 3.0), *, seed: int = 0) -> Distribution:
        """``count`` uniform points inside ``(xmin, ymin, xmax, ymax)``; the same ``seed`` gives the same cloud.

        Example:
            cloud = scene.geometry.duplicate(star, Distribution.random(60, seed=3))
        """
        ...
    @staticmethod
    def phyllotaxis(count: int, spacing: float = 0.2, *, center: tuple[float, float] = (0.0, 0.0)) -> Distribution:
        """``count`` points on a sunflower spiral: point ``i`` at ``spacing * sqrt(i)``, turned by the golden angle.

        Example:
            seeds = scene.geometry.duplicate(scene.geometry.dot(0.04), Distribution.phyllotaxis(300, 0.15))
        """
        ...
    @property
    def points(self) -> list[tuple[float, float]]:
        """Positions of the copies, in order."""
        ...
    def __len__(self) -> int: ...

class PostProcess:
    @staticmethod
    def shader(
        source: str | os.PathLike[str],
        *,
        uniforms: Optional[Mapping[str, float | Parameter | Variable | Computed | TimeInput]] = None,
        audio: Optional[Audio] = None,
    ) -> PostProcess:
        """Create a WGSL post-process applied to the rendered 2D scene.

        A string is inline WGSL; an ``os.PathLike`` value loads a WGSL asset
        immediately. A relative path is found in the working directory, then in
        the calling script's ``assets`` folder, then beside the script. ``source`` must define ``gaanim_post(uv: vec2<f32>,
        resolution: vec2<f32>, time: f32) -> vec4<f32>`` and may call
        ``gaanim_scene(uv)`` to sample everything drawn in 2D: background,
        text, shapes, images, and Lottie. ``uv`` is ``(0, 0)`` at the top-left
        corner of the camera frame, ``resolution`` is the frame size in output
        pixels, and ``time`` is absolute timeline seconds. Sampled colors are
        straight-alpha sRGB values and the result is clamped to ``[0, 1]``.
        Only the camera frame is processed; perspective 3D scenes and SVG
        output are drawn without it.

        ``uniforms`` maps names to values the shader reads as ``f32`` fields of
        ``gaanim_uniforms`` (``gaanim_uniforms.amount``). A value is a number
        or a ``Parameter``, ``Variable``, ``Computed`` or ``scene.time`` of
        the scene that uses the post-process, evaluated every frame, so
        animating a ``Parameter`` animates the effect in the preview and in
        exports alike. Names must be WGSL identifiers (at most 32 per pass).
        Invalid WGSL, an undeclared field or a bad name raises ``ValueError``,
        a non-finite number raises ``ValueError`` and an unreadable asset
        raises ``RuntimeError``.

        ``audio`` gives the shader a whole track's spectrogram at no uniform
        cost (it uses one, ``gaanim_audio_time``, which is reserved). The
        shader can then call ``gaanim_audio_spectrum(x, ago)`` (``x`` from 0,
        20 Hz, to 1, about 11 kHz, on a log scale; each frequency 0 to 1
        against its own loud end), ``gaanim_audio_level(ago)``,
        ``gaanim_audio_band(low_hz, high_hz, ago)`` and ``gaanim_audio_x(hz)``,
        where ``ago`` is seconds before the current frame: reading several
        ``ago`` values draws the spectrum's history, a spectrogram. They read
        0 while the clip is silent. The data is stored once in ``.gaanim``
        bundles. It works for ``shader_effect`` as well.

        Example:
            amount = scene.viz.parameter(0.0)
            scene.canvas.post = PostProcess.shader(split_src, uniforms={"amount": amount})
            scene.play([amount.animate.set(1.0).duration(0.3)])
        """
        ...
    @staticmethod
    def grain(amount: float | Parameter | Computed = 0.06, size: float | Parameter | Computed = 1.0, animated: bool = True) -> PostProcess:
        """Film grain: brightness noise of ``amount`` in cells of ``size`` pixels.

        Sizes are pixels of a frame 1080 pixels tall, so grain looks the same
        at any export resolution. ``animated`` renews the noise every 1/24 s
        of timeline time (deterministic); ``False`` keeps one still pattern.
        Numbers must be ``amount >= 0`` and ``size >= 0.25``, else ``ValueError``.
        """
        ...
    @staticmethod
    def vignette(strength: float | Parameter | Computed = 0.35, softness: float | Parameter | Computed = 0.6) -> PostProcess:
        """Darken toward the corners by up to ``strength`` (0..1).

        ``softness`` (0..1) is how far from the corners the falloff starts.
        """
        ...
    @staticmethod
    def chromatic_aberration(amount: float | Parameter | Computed = 0.004) -> PostProcess:
        """Shift red outward and blue inward by ``amount`` of the frame at its corners (0..0.5)."""
        ...
    @staticmethod
    def color_grade(
        exposure: float | Parameter | Computed = 0.0,
        contrast: float | Parameter | Computed = 1.0,
        saturation: float | Parameter | Computed = 1.0,
        temperature: float | Parameter | Computed = 0.0,
    ) -> PostProcess:
        """Grade colors: ``exposure`` in stops and ``temperature`` (-1 cool to 1
        warm) in linear light, then ``contrast`` about mid-gray and
        ``saturation`` about luma (1 keeps them)."""
        ...
    @staticmethod
    def tint(color: ColorLike, amount: float | Parameter | Computed = 1.0) -> PostProcess:
        """Turn the frame into a monochrome in ``color``, like a sepia print.

        Each pixel's brightness runs from black through ``color`` (where the
        pixel is as bright as ``color``) to white, so the image keeps its
        brightness. ``amount`` (0..1) blends the result with the original
        colors; the color's alpha is ignored. Works as a ``shader_effect``
        too, to tint one photo. An ``amount`` outside 0..1 raises
        ``ValueError``.

        Example:
            photo.shader_effect(PostProcess.tint("#704214"))
        """
        ...
    @staticmethod
    def duotone(
        shadows: ColorLike,
        highlights: ColorLike,
        amount: float | Parameter | Computed = 1.0,
    ) -> PostProcess:
        """Map each pixel's brightness from ``shadows`` (black) to ``highlights`` (white).

        Midtones mix the two colors, as in a two-ink print. ``amount``
        (0..1) blends the result with the original colors; the colors' alpha
        is ignored. Works as a ``shader_effect`` too, to set one photo in a
        brand's colors. An ``amount`` outside 0..1 raises ``ValueError``.

        Example:
            photo.shader_effect(PostProcess.duotone("#1d2b53", "#ffcc66"))
        """
        ...
    @staticmethod
    def overlay(
        path: str | os.PathLike[str],
        blend: Literal["normal", "multiply", "screen", "overlay"] = "multiply",
        opacity: float | Parameter | Computed = 1.0,
    ) -> PostProcess:
        """Lay the image at ``path`` over the frame, such as a paper or grain texture.

        The image covers the frame, centered and cropped like
        ``Background.image``, and blends with what is beneath it:
        ``"multiply"`` darkens like ink (white leaves the frame as it is),
        ``"screen"`` lightens, ``"overlay"`` does both and ``"normal"``
        paints over. ``opacity`` (0..1) and the image's alpha scale the
        blend. As a scene or segment pass it covers every drawable, so a
        texture is set once instead of once per segment. An image larger
        than 2048 pixels on its long side is downscaled when it is read. An
        unknown ``blend`` or an ``opacity`` outside 0..1 raises
        ``ValueError`` and an unreadable file ``RuntimeError``.

        Example:
            scene = Scene(post=PostProcess.overlay("assets/paper.png", opacity=0.8))
        """
        ...
    @staticmethod
    def lut(path: str | os.PathLike[str], strength: float | Parameter | Computed = 1.0) -> PostProcess:
        """Grade through the 3D lookup table of a ``.cube`` file, blended by ``strength`` (0..1).

        The table (``LUT_3D_SIZE`` 2..65, optional ``DOMAIN_MIN``/``DOMAIN_MAX``)
        is read immediately. A relative path is found in the working directory, then in
        the calling script's ``assets`` folder, then beside the script. An unreadable file raises ``RuntimeError``
        and an invalid table raises ``ValueError``.
        """
        ...
    @staticmethod
    def halftone(dot: float | Parameter | Computed = 6.0) -> PostProcess:
        """Print-style dots in cells of ``dot`` pixels (at 1080p): brighter cells
        draw larger dots of their own color on black."""
        ...
    @staticmethod
    def dither(levels: float | Parameter | Computed = 4) -> PostProcess:
        """Ordered (Bayer 4×4) dithering to ``levels`` values per channel (2..256)."""
        ...
    @staticmethod
    def crt(strength: float | Parameter | Computed = 1.0) -> PostProcess:
        """A CRT look: curved screen, scanlines and an RGB mask, scaled by ``strength`` (0..1)."""
        ...
    @staticmethod
    def pixelate(size: float | Parameter | Computed = 8.0) -> PostProcess:
        """Blocks of ``size`` pixels (at 1080p, at least 1)."""
        ...
    @staticmethod
    def bloom(
        threshold: float | Parameter | Computed = 0.8,
        intensity: float | Parameter | Computed = 0.6,
        radius: float | Parameter | Computed = 0.5,
    ) -> PostProcess:
        """Multipass bloom: everything brighter than ``threshold`` glows.

        ``threshold`` (0..1) is the sRGB brightness where the glow starts, with
        a soft knee; ``intensity`` scales the added light and ``radius``
        (0..1) spreads it from a tight halo to a wide haze. The glow is added
        in linear light and turns hot cores white instead of clipping. Its
        spread is a fraction of the camera frame, so it looks the same at any
        export resolution; all three accept a ``Parameter`` to animate.
        """
        ...
    @staticmethod
    def glitch(intensity: float | Parameter | Computed = 0.5, seed: int = 0) -> PostProcess:
        """Bands that jump sideways with an RGB split, 12 times per second.

        ``intensity`` (0..1) sets how many bands jump and how far; ``seed``
        picks another deterministic pattern. Animate ``intensity`` with a
        ``Parameter`` for bursts.

        Example:
            burst = scene.viz.parameter(0.0)
            scene.canvas.post = PostProcess.glitch(intensity=burst, seed=3)
            scene.play([burst.animate.set(1.0).duration(0.2).repeat(2, yoyo=True)])
        """
        ...
    @property
    def source(self) -> str:
        """Return the WGSL source of the post-process function."""
        ...
    @property
    def uniforms(self) -> list[str]:
        """Names of the declared uniforms, in declaration order."""
        ...

class StrokeStyle:
    def __init__(
        self,
        paint: Paint,
        width: float = 0.02,
        *,
        cap: Literal["butt", "round", "square"] = "round",
        join: Literal["bevel", "miter", "round"] = "round",
        miter_limit: float = 4.0,
        dashes: Sequence[float] = (),
        dash_offset: float = 0.0,
        align: Optional[Literal["inside", "center", "outside"]] = None,
    ) -> None:
        """Define a complete reusable stroke; invalid metrics raise ValueError.

        ``dashes`` alternate dash and gap lengths; a zero-length dash with a
        ``"round"`` or ``"square"`` cap draws a dot or a square. ``align``
        places the stroke on closed contours as ``Drawable.stroke(align=...)``
        does; ``None`` keeps the drawable's own alignment.
        """
        ...

class Style:
    def __init__(
        self,
        *,
        fill: Optional[Paint] = None,
        stroke: Optional[StrokeStyle] = None,
        opacity: Optional[float] = None,
        text: Optional[TextStyle] = None,
    ) -> None:
        """Define a property-wise theme rule; strings may name theme tokens."""
        ...

class AxesStyle:
    def __init__(
        self,
        *,
        axis: Optional[StrokeStyle] = None,
        grid: Optional[StrokeStyle] = None,
        minor_grid: Optional[StrokeStyle] = None,
        ticks: Optional[StrokeStyle] = None,
        numbers: Optional[TextStyle] = None,
        labels: Optional[TextStyle] = None,
    ) -> None:
        """Define axis-part strokes and typography under an ``axes`` selector."""
        ...

class Theme:
    """Reusable semantic colors, typography, fonts, and layout tokens."""
    def __init__(
        self,
        base: Optional[ThemeName | Theme] = None,
        *,
        name: Optional[str] = None,
        colors: Optional[dict[str, ColorLike]] = None,
        fonts: Optional[dict[str, str]] = None,
        sizes: Optional[dict[str, float]] = None,
        text: Optional[dict[TextRole, TextStyle]] = None,
        styles: Optional[dict[str, Style | AxesStyle]] = None,
        series: Optional[Sequence[ColorLike]] = None,
        heatmap: Optional[Sequence[ColorLike]] = None,
        palette: Optional[PaletteLike] = None,
        layout: Optional[dict[str, float]] = None,
        font_files: Optional[dict[str, str]] = None,
        font_dir: Optional[str | os.PathLike[str]] = None,
        text_markup: Optional[bool] = None,
    ) -> None:
        """Create or derive a centralized visual theme.

        ``base`` is a built-in name or alias (see ``ThemeName``) or another
        Theme. Without ``base`` the theme starts from the ``technical``
        palette. Rules use family/type/part selectors or ``.classes``. Text
        values reuse the structured ``TextStyle`` overlay.

        ``palette`` colors categories in every chart, legend, arc chart and
        bar race of the scene: a ``Palette``, a palette name or a list of
        colors; ``gaanim`` by default. A field's
        ``Scale.category().colors(...)`` overrides it for that chart.
        ``series`` colors charts without a ``color`` encoding (its first
        color) and ``heatmap`` the cells of heatmaps.

        ``font_dir`` embeds every ``.ttf``, ``.otf``, ``.ttc`` and ``.otc``
        file directly inside the directory (not subdirectories). Each face is
        resolved by the family, weight and style its file declares, so
        ``fonts={"text": "Inter"}`` with ``weight=700`` finds the bold file
        without naming it. ``font_files`` still registers single files: each
        key is the family its file declares, which ``fonts`` then names, not
        an alias, and a key that is not that family warns with the file's own
        family (a ``UserWarning``). A relative ``font_dir`` or font file is
        found in the working directory, then in the calling script's
        ``assets`` folder, then beside the script.

        ``text_markup=False`` makes ``*`` and ``_`` literal by default in
        ``scene.text``, ``badge`` and ``chip``; a call
        that passes ``markup=`` keeps its own choice. ``None`` keeps the
        base theme's value (``True`` for a new theme).

        Invalid selectors, tokens, roles or metrics, a ``font_dir`` without
        font files, or an unreadable font raise ``ValueError``; a missing
        file or directory raises ``OSError``.

        Example:
            Theme("paper", font_dir="assets/fonts", fonts={"text": "Inter"},
                  text_markup=False)
        """
        ...
    @property
    def text_markup(self) -> bool:
        """Default markup mode for text created while this theme is active."""
        ...
    @property
    def name(self) -> str:
        """Read the name value from this Theme.

        Example:
            value = theme.name
        """
        ...
    @staticmethod
    def schemes() -> list[str]:
        """Canonical built-in theme names, without aliases.

        Example:
            result = Theme.schemes()
        """
        ...
    def color(self, role: str) -> Color:
        """Use color on this Theme or create the requested value.

        Example:
            result = theme.color("foreground")
        """
        ...
    def layout_token(self, name: str) -> float:
        """Return a named layout token in canvas units or raise ``ValueError``."""
        ...
    def validate(self) -> list[str]:
        """Use validate on this Theme or create the requested value.

        Example:
            result = theme.validate()
        """
        ...

class Anchor:
    CENTER: ClassVar[Anchor]
    TOP: ClassVar[Anchor]
    BOTTOM: ClassVar[Anchor]
    LEFT: ClassVar[Anchor]
    RIGHT: ClassVar[Anchor]
    TOP_LEFT: ClassVar[Anchor]
    TOP_RIGHT: ClassVar[Anchor]
    BOTTOM_LEFT: ClassVar[Anchor]
    BOTTOM_RIGHT: ClassVar[Anchor]

class TextAnchor:
    """Horizontal reference point on a Text object's typographic baseline.

    For a point of the text's box instead, such as its left edge at its
    vertical center for a left-aligned caption of one or more lines, pass an
    ``Anchor`` to ``move_to``: ``caption.move_to(x, y, Anchor.LEFT)``.
    """
    BASELINE_LEFT: ClassVar[TextAnchor]
    BASELINE_CENTER: ClassVar[TextAnchor]
    BASELINE_RIGHT: ClassVar[TextAnchor]

class MatrixOrder:
    """Native deterministic ordering used by high-level matrix selections."""
    @staticmethod
    def order(rows: int, columns: int, coordinates: Sequence[tuple[int, int]], order: str, seed: int = 0) -> list[tuple[int, int]]:
        """Return selected zero-based coordinates in the requested seeded order."""
        ...

class AnchorPoint:
    """Non-rendered endpoint bound to a drawable's local bounds."""

class PointRef:
    """Non-rendered reactive XY point derived from endpoints or scalar expressions."""

class ConstructedLine(Drawable):
    """A whole line from a ruler-and-compass construction on ``scene.geometry``.

    It is drawn across the frame, follows the points it is built from every
    frame and hides while one of them has no position. Pass it to
    ``intersect``, ``perpendicular``, ``parallel`` or ``foot``.
    """
    @property
    def through(self) -> PointRef:
        """A point the line runs through."""
        ...
    @property
    def toward(self) -> PointRef:
        """A second point on the line."""
        ...

class ConstructedCircle(Drawable):
    """A circle from ``scene.geometry.circle_through`` or ``circle_around``, recomputed every frame."""
    @property
    def center(self) -> PointRef:
        """The center."""
        ...
    @property
    def on(self) -> PointRef:
        """A point on the circle."""
        ...

class Direction:
    UP: ClassVar[Direction]
    DOWN: ClassVar[Direction]
    LEFT: ClassVar[Direction]
    RIGHT: ClassVar[Direction]
    UP_LEFT: ClassVar[Direction]
    UP_RIGHT: ClassVar[Direction]
    DOWN_LEFT: ClassVar[Direction]
    DOWN_RIGHT: ClassVar[Direction]
    @staticmethod
    def custom(x: float, y: float, z: float = 0.0) -> Direction:
        """Use custom on this Direction or create the requested value.

        Example:
            result = Direction.custom(1.0, 1.0)
        """
        ...

Length: TypeAlias = float | str
"""A length: scene units (``1.5``), design pixels (``"24px"``) or a theme layout token (``"space_md"``)."""
SizeRule: TypeAlias = float | str
"""A size: a length, ``"N%"`` of the parent, ``"hug"``/``"auto"`` (the content) or ``"fill"`` (the free space)."""
Track: TypeAlias = float | str
"""A grid track: a length, ``"N%"``, ``"auto"`` or ``"Nfr"`` (a share of the free space)."""
Padding: TypeAlias = Length | tuple[Length, Length] | tuple[Length, Length, Length] | tuple[Length, Length, Length, Length]
"""CSS shorthand: all sides, (vertical, horizontal), (top, horizontal, bottom) or (top, right, bottom, left)."""
Margin: TypeAlias = Length | tuple[Length | Literal["auto"], ...]
Align: TypeAlias = Literal["start", "center", "end", "stretch", "baseline"]
Justify: TypeAlias = Literal["start", "center", "end", "between", "around", "evenly"]
Fit: TypeAlias = Literal["none", "contain", "cover", "stretch", "scale_down"]
AnchorName: TypeAlias = Literal["center", "top", "bottom", "left", "right", "top_left", "top_right", "bottom_left", "bottom_right"]
Shadow: TypeAlias = bool | dict[str, Any]
"""``True`` for the theme's ``shadow`` color, or ``{"color", "x", "y", "blur"}`` with lengths (``color`` defaults to it too).

The ``shadow`` color is a soft black on a light background and a nearly opaque
one on a dark background, where a soft one would not show."""

class LayoutExpression:
    """Linear drawable geometry expression used to build layout constraints.

    Expressions may be added or subtracted and scaled only by finite scalars.
    Combining drawables from different scenes raises ``ValueError``.
    """
    def __add__(self, other: float | LayoutExpression) -> LayoutExpression: ...
    def __sub__(self, other: float | LayoutExpression) -> LayoutExpression: ...
    def __mul__(self, scalar: float) -> LayoutExpression: ...
    def __truediv__(self, scalar: float) -> LayoutExpression: ...
    def __eq__(self, other: object) -> LayoutConstraint: ...  # type: ignore[override]
    def __le__(self, other: float | LayoutExpression) -> LayoutConstraint: ...
    def __ge__(self, other: float | LayoutExpression) -> LayoutConstraint: ...

class LayoutConstraint:
    """Required or prioritized linear relation between drawable geometry.

    An object keeps its own width and height against medium and weak
    relations: only a strong or required one resizes it. Relations on
    positions move objects and never shrink one to settle a conflict.
    """
    def strong(self) -> LayoutConstraint:
        """Return a strong-priority copy of this constraint; it can resize the objects it names."""
        ...
    def medium(self) -> LayoutConstraint:
        """Return a medium-priority copy of this constraint; it moves objects but does not resize them."""
        ...
    def weak(self) -> LayoutConstraint:
        """Return a weak-priority copy, reported by layout diagnostics if violated; it does not resize objects."""
        ...
    def named(self, label: str) -> LayoutConstraint:
        """Return a copy carrying ``label`` in conflict diagnostics."""
        ...

class ConstraintSet:
    """Handle returned after a scene registers one or more constraints."""
    count: int

class BoxStyle:
    """A reusable, immutable set of box properties, like a CSS rule.

    Pass it as ``style=`` to any box, or register it by name with
    ``scene.layout.classes(card=BoxStyle(...))`` and use ``class_="card"``.
    Precedence: classes < ``style=`` < inline properties.

    Example:
        pill = BoxStyle(direction="row", padding=("4px", "12px"), radius="full",
                        background="#4f46e5", color="white")
        tag = pill.but(background="#e0f2fe", color="#075985")
    """
    def __init__(self, **props: Any) -> None: ...
    def but(self, **props: Any) -> BoxStyle:
        """Return a copy with ``props`` overriding this style."""
        ...
    def to_dict(self) -> dict[str, Any]: ...

class BoxCascade:
    """The pieces chosen by ``Box.cascade``.

    Any animation method of a drawable's ``animate`` proxy can be called on it
    with the same arguments; it returns one ``stagger`` over the pieces.
    Raises ``ValueError`` when the box had no pieces and ``AttributeError``
    when a piece has no such animation.
    """
    def __getattr__(self, name: str) -> Callable[..., Composition]: ...

class Box(Drawable):
    """A box of the layout tree, like an HTML ``div``.

    Children flow in a row, a column, grid cells or layers; a box measures
    them, distributes the space and places them, so nothing needs coordinates.
    Strings become text with the box's typography. A Box is a Drawable:
    ``move_to``, ``animate.fade_in()``, ``place`` and friends act on the whole
    box. Positional methods on a child it owns raise ``LayoutOwnershipError``;
    ``scale_to``, ``rotate_to`` and the other shape setters work on a child
    and, like its animations, keep its slot until ``reflow()``.

    Structural changes (``add``, ``remove``, ``replace``, ``set``, a child's
    ``item``) accept ``duration=`` to animate the reflow, and ``advance=False``
    to start the next change at the same time. Changes that start together,
    in this box or another of its tree, run together whatever their order:
    the children slide from where they stood to where all the changes leave
    them, and each child that enters or leaves fades, unfolds or folds in
    its slot.
    The box's scale and rotation
    apply to its children on top of their own, as a CSS transform does. A
    box nested in another takes the room of the scale it was placed with,
    like any child.
    """
    @property
    def children(self) -> list[Drawable]:
        """The direct children, as the objects that were passed in (a ``Box`` or any other drawable)."""
        ...
    def __len__(self) -> int: ...
    def __getitem__(self, index: int) -> Drawable: ...
    def __iter__(self) -> Iterator[Drawable]: ...
    def walk(self, *, boxes: bool = False) -> list[Drawable]:
        """The pieces of the box at any depth, in draw order.

        For each box it lists the background first, then the children,
        descending into child boxes, so animating the result in order reveals
        a card from the back to the front without missing a background. With
        ``boxes=True`` every nested box is listed too, before its own pieces
        (the box itself is never included). Returns a new list.

        Example:
            for piece in card.walk():
                scene.play(piece.animate.fade_in().duration(0.1))
        """
        ...
    def stagger(
        self,
        make: Callable[[Drawable], Optional[Playable]],
        *,
        boxes: bool = False,
        each: float = 0.1,
        total: Optional[float] = None,
        origin: Optional[StaggerOrigin] = None,
        grid: Optional[Literal["auto"] | tuple[int, int]] = None,
        easing: Optional[Easing] = None,
        seed: int = 0,
    ) -> Composition:
        """Animate every piece of ``walk(boxes=boxes)`` as one ``stagger``.

        ``make`` receives each piece and returns its animation, or ``None`` to
        skip it. The other arguments are those of the module-level ``stagger``.
        Raises ``TypeError`` if ``make`` is not callable and ``ValueError``
        when no piece is left to animate.

        Example:
            scene.play(card.stagger(lambda piece: piece.animate.fade_in(), each=0.05))
        """
        ...
    def find(self, *, type: Optional[type | tuple[type, ...]] = None, where: Optional[Callable[[Drawable], bool]] = None, text: Optional[str] = None, boxes: bool = True) -> Optional[Drawable]:
        """The first piece of ``walk(boxes=boxes)`` that matches, or ``None``.

        A piece matches when it is an instance of ``type`` (a class or a tuple
        of classes), it is a ``Text`` whose ``content`` equals ``text``, and
        ``where(piece)`` is true; a filter left out accepts everything. Nested
        boxes are searched too unless ``boxes=False``. Raises ``TypeError`` if
        ``where`` is not callable.

        Example:
            title = card.find(type=Text)
            cell = card.find(where=lambda piece: piece.width > 2)
        """
        ...
    def find_all(self, *, type: Optional[type | tuple[type, ...]] = None, where: Optional[Callable[[Drawable], bool]] = None, text: Optional[str] = None, boxes: bool = True) -> list[Drawable]:
        """Every piece of ``walk(boxes=boxes)`` that matches, in draw order (see ``find``)."""
        ...
    def each(self, make: Callable[[Drawable], Any], *, type: Optional[type | tuple[type, ...]] = None, where: Optional[Callable[[Drawable], bool]] = None, text: Optional[str] = None, boxes: bool = False) -> Self:
        """Call ``make(piece)`` for every matching piece and return the box.

        The filters are those of ``find_all``, except that ``boxes`` defaults
        to ``False``. It applies immediate setters to a whole card in one line.
        Raises ``TypeError`` if ``make`` is not callable.

        Example:
            card.each(lambda piece: piece.fill("#0f172a"), type=Text)
        """
        ...
    def reveal(
        self,
        *,
        each: float = 0.06,
        duration: float = 0.4,
        direction: Optional[Direction] = None,
        distance: float = 0.3,
        rules: Literal["grow", "fade"] = "grow",
        rules_from: Optional[Direction] = None,
    ) -> Composition:
        """Reveal the box piece by piece with the usual slide policy, as one ``stagger``.

        Backgrounds and other drawables fade in (a ``rolling_number`` or a
        ``progress_ring`` too, although its own ``animate`` sets its value),
        texts fade in from ``direction`` (``Direction.UP`` by default) over
        ``distance`` scene units, and boxes without children that draw
        something (rules, bars) grow from ``rules_from`` (``Direction.LEFT``
        by default) or, with ``rules="fade"``, fade in. Each piece takes
        ``duration`` seconds and starts ``each`` seconds after the previous
        one. Use ``cascade`` or ``stagger`` to choose the animation of each
        piece yourself. An unknown ``rules``, a non-positive ``duration`` or a
        box with nothing to show raises ``ValueError``.

        Example:
            scene.play(card.reveal())
        """
        ...
    def cascade(
        self,
        *,
        boxes: bool = False,
        each: float = 0.1,
        total: Optional[float] = None,
        origin: Optional[StaggerOrigin] = None,
        grid: Optional[Literal["auto"] | tuple[int, int]] = None,
        easing: Optional[Easing] = None,
        seed: int = 0,
    ) -> BoxCascade:
        """Choose the pieces of ``walk(boxes=boxes)`` and return a ``BoxCascade``.

        Each animation method of the result (``fade_in``, ``grow_from_center``,
        ``shift_by``...) takes the arguments of the same method under
        ``Drawable.animate`` and returns one ``stagger`` over all the pieces:
        a value display (``rolling_number``, ``progress_ring``) fades or
        moves as a drawable, not its value. The other arguments are those of
        the module-level ``stagger``.

        Example:
            scene.play(card.cascade(each=0.05).fade_in())
        """
        ...
    def move_child(self, child: Drawable, to: int, *, duration: Optional[float] = None, advance: bool = True) -> None:
        """Move ``child`` to position ``to`` (negative counts from the end).

        The other children make room; with ``duration`` they slide there. In a
        ``stack`` the position does not change which child draws on top: use
        ``z_index`` for that. Raises ``ValueError`` if ``child`` is not a child
        of this box and ``IndexError`` if ``to`` is out of range.
        """
        ...
    def swap(self, a: Drawable, b: Drawable, *, duration: Optional[float] = None, advance: bool = True) -> None:
        """Exchange the places of two children; with ``duration`` they slide."""
        ...
    def reverse(self, *, duration: Optional[float] = None, advance: bool = True) -> None:
        """Reverse the order of the children; with ``duration`` they slide."""
        ...
    @property
    def background(self) -> Optional[Drawable]:
        """The drawable behind the box (fill, border, radius, edge), if any.

        The ``edge`` property tears its outline like cut paper, through
        ``modifiers.wiggle_path``: ``edge=True``, or a dict of ``size`` (a
        length, ``"6px"`` by default), ``detail``, ``frequency``, ``hold`` and
        ``seed``. The edge follows the box as it resizes, so a torn strip fits
        its text by itself.

        Example:
            strip = scene.layout.box("Breaking", background="#f5e6c8", edge=True)
        """
        ...
    def add(self, child: Drawable | str, *, at: Optional[int] = None, duration: Optional[float] = None, advance: bool = True, enter: Literal["fade", "unfold"] = "fade") -> Any:
        """Insert a child (at ``at`` or at the end) and return it.

        With ``duration`` the others slide to make room while it fades in. A
        child that comes from another box (taken out with ``detach``) slides
        from where it stands instead, and follows its former box until then.

        ``enter="unfold"`` opens its slot instead, as a CSS ``height``
        transition with ``overflow: hidden``: the slot grows from nothing
        along the box's main axis (down a column, right along a row) with the
        same duration and easing as the others slide, and the child is
        clipped to it, its content on the edge it enters from, moving with
        the sibling before it. Nothing overlaps while the slot opens. The
        clip replaces any ``clip`` the child had; in a grid or a stack the
        slot opens in place. An unknown value raises ``ValueError``.

        Example:
            index.add(detail, at=1, duration=0.45, enter="unfold")
        """
        ...
    def remove(self, child: Drawable, *, duration: Optional[float] = None, advance: bool = True, exit: Literal["fade", "fold"] = "fade") -> None:
        """Remove a child: it fades out while the others close the gap.

        ``exit="fold"`` closes its slot instead, the reverse of
        ``add(enter="unfold")``: the child moves with the sibling before it,
        clipped to the shrinking slot, and is hidden once it has closed (whole
        again, so a later ``add`` shows all of it). An unknown value raises
        ``ValueError``.
        """
        ...
    def detach(self, child: Drawable, *, duration: Optional[float] = None, advance: bool = True) -> None:
        """Take a child out of the box without hiding it: it stays where it is and can move freely again.

        From then on it no longer follows the box's moves, scale or opacity;
        before, it still does. ``other.add(child)`` puts it in another box.
        """
        ...
    def replace(self, old: Drawable, new: Drawable | str, *, duration: Optional[float] = None, advance: bool = True) -> Any:
        """Put ``new`` where ``old`` was (it inherits the old item rules unless it has its own)."""
        ...
    def set(self, *, duration: Optional[float] = None, advance: bool = True, style: Optional[BoxStyle] = None, **props: Any) -> Self:
        """Change box properties (the same names as when creating it).

        With ``duration``, the children move to their new places over that
        time. ``color`` recolors the texts the box made from strings, over
        ``duration`` when given, as it colors them at creation; texts and
        boxes passed as children keep their own color. The other text
        properties (``font_size``, ``weight``...) apply to strings added
        afterwards.
        """
        ...
    def reflow(self, *, duration: Optional[float] = None, advance: bool = True) -> None:
        """Lay the tree out again after children changed their own size.

        Each child of this box, at any depth, is measured with the scale and
        rotation it has now, so one scaled with ``scale_to`` or
        ``animate.scale_to`` gets room for its new size. Other reflows
        (``add``, ``set``…) keep the size a child was placed with, as a CSS
        transform does.
        """
        ...
    def diagnostics(self) -> list[str]:
        """Layout warnings for this box and the boxes nested in it.

        Resolves the scene's layout so far: unsatisfied weak constraints, text
        composition errors, and decorated boxes that end with zero width or
        height (an empty bar without ``width="fill"``). Each warning starts
        with the box's path, such as ``column[2] > row[1]``.
        """
        ...

class Zones:
    """A reusable template that divides a region into named zones.

    Zones only compute rectangles: objects placed in them stay free, so a
    template can be applied to the frame, to a zone or to any object's box.

    Example:
        page = Zones.rows(["80px", "1fr", "60px"], names=["header", "body", "footer"])
        z = scene.layout.zones(page)
        title.place(z["header"], anchor="left")
    """
    @staticmethod
    def rows(tracks: int | Sequence[Track], *, names: Optional[Sequence[str]] = None, gap: Optional[Length] = None, padding: Optional[Padding] = None) -> Zones: ...
    @staticmethod
    def columns(tracks: int | Sequence[Track], *, names: Optional[Sequence[str]] = None, gap: Optional[Length] = None, padding: Optional[Padding] = None) -> Zones: ...
    @staticmethod
    def grid(*, rows: int | Sequence[Track], columns: int | Sequence[Track], names: Optional[Sequence[str]] = None, gap: Optional[Length] = None, row_gap: Optional[Length] = None, column_gap: Optional[Length] = None, padding: Optional[Padding] = None) -> Zones: ...
    @property
    def names(self) -> list[str]: ...

class ZoneSet:
    """The zones of a template resolved in a region, by name or index; a slice is another ``ZoneSet``."""
    def __len__(self) -> int: ...
    @overload
    def __getitem__(self, key: int | str) -> Zone: ...
    @overload
    def __getitem__(self, key: slice) -> ZoneSet: ...
    def __iter__(self) -> Iterator[Zone]: ...
    @property
    def names(self) -> list[str]: ...
    def fill(self, *objects: Drawable, anchor: Optional[AnchorName | Anchor] = None, fit: Optional[Fit] = None, padding: Optional[Padding] = None) -> None:
        """Place one object in each zone, in order."""
        ...

class Zone:
    """A rectangle of the scene in scene units (y up)."""
    left: float
    right: float
    top: float
    bottom: float
    width: float
    height: float
    center: tuple[float, float]
    def point(self, anchor: Optional[AnchorName | Anchor] = None) -> tuple[float, float]:
        """A point of the zone: its center or one of its anchors."""
        ...
    def inset(self, padding: Padding) -> Zone:
        """The zone shrunk by ``padding``."""
        ...
    def crop(self, *, top: Optional[float] = None, bottom: Optional[float] = None, left: Optional[float] = None, right: Optional[float] = None) -> Zone:
        """The zone with the given edges moved to scene coordinates.

        Edges not given stay where they are; an edge that would cross its
        opposite one leaves the zone empty on that axis. Unlike ``inset``,
        the values are positions in the scene (y up), not distances, so the
        result does not depend on the margin or the design resolution.

        Example:
            index = scene.layout.safe.crop(top=0.95, right=-1.5)
            scene.layout.column(*entries, within=index, width="fill", height="fill", justify="start")
        """
        ...
    def split(self, template: Zones) -> ZoneSet:
        """Apply a template inside this zone."""
        ...
    def arrange(self, *objects: Drawable, direction: Literal["row", "column", "wrap"] = "row", gap: Optional[Length] = None, align: Align = "center", justify: Justify = "center", padding: Optional[Padding] = None) -> None:
        """Line up free objects in this zone, once, without owning them.

        ``direction="wrap"`` fills rows and breaks to a new one when the next
        object does not fit.
        """
        ...

class LayoutOwnershipError(Exception):
    """Raised when a Layout cannot take or retain ownership of child position."""

class Transition:
    """Effect used between two segments (``scene.segment`` or ``scene.link``).

    Every transition except ``cut`` accepts ``easing=`` (any ``Easing``,
    including springs, which may overshoot) and every transition accepts
    ``overlay=`` (an ``Overlay`` drawn above the cut). Neither changes a
    segment's duration. Without ``easing`` the original transitions run
    linearly, the morphs (``morph``, ``magic_move``) move with
    ``Easing.SMOOTH`` and fade linearly, and the vector reveals (``wipe``,
    ``clock_wipe``, ``iris``, ``blinds``, ``push``, ``slide``) use
    ``Easing.SMOOTH``. A spring or back easing carries motion past its
    target and back, while fades follow it without going back: once past
    its target a transition has finished fading. Vector reveals
    clip both segments with animated paths in the visible camera frame, so
    they stay sharp at any resolution and need no textures. Shader
    transitions (``shader``, ``preset``) render each segment alone and blend
    them with WGSL on the GPU.

    Every transition also accepts ``sound=`` (an audio file path, relative to
    the assets folder): the sound effect plays once, at full volume, when the
    transition starts, which is the start of the segment it enters. It is
    placed when the transition is passed to ``scene.segment`` or
    ``scene.link`` (a later ``link`` into the same segment replaces it), is
    mixed like ``scene.media.audio`` in preview and MP4/WebM exports and
    never changes a duration. An empty path raises ``ValueError`` here; a
    missing file raises ``ValueError`` from ``segment``/``link``.

    Example:
        scene.segment("detalle", transition=Transition.slide(0.5, "left", sound="whoosh.wav"))
    """

    @staticmethod
    def cut(*, overlay: Optional[Overlay] = None, sound: Optional[str] = None) -> Transition:
        """Switch segments instantly, optionally under an ``overlay``.

        Example:
            result = Transition.cut(overlay=Overlay.flash(WHITE, 0.15))
        """
        ...
    @staticmethod
    def cross_fade(
        duration: float,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Fade the outgoing segment out while the incoming one fades in.

        Example:
            result = Transition.cross_fade(0.4, overlay=Overlay.light_leak(seed=2, hue=0.1))
        """
        ...
    @staticmethod
    def fade_through(
        duration: float,
        color: ColorLike,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Fade out during the first half and fade the next segment in during the second.

        Example:
            result = Transition.fade_through(1.0, BLUE)
        """
        ...
    @staticmethod
    def slide(
        duration: float,
        direction: str,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Slide the incoming segment over the still outgoing one.

        ``direction`` (``"left"``, ``"right"``, ``"up"``, ``"down"``) is the
        motion of the incoming frame, which covers the outgoing segment as it
        travels one frame width or height. Use ``push`` to move both. Raises
        ``ValueError`` for another direction.

        Example:
            result = Transition.slide(0.5, "left", easing=Easing.spring(bounce=0.2))
        """
        ...
    @staticmethod
    def zoom_through(
        duration: float,
        *,
        center: tuple[float, float] = (0.0, 0.0),
        max_zoom: float = 4.0,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Zoom the camera into the outgoing segment and back out on the incoming one.

        Example:
            result = Transition.zoom_through(1.0)
        """
        ...
    @staticmethod
    def morph(
        duration: float,
        *,
        pairs: Sequence[tuple[Drawable, Drawable]] = (),
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Carry paired drawables from the outgoing segment into the incoming one.

        Each ``(source, target)`` pair shares one bounding box that travels
        from the source's box to the target's while the target fades in over
        the first half and the source fades out over the second, so the pair
        reads as one object changing place, size, color and shape. Unpaired
        content cross-fades. Pairs are resolved when the scene compiles, so
        pass them to ``scene.link`` once both segments are declared. Raises
        ``ValueError`` for a non-positive duration, a drawable paired with
        itself, or a drawable repeated on one side.

        Example:
            scene.link(overview, detail, Transition.morph(0.8, pairs=[(card, panel)]))
        """
        ...
    @staticmethod
    def magic_move(
        duration: float,
        *,
        key: Literal["name", "id"] = "name",
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Morph drawables that share a key from the outgoing segment into the incoming one.

        Like ``Transition.morph``, but the pairs are found by key when the
        scene compiles: ``key="name"`` matches the names given with
        ``Drawable.named`` (an imported SVG part answers to its ``id`` when it
        has no name) and ``key="id"`` matches only SVG ``id`` attributes.
        Every visible top-level drawable of either segment and every member of
        its groups is a candidate; a keyed group moves as a whole, so keys
        inside it are not used. Repeated keys pair in declaration order, and
        drawables hidden when the outgoing segment ends (such as the source of
        a finished ``magic_move``) are skipped. Unmatched content cross-fades.
        Use ``magic_move(...)`` for key callables. Raises ``ValueError`` for a
        non-positive duration or an unknown key.

        Example:
            scene.segment("v2", transition=Transition.magic_move(0.8, key="name"))
        """
        ...
    @staticmethod
    def wipe(
        duration: float,
        direction: str = "left",
        feather: float = 0.1,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Sweep a straight edge across the frame to reveal the next segment.

        ``direction`` is the travel of the edge: ``"left"``, ``"right"``,
        ``"up"``, ``"down"`` or a diagonal such as ``"up_left"``. ``"left"``
        starts revealing at the right side. ``feather`` in ``[0, 1]`` is the
        soft-edge width as a fraction of the travel; the soft edge is a vector
        alpha ramp, and ``0`` gives a hard edge. Raises ``ValueError`` for a
        non-positive duration, an unknown direction or a feather outside
        ``[0, 1]``.

        Example:
            result = Transition.wipe(0.6, direction="left", feather=0.1)
        """
        ...
    @staticmethod
    def clock_wipe(
        duration: float,
        start_angle: float = 90.0,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Reveal the next segment behind a hand sweeping clockwise around the frame center.

        ``start_angle`` is in degrees, counter-clockwise from +x, so the
        default ``90`` starts at twelve o'clock. Raises ``ValueError`` for a
        non-positive duration or a non-finite angle.

        Example:
            result = Transition.clock_wipe(0.8, start_angle=90)
        """
        ...
    @staticmethod
    def iris(
        duration: float,
        center: tuple[float, float] = (0.0, 0.0),
        shape: str | Drawable = "circle",
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Open a shape from ``center`` (scene units) until the next segment fills the frame.

        ``shape`` is ``"circle"``, ``"diamond"``, ``"square"``, ``"star"`` or
        a ``Drawable`` whose vector outline is used (centered on its bounds;
        the drawable itself is still drawn in its own segment, so hide it if
        it is only a stencil). A drawable without a path falls back to a
        circle. Raises ``ValueError`` for a non-positive duration, a
        non-finite center or an unknown shape name.

        Example:
            result = Transition.iris(0.7, center=(2, 1), shape="circle")
        """
        ...
    @staticmethod
    def blinds(
        duration: float,
        count: int = 8,
        angle: float = 0.0,
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Open ``count`` parallel slats together to reveal the next segment.

        ``angle`` tilts the slats in degrees; ``0`` gives horizontal slats that
        open downwards. Raises ``ValueError`` for a non-positive duration, a
        count outside ``1..512`` or a non-finite angle.

        Example:
            result = Transition.blinds(0.6, count=8, angle=0)
        """
        ...
    @staticmethod
    def push(
        duration: float,
        direction: str = "up",
        *,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Let the incoming segment push the outgoing one out of the frame.

        Both frames move together by one frame width or height in
        ``direction`` (``"left"``, ``"right"``, ``"up"``, ``"down"``), each
        clipped to its own frame. Raises ``ValueError`` for a non-positive
        duration or another direction.

        Example:
            result = Transition.push(0.5, direction="up")
        """
        ...
    @staticmethod
    def shader(
        source: str | os.PathLike[str],
        duration: float,
        *,
        uniforms: Optional[Mapping[str, float | Parameter | Variable | Computed | TimeInput]] = None,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
    ) -> Transition:
        """Blend the two segments with a WGSL function, like gl-transitions.

        ``source`` (inline WGSL or an ``os.PathLike`` ``.wgsl`` file) defines
        ``fn transition(uv: vec2<f32>) -> vec4<f32>``. A relative path is found in the working directory, then in
        the calling script's ``assets`` folder, then beside the script. Each
        segment is rendered alone, over its own background: ``gaanim_from(uv)``
        samples the outgoing one and ``gaanim_to(uv)`` the incoming one, and
        ``progress`` goes from 0 to 1 (linear unless ``easing`` is given).
        ``uv`` has (0, 0) at the top-left of the camera frame;
        ``gaanim_resolution()`` is its size in pixels and ``gaanim_time()`` the
        timeline seconds. ``uniforms`` become ``f32`` fields of
        ``gaanim_uniforms``: numbers stay fixed, and a ``Parameter``,
        ``Variable``, ``Computed``, ``scene.time`` or audio signal of the same
        scene is evaluated every frame of the transition, so it can pulse with
        the kick (``.gaanim`` bundles record the values). Drawables of neither segment and the ``overlay``
        stay sharp above the blend. Seeks render the same frame as playback.
        Invalid WGSL or uniform names raise ``ValueError``.

        Example:
            swirl = Transition.shader(
                "fn transition(uv: vec2<f32>) -> vec4<f32> {\n"
                "    let q = uv + vec2<f32>(sin(uv.y * 20.0), 0.0) * gaanim_uniforms.amount * sin(progress * 3.14159);\n"
                "    return mix(gaanim_from(q), gaanim_to(q), progress);\n"
                "}",
                0.8,
                uniforms={"amount": 0.03},
            )
            scene.segment("next", transition=swirl)
        """
        ...
    @staticmethod
    def preset(
        name: Literal["cross_zoom", "directional_warp", "ripple", "glitch_displace", "luma"],
        duration: float,
        *,
        image: Optional[str | os.PathLike[str]] = None,
        invert: bool = False,
        easing: Optional[Easing] = None,
        overlay: Optional[Overlay] = None,
        sound: Optional[str] = None,
        **settings: float | int,
    ) -> Transition:
        """A built-in shader transition (see ``Transition.shader``).

        Settings and their defaults:

        - ``cross_zoom``: ``strength=0.4`` (0..1), a radial zoom blur that
          resolves into the incoming segment.
        - ``directional_warp``: ``dx=1, dy=0`` (direction, y up),
          ``smoothness=0.5``; the incoming segment sweeps in with a warp.
        - ``ripple``: ``amplitude=100`` (waves across the frame), ``speed=50``.
        - ``glitch_displace``: ``strength=0.5``, ``bands=24`` and ``seed=0``
          (whole numbers); bands slip sideways with split channels and cut at the middle.
        - ``luma``: ``softness=0.1``; the incoming segment appears first where
          the grayscale ``image`` (scaled to at most 256 px) is darkest, or
          brightest with ``invert=True``. A relative ``image`` path is found in
          the working directory, then in the calling script's ``assets``
          folder, then beside the script.

        An unknown name or setting, ``image`` on another preset or ``luma``
        without it raise ``ValueError``.

        Example:
            scene.segment("results", transition=Transition.preset("cross_zoom", 0.8, strength=0.6))
            scene.segment("map", transition=Transition.preset("luma", 1.2, image="assets/clouds.png"))
        """
        ...

class Overlay:
    """A look drawn above a transition, centered on its midpoint (the cut for
    ``Transition.cut``). Overlays never change segment durations and are pure
    functions of time, so seeks and exports match playback exactly.
    """

    @staticmethod
    def flash(color: Optional[ColorLike] = None, duration: float = 0.2) -> Overlay:
        """Flash the whole frame with ``color`` (white by default), peaking at the cut.

        The flash rises over the first half of ``duration`` seconds and fades
        over the second. Raises ``ValueError`` for a non-positive duration.

        Example:
            result = Transition.cut(overlay=Overlay.flash(WHITE, 0.15))
        """
        ...
    @staticmethod
    def light_leak(
        seed: int = 0,
        hue: float = 0.1,
        duration: float = 0.8,
        intensity: float = 0.8,
    ) -> Overlay:
        """Drift soft, screen-blended light blobs across the frame around the cut.

        ``seed`` makes a deterministic layout; ``hue`` is the base hue in
        turns (``0.1`` warm orange, ``0.6`` blue); ``intensity`` in ``[0, 4]``
        scales the peak brightness. Raises ``ValueError`` for a non-positive
        duration, a non-finite hue or an intensity outside ``[0, 4]``.

        Example:
            result = Transition.cross_fade(0.4, overlay=Overlay.light_leak(seed=2, hue=0.1))
        """
        ...

class Anim:
    def crop(self, x: float, y: float, width: float, height: float, *, normalized: bool = False) -> Anim:
        """Animate an Image/Video source rectangle inside its fixed frame.

        Pixels use the original source's top-left origin; normalized=True uses
        fractions of original dimensions. Reject invalid rectangles or non-media
        targets with ValueError. Position, rotation and scale remain independent.
        """
        ...
    def custom(self, callback: Callable[[float], CustomAnimationValues], *, channels: Sequence[AnimationChannel]) -> Anim:
        """Describe a pure custom animation without scheduling or sampling it.

        The callback receives eased progress at the exact requested time and
        returns absolute local values for exactly the declared channels. It
        must be synchronous, deterministic, and must not mutate the scene.
        Easing may overshoot 0..1. Use duration/delay/easing and composition as
        with native animations; combine other setters using ``parallel``.
        Invalid channels, conflicting writes, non-finite values, or mutations
        raise errors. A runtime failure restores this clip's initial channel
        values and reports a diagnostic; exports fail explicitly.

        Example:
            scene.play(dot.animate.custom(lambda a: {"position": (3*a, a*a)}, channels=("position",)).duration(2))
        """
        ...
    def fill(self, color: Paint) -> Anim:
        """Target a vector fill paint in a compound ``Drawable.animate`` animation.

        Text glyphs interpolate independently from their current fills, so
        fragment-specific colors converge to this target. On ``Primitive3D``
        this targets the material base color instead and requires a solid.
        Same-kind gradients interpolate geometry and normalized color stops;
        a solid can transition to a gradient. Incompatible gradient kinds raise
        ``ValueError``. Text selections retain their solid-color contract.
        """
        ...

    def stroke(self, color: Paint, width: float) -> Anim:
        """Target vector stroke paint and width, including every text glyph.

        Paint interpolation follows ``fill``; incompatible gradient kinds
        raise ``ValueError``. This is unavailable for ``Primitive3D``.
        """
        ...
    def material(self, material: Material3D) -> Anim:
        """Target every animatable material channel of a Primitive3D."""
        ...
    def opacity(self, value: ScalarSource) -> Anim:
        """Target drawable opacity, clamped to the 0..1 range.

        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def set(self, value: float) -> Anim:
        """Target a finite Parameter or Variable value without scheduling it."""
        ...
    def transform_to(self, target: Drawable) -> Anim:
        """Morph in place to a same-scene target.

        Absent fill and composed timing are preserved. Each outline pairs
        with the winding and start point that move its points least, so a
        shape and its mirror do not collapse halfway. A gradient fill or
        stroke interpolates toward the target's (geometry and stops); two
        gradients of different kinds pass through a solid color halfway.

        A ``Text`` transformed into another ``Text`` is a structural
        transition: parts with the same name travel to their new place,
        matching glyphs morph, the rest collapses or grows in, every glyph
        keeps its own (``part()``) color, and the target is shown at the end.
        Texts managed by different Layouts (e.g. cells of two matrices)
        instead morph as one shape: the source keeps its identity, travels
        to where the target stands and takes the target's outline, color and
        typographic baseline.

        Between groups or imported SVGs (an SVG ``<g>`` part too) the morph
        runs part by part in place: parts with the same name or SVG ``id``
        pair at any depth, the other leaves pair by shape within their pair,
        leftover source leaves fade out and leftover target leaves fade in
        where the target is. The source keeps its identity, so its
        ``part()`` handles still apply afterwards.

        The source keeps its own opacity: the target is only a template,
        hidden during and after the morph, so a target declared with
        ``.opacity(0)`` still leaves the source visible. To change it while
        morphing, play an ``animate.opacity`` of the same object in the same
        ``play``.

        Between two 3D meshes (``scene.geometry`` primitives, ``mesh``,
        ``extrude`` and ``revolve`` solids) the source's mesh morphs into the
        target's while it moves, turns and grows to where the target stands
        and its material and colors blend into the target's. Both meshes are
        sampled on one grid of 129 by 97 points: by their texture coordinates
        when these cover the mesh once (a sphere, a torus, a plane, a revolved
        profile), otherwise by rays from the center of their bounds (a cube,
        a capped cylinder, an extruded text). The points pair as they move
        least, so a sphere's poles open into a torus's hole. Before and after
        the morph each mesh is drawn exactly as built; an open lit mesh, as a
        plane, hides the faces it turns away while it bends, as it does at
        rest. A 3D mesh transforms only into another 3D mesh lit
        as it is (both with a material, or neither); anything else raises
        ``ValueError``.
        """
        ...
    def fill_level(self, level: float) -> Anim:
        """Animate an unbound fill drawable to a normalized value in [0, 1].

        A bound fill raises ValueError: animate its source or first call
        set_fill_level(number) to end the binding.
        """
        ...
    def shift_by(self, dx: float, dy: float) -> Anim:
        """Target a relative 2D translation in a compound property animation."""
        ...
    @overload
    def move_to(self, reference: Drawable, /) -> Anim: ...
    @overload
    def move_to(self, point: AnchorPoint, /) -> Anim: ...
    @overload
    def move_to(self, x: ScalarSource, y: ScalarSource, anchor: Optional[AnchorName | Anchor] = None) -> Anim:
        """Target an absolute 2D position, placing ``anchor`` at ``(x, y)``.

        Omitting ``anchor`` uses ``Anchor.CENTER``, except on a ``Text``, which
        lands where ``Text.move_to(x, y)`` puts it: its first baseline centered
        on the point for one line, its visual center for a multiline block.
        The returned animation can be chained with other property targets.


        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def shift_by_3d(self, dx: float, dy: float, dz: float) -> Anim:
        """Target a relative 3D translation in scene units."""
        ...
    def move_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Anim:
        """Target an absolute 3D position in scene units.

        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def scale_by(self, factor: float) -> Anim:
        """Multiply the current uniform scale by ``factor``."""
        ...
    def scale_to(self, factor: ScalarSource) -> Anim:
        """Target an absolute uniform scale.

        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def scale_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Anim:
        """Target absolute scale independently on three axes.

        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def scale_by_3d(self, x: float, y: float, z: float) -> Anim:
        """Multiply the current scale independently on three axes."""
        ...
    def skew_to(self, x: float, y: float) -> Anim:
        """Target absolute shear factors about the drawable's pivot.

        ``x`` moves each point horizontally by ``x`` times its height above
        the pivot, and ``y`` moves it vertically by ``y`` times its offset to
        the right; ``(0, 0)`` removes the shear. The factors are unitless
        tangents, so ``skew_to(0.15, 0)`` leans a shape pinned at its base by
        0.15 units per unit of height. Set the pivot with ``with_pivot``.
        Raises ``ValueError`` for non-finite factors.
        """
        ...
    def matrix_to(self, matrix: tuple[tuple[float, float], tuple[float, float]]) -> Anim:
        """Animate to a general 2D linear map about the drawable's pivot.

        ``matrix`` holds the rows ``((a, b), (c, d))`` of the map
        ``(x, y) -> (a x + b y, c x + d y)``, like ``Drawable.matrix_to``. It
        decomposes into rotation, shear and scale, which animate together.
        Raises ``ValueError`` for a non-finite or non-invertible matrix.
        """
        ...
    def rotate_by(self, radians: float) -> Anim:
        """Target a relative Z rotation in radians."""
        ...
    def rotate_to(self, radians: ScalarSource) -> Anim:
        """Target an absolute Z rotation in radians.

        Reactive targets are evaluated at the clip start and frozen for this
        interpolation. An already linked target channel must first be fixed
        with a numeric setter, or animated through its Parameter.
        """
        ...
    def rotate_by_3d(self, axis: Literal["x", "y", "z"], radians: float) -> Anim:
        """Target a relative rotation around one 3D axis."""
        ...
    def rotate_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Anim:
        """Target an absolute XYZ Euler orientation in radians.

        The angles compose as in ``Drawable.rotate_to_3d``. Reactive targets
        are evaluated at the clip start and frozen for this interpolation. An
        already linked target channel must first be fixed with a numeric
        setter, or animated through its Parameter.
        """
        ...
    def orient_3d(self, x_axis: tuple[float, float, float], y_axis: tuple[float, float, float]) -> Anim:
        """Turn to the orientation that points the local x and y axes along world directions.

        Takes the axes as ``Drawable.orient_3d`` does and turns along the
        shortest arc. Axes that are zero, not finite or parallel raise
        ``ValueError``.

        Example:
            scene.play(card.animate.orient_3d((0, 0, -1), (-1, 0, 0)), duration=1.5)
        """
        ...
    def place(self, target: Zone | Drawable, *, anchor: Optional[AnchorName | Anchor] = None, fit: Optional[Fit] = None, padding: Optional[Padding] = None, offset: Optional[tuple[Length, Length]] = None) -> Anim:
        """Animate the object into a zone, like ``Drawable.place``."""
        ...
    def fade_in(self) -> Anim:
        """Select the drawable fade-in effect; scheduling occurs in ``Scene.play``.

        The drawable stays hidden before the scheduled fade, including when
        declared after earlier animations or placed inside a group. It fades
        in to the opacity it was declared or last set with, or had before a
        ``fade_out``: ``opacity(0.3).hidden()`` ends at 0.3. A drawable
        declared with ``opacity(0)`` ends at 1.
        """
        ...
    def fade_in_from(self, direction: Direction, distance: float = 0.48) -> Anim: ...
    def fade_out_to(self, direction: Direction, distance: float = 0.48) -> Anim:
        """Fade away toward the given side over distance scene units. A zero direction or negative or non-finite distance raises ValueError."""
        ...
    def slide_in(self, direction: Direction, distance: float = 0.48) -> Anim:
        """Slide from this side over distance scene units at the resting opacity. A zero direction or negative or non-finite distance raises ValueError."""
        ...
    def slide_out(self, direction: Direction, distance: float = 0.48) -> Anim:
        """Slide toward this side at the resting opacity, then hide. A zero direction or negative or non-finite distance raises ValueError."""
        ...
    def fly_in(self, direction: Direction) -> Anim:
        """Enter from just outside the scene frame on this side. A zero direction raises ValueError."""
        ...
    def fly_out(self, direction: Direction) -> Anim:
        """Travel beyond this side of the scene frame and stay hidden. A zero direction raises ValueError."""
        ...
    def shrink_to_edge(self, direction: Direction) -> Anim:
        """Shrink to the indicated edge or corner of the current bounds. A zero direction raises ValueError."""
        ...
    def shrink_to_point(self, x: float, y: float) -> Anim:
        """Shrink to the fixed scene point (x, y). Non-finite coordinates raise ValueError."""
        ...
    def wipe_in(self, direction: Optional[Direction] = None) -> Anim:
        """Reveal behind a straight edge moving right by default. Replaces clipping. A zero direction raises ValueError."""
        ...
    def wipe_out(self, direction: Optional[Direction] = None) -> Anim:
        """Hide behind a straight edge moving right by default. Replaces clipping. A zero direction raises ValueError."""
        ...
    def iris_in(self) -> Anim:
        """Reveal the drawable through a circle growing from its bounds center. Replaces clipping."""
        ...
    def iris_out(self) -> Anim:
        """Close a circular mask toward the bounds center and hide the drawable. Replaces clipping."""
        ...
    def split_in(self, axis: Literal["x", "y"] = "x") -> Anim:
        """Open a central slit along x (left/right) or y (down/up). Replaces clipping. Other axes raise ValueError."""
        ...
    def split_out(self, axis: Literal["x", "y"] = "x") -> Anim:
        """Close a slit from both edges along x or y. Replaces clipping. Other axes raise ValueError."""
        ...
    def blinds_in(self, bands: int = 6, *, axis: Literal["x", "y"] = "y") -> Anim:
        """Open equal strips from their centers along y (horizontal strips) or x (vertical strips).

        Replaces clipping. Invalid axes or band counts outside 2 to 128 raise ValueError.
        """
        ...
    def blinds_out(self, bands: int = 6, *, axis: Literal["x", "y"] = "y") -> Anim:
        """Close the strips of ``blinds_in`` and hide the drawable. Replaces clipping.

        The axis must be x or y and the band count 2 to 128, otherwise raises ValueError.
        """
        ...
    def zoom_in(self) -> Anim:
        """Grow from 60% of the resting size while fading in."""
        ...
    def zoom_out(self) -> Anim:
        """Shrink to 60% of the resting size while fading away."""
        ...
    def pop_in(self) -> Anim:
        """Grow from zero with a small overshoot around the bounds center."""
        ...
    def pop_out(self) -> Anim:
        """Expand slightly, then shrink away around the bounds center."""
        ...
    def bounce_in(self) -> Anim:
        """Grow from zero with a bouncing scale around the bounds center."""
        ...
    def bounce_out(self) -> Anim:
        """Bounce in scale, then shrink to zero and hide."""
        ...
    def flip_in(self, axis: Literal["x", "y"] = "y", *, perspective: float = 0.35, pivot: Optional[Direction] = None) -> Anim:
        """Turn vector paths from edge-on to face-on, fading in over a quarter turn.

        Rotate about the vertical y axis or the horizontal x axis. The paths
        share a plane centered on the bounding box unless a side or corner is
        given as the pivot. A negative perspective swaps near and far, zero
        gives parallel projection. Other axes, zero pivot directions and
        perspectives outside the open interval (-1, 1) raise ValueError.
        """
        ...
    def flip_out(self, axis: Literal["x", "y"] = "y", *, perspective: float = 0.35, pivot: Optional[Direction] = None) -> Anim:
        """Turn vector paths edge-on while fading out. Uses the axes, pivot,
        perspective range and ValueError conditions of ``flip_in``.
        """
        ...
    def elastic_in(self, amplitude: float = 1.0, period: float = 0.3, *, pivot: Optional[Direction] = None) -> Anim:
        """Grow from zero with a damped oscillation about the center, a side or a corner.

        Period is a fraction of the duration. Explicit easing replaces the
        elastic curve. Non-finite values, amplitude below 1, non-positive
        period and zero pivot directions raise ValueError.
        """
        ...
    def elastic_out(self, amplitude: float = 1.0, period: float = 0.3, *, pivot: Optional[Direction] = None) -> Anim:
        """Oscillate and shrink to the pivot, then hide. Uses the curve
        parameters, units and ValueError conditions of ``elastic_in``.
        """
        ...
    def roll_in(self, direction: Optional[Direction] = None, distance: float = 2.0, *, angle: float = -3.141592653589793) -> Anim:
        """Roll in from the given side (left by default) while fading in.

        Distance is in scene units. Angle is the signed turn in radians about
        the center, clockwise by default. A zero direction, negative distance
        or non-finite number raises ValueError.
        """
        ...
    def roll_out(self, direction: Optional[Direction] = None, distance: float = 2.0, *, angle: float = -3.141592653589793) -> Anim:
        """Roll toward the given side (right by default) while fading out.
        Uses the units and ValueError conditions of ``roll_in``.
        """
        ...
    def swing_in(self, pivot: Optional[Direction] = None, *, angle: float = 1.0471975511965976) -> Anim:
        """Swing into place with a small overshoot and fade in. The pivot
        is a side or corner (top by default). Angle is the signed initial
        tilt in radians. Zero directions and non-finite angles raise ValueError.
        """
        ...
    def swing_out(self, pivot: Optional[Direction] = None, *, angle: float = 1.0471975511965976) -> Anim:
        """Swing away and fade out to the signed tilt in radians. Uses
        the pivot and ValueError conditions of ``swing_in``.
        """
        ...
    def glitch_in(self, intensity: float = 0.8, *, seed: int = 0) -> Anim:
        """Fade in as displaced horizontal bands and split RGB channels settle.
        Returns a chainable Anim. Intensity outside [0, 1] raises ValueError.
        Seed selects a repeatable pattern and must fit an unsigned 32-bit integer.
        """
        ...
    def glitch_out(self, intensity: float = 0.8, *, seed: int = 0) -> Anim:
        """Increase band displacement and RGB split while fading out.
        Returns an Anim with the same intensity range, seed and errors as glitch_in.
        """
        ...
    def pixelate_in(self, size: float = 180.0) -> Anim:
        """Fade in from coarse blocks to full detail. Returns a chainable Anim.
        Size is the initial block side in pixels at a target texture height
        of 1080 pixels. Values outside [1, 1080] raise ValueError.
        """
        ...
    def pixelate_out(self, size: float = 180.0) -> Anim:
        """Fade out into blocks of the given final size. Returns an Anim.
        Uses the units, range and ValueError conditions of pixelate_in.
        """
        ...
    def dissolve_in(self, grain: float = 48.0, *, seed: int = 0) -> Anim:
        """Reveal the drawable cell by cell in a fixed seeded order.
        Grain is the cell side in pixels at a target texture height of 1080.
        Values outside [1, 1080] raise ValueError. Seed is an unsigned
        32-bit integer. Returns a chainable Anim.
        """
        ...
    def dissolve_out(self, grain: float = 48.0, *, seed: int = 0) -> Anim:
        """Erase cells in reverse order for the same grain and seed.
        Returns an Anim with the units, ranges and errors of dissolve_in.
        """
        ...
    def flicker_in(self, flashes: int = 3, *, seed: int = 0) -> Anim:
        """Pulse the drawable's opacity before settling at its authored value.
        Returns a chainable Anim. Use 1 to 32 flashes per clip and an unsigned
        32-bit seed for repeatable timing and brightness. Invalid counts raise
        ValueError or OverflowError if they do not fit an unsigned byte.
        """
        ...
    def flicker_out(self, flashes: int = 3, *, seed: int = 0) -> Anim:
        """Pulse the opacity until dark. Returns an Anim with the same
        count, seed and error conditions as flicker_in.
        """
        ...
    def shatter_in(self, columns: int = 5, rows: int = 3, *, spread: float = 1.5, seed: int = 0) -> Anim:
        """Reunite rotating shards, two triangles per grid cell. Returns an Anim.
        Use 1..64 cells in total and a finite non-negative spread in scene units.
        Invalid grids or spreads raise ValueError. Grid counts must fit unsigned
        bytes and the repeatable seed must fit uint32, otherwise OverflowError.
        """
        ...
    def shatter_out(self, columns: int = 5, rows: int = 3, *, spread: float = 1.5, seed: int = 0) -> Anim:
        """Scatter spinning triangular pieces along falling arcs. Returns an Anim.
        Uses the grid, scene-unit spread, seed and errors of shatter_in.
        """
        ...
    def assemble_in(self, columns: int = 6, rows: int = 3, *, spread: float = 1.2, seed: int = 0) -> Anim:
        """Bring scattered rectangular tiles into place at staggered times.
        Returns an Anim. Use 1..64 grid cells and a finite non-negative spread
        in scene units or get ValueError. Counts outside uint8 and repeatable
        seeds outside uint32 raise OverflowError.
        """
        ...
    def assemble_out(self, columns: int = 6, rows: int = 3, *, spread: float = 1.2, seed: int = 0) -> Anim:
        """Release the tiles one after another, shrinking them as they travel.
        Returns an Anim with the units, ranges and errors of assemble_in.
        """
        ...
    def dust_in(self, direction: Optional[Direction] = None, distance: float = 1.5, *, grain: float = 0.035, seed: int = 0) -> Anim:
        """Gather particles of the drawable from the given side (left by default).
        Distance and grain size are in scene units. A zero direction, negative
        distance, non-positive grain or non-finite value raises ValueError.
        Seeds outside uint32 raise OverflowError. Returns a chainable Anim.
        """
        ...
    def dust_out(self, direction: Optional[Direction] = None, distance: float = 1.5, *, grain: float = 0.035, seed: int = 0) -> Anim:
        """Blow the drawable into grains toward the given side (right by default).
        Returns an Anim with the units, ranges and errors of dust_in.
        """
        ...
    def sparkle_in(self, size: float = 0.18, *, seed: int = 0) -> Anim:
        """Reveal from left to right with glints anchored to visible ink.
        Size is the glint radius in scene units. A non-positive or non-finite
        size raises ValueError. Seeds outside uint32 raise OverflowError.
        Returns a chainable Anim.
        """
        ...
    def sparkle_out(self, size: float = 0.18, *, seed: int = 0) -> Anim:
        """Hide from right to left in a wave of four-point glints.
        Returns an Anim with the radius, seed and errors of sparkle_in.
        """
        ...
    def spin_in(self) -> Anim:
        """Grow from zero over one counterclockwise turn about the pivot."""
        ...
    def spin_out(self) -> Anim:
        """Shrink away over one counterclockwise turn about the pivot."""
        ...
    def fade_out(self) -> Anim:
        """Select the drawable fade-out effect; scheduling occurs in ``Scene.play``."""
        ...
    def write(self, *, by: Literal["grapheme", "word", "line", "part"] = "grapheme", order: Literal["forward", "reverse", "center", "random"] = "forward", stagger: Optional[float] = None, brush: Literal["pen", "chalk"] = "pen", seed: int = 0) -> Anim:
        """Draw the outlines, then fill them in, piece by piece.

        Each piece (a glyph, a shape, a member of a group) runs over its share
        of the animation, staggered by ``stagger``, and the easing (linear by
        default) applies to each piece's own progress. In the first half of
        its share a piece draws its outline, one Bézier segment after another
        and its contours in order, centered on the contour and about 0.25% of
        the frame height wide, in its stroke color (its fill color without a
        stroke). In the second half the outline turns into the piece's own
        look: the fill appears and the stroke takes its own width, or fades
        out. Without a duration the animation lasts 1 s for fewer than 15
        pieces and 2 s otherwise; ``Scene.play(duration=...)`` still sets it.

        On text, ``by`` starts the glyphs of each grapheme, word, explicit line,
        or innermost semantic part together, with the segmentation of
        ``text.words``, ``text.lines``, and ``text.parts``; punctuation joins the
        neighboring group. ``order`` starts groups ``"forward"``, ``"reverse"``,
        from the ``"center"`` outward, or in a ``"random"`` permutation fixed
        by ``seed``.
        ``stagger`` is the lag ratio between groups: ``None`` uses adaptive
        sequential staggering (``min(4 / pieces, 0.2)``; grouped
        ``by`` word, line or part, ``min(4 / groups, 1)``, so up to four
        groups are written one after another) and a number overrides it. ``brush="chalk"`` draws the drawable as chalk for the whole
        scene, like ``Drawable.chalk(seed)``: a trembling outline and a grain
        that follow ``seed``. Raises ``ValueError`` after a property target or
        another effect.
        """
        ...
    def create(self) -> Anim:
        """Trace vector paths, then smoothly fade closed-shape fills.

        The trace occupies 70% of the configured duration and the fill uses a
        smooth alpha fade over the final 30%. Authored stroke width stays
        constant; a missing outline uses a temporary 0.03-logical-unit stroke.
        ``DoubleSmooth`` is the default easing. Mesh creation keeps its
        scale-and-fade behavior.
        """
        ...
    def unwrite(self) -> Anim:
        """Erase as ``write`` backwards, from the last piece.

        Each piece first turns back into its outline, then the outline
        retracts to where it started. It lasts as long as ``write`` would.
        """
        ...
    def uncreate(self) -> Anim: ...
    def grow_from_center(self) -> Anim: ...
    def grow_from_point(self, x: float, y: float) -> Anim:
        """Grow from zero scale while the scene point ``(x, y)`` stays fixed.

        The drawable scales up about that point and ends at its declared
        position and size. Raises ``ValueError`` for non-finite coordinates.

        Example:
            scene.play(badge.animate.grow_from_point(2, 1))
        """
        ...
    def grow_from_edge(self, direction: Direction) -> Anim:
        """Grow from zero scale while one side of the bounds stays fixed.

        ``Direction.DOWN`` keeps the bottom edge midpoint in place, so a bar
        rises from its baseline; diagonal directions pin a corner, and
        ``Direction.custom`` pins the matching point on the bounding box.

        Example:
            scene.play(bar.animate.grow_from_edge(Direction.DOWN))
        """
        ...
    def wipe(self, direction: Optional[Direction] = None) -> Anim:
        """Reveal the drawable behind a straight edge that sweeps across it.

        The edge travels in ``direction`` (``Direction.RIGHT`` by default:
        it uncovers the left side first), from one side of the drawable's
        bounds to the other; diagonals sweep corner to corner. The drawable
        stays hidden until the wipe plays, and the edge keeps to its bounds
        if it moves or resizes later. It clips the drawable, replacing any
        ``clip`` it had. To drive the edge with a value of your own, such as
        the progress of a simulation, use ``Drawable.wipe(reveal)``. A
        direction without length raises ``ValueError``.

        Example:
            scene.play(chart.layer("marks").animate.wipe(Direction.RIGHT), duration=3)
        """
        ...
    def deform(
        self,
        field: Optional[Callable[[float, float, float], tuple[float, float, float]] | Callable[[float, float], tuple[float, float]]],
        *,
        samples: Optional[int | tuple[int, int, int]] = None,
        region: Optional[tuple[tuple[float, float, float], tuple[float, float, float]]] = None,
    ) -> Anim:
        """Move the drawable's shape from what it is deformed by now to ``field``, or back with ``None``.

        The displacement eases from the current one to the new one with
        this animation's duration and easing, which chain on it (see
        ``Drawable.deform`` for how the field is read and what each member
        does). The animation drives the change, not the drawable, as
        ``wipe`` does. A field that is not callable raises ``TypeError``;
        one that returns another length or a non-finite value, or invalid
        ``samples`` or ``region``, raise ``ValueError``.

        Example:
            scene.play(model.animate.deform(lambda x, y, z: (0.4 * math.sin(math.pi * y / 6), 0, 0)).duration(1.2))
        """
        ...
    def grow_arrow(self) -> Anim:
        """Grow an arrow from its tail, with an undistorted head.

        The tail stays fixed and the tip travels along the arrow's straight or
        curved spine (the head turns along the arc tangent). The head emerges
        with its proportions intact over the first head length, then keeps its
        authored size while the shaft extends; stroke width never changes.
        Applies to ``scene.geometry.arrow``, ``curved_arrow`` and
        ``curved_arrow_arc``. A ``scene.geometry.connector`` grows along its
        live polyline (through every ``via`` waypoint) while its endpoints keep
        following their references; the head keeps its full size and turns at
        corners. Any other drawable, or an arrow reshaped by a transform, falls
        back to ``create()``; on a path with ``tip(...)`` the tips ride its
        growing end. ``Smooth`` is the default easing.
        Raises ``TypeError`` on a text-selection proxy.
        """
        ...
    def shrink_to_center(self) -> Anim: ...
    def spin_in_from_nothing(self) -> Anim: ...
    def draw_border_then_fill(self) -> Anim: ...
    def circumscribe(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, padding: Optional[Padding] = None, corner_radius: float = 0.08) -> Anim:
        """Draw a frame around the drawable, then let it leave from where it started.

        The frame is a new live outline (see ``Geometry.surrounding_rect``),
        ``padding`` away from the drawable's bounds (0.12 by default) and
        invisible outside the animation; it traces the whole outline over the
        first half and erases it from its start over the second. It is
        ``flash_around`` with ``time_width=1.0``.
        ``color`` and ``width`` restyle it (a width needs a color). The
        returned animation plays on the frame, not on the drawable.

        Example:
            scene.play(result.animate.circumscribe(color=GOLD).duration(1.2))
        """
        ...
    def flash(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, lines: int = 12, length: float = 0.3, gap: float = 0.15) -> Anim:
        """Burst ``lines`` rays out of the drawable.

        The rays are a new live drawable: radial lines ``length`` scene units
        long, evenly spaced from the right, that start ``gap`` beyond the
        circle holding the drawable's bounds and follow it if it moves. Each
        ray is drawn outward and then leaves from its inner end; the rays are
        invisible outside the animation. ``color`` and ``width`` restyle them
        (a width needs a color). ``lines`` outside 1 to 64, a non-positive
        ``length`` or a negative ``gap`` raises ``ValueError``. The returned
        animation plays on the rays, not on the drawable.

        Example:
            scene.play(star.animate.flash(color=GOLD).duration(0.6))
        """
        ...
    def blink(self, count: int = 3) -> Anim:
        """Switch the drawable off and on ``count`` times.

        Each blink is a quick fade out and back in and takes half a second, so
        the default duration is ``0.5 * count``; ``duration`` sets the whole
        cycle. The drawable is visible again at the end. ``count`` below 1
        raises ``ValueError``.

        Example:
            scene.play(cursor.animate.blink(3))
        """
        ...
    def broadcast(self, count: int = 4, max_scale: float = 3.0, lag: float = 0.2) -> Anim:
        """Send concentric ripples out from the drawable.

        ``count`` copies of it (1 to 64), placed where it is when the
        animation starts, each grow to ``max_scale`` times its size while
        fading out, one after another: each starts ``lag`` of a ripple after the
        previous one, and ``duration`` covers all of them. The drawable itself
        does not change. ``max_scale`` below 1, a negative ``lag`` or a
        ``count`` out of range raises ``ValueError``.

        Example:
            scene.play(pin.animate.broadcast(count=4, max_scale=3.0, lag=0.2).duration(2))
        """
        ...
    def flash_around(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, padding: Optional[Padding] = None, corner_radius: float = 0.08, time_width: float = 0.4) -> Anim:
        """Sweep a bright window around a frame drawn around the drawable.

        The frame is a new live outline (see ``Geometry.surrounding_rect``),
        ``padding`` away from the drawable's bounds (0.12 by default) and
        invisible outside the flash. ``color`` and ``width`` restyle it (a
        width needs a color); ``time_width`` is the window's length as a
        fraction of the outline, in ``(0, 1]``. The returned animation plays on
        the frame, not on the drawable.

        Example:
            scene.play(term.animate.flash_around(color=GOLD).duration(0.8))
        """
        ...
    def flash_under(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, gap: float = 0.06, overhang: float = 0.04, time_width: float = 0.5) -> Anim:
        """Sweep a bright window along a line under the drawable.

        The line is a new live underline ``gap`` scene units below the
        drawable's bounds and ``overhang`` wider on each side; ``color``,
        ``width`` and ``time_width`` are as in ``flash_around``. The returned
        animation plays on the line, not on the drawable.

        Example:
            scene.play(term.animate.flash_under().duration(0.6))
        """
        ...
    def show_passing_flash(self, *, time_width: float = 0.2) -> Anim:
        """Sweep a visible window of the path from start to end.

        ``time_width`` is the window length as a fraction of the path, in
        ``(0, 1]``. Like ``create()``, the drawable stays hidden before the
        flash unless an earlier path animation (``create``, ``write``,
        ``trim``) shows it, and it is hidden again once the window leaves the
        end. Draw a separate line for a pulse over a visible one.
        """
        ...
    def typewriter(
        self,
        cps: float = 18.0,
        cursor: Optional[str] = "▍",
        blink: float = 2.0,
        jitter: float = 0.2,
        seed: int = 0,
        keep_cursor: bool = True,
    ) -> Anim:
        """Clear this Text and type it again, one grapheme per keystroke.

        ``cps`` is keystrokes per second; each interval is scaled by a factor
        in ``[1 - jitter, 1 + jitter]`` drawn from ``seed`` and the grapheme
        index, so any frame is reproducible from its time. The layout is the
        final one: glyphs appear in place and nothing reflows. ``cursor`` is a
        string drawn after the last typed grapheme (``None`` or ``""`` for
        none; block characters such as ``"▍"`` and ``"█"`` are exact
        rectangles). It stays solid while typing, then blinks ``blink``
        on/off cycles per second (``0`` keeps it solid); ``keep_cursor=False``
        removes it when typing ends. Without an explicit ``duration`` the
        animation lasts until the last keystroke (about ``graphemes / cps``)
        and uses linear timing. Like other entries, the Text stays hidden
        from the scene start until its typing starts, so staggered rows wait
        unseen. Raises ``ValueError`` for ``cps <= 0``,
        ``blink < 0`` or ``jitter`` outside ``[0, 1)``, and ``TypeError``
        unless the proxy belongs to a whole Text.

        Example:
            prompt = scene.text("gaanim render").move_to(-4, 0)
            scene.play(prompt.animate.typewriter(cps=18, cursor="▍"))
        """
        ...
    def backspace(self, count: Optional[int] = None, cps: float = 24.0) -> Anim:
        """Delete the last ``count`` visible graphemes (all when ``None``).

        Deletions land at a steady ``cps`` and the typewriter cursor follows
        them back; a Text without one gets the default blinking cursor.
        ``count`` is capped at the visible graphemes. The default duration is
        ``count / cps``. Raises ``ValueError`` for ``cps <= 0``.

        Example:
            scene.play(prompt.animate.backspace(6))
        """
        ...
    def retype(self, text: str, cps: float = 18.0, jitter: float = 0.2, seed: int = 0) -> Anim:
        """Delete back to the prefix shared with ``text``, then type the rest.

        ``text`` is plain text laid out with this Text's style and pen origin,
        so the shared prefix stays in place. Deletions run at ``cps`` without
        jitter and typing behaves like ``typewriter`` (same ``cps``,
        ``jitter`` and ``seed``). Afterwards the Text shows ``text`` and
        later typing motions continue from it; its declared content (layout
        size, ``text[...]`` selections) is unchanged. Raises ``ValueError``
        for an empty ``text``,
        ``cps <= 0`` or ``jitter`` outside ``[0, 1)``.

        Example:
            scene.play(prompt.animate.retype("gaanim export --from clímax"))
        """
        ...
    def scramble(self, charset: str = "upper", reveal_delay: float = 0.3, speed: float = 20.0, seed: int = 0) -> Anim:
        """Decode this Text: each grapheme cycles through random glyphs, then settles.

        Every non-space grapheme shows a glyph of ``charset`` chosen by
        ``hash(seed, index, floor(time * speed))`` (``speed`` changes per
        second), centered in the final glyph's cell, so the width of the
        final text is reserved and never jumps. After ``reveal_delay``
        seconds the graphemes settle from left to right until the end.
        ``charset`` is ``"upper"``, ``"lower"``, ``"digits"``, ``"hex"``,
        ``"symbols"`` or a literal string such as ``"01"``; its glyphs are
        shaped once with the Text's font. The default duration is
        ``reveal_delay`` plus 0.05 s per grapheme (at least 0.6 s), with
        linear timing. The Text stays hidden until the scramble starts.
        Raises ``ValueError`` for an empty charset,
        ``speed <= 0`` or ``reveal_delay < 0``.

        Example:
            scene.play(label.animate.scramble(charset="upper", reveal_delay=0.3))
        """
        ...
    def scramble_to(self, text: str, charset: str = "upper", reveal_delay: float = 0.3, speed: float = 20.0, seed: int = 0) -> Anim:
        """Like ``scramble``, decoding into the new plain ``text``.

        The current glyphs disappear at the start and every position of
        ``text`` scrambles in the layout of ``text`` before settling left to
        right. Afterwards the Text shows ``text`` (see ``retype``). Raises
        ``ValueError`` for an empty ``text``.

        Example:
            scene.play(label.animate.scramble_to("LANZAMIENTO", charset="01"))
        """
        ...
    def move_along(
        self,
        target: Drawable,
        *,
        orient: bool = False,
        rotate_offset: float = 0.0,
        start: float = 0.0,
        end: float = 1.0,
    ) -> Anim:
        """Travel along ``target``'s outline, optionally turning with it.

        A solid ``arrow`` or ``curved_arrow`` is followed along its axis from
        tail to tip rather than around its silhouette.

        A ``polyline_3d`` with fixed coordinates moves the drawable's origin
        along its visible line. Its transform relative to the mover's parent
        is sampled when the animation is authored. Group both drawables to
        move the orbit and its follower together. A reactive 3D polyline or
        ``orient=True`` with a 3D polyline raises ``ValueError``.

        With ``orient=True`` the drawable's rotation follows the path tangent
        plus ``rotate_offset`` radians, so a plane or arrow points where it
        goes. ``start`` and ``end`` select the travelled portion as arc-length
        fractions in ``[0, 1]``; ``start > end`` travels it backwards. Equal
        or out-of-range values raise ``ValueError``.

        Example:
            scene.play(plane.animate.move_along(route, orient=True).duration(3))
        """
        ...
    def glow(self, color: Optional[ColorLike] = None, radius: float = 0.16, intensity: float = 1.0) -> Anim:
        """Animate the glow toward ``color``/``radius``/``intensity``; ``None`` fades it out.

        A drawable without glow grows it from zero intensity. Combines with
        other property targets such as ``scale_to``, and glows 3D content
        too. Invalid values raise ``ValueError``; text selections raise
        ``TypeError``.

        Example:
            scene.play(orb.animate.glow(CYAN, radius=0.5, intensity=2.0).repeat(3, yoyo=True))
        """
        ...
    def morph(self, name: str, weight: float) -> Anim:
        """Animate the weight of the morph target ``name`` of a glTF node, or of every node of a model that has one by that name.

        At 0 the mesh shows as modelled and at 1 the target in full; weights
        past 1 or below 0 push it further, or the other way. Other weights
        keep theirs, and it combines with other property targets. Only the
        weights change from frame to frame: the targets upload once. An
        unknown name raises ``KeyError``; a drawable without morph targets,
        ``TypeError``; a weight that is not finite, ``ValueError``.

        Example:
            blob = scene.media.gltf("Blob.glb")
            scene.play(blob.animate.morph("Spikes", 1.0).rotate_by_3d("y", 1.2))
        """
        ...
    def blur(self, sigma: float = 0.04) -> Anim:
        """Animate the blur to ``sigma``; ``0`` ends sharp, which makes a blur-in.

        Example:
            hero.blur(0.3)
            scene.play(hero.animate.blur(0.0).duration(0.6))
        """
        ...
    def shadow(self, color: Optional[ColorLike] = None, x: float = 0.08, y: float = -0.08, blur: float = 0.06) -> Anim:
        """Animate the drop shadow; ``None`` fades it out and a new one grows from under the drawable.

        Example:
            scene.play(card.animate.shadow(BLACK, 0, -0.25, 0.4).scale_to(1.04))
        """
        ...
    def points(
        self,
        points: Sequence[tuple[float, float]],
        *,
        path: Literal["linear", "rigid"] = "linear",
        about: Optional[tuple[float, float]] = None,
    ) -> Anim:
        """Move every vertex of a polygon or polyline to ``points``.

        Vertex ``i`` travels to ``points[i]``, in the coordinates the shape was
        declared in (later ``move_to``/``shift`` still apply on top). Unlike
        ``transform_to`` nothing is resampled, so pixel-art or technical shapes
        keep their corners. With ``path="linear"`` each vertex goes in a straight
        line and every frame is the exact blend of both outlines. With
        ``path="rigid"`` the outline turns, scales evenly and moves as one piece,
        by the turn, scale and move that best carry the old vertices onto the
        new ones, and what that leaves over goes straight: a target that is the
        shape turned (up to half a turn, which goes counterclockwise), scaled and
        moved keeps its form all the way instead of shrinking at the middle.
        ``about`` is the point that travels straight while the outline turns
        around it, as ``about_point`` does; by default the center of the
        vertices. With another number of points the shape with fewer vertices
        repeats some of them, spread evenly (vertex ``i`` of the longer list
        pairs with vertex ``i * shorter // longer`` of the other), so a triangle
        opens into a square from its corners and ends with four vertices. An
        empty or non-finite list, a shape that is not a polygon or polyline (or
        is one with reactive coordinates), an unknown ``path``, or ``about``
        without ``path="rigid"`` raises ``ValueError``. Combine with ``fill``,
        ``move_to`` and the other property targets in one ``Anim``.

        Example:
            tri = scene.geometry.polygon([(-1, -1), (1, -1), (0, 1)])
            scene.play([tri.animate.points([(1, 1), (-1, 1), (0, -1)], path="rigid", about=(0, 0))])
            scene.play([tri.animate.points([(-1, -1), (1, -1), (1, 1), (-1, 1)]).duration(1.0)])
        """
        ...
    def burst(self, count: int) -> Anim:
        """Emit ``count`` particles at once from a ``scene.fx`` emitter when this animation starts.

        The particles leave together, each with its own seeded lifetime,
        speed, heading, size and color. Unless ``duration`` is set, the
        animation lasts the particles' longest life, so the cursor waits for
        them to settle. It cannot share an ``Anim`` with property targets or
        another effect. A count below 1 or above 100000, or a drawable that is
        not a particle emitter, raises ``ValueError``.

        Example:
            scene.play([sparks.animate.burst(80)])
        """
        ...
    def count(self, count: float) -> Anim:
        """Animate how many copies of a ``repeat`` or ``duplicate`` group show.

        Copies appear in order, from the first: copy ``i`` is visible once the
        count passes ``i``, and the fractional part fades the next copy in or
        out, so ``count(24)`` from 0 builds the pattern one copy at a time.
        The count goes from 0 to the copies the group was made with; to grow
        a pattern, create it with every copy and lower its count first with
        ``Drawable.count``. The opacity of each copy is kept. A value out of
        range, or a drawable that is not such a group, raises ``ValueError``.

        Example:
            petals = scene.geometry.repeat(petal, 24, rotate=math.tau / 24).count(0)
            scene.play([petals.animate.count(24).duration(2.0)])
        """
        ...
    def dash_offset(self, offset: float) -> Anim:
        """Animate the dash offset of every stroke to ``offset`` scene units.

        The stroke needs dashes (``StrokeStyle(dashes=...)``). A larger offset
        moves the pattern back toward the start of the path, so animating it
        makes the dashes march. The next animation starts from ``offset``.
        For endless flow use ``Updater.dash_flow``. A non-finite value raises
        ``ValueError``.

        Example:
            border.stroke_style(StrokeStyle(WHITE, 0.04, dashes=[0.2, 0.1]))
            scene.play(border.animate.dash_offset(2.0).duration(2))
        """
        ...
    def trim(self, start: Optional[float] = None, end: Optional[float] = None, offset: Optional[float] = None) -> Anim:
        """Animate the visible window of the drawn path (see ``Drawable.trim``).

        Omitted values keep their current setting. On a 3D line the window
        counts segments, so ``Easing.LINEAR`` moves its end one sample per
        equal step of time. ``offset`` slides the
        window and wraps around the path, so animating it makes a segment
        travel. Values outside ``[0, 1]`` for ``start``/``end`` raise
        ``ValueError``.

        Example:
            scene.play(ring.animate.trim(start=0.0, end=1.0))
        """
        ...
    def reveal(
        self,
        style: Optional[Literal["slide_up", "slide_down", "slide_left", "slide_right", "fade", "scale", "blur", "pop", "bounce", "rotate", "flip", "drop", "scatter", "zoom"]] = None,
        *,
        by: Literal["grapheme", "word", "line", "part"] = "line",
        mask: bool = True,
        stagger: float = 0.06,
        order: Literal["forward", "reverse", "center", "random"] = "forward",
        seed: int = 0,
    ) -> Anim:
        """Reveal a Text unit by unit, ``stagger`` seconds apart.

        ``style`` defaults to ``"slide_up"``: each unit rises one row height
        from behind a vector mask clipped to its row, so it works in SVG
        export too. ``"slide_down"`` falls from above; with ``mask=False``
        slides fade in over a short distance. Horizontal slides cross the
        width of each unit. Other styles ignore mask. Pop overshoots,
        bounce and drop fall from above, flip unfolds vertically in 2D,
        rotate turns a quarter turn, zoom shrinks from 180% and scatter
        uses seeded directions. Order starts at the first, last, middle
        or a seeded random unit. Unknown orders raise ValueError. Units are
        graphemes, words, explicit lines (``text.lines``) or semantic parts.
        ``easing`` replaces the default curve for each unit and the
        duration covers the whole cascade; a stagger that does not fit is
        compressed. Glyphs hold their hidden state until the reveal starts,
        as with ``fade_in``. Seeks are exact.

        A selection has its own ``TextSelectionAnimation.reveal`` with
        the same unit options and a default style of ``"fade"``.
        Non-Text drawables raise ``TypeError``; unknown styles or units raise
        ``ValueError``.

        Example:
            scene.play(title.animate.reveal(by="line", style="slide_up", stagger=0.06))
            scene.play(quote.animate.reveal(by="word", style="blur", stagger=0.04))
        """
        ...
    def conceal(
        self,
        style: Literal["slide_up", "slide_down", "slide_left", "slide_right", "fade", "scale", "blur", "pop", "bounce", "rotate", "flip", "drop", "scatter", "zoom"] = "slide_up",
        *,
        by: Literal["grapheme", "word", "line", "part"] = "line",
        mask: bool = True,
        stagger: float = 0.06,
        order: Literal["forward", "reverse", "center", "random"] = "forward",
        seed: int = 0,
    ) -> Anim:
        """Exit matching ``reveal``: units leave in the chosen order and stay hidden.

        Units leave in the requested order (reading order by default),
        ``stagger`` seconds apart, starting
        from rest. Slides keep the reveal's direction of motion:
        ``"slide_up"`` exits upward out of each row mask and
        ``"slide_down"`` downward, and horizontal slides continue left or
        right. Pop and bounce reverse their easing. Seed fixes the random
        order and scatter directions. Raises the same errors as
        ``reveal``.

        Example:
            scene.play(headline.animate.conceal(by="line", style="slide_up"))
        """
        ...
    def blur_in(
        self,
        sigma: float = 0.3,
        *,
        by: Optional[Literal["grapheme", "word", "line", "part"]] = None,
        stagger: Optional[float] = None,
    ) -> Anim:
        """Fade in from Gaussian blur. Sigma is in scene units.

        Text defaults to graphemes 0.02 seconds apart. Other drawables
        animate as a whole and reject by or stagger with TypeError.
        Negative or non-finite sigma or stagger raises ValueError.
        """
        ...
    def blur_out(
        self,
        sigma: float = 0.3,
        *,
        by: Optional[Literal["grapheme", "word", "line", "part"]] = None,
        stagger: Optional[float] = None,
    ) -> Anim:
        """Fade out into Gaussian blur. Sigma is in scene units.

        Text defaults to graphemes 0.02 seconds apart. Other drawables
        animate as a whole and reject by or stagger with TypeError.
        Negative or non-finite sigma or stagger raises ValueError.
        """
        ...
    def tracking(self, value: float) -> Anim:
        """Animate the extra space between neighboring glyphs to ``value`` scene units.

        Glyphs shift along the text's baseline without a new layout: rows
        grow from their left edge, center or right edge according to the
        text alignment, and ``0`` restores the original spacing. Default
        easing is smooth. It combines with text animations that do not move
        glyphs, such as ``blur_in``; ``scene.play`` rejects two simultaneous
        animations that write the same glyph channel (for example ``tracking``
        with a sliding ``reveal``). Non-Text drawables raise ``TypeError``.

        Example:
            title.tracking(0.4)
            scene.play(title.animate.tracking(0.0).duration(1.2))
        """
        ...
    def path_offset(self, value: float) -> Anim:
        """Move a Text made by ``scene.text.on_path`` along its path to ``value``.

        ``value`` is a fraction of the path's length measured from the
        placement ``align`` gives: on a closed path ``1.0`` is one full turn
        and the text wraps around, on an open one glyphs past an end continue
        straight along its last direction. Every frame is computed from the
        offset, so a seek shows what playback does. Default easing is smooth;
        use ``Easing.LINEAR`` for a steady spin. A Text not made by
        ``on_path`` or a non-finite value raise ``ValueError``; a text
        selection raises ``TypeError``.

        Example:
            ring = scene.text.on_path("GAANIM · MOTION · ", scene.geometry.circle(2.0))
            scene.play([ring.animate.path_offset(1.0).duration(4).easing(Easing.LINEAR)])
        """
        ...
    def path_arc(self, angle: float) -> Anim:
        """Travel this animation's ``move_to``/``shift_by`` along a circular arc.

        The arc turns by ``angle`` radians (positive is counterclockwise)
        between the start and end positions instead of the straight line.
        Without a translation target it raises ``ValueError``.

        Example:
            scene.play(ball.animate.move_to(4, 0).path_arc(math.pi / 3))
        """
        ...
    def fade_transform_to(self, target: Drawable) -> Anim:
        """Cross-fade to a same-scene target at the animation's composed start time."""
        ...
    def replacement_transform_to(self, target: Drawable) -> Anim:
        """Morph to and replace with a same-scene target, preserving absent fill and composed timing.

        The source travels to where the target stands, also from one layout
        to another, and the target takes over when the morph ends.
        """
        ...
    def indicate(self, *, color: Optional[ColorLike] = None, scale_factor: float = 1.2) -> Anim:
        """Swell the drawable by ``scale_factor`` and tint it, then return to rest.

        It grows about its visual center over the first half and shrinks back
        over the second, while its solid fills and strokes turn to ``color``
        and back. Without ``color`` the tint is the theme's ``"accent"``, or
        its ``"foreground"`` for a drawable already painted in the accent. A
        non-positive or non-finite ``scale_factor`` raises ``ValueError``.

        Example:
            scene.play(key.animate.indicate().duration(0.7))
        """
        ...
    def wiggle(self, amplitude: float = 0.1, count: int = 3) -> Anim:
        """Shake the drawable sideways ``count`` times, ``amplitude`` scene units each way.

        It ends where it started. A negative ``amplitude`` or a ``count``
        below 1 raises ``ValueError``.

        Example:
            scene.play(wrong.animate.wiggle(amplitude=0.2).duration(0.6))
        """
        ...
    def duration(self, seconds: float) -> Anim:
        """Return a copy configured to last finite, non-negative ``seconds``."""
        ...
    def easing(self, easing: Easing) -> Anim:
        """Return a copy using a typed timing function; scheduling remains deferred."""
        ...
    def delay(self, seconds: float) -> Anim:
        """Return a copy delayed by finite, non-negative ``seconds``."""
        ...
    def sound(self, path: str, *, volume: float = 1.0, offset: float = 0.0) -> Anim:
        """Return a copy that plays the sound effect ``path`` when the animation starts.

        The sound is anchored to the animation, not to the cursor where it was
        written: it starts at the animation's resolved start, including its
        ``delay`` and its place inside ``sequence``, ``stagger`` or
        ``Composition`` inserts, so moving the animation moves the sound.
        ``offset`` seconds shift it from that start (negative anticipates
        it). The file plays once, whole, with linear gain ``volume``; it does
        not lengthen the play, and it is mixed like ``scene.media.audio`` in
        preview (including seeks) and MP4/WebM exports. A relative path uses
        the assets folder. A second call replaces the sound. An empty path, a
        negative or non-finite ``volume`` or a non-finite ``offset`` raise
        ``ValueError``; a missing file, or a sound that would start before
        0 s, raises ``ValueError`` from ``scene.play`` and nothing is played.

        Example:
            scene.play(title.animate.write().sound("typing.wav", volume=0.6))
        """
        ...
    def keyframes(
        self,
        times: Sequence[float],
        *,
        position: Optional[Sequence[Optional[tuple[float, float] | tuple[float, float, float]]]] = None,
        offset: Optional[Sequence[Optional[tuple[float, float] | tuple[float, float, float]]]] = None,
        rotation: Optional[Sequence[Optional[float]]] = None,
        scale: Optional[Sequence[Optional[float | tuple[float, float] | tuple[float, float, float]]]] = None,
        opacity: Optional[Sequence[Optional[float]]] = None,
        fill: Optional[Sequence[Optional[Paint]]] = None,
        stroke: Optional[Sequence[Optional[Paint]]] = None,
        values: Optional[Sequence[Optional[float]]] = None,
        easing: Optional[Easing | Sequence[Easing]] = None,
        spatial: Literal["linear", "catmull_rom"] = "linear",
    ) -> Anim:
        """Move through several stops in one clip, with an easing per segment.

        ``times`` are fractions of the animation: they start at ``0``, end at
        ``1`` and increase. Each channel gives one value per time; ``None``
        keeps the value the drawable has when the animation starts, so
        ``position=[None, (0, 2), (3, 0)]`` starts from wherever it is.
        ``position`` is ``(x, y)`` or ``(x, y, z)``: the drawable's origin,
        not its visual center as in ``move_to``. They coincide for a shape
        created at the origin, but not for an SVG or text drawn elsewhere.
        ``offset`` takes displacements from where the clip starts instead
        (``offset=[None, (3, 0), None]`` goes 3 to the right and back), and
        excludes ``position``. ``rotation`` an absolute
        angle in radians, ``scale`` a factor or ``(sx, sy[, sz])``,
        ``opacity`` within ``[0, 1]``, ``fill``/``stroke`` paints (a ``None``
        first paint needs the drawable to have one).

        ``easing`` is one ``Easing`` for every segment or one per segment
        (linear by default). With ``spatial="catmull_rom"`` the position
        follows a smooth curve through the stops, like After Effects'
        spatial keyframes. The animation's own easing stays linear, so stops
        land at their times; ``Scene.play(easing=)`` does not change it, but
        ``.easing()`` remaps the whole clip. The duration is 1 s or
        ``.duration()``.

        On ``Parameter.animate`` pass ``values=`` instead of channels.
        Mismatched lengths, times that do not run from 0 to 1, or other
        invalid values raise ``ValueError``. It cannot be combined with
        other targets in one ``Anim`` nor with ``settle``.

        Example:
            ball.animate.keyframes(
                times=[0.0, 0.35, 0.7, 1.0],
                position=[None, (0, 2.5), (2.5, 0), (4, 0)],
                scale=[1.0, 1.0, (1.25, 0.8), 1.0],
                easing=[Easing.ease_out(EasingCurve.QUADRATIC), Easing.ease_in(EasingCurve.QUADRATIC), Easing.SMOOTH],
                spatial="catmull_rom",
            ).duration(1.6)
        """
        ...
    def throw(
        self,
        velocity: float | tuple[float, float],
        *,
        gravity: float = 9.8,
        floor: Optional[float] = None,
        restitution: float = 0.55,
    ) -> Anim:
        """Throw the drawable from where it is, with bounces until it rests.

        ``velocity`` is ``(vx, vy)`` in units per second (a number throws
        horizontally) and ``gravity`` pulls down in units per second squared.
        ``floor`` is the height its lowest point bounces on, measured when
        ``throw`` is called; each bounce keeps ``restitution`` (``[0, 1)``)
        of the speed, and the throw ends when a bounce would rise less than
        a thousandth of a unit. Without ``floor`` it flies until it falls
        back to its starting height, which needs an upward velocity.

        The motion is analytic, so any seek is exact. Unless set, the
        duration is the time the throw takes and ``Scene.play(duration=)``
        does not change it; ``.duration()`` plays the same arc faster or
        slower. Invalid numbers, a start below the floor or a downward
        throw without a floor raise ``ValueError``.

        Example:
            scene.play(ball.animate.throw(velocity=(3, 6), gravity=9.8, floor=-3, restitution=0.55))
        """
        ...
    def inertia(
        self,
        velocity: float | tuple[float, float],
        *,
        friction: float = 3.0,
        snap: Optional[Sequence[float | tuple[float, float]]] = None,
    ) -> Anim:
        """Glide the drawable from where it is, slowing down like a flick.

        ``velocity`` is ``(vx, vy)`` in units per second (a number glides
        horizontally); ``friction`` (per second, positive) sets how fast it
        slows: the speed falls by ``e`` every ``1 / friction`` seconds. It
        would rest ``velocity / friction`` away; with ``snap`` it ends
        instead at the nearest snap point, where a number snaps only ``x``
        and ``(x, y)`` a whole point.

        Unless set, the duration is the time to cover 99.9% of the glide,
        ``ln(1000) / friction`` seconds. Invalid numbers raise
        ``ValueError``.

        Example:
            scene.play(coin.animate.inertia(velocity=4.0, friction=3.0, snap=[-2, 0, 2]))
        """
        ...
    def settle(self, overshoot: float = 0.12, frequency: float = 3.0, decay: float = 6.0) -> Anim:
        """Add an inertial bounce after the last value (follow-through).

        When the motion ends, every animated property overshoots its target
        and swings back as ``v * overshoot * sin(2π * frequency * t) /
        e^(decay * t)``, with ``t`` in seconds after the motion and ``v`` its
        final velocity in units per second (the average velocity when the
        easing ends at rest, as ``smooth`` does, so an eased move still
        bounces). ``overshoot`` is After Effects' ``amp``: seconds of
        bounce per unit of velocity. ``frequency`` is in oscillations per
        second and ``decay`` in 1/s.

        The animation grows until the bounce settles below 0.1% of the
        distance travelled (at most 10 s more) and ends exactly on the
        target, so ``play`` waits for it and later animations start from
        rest. It follows the last cycle of ``repeat``/``loop``. The curve is
        a pure function of time, so any seek is exact. ``overshoot = 0``
        keeps the plain motion; a negative ``overshoot`` or a non-positive
        ``frequency``/``decay`` raises ``ValueError``.

        Example:
            card.animate.move_to(0, 0).duration(0.5).settle(overshoot=0.12, frequency=3.0, decay=6.0)
        """
        ...
    def repeat(self, count: int, *, yoyo: bool = False, delay: float = 0.0) -> Anim:
        """Play this animation ``count`` times; ``duration`` and ``easing`` describe one cycle.

        With ``yoyo=True`` every other cycle plays backwards, so an even
        ``count`` ends where it started and later animations continue from
        there. ``delay`` seconds separate cycles. The total duration is
        ``count * duration + (count - 1) * delay``, which ``play`` and
        ``Composition.schedule`` use. ``count`` outside ``[1, 10000]`` or a
        negative ``delay`` raises ``ValueError``.

        Example:
            badge.animate.scale_to(1.08).duration(0.4).repeat(4, yoyo=True, delay=0.1)
        """
        ...
    def loop(self, mode: Literal["cycle", "pingpong", "offset"] = "cycle", *, until: float, delay: float = 0.0) -> Anim:
        """Repeat for as many whole cycles as fit in ``until`` seconds (at least one).

        ``cycle`` restarts each cycle, ``pingpong`` alternates direction, and
        ``offset`` continues from where the previous cycle ended, so
        ``rotate_by`` or ``shift_by`` keep accumulating. The loop stays finite,
        so seeks and exports are exact. Invalid values raise ``ValueError``.

        Example:
            arrow.animate.shift_by(0.3, 0).duration(0.5).loop("pingpong", until=4.0)
        """
        ...
    def lag_ratio(self, value: float) -> Anim:
        """Configure this animation with lag ratio.

        Example:
            result = animation.lag_ratio(1.0)
        """
        ...
    def stroke_width(self, value: float) -> Anim:
        """Target stroke width in a property animation or configure a draw animation.

        Example:
            result = animation.stroke_width(1.0)
        """
        ...
    def with_pen_tip(self) -> Anim:
        """Draw a pen tip on the end of each stroke while ``write``, ``create`` or ``draw_border_then_fill`` traces it.

        The tip is a dot in the stroke's color (in the fill's color for a
        shape drawn without a stroke) that rides the drawing end and is gone
        when the stroke is complete. A path with tips of its own (``tip(...)``)
        keeps them instead; other animations ignore it.

        Example:
            scene.play(path.animate.write().with_pen_tip().duration(1.4))
        """
        ...
    def pivot(self, x: float, y: float) -> Anim:
        """Turn the chained 2D ``rotate_by`` about the scene point ``(x, y)``.

        Call it after ``rotate_by``; the drawable's own pivot is unchanged
        for later animations. Animations without a 2D rotation ignore it.

        Example:
            scene.play([arm.animate.rotate_by(math.pi / 2).pivot(0, 0)])
        """
        ...
    def about_point(self, x: float, y: float) -> Anim:
        """Alias of ``pivot``: turn the chained ``rotate_by`` about ``(x, y)``.

        Example:
            scene.play([arm.animate.rotate_by(math.pi / 2).about_point(0, 0)])
        """
        ...

class ScheduleEntry:
    """One immutable leaf in a locally resolved composition schedule."""
    @property
    def path(self) -> tuple[int, ...]: ...
    @property
    def kind(self) -> Literal["animation", "audio", "video", "lottie"]: ...
    @property
    def start(self) -> float: ...
    @property
    def duration(self) -> Optional[float]: ...
    @property
    def end(self) -> Optional[float]: ...

class Schedule:
    """Read-only timing inspection that neither schedules nor consumes leaves."""
    @property
    def span(self) -> float: ...
    @property
    def entries(self) -> tuple[ScheduleEntry, ...]: ...
    @property
    def labels(self) -> dict[str, float]:
        """Resolved ``label`` instants as ``{name: seconds}``, in time order.

        Times are local to the composition, like ``ScheduleEntry.start``, and
        include nested and inserted labels shifted to their final position.
        A repeated composition reports the first repetition.
        """
        ...

class Composition:
    """Pure, immutable tree of animations and timeline-synchronized media."""
    def delay(self, seconds: float) -> Composition:
        """Return a copy whose complete subtree starts after ``seconds``."""
        ...
    def defaults(self, *, duration: Optional[float] = None, easing: Optional[Easing] = None) -> Composition:
        """Fill duration and easing only on descendant animations without overrides."""
        ...
    def stretch(self, seconds: float) -> Composition:
        """Rescale an animation-only subtree to an exact finite span; media are rejected."""
        ...
    def speed_ramp(self, speeds: float | Mapping[float, float]) -> Composition:
        """Change the playback speed through the composition (a speed ramp).

        ``speeds`` maps fractions of the composition (``0`` to ``1``) to
        speeds, joined linearly: ``1`` is normal speed, ``0.15`` a strong
        slow motion, ``2`` double speed. Before the first key and after the
        last the speed holds; a single number is a constant speed. The span
        becomes the time the ramp takes; children keep their order and
        overlaps, and each clip's motion follows the ramp exactly, so seeks
        match playback. Ramps nest and combine with ``stretch``, applied
        after the ramp. Keys outside ``[0, 1]``, repeated keys, speeds
        ``<= 0`` or media raise ``ValueError``.

        Example:
            scene.play(sequence(a, b, c).speed_ramp({0.0: 1.0, 0.4: 0.15, 0.6: 0.15, 1.0: 1.0}))
        """
        ...
    def time_remap(self, easing: Easing) -> Composition:
        """Run the composition's time through ``easing``.

        At a fraction ``p`` of its span the composition shows what was
        authored at ``easing(p)``: ``Easing.ease_in_out(...)`` starts and
        ends slowly. The span keeps its length. The easing must go from 0 to
        1 without going back, so Back, Elastic and springs raise
        ``ValueError``, as do media.

        Example:
            scene.play(parallel(a, b).time_remap(Easing.ease_in_out(EasingCurve.CUBIC)))
        """
        ...
    def repeat(self, count: int, *, delay: float = 0.0) -> Composition:
        """Play the whole animation-only subtree ``count`` times, ``delay`` seconds apart.

        Each repetition starts from the state the previous one left, so
        relative animations accumulate. Media, ``count < 1`` or a negative
        ``delay`` raise ``ValueError``.

        Example:
            scene.play(parallel(a.animate.rotate_by(TAU), b.animate.shift_by(1, 0)).repeat(2))
        """
        ...
    def schedule(self, *, duration: Optional[float] = None) -> Schedule:
        """Resolve local offsets using the supplied outer defaults without scheduling."""
        ...
    def insert(self, item: Playable, at: str | float) -> Composition:
        """Return a copy that also plays ``item`` at the local position ``at``.

        ``at`` follows GSAP's position parameter and is resolved when the
        composition is scheduled or played:

        - ``"name"``, ``"name+0.15"``, ``"name-0.2"`` (or ``"name+=0.15"``):
          a ``label`` of this composition, including nested and earlier
          inserted labels, plus an offset. An exact label name always wins,
          so ``"part-2"`` finds a label called ``"part-2"``.
        - ``"<"`` / ``">"`` (optionally ``"<+0.1"``, ``">-0.2"``): the start /
          end of the previous item, which is the most recent non-label
          insert, or the last child before any insert.
        - ``"+=0.3"`` / ``"-=0.3"``: relative to the current end of the
          composition, including earlier inserts.
        - A number: absolute local seconds.

        Inserts are placed after the children and before ``stretch``,
        ``repeat`` and ``delay``, which then apply to them as well. A
        malformed position raises ``ValueError`` immediately; an unknown
        label or a position that resolves before 0 raises ``ValueError``
        from ``schedule``/``scene.play`` with the defined labels listed.

        Example:
            intro = sequence(
                title.animate.write().duration(0.8),
                label("hit"),
                subtitle.animate.fade_in().duration(0.4),
            ).insert(logo.animate.grow_from_center(), at="hit+0.15") \\
             .insert(glow.animate.flash(), at="<")
        """
        ...

def label(name: str) -> Composition:
    """A zero-duration named instant for ``sequence``, ``parallel`` or ``stagger``.

    In a ``sequence`` a label takes no step and no ``gap``: it marks where
    the next step starts, or where the previous step ends when it is last.
    Reference it from ``Composition.insert(..., at="name+0.1")``; the
    resolved times are listed by ``Composition.schedule().labels``. Names
    are trimmed and must be unique within one composition tree; empty
    names, numbers and names starting with ``<``, ``>``, ``+``, ``-`` or
    ``=`` raise ``ValueError``.
    """
    ...

# Typing-only in this native stub; import it at runtime with ``from gaanim import Playable``.
Playable: TypeAlias = Anim | Audio | Video | VideoSegment | Lottie | Composition

def parallel(*items: Playable) -> Composition:
    """Compose one or more items at the same local origin."""
    ...

def sequence(*items: Playable, gap: float = 0.0) -> Composition:
    """Compose items consecutively; a bounded negative gap creates overlap."""
    ...

StaggerOrigin: TypeAlias = Literal["start", "end", "center", "edges", "random"] | tuple[float, float]

def stagger(
    *items: Playable,
    each: float = 0.1,
    total: Optional[float] = None,
    origin: Optional[StaggerOrigin] = None,
    grid: Optional[Literal["auto"] | tuple[int, int]] = None,
    easing: Optional[Easing] = None,
    seed: int = 0,
) -> Composition:
    """Offset items by ``index * each`` seconds, or by distance from ``origin``.

    Without ``origin`` or ``grid`` items keep their list order: ``total``
    fixes the whole spread and ``easing`` shapes it, still by index. With
    ``origin`` or ``grid`` the delay of each item grows with its distance from
    ``origin`` (``"start"`` when only ``grid`` is given): the first item (``"start"``), the
    last (``"end"``), the center of the items (``"center"``), the outer edges
    moving inward (``"edges"``), a seeded random order (``"random"``), or an
    ``(x, y)`` scene point. Distances use the items' declared positions
    (``grid="auto"``, the default) or cells of an explicit
    ``grid=(rows, columns)``. ``each`` is the delay per spacing step and
    ``total`` instead fixes the whole spread; ``easing`` shapes it. Items
    whose position depends on a layout fall back to their index.

    Example:
        scene.play(stagger(*[d.animate.grow_from_center() for d in dots], each=0.03, origin="center"))
    """
    ...

def magic_move(
    before: Drawable,
    after: Drawable,
    *,
    key: Literal["name", "id"] | Callable[[Drawable], object] = "name",
    unmatched: Literal["fade", "cut"] = "fade",
    duration: Optional[float] = None,
) -> Anim:
    """Animate ``before`` into ``after``, morphing the members that share a key.

    Members of both drawables with the same key interpolate position, size,
    color and shape; a pair of groups also morphs their parts, like
    ``transform_matching``. Keys come from ``key``: ``"name"`` (the default)
    uses ``Drawable.named`` names, falling back to the SVG ``id`` of imported
    parts; ``"id"`` uses only SVG ``id`` attributes; a callable receives each
    candidate as a ``Drawable`` and returns its key, or ``None`` to look inside
    it (other return values are converted with ``str()``). Candidates are
    searched depth-first under each drawable, and a keyed member moves as a
    whole. Keys are read when ``magic_move`` is called and repeated keys pair
    in declaration order. With ``unmatched="fade"`` the other members fade out
    and in during the move; with ``"cut"`` they disappear at its start and
    appear at its end. ``after`` stays hidden until the move and takes over
    at its end, so later animations continue from it. Returns an ``Anim`` to
    pass to ``scene.play``; chain ``.duration()`` or an easing as usual.
    Without ``duration`` it lasts a second, or the ``duration`` given to
    ``scene.play``.
    Raises ``ValueError`` for drawables of different scenes, the same
    drawable twice, a non-positive duration, or an unknown ``key`` or
    ``unmatched``; an exception raised by a key callable propagates.

    Example:
        scene.play([magic_move(before, after, key="name", unmatched="fade").duration(0.8)])
    """
    ...

def distribute(
    items: Sequence[Drawable],
    low: float,
    high: float,
    *,
    origin: Optional[StaggerOrigin] = None,
    grid: Optional[Literal["auto"] | tuple[int, int]] = None,
    easing: Optional[Easing] = None,
    seed: int = 0,
) -> list[float]:
    """Spread values from ``low`` to ``high`` over ``items`` by distance from ``origin``.

    Uses the same ordering as ``stagger`` (list order without ``origin`` or
    ``grid``) and returns one value per item, so
    it distributes sizes, colors or opacities instead of start times.

    Example:
        for dot, size in zip(dots, distribute(dots, 0.4, 1.4, origin="edges")):
            dot.scale_by(size)
    """
    ...

class Audio:
    """A validated audio declaration activated explicitly by ``Scene.play``.

    Audio declarations are bound to their creating scene. A finite ``duration``
    contributes to the enclosing play duration; an open-ended declaration, or
    one trimmed with ``end``, starts as background audio without extending the
    timeline.

    Its data animates the scene: ``level``, ``band`` and ``pulse`` return a
    ``Computed`` of the time, from 0 to 1, that every ``ScalarSource`` accepts
    (``scale_to``, ``opacity``, ``move_to``, the camera, shader uniforms,
    ``computed``, readouts), as do ``Updater.rotate``/``wiggle`` and
    ``Falloff.source`` for colors. The file is analyzed once (WAV natively,
    other formats with FFmpeg) and each signal looks the analysis up where the
    clip plays, following its start, so seeks and exports read what playback
    reads. Before the clip plays and after it ends, signals read 0.

    Example:
        music = scene.media.audio("track.mp3")
        bass = music.band(20, 150, smoothing=0.6)
        logo.scale_to(computed(lambda b: 1 + 0.3 * b, inputs=[bass]))
        scene.play(music)
        scene.wait(music.duration)
    """
    def level(self, *, smoothing: float = 0.0, range_db: Optional[float] = None) -> Computed:
        """Loudness where the clip plays, 0 in silence and 1 at its loud end.

        ``smoothing`` in ``[0, 1)`` keeps that share of the previous frame, so
        values near 1 move slowly; outside that range raises ``ValueError``.
        The loud end is the file's 99th percentile, so in a mastered track
        the loud passages all sit near 1. ``range_db`` measures in decibels
        instead, as the ear does: 0 at ``range_db`` dB below the loud end, 1
        at it, so ``range_db=24`` tells a drop from a quieter verse. It must
        be in ``(0, 120]`` or raises ``ValueError``.
        """
        ...
    def band(self, low: float, high: float, *, smoothing: float = 0.0) -> Computed:
        """Amplitude of the frequencies from ``low`` to ``high`` Hz, 0 to 1.

        ``band(20, 150)`` follows the bass, ``band(2000, 8000)`` the hi-hats
        and sibilants. Each band is 1 at its own loud end of the file. A band
        with ``low >= high``, negative, or above the analyzed range (11 kHz)
        raises ``ValueError``.
        """
        ...
    def pulse(
        self, decay: float = 0.15, *, low: Optional[float] = None, high: Optional[float] = None,
        threshold: Optional[float] = None, min_gap: float = 0.08,
    ) -> Computed:
        """1 at each onset (a hit, a note, a syllable), fading out over ``decay`` seconds.

        The easiest way to make something react on the beat:
        ``scale_to(computed(lambda p: 1 + 0.2 * p, inputs=[music.pulse()]))``.
        With ``low`` and ``high`` only the onsets between those frequencies
        count, so ``pulse(low=40, high=120)`` follows the kick drum and not
        the hi-hats. ``threshold`` and ``min_gap`` select the same hits as
        ``beats``. Invalid detection settings or a non-positive or non-finite
        ``decay`` raise ``ValueError``.
        """
        ...
    def beats(
        self, *, low: Optional[float] = None, high: Optional[float] = None,
        threshold: Optional[float] = None, min_gap: float = 0.08,
    ) -> list[float]:
        """Seconds from the clip's start at which a sound starts, in order.

        These are onsets (hits, notes, syllables), not a tempo grid; add
        ``music.start`` once the clip has played to get timeline seconds.
        With ``low`` and ``high``, only the onsets in that band (Hz).
        ``threshold`` is the minimum fraction of the strongest rise in the
        file (default 0.3 in a band, 0.1 for full-spectrum flux). Peaks must
        still stand out locally. ``min_gap`` skips hits within this many
        source seconds of the last accepted hit. An incomplete or invalid
        band, threshold outside [0, 1], negative gap or non-finite value
        raises ``ValueError``. For a regular beat pattern use ``grid``.
        """
        ...
    def grid(
        self, *, bpm: Optional[float] = None, offset: Optional[float] = None, beats_per_bar: int = 4,
    ) -> AudioGrid:
        """Build a steady grid for this clip, without changing the scene tempo.

        Without ``bpm``, use ``tempo()`` and treat its first beat as bar zero.
        An explicit BPM starts at zero seconds. In either case ``offset``
        sets the first bar's start in clip seconds. Supply it to align a
        pickup or skip an intro. Invalid BPM (outside (0, 400]), negative
        offset, non-finite values or a bar outside 1-64 beats raise ``ValueError``.

        Example:
            grid = music.grid(bpm=120, offset=2)
            kick.opacity(grid.pulse(steps=[0, 2]))
            hat.opacity(grid.pulse(2, steps=[1, 3, 5, 7], decay=0.06))
        """
        ...
    def tempo(self, *, min_bpm: float = 60.0, max_bpm: float = 200.0) -> AudioTempo:
        """Estimate the clip's steady tempo between ``min_bpm`` and ``max_bpm``.

        The period is where the onsets repeat best, weighing the low hits
        (kick and bass, 40-150 Hz), and the phase puts the beats on those
        hits. ``offset`` is the first beat in seconds from the clip's start,
        so ``scene.tempo(t.bpm, offset=music.start + t.offset)`` lines
        ``wait_until(bar=...)`` up with the music. Both follow the clip's
        ``speed`` and ``offset``. It suits music with a steady pulse; check
        ``confidence`` (below about 0.3 there is no clear beat), which
        measures how strongly the onsets repeat on the beat grid at one, two
        or four beats, so a half-time kick still counts. A range that does
        not contain the music's tempo returns the best peak inside it with a
        low confidence, never one of its ends. A range
        outside ``0 < min_bpm < max_bpm <= 400`` raises ``ValueError``.

        Example:
            scene.play(music)
            beat = music.tempo()
            scene.tempo(beat.bpm, offset=music.start + beat.offset)
            scene.wait_until(bar=16)
        """
        ...
    def analysis(self) -> AudioData:
        """The analysis of the clip's file as plain numbers, for placing cuts by hand.

        Times are seconds of the file, before the clip's ``offset`` and
        ``speed``. Reading it never changes the scene.

        Example:
            data = music.analysis()
            loud = [t for t, v in zip(data.times, data.band(40, 120)) if v > 0.9]
        """
        ...
    @property
    def start(self) -> Optional[float]:
        """Timeline second where the clip last started playing, or ``None`` before it plays."""
        ...
    def spectrum(
        self,
        bands: int = 32,
        *,
        low: float = 40.0,
        high: Optional[float] = None,
        smoothing: float = 0.0,
        normalize: Literal["band", "global"] = "band",
    ) -> list[Computed]:
        """One signal per frequency band, lowest first, each from 0 to 1.

        The ``bands`` (1-256) split ``low``-``high`` Hz on a logarithmic
        scale, as the ear hears pitch; ``high`` defaults to the analysis's
        top frequency (about 11 kHz). With ``normalize="band"`` each band is
        measured against its own loud end, like ``band``, so quiet treble
        still moves; with ``"global"`` every band is measured against the
        loudest one, so the bars keep the real shape of the spectrum (tall
        bass, low treble). Any other ``normalize`` raises ``ValueError``. They are
        ordinary signals: pass them to ``scene.viz.equalizer``, to
        ``computed``, or as shader uniforms. An invalid range raises
        ``ValueError``.

        Example:
            bars = scene.viz.equalizer(music.spectrum(24, smoothing=0.3))
        """
        ...
    def waveform(
        self,
        points: int = 64,
        *,
        span: float = 2.0,
        low: Optional[float] = None,
        high: Optional[float] = None,
        smoothing: float = 0.0,
    ) -> list[Computed]:
        """The loudness over the last ``span`` seconds at ``points`` instants, oldest first.

        Point ``i`` reads the clip ``span * (1 - i / (points - 1))`` seconds
        ago, so the values scroll toward the first point as the clip plays,
        like a recorder's trace. With ``low`` and ``high`` it follows that
        band instead of the whole loudness. ``points`` is 2-512 and ``span``
        positive; otherwise ``ValueError``.

        Example:
            trace = scene.viz.equalizer(music.waveform(96, span=3), shape="line", layout="mirror")
        """
        ...
    def samples(self, points: int = 256, *, span: float = 0.05) -> list[Computed]:
        """The sound wave itself over the last ``span`` seconds, oldest first, from -1 to 1.

        Unlike ``waveform``, which follows the loudness (0 to 1), these are
        the signed samples against the file's peak: an oscilloscope. Point
        ``i`` reads the clip ``span * (1 - i / (points - 1))`` seconds ago.
        A short ``span`` (a few hundredths of a second) shows the shape of
        the notes. ``points`` is 2-1024 and ``span`` positive; otherwise
        ``ValueError``.

        Example:
            wave = music.samples(200, span=0.03)
            scope = scene.geometry.polyline([(-6 + 12 * i / 199, computed(lambda v: 1.5 * v, inputs=[s])) for i, s in enumerate(wave)])
        """
        ...
    @property
    def duration(self) -> float:
        """Seconds the clip plays: its ``duration``, or the whole file.

        ``scene.play(music)`` without ``duration`` does not lengthen the play;
        follow it with ``scene.wait(music.duration)`` to keep the scene
        running while the track sounds.
        """
        ...

class AudioGrid:
    """A repeating pattern tied to each play of one clip, including silent passages."""
    @property
    def bpm(self) -> float:
        """Estimated or supplied beats per minute."""
        ...
    @property
    def offset(self) -> float:
        """Clip second at which the first bar begins."""
        ...
    @property
    def beats_per_bar(self) -> int:
        """Number of beats before the pattern repeats."""
        ...
    @property
    def confidence(self) -> Optional[float]:
        """Strength of the estimated beat from 0 to 1, or None for a supplied BPM."""
        ...
    def times(self, subdivision: int = 1, *, steps: Optional[Sequence[int]] = None) -> list[float]:
        """Clip seconds of selected steps in order, excluding the clip end.

        Each beat has ``subdivision`` equal parts (2 for eighths, 3 for
        triplets, 4 for sixteenths with a quarter-note beat). ``steps``
        selects zero-based positions within each bar. None selects all,
        duplicates count once, [] selects none. A subdivision outside
        1-64 or a step outside [0, beats_per_bar * subdivision) raises
        ``ValueError``. Add ``music.start`` after play for scene seconds.
        """
        ...
    def pulse(
        self, subdivision: int = 1, *, steps: Optional[Sequence[int]] = None, decay: float = 0.15,
    ) -> Computed:
        """Jump to 1 at each selected time and decay exponentially toward 0.

        Uses the same pattern and validation as ``times``. The time constant
        ``decay`` in seconds must be finite and positive or raises ``ValueError``.
        Zero outside playback and until the first selected step.
        """
        ...
    def phase(self) -> Computed:
        """Fraction of the bar elapsed in [0, 1), restarting at each bar.

        Zero before the first bar and outside playback. Use as a playhead.
        For overlapping plays, grid signals return the largest active value.
        """
        ...

class AudioTempo:
    """A steady tempo estimated by ``Audio.tempo``."""
    @property
    def bpm(self) -> float:
        """Beats per minute, following the clip's speed."""
        ...
    @property
    def offset(self) -> float:
        """Seconds from the clip's start to its first beat, less than one beat."""
        ...
    @property
    def confidence(self) -> float:
        """How strongly the onsets repeat on the beat grid (at one, two or four beats), 0 to 1; below about 0.3 there is no steady beat."""
        ...

class AudioData:
    """The analysis of an audio file as plain numbers, from ``Audio.analysis``.

    Frames are about 23 ms apart (``frame_rate`` per second); ``times`` gives
    each frame's second of the file. Lists are plain Python lists, ready for
    numpy if you use it.
    """
    @property
    def frame_rate(self) -> float:
        """Analysis frames per second of the file."""
        ...
    @property
    def duration(self) -> float:
        """Seconds of audio in the file."""
        ...
    @property
    def times(self) -> list[float]:
        """The file second of every frame."""
        ...
    @property
    def level(self) -> list[float]:
        """Loudness of every frame, 0 to 1 like ``Audio.level``."""
        ...
    @property
    def level_db(self) -> list[float]:
        """Loudness of every frame in decibels below the loud end of the file (the 99th percentile): 0 there, negative below, -120 in silence."""
        ...
    @property
    def frequencies(self) -> list[float]:
        """Center frequency, in Hz, of each of the 96 log-spaced spectrum bins."""
        ...
    @property
    def spectrum(self) -> list[list[float]]:
        """One row per frame with the amplitude of every bin, 0 to 1 against the loud end of the file."""
        ...
    def onsets(
        self, *, low: Optional[float] = None, high: Optional[float] = None,
        threshold: Optional[float] = None, min_gap: float = 0.08,
    ) -> list[float]:
        """File seconds of hits, with the same filters and validation as ``Audio.beats``."""
        ...
    def band(self, low: float, high: float) -> list[float]:
        """The amplitude between ``low`` and ``high`` Hz in every frame, 0 to 1 like ``Audio.band``; an invalid band raises ``ValueError``."""
        ...

class Voiceover:
    """A voiceover block created by ``Scene.voiceover``.

    Markers are named instants of the take. A marker resolves, in order, from
    the times tapped while recording, then the Whisper transcript (the marker
    name must be the spoken word or phrase; case, accents and punctuation are
    ignored), then its proportional position in the block's text. Markers are
    searched after the previous one, so a repeated word matches its next
    occurrence; asking again for the same name returns the same time. A
    marker found nowhere warns and does not wait.
    """
    def __enter__(self) -> Voiceover: ...
    def __exit__(self, exc_type: object, exc: object, traceback: object) -> bool:
        """Wait for the rest of the take unless the block raised."""
        ...
    def wait_until(self, marker: str) -> None:
        """Advance the scene cursor to ``marker``.

        A marker already behind the cursor, or not found, does not wait.

        Raises:
            ValueError: If the block has finished.
        """
        ...
    def until(self, marker: str) -> float:
        """Seconds from the scene cursor to ``marker``, never negative.

        Use it as an animation duration that ends exactly on the marker.

        Example:
            scene.play([arrow.animate.move_to(2, 0)], duration=vo.until("pendiente"))
        """
        ...
    def finish(self) -> None:
        """Wait for the rest of the take and close the block; idempotent."""
        ...
    @property
    def key(self) -> str:
        """Take name, the file stem inside ``narration/``."""
        ...
    @property
    def text(self) -> Optional[str]:
        """Script of the block: ``text``, else the ``## <key>`` section of the
        narration script, else the segment notes; ``None`` without any."""
        ...
    @property
    def start(self) -> float:
        """Absolute timeline second where the take starts."""
        ...
    @property
    def duration(self) -> float:
        """Take length in seconds, measured or estimated from the text."""
        ...
    @property
    def end(self) -> float:
        """Absolute timeline second where the take ends."""
        ...
    @property
    def remaining(self) -> float:
        """Seconds from the scene cursor to the end of the take."""
        ...
    @property
    def recorded(self) -> bool:
        """Whether an audio file backs the take; ``False`` means estimated."""
        ...

class Falloff:
    """A value per instance, computed from its index, its distance to a target or noise.

    Connect it to a channel with ``Drawable.drive``: one call moves, scales,
    tints or fades every member of a group, and the value follows the scene as
    it plays. It is evaluated natively per member and frame without calling
    Python, and it is a pure function of the timeline time, so seeks and
    exports agree with playback. Falloffs combine with ``+``, ``-`` and ``*``
    (with numbers or other falloffs), ``maximum`` and ``minimum``.

    Example:
        cursor = scene.geometry.circle(0.1).move_to(-6, 0)
        near = Falloff.distance(cursor, radius=2.0, falloff="smooth")
        grid.drive("scale", near.remap(1.0, 1.8))
        grid.drive("fill", near.gradient(BLUE, GOLD))
        scene.play(cursor.animate.move_to(6, 0).duration(3))
    """
    @staticmethod
    def constant(value: float) -> Falloff:
        """The same value for every instance; a non-finite value raises ``ValueError``."""
        ...
    @staticmethod
    def index(*, easing: Optional[Easing] = None, reverse: bool = False) -> Falloff:
        """The instance's place in its group: 0 for the first member, 1 for the last.

        A group of one gives 0. ``easing`` shapes the ramp and ``reverse``
        counts from the last member.

        Example:
            grid.drive("opacity", Falloff.index(easing=Easing.SMOOTH).remap(0.2, 1.0))
        """
        ...
    @staticmethod
    def distance(target: Drawable | tuple[float, float], *, radius: float = 2.0, falloff: Literal["linear", "smooth", "sharp", "round"] = "smooth") -> Falloff:
        """1 at ``target``, 0 at ``radius`` scene units and beyond.

        ``target`` is a drawable, followed wherever its animations move it, or
        an ``(x, y)`` point. ``falloff`` shapes the drop: ``"linear"``,
        ``"smooth"`` (smoothstep), ``"sharp"`` (concentrated near the target)
        or ``"round"`` (reaching far). A non-positive ``radius`` or another
        ``falloff`` raises ``ValueError``; a target of another type raises
        ``TypeError``, and ``drive`` raises ``ValueError`` for a target of
        another scene.
        """
        ...
    @staticmethod
    def linear(start: Drawable | tuple[float, float], end: Drawable | tuple[float, float], *, falloff: Literal["linear", "smooth", "sharp", "round"] = "linear") -> Falloff:
        """0 at ``start``, 1 at ``end`` and in between along the line joining them.

        Instances before ``start`` get 0 and beyond ``end`` get 1, so it sweeps
        a wave across a group when one end moves.
        """
        ...
    @staticmethod
    def noise(*, frequency: float = 0.5, scale: float = 0.5, octaves: int = 1, seed: int = 0) -> Falloff:
        """Seeded simplex noise in ``[0, 1]`` over each instance's position and the time.

        ``scale`` is noise cycles per scene unit (neighbors get similar
        values), ``frequency`` how fast the field drifts and ``octaves`` (1 to
        8) adds finer detail. The same seed gives the same field; ``octaves``
        outside 1 to 8 raises ``ValueError``.

        Example:
            grid.drive("rotation", Falloff.noise(frequency=0.4, seed=2).remap(-0.3, 0.3))
        """
        ...
    @staticmethod
    def source(value: Computed) -> Falloff:
        """The value of a ``Computed`` of the time alone, the same for every instance.

        Brings audio signals, ``scene.noise`` and ``scene.time`` to
        ``drive``, which is how colors follow them. A ``Computed`` that reads
        a ``Parameter`` raises ``ValueError``.

        Example:
            bass = music.band(20, 150, smoothing=0.5)
            dots.drive("fill", Falloff.source(bass).gradient(BLUE, GOLD))
        """
        ...
    def remap(self, low: float, high: float) -> Falloff:
        """Map ``[0, 1]`` to ``[low, high]``: 0 becomes ``low`` and 1 becomes ``high``."""
        ...
    def invert(self) -> Falloff:
        """``1 - value``: near becomes far and far becomes near."""
        ...
    def maximum(self, other: Falloff | float) -> Falloff:
        """The larger of this falloff and ``other``; another type raises ``TypeError``."""
        ...
    def minimum(self, other: Falloff | float) -> Falloff:
        """The smaller of this falloff and ``other``; another type raises ``TypeError``."""
        ...
    def gradient(self, *colors: ColorLike) -> FalloffColor:
        """Turn the value into a color: 0 is the first color and 1 the last.

        Colors are evenly spaced and blended in between. Fewer than two colors
        raise ``ValueError``. Pass the result to ``drive("fill", ...)``.
        """
        ...
    def __add__(self, other: Falloff | float) -> Falloff: ...
    def __radd__(self, other: Falloff | float) -> Falloff: ...
    def __sub__(self, other: Falloff | float) -> Falloff: ...
    def __rsub__(self, other: Falloff | float) -> Falloff: ...
    def __mul__(self, other: Falloff | float) -> Falloff: ...
    def __rmul__(self, other: Falloff | float) -> Falloff: ...

class FalloffColor:
    """A falloff turned into colors by ``Falloff.gradient``; pass it to ``drive("fill", ...)``."""

class Updater:
    """Preset updater — attach to a DrawableHandle via add_updater()."""
    @staticmethod
    def orbit(cx: float, cy: float, radius: float, speed: float) -> Updater:
        """Create an updater that will orbit the drawable each frame.

        Example:
            result = Updater.orbit(1.0, 1.0, 1.0, 1.0)
        """
        ...
    @staticmethod
    def advance_x(speed: float) -> Updater:
        """Create an updater that will advance x the drawable each frame.

        Example:
            result = Updater.advance_x(1.0)
        """
        ...
    @staticmethod
    def bob(amplitude: float, frequency: float) -> Updater:
        """Create an updater that will bob the drawable each frame.

        Example:
            result = Updater.bob(1.0, 1.0)
        """
        ...
    @staticmethod
    def rotate(speed: float | Parameter | Computed) -> Updater:
        """Turn the drawable about z at ``speed`` radians per second.

        A ``Parameter`` speed can be animated to speed the turn up or slow it
        down without jumps: the angle is its integral from when the updater is
        added, so seeks and exports land on the same angle as playback, and
        ``remove_updater()`` keeps the angle reached. A parameter driven by
        ``drive_from_samples`` or ``add_updater_fn`` uses each frame's value.
        A ``Computed`` of the time alone, such as an audio signal, turns at
        its value, integrated from timeline second 0 at a fixed step; a
        ``Computed`` that reads a ``Parameter`` raises ``ValueError``.

        Example:
            speed = scene.viz.parameter(0.5)
            circle.add_updater(Updater.rotate(speed))
            scene.play([speed.animate.set(6.0).duration(2)])
        """
        ...
    @staticmethod
    def wiggle(
        *,
        position: float | Parameter | Computed = 0.08,
        rotation: float | Parameter | Computed = 0.0,
        scale: float | Parameter | Computed = 0.0,
        frequency: float | Parameter | Computed = 2.0,
        octaves: int = 2,
        seed: int = 0,
        hold: bool = False,
    ) -> Updater:
        """Layer organic, seeded jitter over the drawable's own animation.

        ``position`` (scene units), ``rotation`` (radians) and ``scale``
        (fraction) are the noise amplitudes; ``frequency`` sets how fast the
        jitter changes and ``octaves`` (1 to 8) adds finer detail. The offset
        starts at zero, is a pure function of timeline time, and adds to
        ``animate.move_to`` and other clips instead of replacing them.
        ``remove_updater()`` ends it. The amplitudes and ``frequency`` accept a
        ``Parameter``: animating an amplitude to 0 calms the jitter instead of
        cutting it, and a changing frequency changes the pace without jumps.
        They also accept a ``Computed`` of the time alone, such as
        ``music.level()``, to shake with the sound. With ``hold=True`` the
        offset keeps each value and jumps to an unrelated one ``frequency``
        times a second, as a stop-motion cutout trembles, instead of drifting;
        the first period keeps the drawable in place. Invalid values raise
        ``ValueError``.

        Example:
            logo.add_updater(Updater.wiggle(position=0.08, rotation=0.03, frequency=2.0, seed=1))
            sticker.add_updater(Updater.wiggle(position=0.03, rotation=0.02, frequency=8, hold=True))
            shake = scene.viz.parameter(0.15)
            logo.add_updater(Updater.wiggle(position=shake))
            scene.play([shake.animate.set(0).duration(1.5)])
        """
        ...
    @staticmethod
    def oscillate(
        channel: Literal["x", "y", "rotation", "scale", "opacity"],
        *,
        waveform: Literal["sine", "square", "triangle", "saw"] = "sine",
        frequency: float = 1.0,
        low: float = 0.0,
        high: float = 1.0,
        phase: float = 0.0,
    ) -> Updater:
        """Layer a periodic value between ``low`` and ``high`` on one channel.

        ``x``, ``y`` and ``rotation`` values are added to the animated value;
        ``scale`` and ``opacity`` values multiply it (opacity factors must lie
        in ``[0, 1]``). Every waveform starts at ``low``; ``phase`` shifts it
        in cycles. Like ``wiggle`` it is a pure function of timeline time and
        combines with animations. Invalid values raise ``ValueError``.

        Example:
            light.add_updater(Updater.oscillate("opacity", waveform="triangle", frequency=0.5, low=0.4, high=1.0))
        """
        ...
    @staticmethod
    def pulse(min_scale: float, max_scale: float, frequency: float) -> Updater:
        """Create an updater that will pulse the drawable each frame.

        Example:
            result = Updater.pulse(1.0, 1.0, 1.0)
        """
        ...
    @staticmethod
    def dash_flow(speed: float = 0.5) -> Updater:
        """Make the dashes of every stroke flow along their path ("marching ants").

        The pattern travels ``speed`` scene units per second in the direction
        of the path (a negative speed reverses it), on top of the authored
        ``dash_offset``. The shift is a function of timeline time, so seeks
        and exports match playback. ``remove_updater()`` stops it where it is.
        The stroke needs dashes (``StrokeStyle(dashes=...)``). A non-finite
        speed raises ``ValueError``.

        Example:
            pipe.stroke_style(StrokeStyle(CYAN, 0.05, dashes=[0.2, 0.15]))
            pipe.add_updater(Updater.dash_flow(speed=0.8))
        """
        ...

class Annotations:
    """Hand-drawn notations around a drawable or text selection; see ``Drawable.annotate``.

    Every method returns a new stroked Drawable drawn in the style of
    rough-notation: lines wobble and bow as if drawn by hand, and the shape
    is drawn ``passes`` times over itself with fresh randomness. The mark
    follows the target's bounds every frame, keeps its scribble while the
    target moves, and stays hidden until a ``play`` includes it, so
    ``mark.animate.create()`` draws it on, one pass after another; fade or
    restyle it like any other drawable, but move it by moving its target.
    The same ``seed`` always draws the same scribble.

    Common arguments: ``color`` and ``width`` style the stroke (without a
    color the theme's stroke applies, and a ``width`` needs a ``color``);
    ``roughness`` scales the wobble (``0`` draws clean geometry, ``1`` the
    rough-notation look); ``passes`` is 1 to 8. A negative or non-finite
    ``roughness`` or ``padding``, a ``passes`` outside 1 to 8 or a
    non-positive ``width`` raise ``ValueError``.
    """
    def underline(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Underline the target with a hand-drawn line.

        ``padding`` grows the target's bounds first (default 0.08 below and 0.04 to each side); it takes a
        scalar, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.
        See ``Annotations`` for the other arguments.
        """
        ...
    def box(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Draw a hand-drawn box around the target.

        ``padding`` grows the target's bounds first (default 0.1 on every side); it takes a
        scalar, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.
        See ``Annotations`` for the other arguments.
        """
        ...
    def circle(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Circle the target with a hand-drawn ellipse through the middle of each padded side.

        ``padding`` grows the target's bounds first (default 0.25 above and below, 0.35 to each side); it takes a
        scalar, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.
        See ``Annotations`` for the other arguments.
        """
        ...
    def strike_through(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Strike the target through its middle with a hand-drawn line.

        ``padding`` grows the target's bounds first (default 0.06 to each side); it takes a
        scalar, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.
        See ``Annotations`` for the other arguments.
        """
        ...
    def crossed_off(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Cross the target off with two hand-drawn diagonals.

        ``padding`` grows the target's bounds first (default 0.05 on every side); it takes a
        scalar, ``(vertical, horizontal)`` or ``(top, right, bottom, left)``.
        See ``Annotations`` for the other arguments.
        """
        ...
    def bracket(
        self,
        sides: str | Sequence[str] = ("left", "right"),
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        roughness: float = 1.0,
        passes: int = 2,
        seed: int = 0,
        padding: Optional[Padding] = None,
    ) -> Drawable:
        """Draw hand-drawn square brackets on ``sides`` of the target.

        ``sides`` names one or more of ``"left"``, ``"right"``, ``"top"`` and
        ``"bottom"``; an unknown name raises ``ValueError``. ``padding``
        defaults to 0.05 above and below and 0.1 to each side. See
        ``Annotations`` for the other arguments.

        Example:
            scene.play([eq["rhs"].annotate.bracket("right").animate.create()])
        """
        ...

class PathModifiers:
    """Adds path modifiers to a drawable; see ``Drawable.modifiers``."""
    def zigzag(self, size: float = 0.1, ridges: int = 4, *, smooth: bool = False) -> PathModifier:
        """Zig zag: ``ridges`` peaks on every segment, ``size`` units to each side.

        Vertices stay in place; ``smooth`` makes waves instead of corners.
        Animates ``size``. ``ridges`` outside ``1..=256`` raises ``ValueError``.
        """
        ...
    def round_corners(self, radius: float) -> PathModifier:
        """Round each corner between straight segments with an arc of ``radius`` units.

        A side shorter than two radii limits its corners. Curves keep their
        vertices. Animates ``radius`` (``>= 0``).
        """
        ...
    def pucker_bloat(self, amount: float) -> PathModifier:
        """Pucker (``amount < 0``) into spikes or bloat (``> 0``) into lobes.

        Vertices move ``amount`` of the way to the path's center and the
        curves between them the other way. Animates ``amount`` within
        ``[-1, 1]``.
        """
        ...
    def twist(self, angle: float) -> PathModifier:
        """Twist the path about its center by ``angle`` radians.

        The turn fades to nothing at the farthest vertex. Animates ``angle``.
        """
        ...
    def wiggle_path(self, size: float = 0.1, *, detail: int = 6, frequency: float = 1.0, seed: int = 0, hold: bool = False) -> PathModifier:
        """Wiggle the outline with seeded noise, alive in time.

        ``detail`` points per segment move along the path's normal by up to
        ``size`` units, changing ``frequency`` times a second from the
        moment the modifier is added; the points are joined smoothly. The
        same seed gives the same wiggle at the same time. With ``hold=True``
        the outline keeps each shape and jumps to a new, unrelated one
        ``frequency`` times a second: the line boil of hand-drawn animation
        (8 to 12 is typical). ``frequency=0`` keeps one rough shape still.
        Animates ``size`` and ``frequency``.

        Example:
            badge.modifiers.wiggle_path(0.03, detail=8, frequency=8, hold=True)
        """
        ...
    def offset(self, amount: float, *, join: Literal["miter", "round", "bevel"] = "miter", copies: int = 1) -> PathModifier:
        """Grow (``amount > 0``) or shrink (``< 0``) closed shapes by ``amount`` units.

        Open paths become a band ``|amount|`` to each side. ``copies`` draws
        that many outlines, ``amount`` apart, like concentric rings; they form
        one path, so an inside-aligned stroke (the default) keeps only the
        inner half of the outermost ring: stroke rings with
        ``align="center"``. Shrinking past a shape's inner radius leaves
        nothing. Animates ``amount``. ``copies`` outside ``1..=64`` raises
        ``ValueError``.
        """
        ...

class PathModifier:
    """One modifier of a drawable's stack."""
    @property
    def names(self) -> list[str]:
        """Names of the numbers this modifier animates, such as ``"size"``."""
        ...
    @property
    def animate(self) -> PathModifierAnimation:
        """Animations of the modifier's numbers, for ``Scene.play``."""
        ...
    def set(self, **values: float) -> None:
        """Set numbers from the cursor on as a cut: ``zigzag.set(size=0.2)``.

        An unknown name or an invalid value raises ``ValueError``.
        """
        ...

class PathModifierAnimation:
    """Animates a modifier's numbers; each method returns an ``Anim``.

    A name the modifier does not have raises ``ValueError``.
    """
    def size(self, value: float) -> Anim: ...
    def radius(self, value: float) -> Anim: ...
    def amount(self, value: float) -> Anim: ...
    def angle(self, value: float) -> Anim: ...
    def frequency(self, value: float) -> Anim: ...

class Drawable:
    left: LayoutExpression
    right: LayoutExpression
    top: LayoutExpression
    bottom: LayoutExpression
    center_x: LayoutExpression
    center_y: LayoutExpression
    width: LayoutExpression
    height: LayoutExpression
    def part(self, id: str) -> Drawable:
        """Return a named SVG part, or a node of a glTF model, by its name.

        A glTF node without a name is ``node<index>``; a name two nodes share
        takes ``#<index>`` after it. ``parts()`` lists them. A node moves,
        turns and scales in the frame of its parent node, in the file's
        units: ``scale_to`` on the model scales its moves too.

        Example:
            head = wolf.part("Head")
            scene.play(head.animate.scale_by(1.3))
        """
        ...
    def link_to(self, target: Segment | str) -> Self:
        """Link this drawable to a segment or a web address.

        While presenting, a click on the drawable follows the link instead of
        advancing: a ``Segment`` plays from its start (a backup made with
        ``scene.segment(..., skip=True)`` included), and moving on from its
        end, or back from its start, returns to the step the click came
        from; a string with a scheme, such as ``"https://doi.org/..."`` or
        ``"mailto:..."``, opens in the browser, and any other string names a
        segment, found when the scene builds (``gaanim check`` reports one
        that does not exist). The pointer turns into a hand over a link. A
        PDF deck keeps the links, to the segment's first page or to the
        address, and so does a ``.gaanim`` bundle; videos ignore them. A
        later call replaces the link. A segment of another scene raises
        ``ValueError``, and a target that is neither raises ``TypeError``.

        Example:
            backup = scene.segment("Trial details", skip=True)
            chip.link_to(backup)
            reference.link_to("https://doi.org/10.1000/182")
        """
        ...
    def copy(self) -> Drawable:
        """An independent drawable declared like this one.

        The copy has the same shape, style, effects and position, with
        copies of its members and, for an imported SVG, of its named parts
        (``copy.part("cabeza")`` is the copy's head). Animations and
        updaters are not copied, and later changes to either drawable do
        not reach the other. It draws above the drawables declared before
        it. A ``Text`` copy is a ``Text``.

        Example:
            ghost = head.copy().opacity(0.3).shift(-0.4, 0)
        """
        ...

    def parts(self) -> tuple[str, ...]: ...
    def morph_targets(self) -> tuple[str, ...]:
        """The names of the morph targets of a glTF node's mesh, or of all the nodes of a model, each once.

        Blender's shape keys export as morph targets, named as in Blender; a
        target without a name is ``target<index>``. Empty for drawables
        without morph targets.

        Example:
            blob = scene.media.gltf("Blob.glb")
            blob.morph_targets()  # ("Squash", "Spikes", "Lean")
        """
        ...
    def morph(self, name: str, weight: float) -> Self:
        """Set the weight of the morph target ``name`` of a glTF node, or of every node of a model that has one by that name.

        At 0 the mesh shows as modelled and at 1 the target in full. Before
        the scene shows the model, it is the weight the model starts with,
        in place of the file's; afterwards, a cut at the cursor. A model's
        animation that moves the same weights starts from them and sets them
        while it plays, and a later ``morph`` starts where it leaves them.
        ``animate.morph`` animates the weight. An unknown name raises
        ``KeyError``; a drawable without morph targets, ``TypeError``; a
        weight that is not finite, ``ValueError``.

        Example:
            blob = scene.media.gltf("Blob.glb").morph("Squash", 0.4)
        """
        ...
    def animations(self) -> dict[str, float]:
        """The animations of a glTF model, in the file's order, with their durations in seconds.

        Empty for drawables that are not glTF models. Iterating it gives the
        names, which ``animation(name)`` plays.

        Example:
            wolf = scene.media.gltf("Wolf.glb")
            wolf.animations()  # {"Death": 0.9, ..., "Run": 0.5, "Walk": 0.73}
        """
        ...
    @property
    def modifiers(self) -> PathModifiers:
        """The drawable's stack of non-destructive path modifiers.

        Each method adds a modifier from the cursor on and returns it; its
        numbers animate with ``modifier.animate``. Modifiers apply in the
        order they were added, to every member of a group or text that has a
        path, after trims, morphs and other animations, right before the
        path is drawn. ``bounds()`` and layout still measure the authored
        path.

        Example:
            zz = star.modifiers.zigzag(size=0.0, ridges=3)
            star.modifiers.round_corners(0.15)
            scene.play(zz.animate.size(0.12).duration(1.0))
        """
        ...
    @property
    def annotate(self) -> Annotations:
        """Hand-drawn notations around this drawable: underline, box, circle, strikes and brackets.

        Example:
            ul = card.annotate.underline(color=RED, roughness=1.0, passes=2, seed=1)
            box = card.annotate.box(padding=0.1)
            scene.play([ul.animate.create(), box.animate.create()])
        """
        ...
    @property
    def animate(self) -> Anim:
        """Start a typed compound property animation.

        Chain transform, opacity, fill, stroke, color, or material targets and
        pass the result to ``scene.play``. All selected channels share timing
        and easing and run concurrently.

        Example:
            scene.play([drawable.animate.move_to(120, 0).fill(BLUE).duration(1.5)])
        """
        ...
    def animation(
        self,
        name: str,
        *,
        duration: Optional[float] = None,
        speed: float = 1.0,
        loop: bool = False,
        reverse: bool = False,
        transition: float = 0.0,
        start_time: float = 0.0,
    ) -> Anim:
        """Play the animation ``name`` of a glTF model on the timeline.

        By default it plays once through, from ``start_time`` seconds into the
        animation to its end, at ``speed``; a ``duration`` given here or to
        ``scene.play`` sets how long it lasts instead. ``loop=True`` wraps
        around for as long as it lasts (one cycle by default), and
        ``reverse`` plays it backwards. ``transition`` fades from the model's previous
        animation, which keeps running meanwhile, over that many seconds;
        the first animation fades from the rest pose. The animation's time
        runs linearly unless ``.easing(...)`` is given. Seeks land exactly:
        the pose is computed from the time alone. Before its first animation
        a model shows its rest pose, and after an animation ends it holds its
        last pose. Under ``Scene.launch`` it keeps running while later plays
        are scheduled, and the model's next animation takes over from it,
        fading from it over its ``transition``. Unknown names raise
        ``KeyError``; drawables that are not glTF models, ``TypeError``.

        Example:
            wolf = scene.media.gltf("Wolf.glb").scale_to(1.7)
            scene.launch(wolf.animation("Walk", loop=True), duration=6)
            scene.play(wolf.animate.shift_by(3, 0), duration=3)
            scene.play(wolf.animation("Run", loop=True, transition=0.4), duration=2)
        """
        ...
    def fill(self, paint: Paint) -> Self:
        """Apply fill to this drawable and return the result.

        Example:
            result = drawable.fill(BLUE)
        """
        ...
    def no_fill(self) -> Self:
        """Apply no fill to this drawable and return the result.

        Example:
            result = drawable.no_fill()
        """
        ...
    def stroke(
        self,
        paint: Paint,
        width: float,
        *,
        align: Optional[Literal["inside", "center", "outside"]] = None,
        scale_with_object: Optional[bool] = None,
    ) -> Self:
        """Apply a stroke whose width is measured in logical scene units.

        The width does not follow the drawable's scale: ``scale_to``,
        ``scale_to_3d``, ``matrix_to``, skews, group scales and their
        animations resize the shape, never the pen, which stays round and
        equally wide on every side. This includes an imported SVG root or
        part scaled to fit the scene. ``scale_with_object=True`` makes the
        width follow that scale instead, as ``scale_stroke_with_object`` does.

        ``align`` places the stroke on closed contours, including every text
        glyph. By default the whole width stays inside the shape, so
        ``write`` draws a constant width; ``"center"`` straddles the contour
        and ``"outside"`` draws the whole width beyond it (a text halo). The
        visible stroke is ``width`` wide in all three, and dashes keep their
        lengths. Open paths always center their stroke. The alignment is
        declaration state and is not animated. Other values raise
        ``ValueError``. Caps, joins and dashes set before with
        ``stroke_style`` are kept: only the paint and width change.

        Example:
            result = drawable.stroke(BLUE, 1.0)
            halo = scene.text("Lima").fill(WHITE).stroke(WHITE, 0.1, align="outside")
        """
        ...
    def stroke_style(self, style: StrokeStyle) -> Self:
        """Apply complete stroke geometry and return this drawable.

        The style's ``align``, when given, places the stroke as
        ``stroke(align=...)`` does; a later ``stroke(paint, width)`` keeps its
        caps, joins and dashes.
        """
        ...
    def scale_stroke_with_object(self, enabled: bool = True) -> Self:
        """Let the stroke width follow the drawable's accumulated scale.

        Scaling the drawable, its groups or a coordinate view then widens or
        narrows the pen with the shape, as if the drawing were enlarged; a
        non-uniform scale widens it along its axis. On a group or an imported
        SVG it applies to every stroke inside. ``enabled=False`` keeps the
        width in scene units again (the default). This is declaration state
        and is not animated.

        Example:
            face = scene.geometry.group([head, brows, nose]).scale_stroke_with_object()
            face.scale_to(1.18)  # The brows thicken with the head.
        """
        ...
    def glass(
        self,
        blur: float = 0.25,
        *,
        saturation: float = 1.4,
        refraction: float = 0.08,
        edge: float = 0.3,
        dispersion: float = 0.0,
        bevel: float = 0.12,
        transparency: float = 1.0,
        twist: float = 0.0,
    ) -> Self:
        """Turn this drawable into glass over what is drawn behind it.

        Inside its outline, the canvas and every drawable drawn before it
        show blurred by ``blur`` scene units, with their colors saturated by
        ``saturation`` (1 keeps them). The outline is a lens with a rounded
        rim ``bevel`` scene units wide: across it, what lies just outside
        bends in by up to ``refraction`` scene units (most at the outline,
        none in the flat middle), splits into its colors by ``dispersion``
        (0 to 1), and a thin line along the outline catches a light from the
        top left as bright as ``edge`` (0 to 1). ``twist`` (-2 to 2) also
        slides what the rim shows along the outline, as a share of the bend:
        clockwise when positive (to the right along the top, to the left
        along the bottom), like Liquid Glass. ``transparency`` (0 to 1)
        is how clear the glass is: 1 shows what is behind it, lower values
        turn it milky, and 0 is opaque white. The rim follows the real outline of any
        shape, metaballs included. The drawable itself is drawn on top, so a
        translucent fill tints the glass and a stroke frames it; the glass
        fades with it. It is declaration state for the whole timeline and
        works in previews, exports and ``.gaanim`` bundles. Negative or
        non-finite values, or ``edge``, ``dispersion`` or ``transparency``
        above 1, raise
        ``ValueError``.

        Example:
            card = scene.geometry.rounded_rect(5, 3, 0.4).fill("#ffffff22").stroke("#ffffff55", 0.02)
            card.glass(blur=0.3, refraction=0.12)
        """
        ...
    def liquid_glass(
        self,
        *,
        refraction: float = 1.0,
        dispersion: float = 0.12,
        bevel: float = 0.6,
        blur: float = 0.04,
        edge: float = 0.8,
        saturation: float = 1.4,
        transparency: float = 0.92,
        twist: float = 0.6,
    ) -> Self:
        """Turn this drawable into liquid glass: clear, with a thick lens rim.

        ``glass`` with Liquid Glass defaults: almost no blur, a flat middle
        and a wide rim, steep at the outline, that bends what is behind
        strongly while sliding it along the outline (``twist``), with faint
        red, green and blue fringes (``dispersion``), and a thin bright line along
        the outline. A light fill (``"#ffffff30"``) frosts it like iOS. On ``scene.geometry.metaballs`` the drops keep
        their lens as they melt together.

        Example:
            drops = [scene.geometry.circle(0.8).move_to(x, 0) for x in (-1.5, 1.5)]
            scene.geometry.metaballs(drops, smoothness=0.8).fill("#ffffff12").liquid_glass()
        """
        ...
    def backdrop_blur(self, radius: float = 0.25, *, saturation: float = 1.0) -> Self:
        """Blur what is drawn behind this drawable, inside its outline.

        The same as ``glass(radius, saturation=saturation, refraction=0, edge=0)``.

        Example:
            panel = scene.geometry.rect(6, 2).fill("#0f172a88").backdrop_blur(0.4)
        """
        ...
    def no_glass(self) -> Self:
        """Remove the glass or backdrop blur."""
        ...
    def matte(
        self,
        source: Optional[Drawable],
        mode: Literal["alpha", "alpha_inverted", "luma", "luma_inverted"] = "alpha",
    ) -> Self:
        """Show this drawable and its descendants only through ``source``, a track matte.

        ``"alpha"`` shows it where ``source`` is opaque, so a photo or a
        gradient appears inside the letters of a title; ``"luma"`` where
        ``source`` is bright, so a gradient rectangle makes a soft reveal;
        ``"alpha_inverted"`` and ``"luma_inverted"`` show the opposite. The
        matte follows ``source`` as it moves, scales, fades or is written,
        but ``source`` is no longer drawn on its own. A blurred ``source``
        (``blur``, ``blur_in``) softens the matte, not this drawable: the
        edges of its parts stay sharp inside the soft region, so bars matted
        by a text entering with ``blur_in`` show as whole bars where a glyph
        is still a blur. To bring the result in softly, fade ``source`` with
        ``animate.opacity`` or blur this drawable. ``None`` removes the
        matte. It is declaration state for the whole timeline and works in
        previews, exports and ``.gaanim`` bundles. A ``source`` from another
        scene, the drawable itself or an unknown ``mode`` raises
        ``ValueError``.

        Example:
            title = scene.text("OCÉANO").scale_to(2.5)
            waves = scene.media.image("olas.jpg").scale_to(8).matte(title)
            scene.play([title.animate.write()])
        """
        ...
    def shader_effect(
        self,
        effect: Optional[PostProcess | Sequence[PostProcess]],
        *,
        margin: float = 0.25,
    ) -> Self:
        """Draw this drawable and its descendants through WGSL passes, as one layer.

        The drawable is drawn into a texture of its own ``margin`` scene
        units wider than it, the passes run over that texture, and the
        result is drawn back in the drawable's place in draw order. Inside
        the shader ``gaanim_scene(uv)`` reads only this drawable
        (transparent around it), ``uv`` spans its box with the margin,
        ``resolution`` is the texture size in pixels and ``time`` the scene
        time. Uniforms take Parameters, Computeds and audio signals, and the
        ``PostProcess`` presets work too. A ``shadow`` the drawables inside
        share (a drawable's own, a text's, a group's style) stays out of the
        texture and is cast from the result, beneath it; members with
        different shadows keep them inside.
        ``None`` removes the effect. It is
        declaration state for the whole timeline; a drawable with an effect
        inside another one is drawn by the outer effect. Previews, exports
        and ``.gaanim`` bundles draw it; a bundle stores the uniforms of
        every frame. A negative ``margin`` raises ``ValueError``.

        Example:
            title.shader_effect(PostProcess.shader(ripple_src, uniforms={"amount": level}), margin=0.4)
        """
        ...
    def outline(self, color: Optional[ColorLike], width: float = 0.06) -> Self:
        """Trace a ``color`` border ``width`` scene units wide around this drawable, like a sticker's.

        The border follows the alpha of the drawable and its descendants,
        not their box: around the opaque pixels of a cutout image, the
        glyphs of a text or the members of a group, with an antialiased
        edge, and drawn beneath them. It is traced after any
        ``shader_effect`` passes, around what they leave, and a ``shadow``
        is then cast from the outlined result. ``None`` removes it. It is
        declaration state for the whole timeline. A ``width`` that is not
        finite and positive raises ``ValueError``.

        Example:
            photo.outline(WHITE, width=0.08).shadow("#00000088", 0.1, -0.1, 0.05)
        """
        ...
    def chalk(self, seed: int = 0, roughness: float = 0.01) -> Self:
        """Draw the fill and stroke as chalk on a blackboard.

        The outline trembles by up to ``roughness`` scene units and a grain
        breaks the paint; both follow ``seed``, so every frame and export
        draws the same chalk. On a text or a group it applies to every glyph
        and child. This is declaration state and is not animated. Playback
        bundles (``.gaanim``) record and replay it.

        Example:
            formula = scene.text.equation("E = m c^2").chalk(seed=7)
            scene.play([formula.animate.write()])
        """
        ...
    def no_stroke(self) -> Self:
        """Apply no stroke to this drawable and return the result.

        Example:
            result = drawable.no_stroke()
        """
        ...
    def style_class(self, name: str) -> Self:
        """Attach an ordered theme class; explicit fluent styles still win."""
        ...
    def glow(self, color: ColorLike, radius: float = 0.16, intensity: float = 1.0) -> Drawable:
        """Apply glow to this drawable and return the result.

        On 3D content (primitives, surfaces, 3D lines and glTF models), on
        the drawable or a group holding it, the glow surrounds its visible
        silhouette: the parts another drawable hides do not glow.

        Example:
            result = drawable.glow(BLUE)
        """
        ...
    def trim(
        self,
        start: Optional[float] = None,
        end: Optional[float] = None,
        offset: Optional[float] = None,
        mode: Optional[Literal["simultaneous", "sequential"]] = None,
    ) -> Self:
        """Show only the window ``[start, end]`` of the drawn path, shifted by ``offset``.

        Values are arc-length fractions; omitted ones keep their current
        setting (initially ``0``, ``1`` and ``0``). A 3D line
        (``polyline_3d``) is trimmed by fractions of its segments instead, so
        a line of samples evenly spaced in time grows at a steady rate.
        ``offset`` wraps around the end of the path. ``"simultaneous"`` (default) trims every
        sub-path and every drawn descendant at once; ``"sequential"`` trims
        the total length, so sub-paths appear one after another. Animate it
        with ``animate.trim(...)``.

        Example:
            logo.trim(end=0.0)
            scene.play(logo.animate.trim(end=1.0).duration(1.2))
        """
        ...
    def blur(self, sigma: float = 0.04) -> Drawable:
        """Blur this drawable by ``sigma`` scene units; ``0`` removes the blur.

        After the first ``play`` or ``wait`` the change is a cut at the
        cursor, like ``fill``. ``blur(0)`` also gives a sharp start for
        ``animate.blur``. 3D content (or a drawable placed with ``in_3d``,
        or a group holding either) is drawn apart and its blurred color laid
        over what lies behind it; what lies in front of it hides the blur. A
        negative or non-finite ``sigma`` raises ``ValueError``.

        Example:
            result = drawable.blur()
        """
        ...
    def shadow(
        self,
        color: ColorLike,
        x: float = 0.08,
        y: float = -0.08,
        blur: float = 0.06,
    ) -> Drawable:
        """Apply shadow to this drawable and return the result.

        The shadow is ``color`` blurred by ``blur`` scene units and offset by
        ``(x, y)``; the color's alpha scales its opacity continuously. An
        image casts the shadow of its opaque pixels, not of its rectangle.
        On a text or group, a blurred shadow is drawn once from the
        silhouette of its filled members, beneath all of them, like CSS
        ``drop-shadow`` on a group: overlaps do not darken and the cost does
        not grow with each glyph. Members that are clipped, blended or only
        stroked cast their own. With a ``shader_effect`` the shadow is cast
        from what the effect draws, whichever is set first (on a text or
        group, when its members share one shadow, as its style gives them).
        On 3D content (or a drawable placed with ``in_3d``, or a group holding
        either), the shadow is cast from what the camera sees of it, moved by
        its offset, and what lies in front of it hides the shadow.

        Example:
            result = drawable.shadow(BLUE)
        """
        ...
    def no_effects(self) -> Drawable:
        """Remove this drawable's glow, blur and shadow and return it.

        Like ``glow``, ``blur`` and ``shadow``, after the first ``play`` or
        ``wait`` it is a cut at the cursor: the effects show until then.

        Example:
            result = drawable.no_effects()
        """
        ...
    def tip(
        self,
        end: Optional[Literal["arrow", "dot"]] = "arrow",
        start: Optional[Literal["arrow", "dot"]] = None,
        *,
        length: Optional[float] = None,
        width: Optional[float] = None,
    ) -> Drawable:
        """Draw an arrowhead or a dot on the ends of any stroked path.

        The tips are filled with the stroke paint and follow the path's
        current ends, so they ride along trims, ``create()``, connectors and
        regenerated curves; ``animate.grow_arrow()`` on a tipped path draws it
        from its tail with the head in front. An arrowhead's apex is the end
        of the path and the stroke stops under its base. ``length`` (default
        five stroke widths, at least 0.15) and ``width`` (default 0.9 of the
        length; a dot's diameter, default three stroke widths) are scene
        units. A head shrinks with the path when the path is shorter than it.
        ``tip(None)`` removes the tips. Raises ``ValueError`` for an unknown
        kind or a non-positive size.

        Example:
            route = scene.geometry.polyline([(-4, -1), (0, 2), (4, -1)]).no_fill()
            route.stroke(WHITE, 0.05).tip(end="arrow", start="dot")
            scene.play([route.animate.grow_arrow()])
        """
        ...
    def blend(self, mode: BlendModeName = "normal") -> Drawable:
        """Composite this drawable with what is drawn beneath it using ``mode``.

        ``"screen"`` and ``"add"`` brighten (lights, flares, glows),
        ``"multiply"`` darkens like ink (highlighters, shadows) and
        ``"overlay"``, ``"soft_light"`` and the rest follow the usual
        compositing formulas. ``"normal"`` (default) paints plainly, also for a
        group member whose group has another mode.
        Like ``fill``, on a group or ``Text`` the mode reaches every member; a
        member restyled afterwards keeps its own. The drawable is painted in its own layer, so inside
        a clip, an opacity group or a transition it blends with that group's
        content only. The mode is declaration state: it is not animated.
        Raises ``ValueError`` for an unknown mode.

        Example:
            flare = scene.geometry.circle(1.2).fill(ORANGE).blend("screen")
        """
        ...
    def stroke_profile(self, profile: Optional[Sequence[tuple[float, float]]]) -> Drawable:
        """Shape the stroke width along the path with ``(position, factor)`` pairs.

        Positions are fractions of the visible path's arc length in [0, 1];
        factors scale the stroke width and are interpolated linearly, so
        ``[(0, 0), (0.5, 1), (1, 0)]`` swells in the middle and ends in points.
        The stroke is drawn as a filled outline: dashes do not apply, while
        ``trim``, ``create`` and ``show_passing_flash`` shape the visible part,
        so a tapered flash stays pointed. On a group or ``Text`` it reaches
        every member. ``None`` restores the plain pen; a position outside
        [0, 1] or a negative factor raises ``ValueError``.

        Example:
            wave = scene.geometry.polyline(points).stroke(WHITE, 0.12).stroke_profile([(0, 0.2), (0.5, 1), (1, 0.2)])
        """
        ...
    def stroke_taper(self, start: float = 0.2, end: float = 0.2) -> Drawable:
        """Taper the stroke to a point over the first ``start`` and last ``end`` of the path.

        Fractions of the visible arc length, with ``start + end <= 1``. A
        shorthand for ``stroke_profile``, e.g. for brush strokes and
        calligraphic arrows.

        Example:
            stroke = scene.geometry.arc(0, 0, 2.0, 0.0, 3.0).no_fill().stroke(GOLD, 0.2).stroke_taper(0.3, 0.5)
        """
        ...
    def burst(self, count: int) -> Drawable:
        """Emit ``count`` particles at once from this ``scene.fx`` emitter at the cursor.

        The cursor does not move; before the first ``scene.play`` the burst
        happens at the declaration time. A count below 1 or above 100000, or a
        drawable that is not a particle emitter, raises ``ValueError``.

        Example:
            sparks.burst(40)
        """
        ...
    def count(self, count: float) -> Drawable:
        """Show the first ``count`` copies of a ``repeat`` or ``duplicate`` group.

        Copies stay in the group but hide from the last one down; a fractional
        count fades the next copy (``2.5`` shows two copies and half of the
        third). Before the first ``scene.play`` it sets the initial count; later
        it changes at the cursor. Animate it with ``animate.count``. A value
        outside ``0`` to the number of copies, or a drawable that is not such a
        group, raises ``ValueError``.

        Example:
            ring = scene.geometry.duplicate(dot, Distribution.circle(16, 2.5)).count(4)
        """
        ...
    def points(self, points: Sequence[tuple[float, float]]) -> Drawable:
        """Set every vertex of a polygon or polyline, in its declared coordinates.

        Before the first ``scene.play`` it replaces the declared shape; later it
        changes the shape at the cursor. The shape takes one vertex per point,
        however many it had, and ``animate.points`` then moves the vertices on
        from there; a ``closed=True`` polyline stays closed. An empty list, a
        non-finite value, a drawable that is not a polygon or polyline, or a
        polyline with reactive coordinates raises ``ValueError``.

        Example:
            frame = scene.geometry.polygon([(0, 0), (1, 0), (0, 1)]).points([(0, 0), (1, 0), (1, 1)])
            scene.play([frame.animate.points([(0, 0), (2, 0), (0, 2)])])
        """
        ...
    def squash_stretch(self, amount: float = 0.1, max_ratio: float = 1.6) -> Drawable:
        """Stretch along the velocity and squash across it, keeping the area.

        The stretch is ``1 + amount * speed`` (scene units per second), at
        most ``max_ratio``, and the squash its reciprocal. The velocity comes
        from the drawable's own animations (``animate``, ``move_along``...)
        measured at ``t ± 1/60`` s, so a drawable at rest is never deformed
        and seeks are exact. Members of a group deform with it. Motion from
        updaters, reactive positions or a moving parent does not count.
        ``amount=0`` removes the effect; a negative ``amount`` or a
        ``max_ratio`` below 1 raises ``ValueError``.

        Example:
            ball = scene.geometry.circle(0.4).squash_stretch(0.08, max_ratio=1.8)
            scene.play([ball.animate.move_to(5, 0).duration(0.5)])
        """
        ...
    def motion_blur(self, enabled: bool = True) -> Drawable:
        """Whether ``Canvas.motion_blur`` smears this drawable (the default).

        With ``False`` the drawable and its members draw in every sub-frame as
        they are at the frame time, e.g. a title or HUD that must stay sharp
        while everything else moves. Echo copies inherit the setting.

        Example:
            hud = scene.text("t = 0").move_to(-6, 4).motion_blur(False)
        """
        ...
    def post_process(self, enabled: bool = True) -> Drawable:
        """Whether the scene's post-process applies to this drawable (the default).

        With ``False`` the drawable and its members stay out of
        ``scene.canvas.post`` and of a segment's ``post``: they draw above the
        processed frame, e.g. labels that pixelation, glitch or halftone would
        make unreadable. They draw above every processed drawable, whatever
        their ``z_index``, and still follow their segment's transitions; under
        a shader transition they cross-fade with it. Echo copies inherit the
        setting.

        Example:
            label = scene.text("Live").hud().move_to(-6, 4).post_process(False)
        """
        ...
    def step_rate(self, rate: Optional[float]) -> Drawable:
        """Step this drawable's time like stop-motion, ``rate`` times a second.

        Its animations, updaters, ``Updater.wiggle``/``oscillate``/``rotate``
        motion, path modifiers such as ``wiggle_path``, dash flow and video or
        Lottie frames, and those of its members, are evaluated ``rate`` times
        a second and hold in between, as cutouts animated "on twos" (12 at
        24 fps). The steps sit on a grid from timeline second 0, so drawables
        with the same rate change together, and an animation still lands on
        its final value at its end. The rest of the scene stays smooth; to
        step a whole segment, camera included, use
        ``scene.segment(..., step_rate=...)``. ``None`` restores smooth time.
        It is declaration state: it holds for the whole timeline. A rate that
        is not a positive number raises ``ValueError``.

        Example:
            cutout = scene.media.image("assets/badge.png").step_rate(12)
            scene.play([cutout.animate.move_to(4, 0).duration(1.5)])
        """
        ...
    def echo(
        self,
        count: int = 5,
        *,
        delay: float = 0.04,
        decay: float = 0.6,
        hold: bool = False,
        start: Optional[float] = None,
        end: Optional[float] = None,
    ) -> Drawable:
        """Trail this drawable with ``count`` copies of itself as it was earlier.

        Copy ``k`` shows the drawable ``k * delay`` seconds ago with ``decay ** k``
        of its opacity, beneath it. Copies replay the drawable's own animations
        (``animate``, ``create``, fades, color and path changes) with that delay,
        so they are exact at any seek and in every export, SVG included. They
        are hidden while the drawable is hidden and never reach back across a
        segment cut. Motion from updaters, reactive positions and a moving
        parent group is not delayed. ``count`` is 1-32 (0 removes the echo),
        ``delay`` is positive and ``decay`` is in (0, 1]. Echo is declaration
        state: it applies for the whole timeline. Lottie and video frames are
        not copied.

        By default the copies catch up with the drawable when it stops, and
        a copy that draws exactly what the drawable draws is not drawn, so
        translucent parts at rest do not stack. With
        ``hold=True`` they are delayed along its motion instead of the clock:
        when its animations stop, the copies freeze where they were (an onion
        skin of ``count`` frozen poses) and move on when it moves again.

        ``start`` and ``end`` (scene seconds) limit what the copies record:
        a copy shows the drawable only as it was between them and is hidden
        otherwise, so the trail grows from ``start`` and drains after
        ``end``, while the drawable moves freely the rest of the time. Either
        may be left open; ``end`` must come after ``start``.

        Example:
            ball = scene.geometry.circle(0.4).fill(CORAL).echo(6, delay=0.05)
            scene.play([ball.animate.move_to(4, 0).duration(1.0)])
        """
        ...
    def deform(
        self,
        field: Optional[Callable[[float, float, float], tuple[float, float, float]] | Callable[[float, float], tuple[float, float]]],
        *,
        amount: Optional[_ReactiveScalar] = None,
        samples: Optional[int | tuple[int, int, int]] = None,
        region: Optional[tuple[tuple[float, float, float], tuple[float, float, float]]] = None,
    ) -> Self:
        """Deform the drawable and everything in it by a displacement field, from the cursor on.

        ``field(x, y, z) -> (dx, dy, dz)`` (or ``field(x, y) -> (dx, dy)``
        in the plane) is read in world coordinates, at each place of the
        drawable as it stands undeformed, times ``amount`` (1 by default; a
        ``Parameter`` or ``Computed`` moves the shape with it, so animating
        the parameter sways the model). ``None`` puts the shape back.
        Each member takes it the way it is drawn: the vertices of meshes
        (primitives, ``mesh``, extrusions, subdivided ``plane`` walls) and
        of 3D line lists move one by one, so a wall bends; each copy of
        ``instances`` or ``points_3d`` moves as a whole by the displacement
        at its place, whatever its scale and turn, and keeps the shape of
        the mesh the copies share; a ``line_3d`` whose ends follow other
        objects follows them; and any other member
        (a point, a text, a billboard, a 2D drawable in the 3D world) moves
        as a whole by the displacement at its origin. A group passes it to
        its members at any depth. The authored values never change, and a
        seek finds the same shape as playback.

        The field is sampled once, on a grid that the drawable's first
        deformation fixes over ``region`` (two corners) or over its world
        box padded by a quarter of its longest side, with ``samples``
        points along the longest side (12 by default) or ``(x, y, z)``
        points along each axis, and read between them trilinearly: give
        more samples to a field that changes quickly. ``animate.deform``
        eases from one field to another. A field that is not callable
        raises ``TypeError``; one that returns another length or a
        non-finite value, or ``samples`` out of 1 to 64 (2 to 64 for the
        longest side) or an inverted ``region``, raise ``ValueError``.

        Example:
            height = 10.0
            model.deform(lambda x, y, z: (0.0, 0.0, -math.sin(math.pi * y / (2 * height))), amount=sway)
            scene.play(sway.animate.set(0.6).duration(1.2))
        """
        ...
    def wipe(self, reveal: _ReactiveScalar, direction: Optional[Direction] = None) -> Drawable:
        """Reveal this drawable behind an edge driven by ``reveal`` and return it.

        ``reveal`` goes from 0 (hidden) to 1 (whole): a number, a
        ``Parameter`` (animated, or driven by ``drive_from_samples``) or a
        ``Computed`` value, read every frame. The edge travels in
        ``direction`` (``Direction.RIGHT`` by default) across the drawable's
        live bounds, so it follows later moves and resizes. It clips the
        drawable, replacing any ``clip`` it had. For a plain timed sweep use
        ``drawable.animate.wipe()``. A direction without length raises
        ``ValueError``.

        Example:
            progress = scene.viz.parameter(0.0).drive_from_samples(times, done)
            heat.layer("marks").wipe(progress, Direction.RIGHT)
        """
        ...
    def clip(
        self,
        mask: Drawable,
        rule: Literal["nonzero", "evenodd"] = "nonzero",
        invert: bool = False,
    ) -> Drawable:
        """Dynamically clip this drawable to a vector mask and return it.

        The mask keeps following its own geometry and transforms, and stays
        a visible drawable of the scene: one with a fill or stroke is drawn
        too, on top of the clipped content when declared after it. Hide it
        with ``no_fill().no_stroke()`` when it should only cut. ``invert``
        uses the area outside the mask; invalid fill rules raise ``ValueError``.

        Example:
            mask = scene.geometry.rect(2, 4).no_fill().no_stroke()
            photo.clip(mask)
        """
        ...
    def no_clip(self) -> Drawable:
        """Apply no clip to this drawable and return the result.

        Example:
            result = drawable.no_clip()
        """
        ...
    def camera_view(
        self,
        frame: Optional[Drawable] = None,
        *,
        center: tuple[float, float] | Drawable | AnchorPoint | None = None,
        zoom: ScalarSource | None = None,
        fit: Literal["contain", "cover", "stretch"] = "contain",
        background: Paint | Literal["canvas"] | None = "canvas",
        exclude: Sequence[Drawable] = (),
        layers: Sequence[str] = (),
    ) -> CameraView:
        """Show inside this shape what a second camera sees and return the camera.

        This drawable becomes a screen, like a picture-in-picture or a
        magnifying lens. The camera looks through ``frame``: its center sets
        where the camera looks and its rotation turns the view the other way,
        every frame. Without ``zoom`` the frame's size also sets the zoom
        (screen size over frame size, mapped by ``fit``: ``"contain"`` keeps
        the whole frame visible, ``"cover"`` fills the screen and
        ``"stretch"`` scales each axis on its own), so scaling the frame down
        zooms in.

        ``zoom`` fixes the magnification instead and the frame's size stops
        mattering: a number gives the view its own zoom, which
        ``CameraView.animate.zoom_to`` changes at a constant perceived speed;
        a ``Parameter`` is animated linearly by it; a ``Computed`` or time
        input is followed and cannot be set. Without ``frame`` the camera
        looks through an invisible frame at ``center`` (the origin by
        default) with a zoom of 1 unless ``zoom`` is given.

        The screen draws its own fill first, then ``background`` and the view
        clipped to its outline, then its stroke on top; opacity and fades
        apply to all of it. ``background="canvas"`` paints the scene
        background as the camera sees it, a color or ``Brush`` paints the
        screen, and ``None`` lets the screen's own fill show. The screen, the
        frame and every drawable in ``exclude`` (with its children) stay out
        of the view; hide a visible frame with ``no_stroke()`` to use it only
        as the camera. ``layers`` lists the view layers (see ``view_layer``)
        this view shows besides ordinary drawables. HUD overlays never appear
        in a view. A screen seen inside another view shows its own view too,
        one level deep: screens inside that one show their paint, so views
        that show each other end. A later call or ``no_camera_view()`` replaces the
        view.

        The screen must be a single closed 2D shape: a rect, square, rounded
        rect, circle, dot, ellipse, polygon, star, sector, annulus, curve, SVG
        path or boolean. Text, groups, images and 3D objects, a ``frame``
        equal to this drawable, both ``frame`` and ``center``, drawables or
        parameters of another Scene, a zoom that is not positive, an empty
        layer name, or an unknown ``fit`` or ``background`` raise
        ``ValueError``.

        Example:
            frame = scene.geometry.rect(2, 1.125).no_fill().stroke(YELLOW, 0.04)
            screen = scene.geometry.rounded_rect(6.4, 3.6, 0.2).move_to(-4, -1.5)
            view = screen.camera_view(frame)
            scene.play([frame.animate.scale_to(0.5)])  # zoom in twice as much
            lens = scene.geometry.circle(1).camera_view(center=(2, 1), zoom=3)
            scene.play([lens.animate.zoom_to(6), lens.animate.pan_to(3, 1)])
        """
        ...
    def camera_view_3d(
        self,
        eye: Endpoint,
        target: Endpoint,
        *,
        fov_y: float = 0.75,
        up: Optional[tuple[float, float, float]] = None,
        background: Paint | Literal["canvas"] | None = "canvas",
        exclude: Sequence[Drawable] = (),
    ) -> CameraView:
        """Show inside this shape the scene's 3D content as a camera of its own sees it.

        The view's camera looks from ``eye`` at ``target`` through a
        perspective with a vertical field of view of ``fov_y`` radians, on a
        frame the screen's shape as tall as the main camera's, so its lines
        and glows look as they would on the main camera. A drawable or an
        anchor point as ``eye`` or ``target`` is read where it is on every
        frame: animate it to move the camera, or pass a moving drawable as
        ``target`` to keep it at the center. ``up`` defaults to
        ``(0, 1, 0)``. It shows primitives, surfaces, 3D lines, models and
        drawables placed in 3D; the canvas's 2D drawables and the drawables
        in ``exclude`` (with their children) stay out. ``snapshot`` freezes
        it like any view; ``pan_to``, ``zoom_to``, ``rotate_to`` and
        ``follow`` move the 2D frame, which this view does not use.

        The screen must be a single closed 2D shape, as for ``camera_view``.
        A ``fov_y`` outside ``(0, pi)`` or a zero ``up`` raise ``ValueError``.

        Example:
            top = scene.geometry.rounded_rect(4.8, 2.7, 0.15).hud().move_to(5, 2.6)
            view = top.camera_view_3d(eye=(0, 12, 0.5), target=ball, fov_y=0.6)
        """
        ...
    def no_camera_view(self) -> Drawable:
        """Remove the camera view shown inside this drawable and return it.

        From the cursor on the drawable draws as a plain shape again; before
        it the view still shows.
        """
        ...
    def view_layer(self, name: Optional[str]) -> Drawable:
        """Put this drawable and its children on a view layer and return it.

        The main camera does not draw drawables on a layer: only camera
        views that list the layer in ``layers`` show them, for example a
        skeleton that appears only inside an X-ray lens. ``None`` puts the
        drawable back on no layer. An empty name raises ``ValueError``.

        Example:
            bones = scene.geometry.group(...).view_layer("xray")
            lens.camera_view(center=(0, 0), zoom=2, layers=["xray"])
        """
        ...
    def set_fill_level(self, level: ScalarSource) -> Drawable:
        """Set or bind this fill's normalized level and return the drawable.

        A reactive source follows its value at every seek; finite values are
        clamped to [0, 1]. A fixed number in [0, 1] ends the binding reversibly
        at the current cursor. Invalid fixed values, foreign sources and other
        drawable types raise ValueError. Animate the source while bound.
        """
        ...
    def opacity(self, op: ScalarSource) -> Self:
        """Apply opacity to this drawable and return the result.

        Example:
            result = drawable.opacity(1.0)

        Opacity multiplies down the hierarchy: a group's opacity scales its
        members without changing their own values, exactly as
        ``group.animate.opacity(...)`` does, so a group hidden with
        ``opacity(0)`` reappears when its opacity is animated back up.

        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. The bound value is the whole
        opacity, replacing a fixed one, and entrances and exits multiply it:
        ``fade_in``, ``fade_out``, ``write``, ``create`` and the like show and
        hide a bound drawable like any other, the drawn opacity being the
        reactive value times their progress. Animate the source Parameter to
        change the value itself; ``animate.opacity(...)``, which asks for a
        fixed value, errors while linked.
        """
        ...
    def item(self, *, duration: Optional[float] = None, advance: bool = True, **props: Any) -> Self:
        """Set how this object sits in the box that holds it, like CSS on the element.

        Properties: ``grow``, ``shrink``, ``basis`` (a length, ``"N%"`` of the
        parent, ``"hug"`` or ``"fill"``), ``align_self``, ``row``,
        ``column``, ``row_span``, ``column_span``, ``margin`` (``"auto"``
        takes the free space), ``fit``, ``anchor``, ``absolute``, ``offset``,
        and a layout ``width``/``height`` that replaces the object's own.
        Inside a box already, the box reflows (over ``duration`` if given).

        Example:
            scene.layout.row(label, bar.item(grow=1), value)
        """
        ...
    def place(self, target: Zone | Drawable, *, anchor: Optional[AnchorName | Anchor] = None, fit: Optional[Fit] = None, padding: Optional[Padding] = None, offset: Optional[tuple[Length, Length]] = None) -> Self:
        """Move this object into a zone (or onto another object's box) without tying it there.

        Its ``anchor`` meets the same anchor of the target, inset by
        ``padding`` and shifted by ``offset``; ``fit`` scales it to the target.
        """
        ...
    def hidden(self) -> Self:
        """Start hidden until an animation in ``scene.play`` shows it, and return it.

        A drawable created after a segment's first ``play`` without an
        entrance is part of the segment's starting state, so it is visible from
        the segment's start. ``hidden()`` keeps it out of sight until ``create``,
        ``write``, ``fade_in``, a move or another animation shows it; a
        template that only gives ``transform_to`` its shape never shows. Call it
        right after creating the drawable; once it has been shown or cut,
        raises ``ValueError``: hide it with ``fade_out`` or ``opacity(0)``.

        Example:
            target = scene.text("Paso 2").move_to(0, 1).hidden()
            scene.play(step.animate.transform_to(target))
        """
        ...
    def named(self, name: str) -> Self:
        """Name this drawable and return it.

        Names identify the same object in two states: ``magic_move`` and
        ``Transition.magic_move`` pair drawables whose names are equal. Names
        need not be unique; repeated names pair in declaration order. Raises
        ``ValueError`` for a blank name.

        Example:
            bar = scene.geometry.rect(3, 0.5).named("ana")
        """
        ...
    @property
    def name(self) -> Optional[str]:
        """The name given with ``named()``, or ``None``.

        Example:
            key = bar.name
        """
        ...
    def z_index(self, z: int) -> Self:
        """Set the stacking layer; higher values draw on top.

        A group's or text's ``z_index`` is added to every descendant's, so it
        moves the whole subtree. Ties keep creation order. With
        ``scene.z_layers``, it orders the drawable within its layer.

        Example:
            card = scene.geometry.group([box, label]).z_index(5)
        """
        ...
    def z_layer(self, name: str) -> Self:
        """Draw this drawable in the named layer ``name`` of ``scene.z_layers``.

        Every drawable of a layer draws above every drawable of the layers
        behind it, whatever their ``z_index``, which only orders drawables
        within a layer. A group or text takes its members with it, unless a
        member names its own layer. Draw order holds for the whole scene, so
        a call after the drawable is shown applies from its start. A name the
        scene has not declared raises ``ValueError``.

        Example:
            scene.z_layers("model", "overlay")
            lens = scene.geometry.circle(0.8).z_layer("overlay")
        """
        ...
    def covers_on_purpose(self) -> Self:
        """Let this drawable, and its members, hide texts on purpose.

        ``gaanim check`` warns about a text that an opaque shape drawn above
        it hides completely; it skips the texts this drawable covers, such
        as a dialog drawn over a model while it is explained. Nothing
        changes in the drawing, and it holds for the whole scene.

        Example:
            dialog = scene.geometry.rect(4, 2).fill(WHITE).covers_on_purpose()
        """
        ...
    def outside_safe_on_purpose(self) -> Self:
        """Let this drawable, and its members, leave the safe area on purpose.

        ``gaanim check`` warns about a text that reaches past the safe area
        where the presentation rests; it skips the texts of this drawable,
        such as the labels of a progress rail, a footer or a slide number in
        the margin. Other warnings about them stay. Nothing changes in the
        drawing, and it holds for the whole scene.

        Example:
            rail.root.shift_by(0, -4.46).hud().outside_safe_on_purpose()
        """
        ...
    @overload
    def move_to(self, reference: Drawable, /) -> Self: ...
    @overload
    def move_to(self, point: AnchorPoint, /) -> Self: ...
    @overload
    def move_to(self, x: ScalarSource, y: ScalarSource, anchor: Optional[AnchorName | Anchor] = None) -> Self:
        """Place this drawable at coordinates, another drawable, or an anchor point.

        Omitting ``anchor`` places ordinary drawables by their visual center.
        Coordinate-system roots instead place their authored local origin, so
        labels cannot displace the mathematical axes. The optional anchor, an
        ``Anchor`` or its name (``"top_left"``), can be passed positionally or
        by keyword. Passing one ``Drawable`` creates a deferred
        center-to-center layout relation; use ``follow`` or ``attach_to`` when
        the target must continue following an animated reference. Passing an
        ``AnchorPoint`` places this drawable's center on that transformed local
        anchor during initial layout. References and anchor points cannot be
        combined with ``y`` or ``anchor``.

        Example:
            result = drawable.move_to(1.0, 1.0, Anchor.TOP_LEFT)
            centered = label.move_to(drawable)
            corner_label = label.move_to(drawable.anchor_point(Anchor.TOP_RIGHT))


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def bounds(self) -> Bounds:
        """Measure this drawable's box in scene units at the current cursor.

        Works for any object (shapes, text, math, SVG, images, groups): the
        box includes descendants and reflects layout, transforms, text
        shaping, every animation that ended by ``scene.cursor`` and every
        setter applied at it (such as ``move_to`` on an animated object), as
        it would render there. Geometry that reactive updaters rebuild every
        frame is measured as declared. Raises ``ValueError`` when the object
        has no geometry at the cursor.

        Measuring an object declared since the last ``play``/``wait`` that
        nothing else acts on yet (no animation, later group or layout) takes
        about a millisecond: only its declaration, its members and its
        ``next_to``/``align_to`` references are compiled. Otherwise the call
        compiles the scene authored so far. Calls with nothing authored in
        between share one compilation, and so do the members of one fresh
        layout, so measure before animating and measure the boxes you need
        together. A later call resumes that compilation from the segment
        where the scene changed, as an editor reload does, and the next run
        of the script resumes the last one; a segment holding Python
        functions (reactive values, updaters) is not reused across runs.

        Example:
            label = scene.text("PGA = 0.35 g", role="label").move_to(0, 1)
            box = label.bounds()
            frame = scene.geometry.rounded_rect(box.width + 0.56, box.height + 0.32, 0.14)
            frame.move_to(*box.center)
        """
        ...
    def pixel(self, px: float, py: float) -> AnchorPoint:
        """Point of an image or video at pixel ``(px, py)`` of its source file.

        Pixels count from the top-left corner with y growing downwards, as in
        an image editor, in the file's own resolution: crops, ``width=`` and
        fit modes are accounted for, so measure on the original file rather
        than on a reduced screenshot. The point follows the drawable when it
        moves, scales or turns, and works wherever an anchor point does
        (``move_to``, ``camera.inset``, ``pan_to``, connectors). It is
        measured with the frame and crop the drawable has when it is called;
        ``Image.point_ref`` follows a later or animated crop. Raises
        ``ValueError`` on other drawables or non-finite coordinates.

        Example:
            ui = scene.media.image("alba.png", width=12)
            scene.camera.inset(ui.pixel(812, 240), zoom=3)
        """
        ...
    def anchor_point(
        self,
        anchor: Optional[AnchorName | Anchor] = None,
        *,
        offset: tuple[float, float] = (0.0, 0.0),
    ) -> AnchorPoint:
        """Create a reactive endpoint on this drawable.

        ``anchor`` selects one of the nine normalized local-bounds points;
        ``offset`` is measured in local scene units and follows parent
        translation, rotation, and scale. Non-finite offsets raise
        ``ValueError``.

        Example:
            corner = frame.anchor_point(Anchor.TOP_RIGHT)
        """
        ...
    def with_port(self, name: str, anchor: AnchorName | Anchor, *, offset: tuple[float, float] = (0.0, 0.0)) -> Self:
        """Define a unique named local anchor and return this same drawable.

        Empty/duplicate names and nonfinite offsets raise ValueError. A port
        follows bounds, reflow and parent transforms; definitions are immutable.
        """
        ...
    def port(self, name: str) -> AnchorPoint:
        """Return a named reactive endpoint; an unknown name raises KeyError."""
        ...
    def at_coordinate(
        self,
        coordinate: CoordinateRef,
        *,
        anchor: Optional[AnchorName | Anchor] = None,
        offset: Optional[tuple[float, float]] = None,
    ) -> Drawable:
        """Place this drawable at a symbolic coordinate owned by a coordinate space.

        The drawable becomes a child of the space and follows its view. Its
        origin goes to the coordinate, or with ``anchor`` that point of its
        box (``"left"`` puts its left edge on the data point); ``offset``
        then moves it that far in scene units, whatever the axes' scales. A
        non-finite offset raises ``ValueError``.

        Example:
            peak.at_coordinate(plane.coord(4.2, 0.3), anchor="left", offset=(0.15, 0))
        """
        ...
    def move_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Self:
        """Place the drawable at a 3D world-space position.

        Coordinates are interpreted by the perspective camera. The method is
        chainable and returns the same ``Drawable``.

        Example:
            dot = scene.dot(8).fill(RED).move_to_3d(1.0, 2.0, 0.5)


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def shift_by(self, dx: float, dy: float) -> Self:
        """Apply a relative 2D translation as an immediate cursor cut."""
        ...
    def shift_by_3d(self, dx: float, dy: float, dz: float) -> Self:
        """Apply a relative 3D translation as an immediate cursor cut."""
        ...
    def billboard(
        self,
        *,
        offset: tuple[float, float] = (0.0, 0.0),
        anchor: Optional[AnchorName | Anchor] = None,
    ) -> Self:
        """Keep a 3D drawable facing the perspective camera.

        This is useful for labels and markers attached to a 3D scene. The
        3D pass draws it, as large as its text on screen, so meshes and 3D
        lines in front of it hide it pixel by pixel; it is drawn half its
        larger side nearer the camera, so a surface it rests on does not cut
        it. Its images, Lottie scenes, shadows, glows and blurs are drawn by
        the 3D pass too, as for ``in_3d``; only one holding chalk is drawn
        over the 3D content instead, and fades out, with its children, while
        an opaque 3D mesh lies between its anchor and the camera. The method
        is chainable and returns the same ``Drawable``.

        ``move_to_3d`` places its 3D point, and the drawable is drawn on
        screen around where the camera shows that point, in scene units of
        the frame, whatever the depth: ``anchor`` names the point of its box
        that lies on it (its own origin without one, or a group's pivot), and
        ``offset`` moves it from there, so
        ``billboard(offset=(0, 0.4), anchor="bottom")`` keeps a label just
        above a 3D point at every distance. ``shift_by`` moves the 3D point
        instead. A billboarded group turns about its pivot (its ``origin=``,
        or the center of its members' box), which ``move_to_3d`` places, and
        ``anchor`` names a point of its members' box; the members are placed
        in those screen units around it. A non-finite ``offset`` raises
        ``ValueError``.

        Example:
            label = scene.text("origin").move_to_3d(0.0, 1.0, 0.0).billboard()
            tag = scene.text("load").move_to_3d(*node).billboard(offset=(0, 0.3), anchor="bottom")
        """
        ...
    def in_3d(
        self,
        material: Optional[Material3D] = None,
        *,
        plane: Optional[Literal["xy", "xz", "yz"] | tuple[tuple[float, float, float], tuple[float, float, float]]] = None,
        origin: Optional[tuple[float, float, float]] = None,
    ) -> Self:
        """Place the drawable in the 3D world, where perspective tilts it and meshes hide it.

        ``plane`` lays the drawing on a plane of the model: its x axis goes
        along ``u`` and its y axis along ``v`` (squared to ``u``), given as
        ``"xy"``, ``"xz"``, ``"yz"`` or a pair of directions ``(u, v)``, and
        ``origin`` is where the drawing's scene origin lands (``(0, 0, 0)``
        by default). Every point ``(x, y)`` of the drawing, as it is drawn
        now, lands at ``origin + x * u + y * v``, whatever its own position
        or pivot, and it turns about that origin from then on. With
        ``Scene(up="z")`` a floor plan is ``in_3d(plane="xy", origin=(0, 0,
        z))`` and a wall along y, drawn in (y, z), ``in_3d(plane="yz",
        origin=(x, 0, 0))``. Parallel or zero directions, an unknown plane
        or a non-finite origin raise ``ValueError``; a box child raises
        ``LayoutOwnershipError``.

        ``move_to_3d`` and ``rotate_to_3d`` then place and turn it in the
        world under the perspective camera. The 3D pass draws it from its
        outlines, so its edges stay sharp at any size and meshes in front of
        it hide it pixel by pixel, instead of drawing it above all 3D content.
        It keeps its animations, colors, gradients and strokes: a write, a
        fade or a color change plays as in 2D. A ``wipe`` sweeps across it in
        its own plane, whichever way it faces; a ``clip`` by another shape
        clips it while its x and y axes stay in the scene's plane. Without a ``material`` it keeps
        its colors unlit; with one it is lit, and receives shadows, as a
        surface. Either way it casts shadows on lit 3D content, as an opaque
        mesh does, where it is at least half opaque. An image is drawn in
        its plane with its pixels, and a Lottie scene with the outlines it
        fills and strokes, on the timeline (its blend modes draw as the normal
        one, and a translucent layer fades each of its shapes). Its shadow,
        glow and blur, or its parts' (a text's letters), are drawn by the 3D
        pass as for a mesh; chalk is left out. ``billboard`` instead keeps a
        drawable facing the camera, and ``hud`` pins it to the frame. The
        method is chainable and returns the same ``Drawable``.

        Example:
            sign = scene.text("Hola").in_3d().move_to_3d(0.0, 1.0, -2.0).rotate_to_3d(-1.2, 0.0, 0.0)
            floor = scene.geometry.polygon(outline).in_3d(plane="xy", origin=(0, 0, 3.2))
        """
        ...
    def hud(self) -> Self:
        """Pin the drawable to the output frame as a HUD overlay.

        A HUD drawable keeps its place on screen while the 2D camera pans,
        zooms or rotates, and while a 3D camera moves. Its coordinates are
        scene units of the unmoved camera, so ``move_to(0, 3.5)`` puts it near
        the top of a 16 x 9 frame. HUD drawables draw above the scene and
        never appear inside camera views. The method is chainable and returns
        the same ``Drawable``.

        Example:
            title = scene.text("3D demo").hud().move_to(0.0, 3.5)
        """
        ...
    def scale_by(self, factor: float) -> Self:
        """Multiply uniform scale immediately at the current cursor."""
        ...
    def scale_to(self, factor: ScalarSource) -> Self:
        """Apply scaled to this drawable and return the result.

        Example:
            result = drawable.scale_to(1.0)


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def scale_by_3d(self, x: float, y: float, z: float) -> Self:
        """Multiply per-axis scale immediately at the current cursor."""
        ...
    def scale_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Self:
        """Scale independently on three axes and preserve the specialized handle.

        Example:
            label = scene.text("depth").scale_to_3d(1.0, 1.0, 0.5)


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def skew_to(self, x: float, y: float) -> Self:
        """Shear the drawable about its pivot immediately at the current cursor.

        ``x`` moves each point horizontally by ``x`` times its height above
        the pivot, and ``y`` moves it vertically by ``y`` times its offset to
        the right; ``(0, 0)`` removes the shear. Shearing a group deforms all
        of its children together. Animate the change with
        ``drawable.animate.skew_to(x, y)``. Raises ``ValueError`` for
        non-finite factors.

        Example:
            house = scene.geometry.rect(2, 3).with_pivot(0, -1.5).skew_to(0.2, 0)
        """
        ...
    def matrix_to(self, matrix: tuple[tuple[float, float], tuple[float, float]]) -> Self:
        """Apply a general 2D linear map about the pivot at the current cursor.

        ``matrix`` holds the rows ``((a, b), (c, d))`` of the map
        ``(x, y) -> (a x + b y, c x + d y)`` applied to the drawable's own
        geometry; it replaces the current rotation, skew and scale. Unlike
        ``skew_to``, it can send the x and y axes anywhere, so a face drawn
        flat maps onto an isometric or oblique projection without being cut
        up. Animate it with ``drawable.animate.matrix_to(...)``. Raises
        ``ValueError`` for a non-finite or non-invertible matrix.

        Example:
            import math
            c, s = math.cos(math.pi / 6), math.sin(math.pi / 6)
            # Unit x to the right-down isometric axis, unit y straight up.
            face = scene.geometry.rect(2, 1).matrix_to(((c, 0), (-s, 1))).move_to(2, 0)
        """
        ...
    def rotate_by(self, radians: float) -> Self:
        """Apply a relative Z rotation immediately at the current cursor."""
        ...
    def rotate_to(self, radians: ScalarSource) -> Self:
        """Apply rotated to this drawable and return the result.

        Example:
            result = drawable.rotate_to(1.0)


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def rotate_by_3d(self, axis: Literal["x", "y", "z"], radians: float) -> Self:
        """Apply a relative 3D axis rotation immediately at the current cursor."""
        ...
    def rotate_to_3d(self, x: ScalarSource, y: ScalarSource, z: ScalarSource) -> Self:
        """Apply Euler rotation in radians and preserve the specialized handle.

        The angles compose as ``Rx(x) · Ry(y) · Rz(z)`` acting on the
        drawable's points: it turns ``z`` about the world z axis first, then
        ``y`` about the world y axis, then ``x`` about the world x axis. A
        positive angle turns counterclockwise looking down the axis toward
        the origin, so ``rotate_to_3d(-math.pi / 2, 0, 0)`` lays a 2D drawable
        on the ground (y up), facing up. ``orient_3d`` sets the same
        orientation from the directions of its axes instead.

        Example:
            label = scene.text("axis").rotate_to_3d(0.0, 0.0, 0.5)


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def orient_3d(self, x_axis: tuple[float, float, float], y_axis: tuple[float, float, float]) -> Self:
        """Turn the drawable so its local x and y axes point along world directions.

        ``x_axis`` is where its local x axis points and ``y_axis`` where its
        local y axis points, squared to ``x_axis`` within the plane both
        span; their lengths do not matter. Its local z axis, the side a 2D
        drawable faces, ends along ``x_axis × y_axis``. This sets the
        orientation ``rotate_to_3d`` would, without working out its angles;
        ``.animate.orient_3d`` turns to it. Axes that are zero, not finite or
        parallel raise ``ValueError``. Chainable; returns the same handle.

        Example:
            chart.drawable().in_3d().orient_3d(x_axis=(0, 0, -1), y_axis=(-1, 0, 0))
        """
        ...
    def with_pivot(self, x: float, y: float) -> Self:
        """Set the scene-space pivot of rotations, scales and skews.

        Without a pivot, shapes turn about their own origin; shapes declared
        in scene coordinates (``line``, ``polygon``, arcs, arrows, curves)
        turn about the center of their box instead. Once the drawable has
        been shown, the pivot changes at the cursor without moving it. The
        point is in scene coordinates for the part of an SVG too, however the
        SVG is scaled and placed.

        Example:
            result = drawable.with_pivot(1.0, 1.0)
        """
        ...
    def with_pivot_3d(self, x: float, y: float, z: float) -> Self:
        """Set a three-dimensional transform pivot and preserve the handle type.

        Example:
            label = scene.text("orbit").with_pivot_3d(20.0, 0.0, 0.0)
        """
        ...
    def pivot(self, x: float, y: float) -> Self:
        """Apply pivot to this drawable and return the result.

        Example:
            result = drawable.pivot(1.0, 1.0)
        """
        ...
    def next_to(
        self,
        reference: Drawable,
        direction: Direction,
        spacing: float = 0.24,
        aligned_edge: Optional[AnchorName | Anchor] = None,
    ) -> Self:
        """Apply next to to this drawable and return the result.

        Example:
            result = drawable.next_to(reference, Direction.RIGHT)
        """
        ...
    def align_to(
        self,
        reference: Drawable,
        target_anchor: AnchorName | Anchor,
        reference_anchor: Optional[AnchorName | Anchor] = None,
    ) -> Self:
        """Apply align to to this drawable and return the result.

        Example:
            result = drawable.align_to(reference, Anchor.CENTER)
        """
        ...
    def to_edge(self, direction: Direction, buff: float = 0.24) -> Self:
        """Apply to edge to this drawable and return the result.

        Example:
            result = drawable.to_edge(Direction.RIGHT)
        """
        ...
    def to_corner(self, corner: AnchorName | Anchor, buff: float = 0.24) -> Self:
        """Apply to corner to this drawable and return the result.

        Example:
            result = drawable.to_corner(Anchor.CENTER)
        """
        ...
    def animated_boundary(self, colors: Sequence[ColorLike], *, cycle_rate: float = 0.5, width: float = 0.04, padding: Optional[Padding] = None, corner_radius: float = 0.08) -> Drawable:
        """Draw a live frame around this drawable whose stroke cycles through ``colors``.

        ``cycle_rate`` is the turns through the whole list per second from the
        timeline cursor on (the last color blends back into the first);
        ``width`` is the stroke width in scene units. The frame is a new
        drawable, visible right away and following this one's bounds,
        ``padding`` away (0.12 by default): animate it like any drawable to
        fade it in. Fewer than two colors, a non-positive ``width`` or a
        non-finite ``cycle_rate`` raises ``ValueError``.

        Example:
            border = card.animated_boundary([BLUE, PURPLE, CYAN], cycle_rate=0.5)
        """
        ...
    # Reactive methods
    def drive(self, channel: Literal["scale", "rotation", "opacity", "x", "y", "fill"], value: Falloff | FalloffColor) -> None:
        """Connect a ``Falloff`` to a channel of this drawable, or of each member of this group.

        It applies from the timeline cursor on, until ``clear_drive``.
        ``"scale"`` and ``"opacity"`` multiply the authored value, ``"rotation"``
        adds radians and ``"x"`` or ``"y"`` add scene units; each takes a
        ``Falloff``. ``"fill"`` takes the ``FalloffColor`` of
        ``Falloff.gradient`` and replaces the fill color. The authored values
        stay untouched, and several drives on one channel combine. An unknown
        channel raises ``ValueError`` and a value of the wrong type raises
        ``TypeError``.

        Example:
            grid.drive("scale", Falloff.distance(cursor, radius=2).remap(1.0, 1.8))
        """
        ...
    def look_at(self, target: Drawable | tuple[float, float], *, offset: float = 0.0) -> None:
        """Turn this drawable, or each member of this group, to point its x axis at ``target``.

        ``target`` is a drawable, followed wherever it moves, or an ``(x, y)``
        point; ``offset`` adds radians, for shapes that point elsewhere. It
        applies from the timeline cursor on, until ``clear_drive``.

        Example:
            arrows.look_at(cursor)
        """
        ...
    def clear_drive(self) -> None:
        """End every ``drive`` and ``look_at`` of this drawable, or of the members of this group, at the cursor.

        A ``drive`` stops adding its offset, so the drawable returns to its own
        state. A ``look_at`` leaves the drawable turned as it was at the
        cursor: the turn, measured on the authored positions, joins its
        rotation (a target moved only by an updater may end slightly off).
        """
        ...
    def add_updater(self, updater: Updater) -> None:
        """Use add updater on this Drawable or create the requested value.

        Example:
            drawable.add_updater(Updater.orbit(0.0, 0.0, 100.0, 1.0))
        """
        ...
    def add_updater_fn(
        self,
        callback: Callable[
            [tuple[float, float, float], float, float],
            tuple[float, float, float] | Sequence[float],
        ],
        *,
        reset: Callable[[], None] | None = None,
        fixed_dt: float | None = None,
    ) -> Drawable:
        """Attach a Python position updater or a deterministic simulation.

        ``callback(position, dt, elapsed)`` returns the new local ``(x, y, z)``
        position. For stateful simulations, provide both ``reset`` and a positive
        ``fixed_dt``. Gaanim calls ``reset()`` before replaying fixed substeps for
        timeline seeks and exports. Fixed-step simulations run before ordinary
        callbacks, so dependent force parameters and labels observe the rebuilt
        state in the same frame.

        Example:
            bob.add_updater_fn(step, reset=reset_state, fixed_dt=1 / 240)
        """
        ...
    def remove_updater(self) -> None:
        """Use remove updater on this Drawable or create the requested value.

        Example:
            drawable.remove_updater()
        """
        ...
    def drive_from_samples(
        self,
        times: Sequence[float],
        values: Sequence[float] | Sequence[tuple[float, float]] | Sequence[tuple[float, float, float, float]],
        property: Literal["x", "y", "xy", "z", "rotation", "orientation", "scale", "opacity", "signal", "fill"] = "x",
        *,
        interpolation: Literal["linear", "step"] = "linear",
        scale: float = 1.0,
        offset: float = 0.0,
        colors: Sequence[ColorLike] | None = None,
        domain: tuple[float, float] | None = None,
        absolute: bool = False,
    ) -> Drawable:
        """Drive a property along a sampled ``(times, values)`` series natively.

        Evaluated as a pure function of timeline time — no per-frame Python
        callbacks, exact under seeks and paused scrubbing. Translation axes
        and ``rotation`` are relative to the authored pose
        (``base + offset + scale * sample``); ``scale``, ``opacity``, and
        ``signal`` are absolute (``offset + scale * sample``). ``times`` are
        relative to the timeline cursor where this call is made. Before that
        cursor the series leaves the channel to earlier animations, so a
        ``fade_in`` followed by an ``"opacity"`` series shows the fade; between
        and after its samples it holds the first/last value. Each property is
        an independent channel: driving ``"x"`` and then ``"y"`` keeps both,
        while driving the same property again takes over from the new cursor
        (or replaces a series made at the same cursor). Detach with
        ``remove_updater()``. Translations are in the units of the drawable's
        parent: for a node of a glTF model (``part``), the file's units, so
        the model's ``scale_to`` scales the motion too.

        Example:
            times = [i * 0.02 for i in range(len(accel))]
            building.drive_from_samples(times, accel, "x", scale=520.0)

        ``property="xy"`` takes ``(x, y)`` pairs (tuples or two-element lists)
        and drives both translation axes at once, as the ``"x"`` and ``"y"``
        channels; ``scale`` and ``offset`` apply to both. Both series are
        validated before either is attached. Scalars with ``"xy"``, or pairs
        with another property, raise ``ValueError``::

            path = [(math.cos(t), math.sin(t)) for t in times]
            probe.drive_from_samples(times, path, "xy", scale=2.0)

        ``property="fill"`` colors the fill of this drawable, and of the members
        of a group that have one. It requires ``colors`` (at least two, evenly
        spaced over ``domain``); the value ``offset + scale * sample`` is read
        in ``domain``, the series' range by default, and clamps to its end
        colors. ``colors`` or ``domain`` with another property, fewer than two
        colors, or a domain without ``low < high`` raise ``ValueError``::

            car.drive_from_samples(times, speed, "fill",
                                   colors=["#ef4444", "#facc15", "#22c55e"], domain=(0, 30))

        ``absolute=True`` reads translation and ``rotation`` samples as
        positions and angles of their own, ``offset + scale * sample``, in
        the parent's coordinates (the scene's for a top-level drawable),
        so a computed trajectory needs no subtraction of the starting pose.
        Other properties are absolute already::

            path = [ring_point(p) for p in positions]
            car.drive_from_samples(times, path, "xy", absolute=True)

        ``property="orientation"`` turns the drawable in 3D: each value is a
        ``(w, x, y, z)`` quaternion (normalized for you), its orientation in
        the parent's frame at that time, whatever the authored one; between
        samples ``"linear"`` turns the shorter way (slerp). It suits a rigid
        body from a simulation, whatever Euler convention computed it, with
        no Python per frame. ``scale`` and ``offset`` do not apply and raise
        ``ValueError``, as does a zero or non-finite quaternion::

            top.drive_from_samples(times, quaternions, "orientation")
        """
        ...
    def bind_y_from(self, source: Drawable) -> None:
        """Copy the Y of ``source`` every frame and defer this visual until its entry animation is played.

        The copy sees ``source`` wherever it is placed that frame: animated,
        moved by an updater, or positioned with ``follow``.

        Example:
            drawable.bind_y_from(source)
        """
        ...
    def bind_x_from(self, source: Drawable) -> None:
        """Copy the X of ``source`` every frame and defer this visual until its entry animation is played.

        The copy sees ``source`` wherever it is placed that frame: animated,
        moved by an updater, or positioned with ``follow``.

        Example:
            drawable.bind_x_from(source)
        """
        ...
    def attach_to(self, source: Drawable) -> None:
        """Attach and defer this visual until its entry animation is played.

        Example:
            drawable.attach_to(source)
        """
        ...
    def follow_to(self, source: Drawable, offset: tuple[float, float]) -> None:
        """Follow and defer this visual until its entry animation is played.

        Example:
            drawable.follow_to(source, (0.0, 0.0))
        """
        ...
    def follow(self, source: Endpoint, *, offset: tuple[float, float] = (0.0, 0.0), offset_space: Literal["world", "local"] = "world", delay: float = 0.0, anchor: AnchorName | Anchor | None = None) -> Self:
        """Follow any endpoint in the same frame and return this drawable.

        World offsets remain screen-aligned; local offsets rotate and scale with
        drawable or anchored sources. Non-finite offsets and invalid modes error.
        The drawable stays hidden until its entry animation is played. Without
        ``delay`` the follow starts at the cursor, so earlier animations of this
        drawable still play.

        With ``anchor``, the selected point on this drawable's local bounds
        follows the source plus the offset. For a HUD label following a
        projected point, the offset is in HUD units. Supplying an anchor
        with a positive ``delay`` raises ValueError.

        ``delay`` (seconds) places this drawable where a Drawable ``source``
        was ``delay`` seconds earlier, like After Effects'
        ``valueAtTime(time - delay)``: chain followers with growing delays
        for trails and tails (overlapping action). The leader's animations
        are re-evaluated at ``t - delay`` on every frame, so any seek
        reproduces the trail without accumulated state. The leader may itself
        follow another drawable (``follow`` with or without ``delay``,
        ``follow_to``, ``attach_to``), so followers of followers trail one
        another; anchor and expression endpoints further up such a chain are
        read undelayed. Until the current
        segment has run for ``delay`` seconds the follower holds the
        leader's position at the segment start. A positive ``delay`` needs a
        Drawable ``source`` (``TypeError`` otherwise); a negative or
        non-finite one raises ``ValueError``.

        Example:
            for i, dot in enumerate(dots):
                dot.follow(leader, delay=0.06 * (i + 1))
        """
        ...
    def bind_rotation_from(self, source: Drawable, *, ratio: float = 1.0, phase: float = 0.0) -> Self:
        """Copy source world rotation using ``source * ratio + phase`` in radians.

        The source turns by its own rotation and its parents', a spinning
        ``Updater.rotate`` and a ``rotate_to(Parameter)`` included.
        """
        ...
    def bind_translation_from_rotation(self, source: Drawable, *, axis: Optional[Direction] = None, scale: float = 1.0) -> Self:
        """Translate along an axis by source rotation delta times ``scale``.

        Whole turns count: a wheel turned by ``rotate_to(Parameter)`` or a
        spinning ``Updater.rotate`` keeps pushing past half a turn. Other
        rotations count up to two turns either way.
        """
        ...
    def bind_position_from(self, source: Drawable, axes: str = "xy") -> None:
        """Bind position and defer this visual until its entry animation is played.

        Example:
            drawable.bind_position_from(source)
        """
        ...
    # Axes coordinate mapping and graph helpers (only valid when self is an axes)
class Dimension(Drawable):
    """Reactive technical dimension with independently styleable parts."""
    @property
    def line(self) -> Drawable: ...
    @property
    def extensions(self) -> Drawable:
        """Return the reactive extension-line group for independent styling."""
        ...
    @property
    def label(self) -> Optional[Drawable]: ...
    @property
    def number(self) -> Optional[Drawable]: ...
    @property
    def unit(self) -> Optional[Drawable]: ...

class AngleDimension(Drawable):
    """Reactive angular dimension with separately styleable visual and text parts."""
    @property
    def arc(self) -> Drawable: ...
    @property
    def arrows(self) -> Drawable: ...
    @property
    def extensions(self) -> Drawable: ...
    @property
    def label(self) -> Optional[Drawable]: ...
    @property
    def number(self) -> Optional[Drawable]: ...
    @property
    def unit(self) -> Optional[Drawable]: ...

class SurroundingRect(Drawable):
    """Live axis-aligned frame around drawable or text-selection bounds.

    The frame follows its current targets after movement, scaling, rotation,
    or layout. Its path and transform are owned by the binding; use
    :meth:`retarget` instead of positional or geometric Drawable operations.
    Visual styling, create/write, fade, opacity, and effects remain available.
    """
    def retarget(
        self,
        targets: Drawable | TextSelection | Sequence[Drawable | TextSelection],
    ) -> Anim:
        """Tween all four frame edges to new live targets and keep following them.

        Configure timing afterward with ``duration`` and ``easing``. The
        returned animation remains pure until passed to ``Scene.play``.
        Empty, foreign-scene, or invalid targets raise ``ValueError`` or
        ``TypeError``.
        """
        ...

class ParallaxLayer(Drawable):
    """A 2.5D parallax layer created by ``Scene.layer``.

    Its members move by ``1 / depth`` of the orthographic camera's pan, so a
    far layer drifts slowly behind the scene and a near one sweeps past in
    front. The layer itself is a Drawable: move, fade or animate it to act on
    all its members at once.
    """
    def add(self, drawable: Drawable, *others: Drawable) -> Self:
        """Move drawables into the layer, keeping their current place; returns the layer.

        Adding a drawable to a second layer moves it there. A drawable from
        another scene, the layer itself or another layer raise ``ValueError``.

        Example:
            far = scene.layer(depth=3.0)
            far.add(scene.geometry.circle(1.0).move_to(4, 2))
        """
        ...
    @property
    def depth(self) -> float:
        """The depth the layer was created with."""
        ...

class ForceVector(Drawable):
    """Reactive force/vector with independently styleable shaft, solid head, and readout parts."""
    @property
    def shaft(self) -> Drawable: ...
    @property
    def head(self) -> Drawable: ...
    @property
    def label(self) -> Optional[Drawable]: ...
    @property
    def number(self) -> Optional[Drawable]: ...
    @property
    def unit(self) -> Optional[Drawable]: ...

class Support(Drawable):
    """Editorial mechanical support with independently styleable vector parts."""
    @property
    def joint(self) -> Drawable: ...
    @property
    def body(self) -> Drawable: ...
    @property
    def ground(self) -> Drawable: ...
    @property
    def rollers(self) -> Drawable: ...
    @property
    def guides(self) -> Drawable: ...
    @property
    def hatching(self) -> Drawable: ...

Endpoint: TypeAlias = Drawable | AnchorPoint | PointRef | tuple[float, float] | tuple[float, float, float]
ScalarSource: TypeAlias = float | Parameter | Variable | Computed | TimeInput
Endpoint3D: TypeAlias = Endpoint | tuple[ScalarSource, ScalarSource, ScalarSource]
AngleRay: TypeAlias = Direction | Endpoint

class Material3D:
    """Material of a lit 3D primitive; its numeric properties interpolate in linear space."""
    def __init__(
        self,
        color: ColorLike = WHITE,
        roughness: float = 0.55,
        metallic: float = 0.0,
        emissive: Optional[ColorLike] = None,
        emissive_strength: float = 0.0,
        outline: Optional[ColorLike] = None,
        outline_width: float = 0.03,
    ) -> None:
        """A material; with ``outline``, the mesh's silhouette and folds are
        drawn in that color, ``outline_width`` scene units wide, as the
        contour of an illustration. An outline animates with the material.
        A negative or non-finite width raises ``ValueError``.
        """
        ...
    def outlined(self, color: ColorLike, width: float = 0.03) -> Material3D:
        """This material with an outline of ``color``, ``width`` scene units wide.

        Example:
            cube = scene.geometry.cube(1.5, material=Material3D.matte(accent).outlined(ink))
        """
        ...
    @staticmethod
    def matte(color: ColorLike = WHITE) -> Material3D: ...
    @staticmethod
    def metal(color: ColorLike = WHITE) -> Material3D: ...
    @staticmethod
    def emissive(color: ColorLike = WHITE, strength: float = 1.0) -> Material3D: ...
    @property
    def color(self) -> Color: ...
    @property
    def roughness(self) -> float: ...
    @property
    def metallic(self) -> float: ...
    @property
    def emissive_color(self) -> Color: ...
    @property
    def emissive_strength(self) -> float: ...
    @property
    def outline(self) -> Color: ...
    @property
    def outline_width(self) -> float: ...

class Primitive3D(Drawable):
    """Indexed 3D mesh with an animatable material, lit and drawn by Vello."""
    def material(self, material: Material3D) -> Self: ...

TextRole: TypeAlias = Literal["title", "subtitle", "kicker", "heading", "body", "caption", "label", "code", "math"]
TextWrap: TypeAlias = Literal["auto", False] | float
TextAlign: TypeAlias = Literal["left", "center", "right", "justify"]
TextOverflow: TypeAlias = Literal["visible", "clip", "ellipsis"]
TextBox: TypeAlias = Literal["line", "cap", "ink"]
TextDirection: TypeAlias = Literal["auto", "ltr", "rtl"]

class TextStyle:
    """Reusable visual and metric text style without outer box layout."""
    def __init__(
        self,
        *,
        font: Optional[str] = None,
        math_font: Optional[str] = None,
        fallbacks: Sequence[str] = (),
        size: Optional[float] = None,
        weight: Optional[int] = None,
        italic: Optional[bool] = None,
        color: Optional[ColorLike] = None,
        stroke: Optional[ColorLike] = None,
        stroke_width: Optional[float] = None,
        opacity: Optional[float] = None,
        letter_spacing: Optional[float] = None,
        word_spacing: Optional[float] = None,
        decorations: Sequence[str] = (),
        baseline: Optional[float] = None,
    ) -> None:
        """Create a reusable typography overlay.

        Sizes and spacing use scene units. Invalid non-positive sizes
        raise ``ValueError``. Outer width, height, padding, fit, and growth are
        intentionally controlled by boxes.

        As the root style of a text it covers every glyph, and in a ``part``
        only the part's: ``stroke`` outlines the glyphs ``stroke_width`` wide
        (0.02 when only ``stroke`` is given), ``letter_spacing`` and
        ``word_spacing`` add space between glyphs and words, ``decorations``
        underline or strike them, and a positive ``baseline`` raises them
        within their line. ``opacity`` applies to the whole text.

        Example:
            body = TextStyle(font="Inter", size=0.32, color=WHITE)
        """
        ...
    @property
    def size(self) -> Optional[float]:
        """The size this style sets, in scene units, or ``None`` to keep the role's."""
        ...

class TextFlow:
    """Reusable internal line-composition options for Text."""
    def __init__(
        self,
        *,
        wrap: TextWrap = "auto",
        align: TextAlign = "left",
        line_spacing: float = 1.0,
        max_lines: Optional[int] = None,
        overflow: TextOverflow = "clip",
        direction: TextDirection = "auto",
        hyphenate: bool = False,
        lang: Optional[str] = None,
        text_box: TextBox = "line",
    ) -> None:
        """Configure wrapping and line composition inside a measured Text leaf.

        ``"auto"`` consumes the width offered by its box or the safe frame;
        ``False`` keeps one line except for explicit newlines; a number caps the
        typographic width. ``lang`` is a lowercase ISO 639 code (``"es"``,
        ``"en"``, …) that selects the hyphenation patterns used with
        ``hyphenate=True``; ``None`` keeps Typst's English default. Invalid
        widths, spacing, line counts, or language codes raise ``ValueError``.

        ``line_spacing`` is the distance between baselines in multiples of the
        font size, like CSS ``line-height``: 1.2 puts them 1.2 sizes apart.
        The default 1.0 puts them one size apart, tight but without overlap;
        raise it for long paragraphs.

        ``max_lines`` limits the text to that many lines: ``overflow="clip"``
        keeps the words that fit (a first word too long for the lines is cut
        between characters), ``"ellipsis"`` ends them with ``…``, and
        ``"visible"`` draws every line.

        ``text_box`` is the box a layout measures and places the text by, like
        CSS ``text-box``: ``"line"`` spans full lines (ascent to descent),
        ``"cap"`` runs from the capital height to the baseline of a single
        line so capitals meet a box edge, and ``"ink"`` hugs the glyphs.
        ``$...$`` formulas always use their ink.

        Example:
            flow = TextFlow(wrap="auto", align="justify", line_spacing=1.25)
            spanish = TextFlow(wrap=4.0, align="justify", hyphenate=True, lang="es")
        """
        ...

class TextPart:
    """Immutable named subtree created by :func:`part`."""

class TextParts:
    """Immutable ordered group of plain named parts created by :func:`parts`."""

TextContent: TypeAlias = str | TextPart | TextParts

def parts(mapping: Optional[Mapping[str, str]] = None, /, **content: str) -> TextParts:
    """Build an ordered group of plain semantic text parts.

    Name the parts either with a mapping, like :func:`part` takes its name as
    a string, or with keyword arguments as a shortcut. A mapping keeps its
    insertion order and accepts names that are not Python identifiers, such as
    ``"tb:dist"`` or ``"x-1"``. Inside ``$...$`` math, adjacent parts are
    separated as distinct Typst tokens while retaining Typst's native tight
    spacing. Use explicit ``part`` values when local styling or nested content
    is needed. Calling ``parts()`` without entries, mixing a mapping with
    keyword entries, repeating a name, using an empty name, or producing
    wholly empty content raises ``ValueError``; a non-mapping positional
    argument, a non-string name, or a non-string value raises ``TypeError``.

    Example:
        terms = parts(mass="m", gravity="g sin(theta)")
        labels = parts({"tb:dist": "d", "x-1": "x"})
        equation = scene.text("$", terms, "$")
    """
    ...

def quantity(
    value: int | float,
    unit: str = "",
    *,
    decimals: Optional[int] = None,
    decimal_separator: str = ".",
) -> str:
    """Typst math for a number with its unit, like LaTeX's siunitx.

    The number and the unit are separated by a thin space (except ``°``,
    ``′`` and ``″``), unit symbols are upright, ``^`` writes exponents and
    ``/`` a slash instead of a fraction, so ``1 m³`` and ``181 L`` are spaced
    alike. ``unit`` lists factors separated by spaces, ``*``, ``·`` or
    ``.``: ``"kg m/s^2"``, ``"s^-1"``, ``"°C"``. ``decimals`` fixes the
    decimal places and ``decimal_separator`` replaces the point. Use the
    result as content of ``scene.text.equation``. A malformed unit raises
    ``ValueError``.

    Example:
        scene.text.equation("V =", quantity(1, "m^3"), "=", quantity(1000, "L"))
    """
    ...

def part(
    name: str,
    *content: TextContent,
    style: Optional[TextStyle] = None,
    font: Optional[str] = None,
    math_font: Optional[str] = None,
    size: Optional[float] = None,
    weight: Optional[int] = None,
    italic: Optional[bool] = None,
    color: Optional[ColorLike] = None,
    opacity: Optional[float] = None,
    letter_spacing: Optional[float] = None,
    word_spacing: Optional[float] = None,
    baseline: Optional[float] = None,
) -> TextPart:
    """Build a composable semantic text part with optional local style.

    Names must be non-empty and unique among siblings. Nested parts keep a
    stable semantic path used by selections and text transitions. Within
    ``$...$``, whitespace written at a content/part boundary becomes visible
    mathematical spacing instead of being discarded by Typst.

    Example:
        formula = part("formula", "$E = ", part("mass", "m", color=GOLD), " c^2$")
    """
    ...

class TextSelectionAnimation:
    """Pure typed proxy for one text selection."""
    def fill(self, color: ColorLike) -> Anim: ...
    def opacity(self, value: float) -> Anim: ...
    def indicate(self) -> Anim:
        """Swell the selected glyphs by 1.2 and tint them with the theme's ``"accent"`` (its ``"foreground"`` for glyphs in the accent), then return to rest."""
        ...
    def wiggle(self) -> Anim:
        """Shake the selected glyphs sideways together, as ``Anim.wiggle()``."""
        ...
    def flash_around(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, padding: Optional[Padding] = None, corner_radius: float = 0.08, time_width: float = 0.4) -> Anim:
        """Sweep a bright window around a frame drawn around the selected glyphs (see ``Anim.flash_around``)."""
        ...
    def flash_under(self, *, color: Optional[ColorLike] = None, width: Optional[float] = None, gap: float = 0.06, overhang: float = 0.04, time_width: float = 0.5) -> Anim:
        """Sweep a bright window along a line under the selected glyphs (see ``Anim.flash_under``)."""
        ...
    def pulse(self) -> Anim:
        """Swell the selected glyphs twice, like a heartbeat, without tinting them."""
        ...
    def wave(self) -> Anim:
        """Lift the selected glyphs a third of their height and settle them, one after another."""
        ...
    def highlight(self) -> Anim:
        """Tint the selected glyphs with the theme's ``"accent"`` (its ``"foreground"`` for glyphs in the accent) and back, without moving them."""
        ...
    def focus(self) -> Anim: ...
    def cancel(self) -> Anim: ...
    def reveal(
        self,
        style: Literal["fade", "wipe", "from_below", "slide_up", "slide_down", "slide_left", "slide_right", "scale", "blur", "pop", "bounce", "rotate", "flip", "drop", "scatter", "zoom"] = "fade",
        *,
        by: Optional[Literal["grapheme", "word", "line", "part"]] = None,
        mask: Optional[bool] = None,
        stagger: Optional[float] = None,
        order: Optional[Literal["forward", "reverse", "center", "random"]] = None,
        seed: Optional[int] = None,
    ) -> Anim:
        """Reveal only the selected glyphs, leaving the surrounding text in place.

        The default fades the selection together. The unit styles of
        ``Anim.reveal`` use only matching glyphs, grouped by line unless
        ``by`` is given. Masked slides, a 0.06 second stagger, forward order
        and seed 0 are the defaults. A stroke wipe (``"wipe"``) or a short
        rising fade (``"from_below"``) takes no unit options (TypeError).
        Unknown styles, units, orders or invalid staggers raise ValueError.

        Example:
            scene.play(title.words[1].animate.reveal("pop", by="grapheme"))
        """
        ...
    def conceal(
        self,
        style: Literal["fade", "wipe", "from_below", "slide_up", "slide_down", "slide_left", "slide_right", "scale", "blur", "pop", "bounce", "rotate", "flip", "drop", "scatter", "zoom"] = "fade",
        *,
        by: Optional[Literal["grapheme", "word", "line", "part"]] = None,
        mask: Optional[bool] = None,
        stagger: Optional[float] = None,
        order: Optional[Literal["forward", "reverse", "center", "random"]] = None,
        seed: Optional[int] = None,
    ) -> Anim:
        """Hide the selection in place, leaving the other glyphs visible.

        Accepts the styles, unit options, defaults and errors of the selection's
        ``reveal``. Slides keep moving in the same direction, ``"wipe"``
        undraws the strokes and ``"from_below"`` fades upward. The resulting
        Anim can be timed with ``duration`` and ``delay``.
        """
        ...
    def brace(self, label: str = "", *, above: bool = False) -> Anim:
        """Draw a brace under the selection (over it with ``above=True``) and fade in ``label``.

        The brace and label are new scene objects that stay after the
        animation, colored like the selected glyphs.

        Example:
            scene.play(eq["mass"].animate.brace("masa"))
        """
        ...
    def annotate(self, label: str, offset: tuple[float, float] = (0.0, 0.6)) -> Anim:
        """Place ``label`` at ``offset`` from the selection with a leader line.

        The line and label stay after the animation. Raises ``ValueError``
        for a non-finite offset.

        Example:
            scene.play(eq["c"].animate.annotate("velocidad de la luz", offset=(0, 0.6)))
        """
        ...
    def marker(
        self,
        color: ColorLike | None = None,
        *,
        skew: float = 0.05,
        blend: Literal["normal", "multiply"] = "normal",
        opacity: float = 0.45,
        padding: float | None = None,
    ) -> Anim:
        """Sweep a highlighter band behind each rendered line of the selection.

        Every line spanned by the selection gets one band that covers the
        full glyph height of that line plus ``padding`` (world units; ``None``
        uses 10% of the line height). Bands grow from the left edge, one line
        after another, sharing the animation duration by band length. On a
        rotated text, or one inside a rotated group, the bands follow its
        lines and turn with it. They are drawn behind the glyphs but above
        objects authored before the text, and stay on screen afterwards.

        ``color`` defaults to a highlighter yellow and its alpha is multiplied
        by ``opacity``. ``skew`` tilts each band in radians (positive rises to
        the right), capped so long lines stay covered. ``blend="multiply"``
        multiplies the band with the background, cards or panels under it,
        like ink on paper (it disappears on a black background);
        ``"normal"`` paints it over them. Raises ``ValueError`` for an
        unknown ``blend``, a non-finite ``skew``, ``opacity`` outside
        ``[0, 1]``, or a negative ``padding``.

        Example:
            scene.play(quote.words[3:6].animate.marker(YELLOW, skew=0.05))
        """
        ...
    def morph_to(self, target: TextSelection) -> Anim: ...
    def copy_to(self, target: TextSelection) -> Anim: ...

class TextSelection:
    """Deferred grapheme, word, line, or semantic-part selection.

    Mathematical animations first match the authored fragment literally. If
    that produces no glyphs, Typst symbol names, modifiers, shorthands, and
    prime syntax are resolved to their rendered Unicode through Typst Codex;
    for example, ``g sin(theta)`` targets the rendered ``g sin(θ)``.
    """
    def __getitem__(self, name: str) -> TextSelection: ...
    @property
    def annotate(self) -> Annotations:
        """Hand-drawn notations around the selected glyphs; see ``Annotations``.

        Example:
            scene.play([eq["rhs"].annotate.underline(color=RED).animate.create()])
        """
        ...
    def fill(self, color: ColorLike) -> TextSelection:
        """Persistently color selected glyphs and invalidate metric state if needed.

        Before the text is first shown this is the selection's declared
        color; afterwards the glyphs change color at the cursor, like any
        immediate setter. In mathematics, the selected part remains inside
        the same Typst equation, so changing its fill does not insert spacing
        or alter the positions of neighboring unstyled terms.

        Example:
            formula["mass"].fill(GOLD)
        """
        ...
    def marker(
        self,
        color: ColorLike | None = None,
        *,
        skew: float = 0.05,
        blend: Literal["normal", "multiply"] = "normal",
        opacity: float = 0.45,
        padding: float | None = None,
    ) -> TextSelection:
        """Place a highlighter band behind each selected line immediately.

        Static form of ``selection.animate.marker(...)`` with the same
        arguments and errors: the full bands appear at the current timeline
        cursor (the scene start during declaration) and stay on screen.
        Returns this selection for chaining.

        Example:
            quote.words[0:2].marker(opacity=0.35)
        """
        ...
    @property
    def animate(self) -> TextSelectionAnimation:
        """Return a pure animation proxy scoped to the selected glyphs.

        Only ``fill`` and ``opacity`` targets are supported; other
        property channels raise ``TypeError``.

        Example:
            scene.play([formula["mass"].animate.fill(RED).opacity(0.6)])
        """
        ...
class TextQuery:
    """Deferred indexable view over rendered text units.

    Words follow Unicode word boundaries, so punctuation is not a word. A
    grapheme, word, or line slice selects the rendered text from its first
    to its last unit, punctuation included, where the slice starts.
    """
    def __len__(self) -> int: ...
    def __contains__(self, value: str) -> bool: ...
    @overload
    def __getitem__(self, index: int) -> TextSelection: ...
    @overload
    def __getitem__(self, index: slice) -> TextSelection: ...

class TextAnimator:
    """Range selector over the units of one Text (After Effects-style text animator).

    Create it with ``Text.animator``, define the "out" state with ``set`` and
    play it with ``animate.sweep()``. Each unit's influence is evaluated
    natively from its position in ``order`` and the selector ``shape``, so
    seeks are exact and nothing calls back into Python per frame.
    """
    def set(
        self,
        *,
        offset: Optional[tuple[float, float]] = None,
        opacity: Optional[float] = None,
        scale: Optional[float] = None,
        rotation: Optional[float] = None,
        blur: Optional[float] = None,
        tracking: Optional[float] = None,
        color: Optional[ColorLike] = None,
    ) -> TextAnimator:
        """Define the state a unit reaches at full influence and return this animator.

        ``offset`` moves units in scene units, ``opacity`` (0..1) is
        absolute, ``scale`` and ``rotation`` (radians, clamped to less than
        half a turn) act around each unit's center, ``blur`` is a Gaussian
        sigma in scene units, ``tracking`` adds scene units between glyphs
        and ``color`` sets a solid fill. Omitted values keep what an earlier
        ``set`` defined; unset channels stay at rest. Sweeps capture the
        state when ``sweep()`` is called. Invalid values raise ``ValueError``.

        Example:
            wave = title.animator(by="grapheme", shape="smooth").set(offset=(0, -0.4), opacity=0.0)
        """
        ...
    @property
    def animate(self) -> TextAnimatorAnimation:
        """Typed proxy whose ``sweep()`` returns a composable ``Anim``."""
        ...

class TextAnimatorAnimation:
    """Animation proxy of a ``TextAnimator``."""
    def sweep(self, start: float = 0.0, end: float = 1.0, *, stagger: Optional[float] = None) -> Anim:
        """Move the selector range from ``start`` to ``end`` over the animation.

        ``0`` lies before the first unit and ``1`` after the last, so the
        default sweep crosses every unit once; ``sweep(1, 0)`` plays it
        backward. Units take their window in ``order``: with a reveal shape
        they move from the out state to rest, with ``"triangle"``/``"round"``
        a wave passes through them. ``stagger`` is the delay in seconds
        between units (``None`` staggers adaptively). ``easing`` eases each
        unit's transition (linear by default) and the result works in
        ``scene.play``, ``parallel``, ``sequence`` and ``stagger``. Entry
        sweeps hold their first frame until they start.

        Example:
            scene.play(wave.animate.sweep().duration(1.2))
        """
        ...

class Text(Drawable):
    """Structured, layout-measurable vector text and mathematics."""
    def copy(self) -> Text:
        """An independent copy of the text, still a ``Text``; see ``Drawable.copy``.

        Example:
            shadow = title.copy().fill(BLACK).opacity(0.3).shift_by(0.05, -0.05)
        """
        ...
    def glow(self, color: ColorLike, radius: float = 0.16, intensity: float = 1.0) -> Self:
        """Apply glow while preserving Text chaining and typographic placement.

        Example:
            title.glow(BLUE).move_to(0.0, 0.0)
        """
        ...
    def blur(self, sigma: float = 0.04) -> Self:
        """Blur the text by ``sigma``, keeping Text chaining and placement; ``0`` removes the blur.

        Example:
            label.blur(0.04).move_to(0.0, 0.0)
        """
        ...
    def shadow(
        self,
        color: ColorLike,
        x: float = 0.08,
        y: float = -0.08,
        blur: float = 0.06,
    ) -> Self:
        """Apply shadow while preserving Text chaining and typographic placement.

        Example:
            title.shadow(BLACK).move_to(0.0, 0.0)
        """
        ...
    def no_effects(self) -> Self:
        """Remove visual effects while preserving the specialized Text handle.

        Example:
            title.no_effects().move_to(0.0, 0.0)
        """
        ...
    def blend(self, mode: BlendModeName = "normal") -> Self:
        """Blend every glyph with what is beneath, preserving Text chaining.

        See ``Drawable.blend`` for the modes.

        Example:
            title.blend("overlay").move_to(0.0, 0.0)
        """
        ...
    def motion_blur(self, enabled: bool = True) -> Self:
        """Whether ``Canvas.motion_blur`` smears the text, preserving Text chaining.

        See ``Drawable.motion_blur``.

        Example:
            title.motion_blur(False).move_to(0.0, 3.0)
        """
        ...
    def post_process(self, enabled: bool = True) -> Self:
        """Whether the scene's post-process applies to the text, preserving Text chaining.

        See ``Drawable.post_process``.

        Example:
            caption.post_process(False).move_to(0.0, -3.5)
        """
        ...
    def echo(
        self,
        count: int = 5,
        *,
        delay: float = 0.04,
        decay: float = 0.6,
        hold: bool = False,
        start: Optional[float] = None,
        end: Optional[float] = None,
    ) -> Self:
        """Trail the text with fading copies of itself, preserving Text chaining.

        See ``Drawable.echo``; each glyph's copy replays that glyph's own
        animations, so per-glyph reveals echo glyph by glyph.

        Example:
            title.echo(3, delay=0.1, decay=0.5)
            scene.play([title.animate.write()])
        """
        ...
    @overload
    def __getitem__(self, name: str) -> TextSelection:
        """Select a top-level part by name, or else every literal occurrence of the text.

        Literal matching ignores case and whitespace like ``color_by``.
        A string that is neither a part name nor text in this ``Text``
        raises ``KeyError``.

        Example:
            scene.play(copy["no se generaliza"].animate.marker())
        """
        ...
    @overload
    def __getitem__(self, index: int | slice) -> TextSelection: ...
    @property
    def content(self) -> str:
        """The visible text, without markup delimiters or math dollars.

        Example:
            title = card.find(text="Título")
        """
        ...
    @property
    def graphemes(self) -> TextQuery: ...
    @property
    def words(self) -> TextQuery: ...
    @property
    def lines(self) -> TextQuery: ...
    @property
    def parts(self) -> TextQuery: ...
    def animator(
        self,
        by: Literal["grapheme", "word", "line", "part"] = "grapheme",
        shape: Literal["square", "ramp", "smooth", "ease_in", "ease_out", "triangle", "round"] = "smooth",
        order: Literal["forward", "reverse", "center", "random"] = "forward",
        seed: int = 0,
    ) -> TextAnimator:
        """Create a range animator over this text's graphemes, words, explicit lines or parts.

        ``shape`` is the selector profile: ``"square"``, ``"ramp"``,
        ``"smooth"``, ``"ease_in"`` and ``"ease_out"`` move each unit from the
        out state to rest (a reveal); ``"triangle"`` and ``"round"`` rise to
        the out state and settle back (a wave). ``order`` sets which unit the
        range reaches first; ``"random"`` is a permutation fixed by ``seed``.
        Units follow ``text.graphemes``/``words``/``lines``/``parts`` and
        punctuation joins its neighbor. Invalid names raise ``ValueError``.

        Example:
            wave = title.animator(by="grapheme", shape="smooth", order="forward", seed=0)
            wave.set(offset=(0, -0.4), opacity=0.0, scale=0.6, rotation=0.2)
            scene.play(wave.animate.sweep().duration(1.2))
        """
        ...
    def tracking(self, value: float) -> Self:
        """Set the extra space between neighboring glyphs to ``value`` scene units now.

        Glyphs shift along the baseline without a new layout, anchored at
        the left edge, center or right edge of each row according to the
        text alignment; ``0`` restores the layout spacing. Animate it with
        ``animate.tracking(value)``. Returns this Text.

        Example:
            title.tracking(0.4)
            scene.play(title.animate.tracking(0.0))
        """
        ...
    def path_offset(self, value: float) -> Self:
        """Shift a Text made by ``scene.text.on_path`` along its path now.

        ``value`` is a fraction of the path's length, as in
        ``animate.path_offset``. Declared before the first ``play`` it is the
        initial offset; later it cuts at the cursor. Returns this Text; a
        Text not made by ``on_path`` or a non-finite value raise ``ValueError``.

        Example:
            label = scene.text.on_path("ola", wave, align="center").path_offset(-0.2)
        """
        ...
    @overload
    @overload
    def move_to(self, reference: Drawable, /) -> Self: ...
    @overload
    def move_to(self, point: AnchorPoint, /) -> Self: ...
    @overload
    def move_to(
        self,
        x: ScalarSource,
        y: ScalarSource,
        anchor: Optional[AnchorName | Anchor | TextAnchor] = None,
    ) -> Self:
        """Place this Text and preserve its specialized handle.

        ``anchor`` may be passed positionally or by keyword.

        A single visual line defaults to ``TextAnchor.BASELINE_CENTER``. A
        multiline block defaults to its visual center. Explicit
        ``TextAnchor`` values align the first line's baseline; geometric
        ``Anchor`` values retain bounds-based placement, so ``Anchor.LEFT``
        puts the left edge at ``x`` and the vertical center at ``y`` without
        measuring ``bounds()``. When a text with
        explicit line breaks was created without ``flow`` or ``text_align``,
        an explicit anchor also aligns its lines: ``*_LEFT`` anchors left, ``*_RIGHT`` anchors right,
        and the others center. Layout-owned text raises
        ``LayoutOwnershipError``. Passing one ``Drawable`` aligns the
        text's visual center to the reference's center. Passing an
        ``AnchorPoint`` aligns the visual center to that transformed anchor;
        neither form creates a reactive follow relationship.

        Example:
            label.move_to(0.0, 0.4, TextAnchor.BASELINE_LEFT)
            label.move_to(marker)
            label.move_to(marker.anchor_point(Anchor.TOP))


        A reactive source binds this channel from the current cursor; another
        source replaces it and a numeric setter ends the binding reversibly.
        Sources must belong to this Scene. Animate the source Parameter while
        linked; direct animation or relative writes to this channel error.
        """
        ...
    def become(self, *content: TextContent, role: Optional[TextRole] = None, style: Optional[TextStyle] = None, flow: Optional[TextFlow] = None, markup: Optional[bool] = None) -> None:
        """Replace structured content while retaining Text identity and reflowing owners.

        The text version and all owning Layout snapshots are incremented.
        Once a free text has been shown, the new content replaces it at the
        cursor, placed as the text was declared (``move_to``, ``place``), and
        later animations of this Text act on it. ``markup=None`` keeps the
        current markup mode. An invalid delimiter or content tree raises
        ``ValueError``.

        Example:
            copy.become("Resultado: ", part("value", "$42$", color=GOLD))
        """
        ...

class Canvas:
    """Resolution-independent logical frame configuration owned by a Scene."""
    @property
    def frame_width(self) -> float:
        """Logical frame width; 16.0 for the default widescreen scene."""
        ...
    @property
    def frame_height(self) -> float:
        """Logical frame height; 9.0 for the default widescreen scene."""
        ...
    @property
    def aspect_ratio(self) -> float:
        """Logical frame width divided by height."""
        ...
    @property
    def safe_width(self) -> float:
        """Logical width remaining after left and right safe-area margins."""
        ...
    @property
    def safe_height(self) -> float:
        """Logical height remaining after top and bottom safe-area margins."""
        ...
    background: Optional[BackgroundLike]
    def motion_blur(self, shutter_angle: Optional[float] = 180.0, samples: int = 8, *, phase: Optional[float] = None) -> None:
        """Blur motion in exported frames and snapshots like a film camera.

        Every frame averages ``samples`` (2-64) sub-frames spread over the time
        its shutter is open: ``shutter_angle`` degrees of a frame (180 is the
        film standard, 360 blurs across the whole frame, up to 720). ``phase``
        is where the shutter opens relative to the frame time, in degrees of a
        frame; by default the shutter is centered on it. Sub-frames are exact
        timeline seeks averaged in linear light, so blurred exports are
        deterministic, and they never cross a segment cut. The shutter length
        follows the export frame rate (snapshots use 60 fps). ``None`` turns
        the blur off. The interactive preview stays sharp;
        rendering costs ``samples`` times as much. Keep a drawable sharp with
        ``drawable.motion_blur(False)``, and give a segment its own blur with
        ``Segment.motion_blur``.

        Example:
            scene.canvas.motion_blur(180, samples=12)
            title.motion_blur(False)
        """
        ...
    @property
    def post(self) -> Optional[PostProcess | list[PostProcess]]:
        """Return the scene post-process: ``None``, one ``PostProcess``, or a
        list of them when several are chained."""
        ...
    @post.setter
    def post(self, value: Optional[PostProcess | Sequence[PostProcess]]) -> None:
        """Replace the scene post-process; ``None`` or an empty list removes it.

        A sequence chains the passes in order: each one samples, through
        ``gaanim_scene``, what the previous pass wrote. Segments that set
        their own ``post`` keep their override, and
        ``drawable.post_process(False)`` keeps a drawable out of every pass.
        Uniforms that read values of another Scene raise ``ValueError``;
        anything else raises ``TypeError``.

        Example:
            scene.canvas.post = [PostProcess.grain(0.06), PostProcess.vignette(0.35)]
        """
        ...
    @property
    def theme(self) -> Optional[str]:
        """Name of the active built-in or custom theme; ``None`` without one.

        New scenes report ``"technical"``. Read-only: change it with
        ``set_theme``.
        """
        ...
    def set_theme(self, theme: ThemeName | Theme | None) -> None:
        """Apply a built-in color scheme or a custom Theme; ``None`` removes it.

        The theme background replaces the current one unless the scene was
        created with an explicit ``background=``. ``None`` leaves a plain
        canvas: white background (unless one was set explicitly) and white
        default text, shapes and axes, so give objects explicit colors.
        ``color`` and ``validate_theme`` raise ``ValueError`` without a theme.
        Unknown names raise ``ValueError``; other types raise ``TypeError``.

        Example:
            scene.canvas.set_theme("paper")
        """
        ...
    def set_fonts(
        self,
        *,
        font: Optional[str] = None,
        math_font: Optional[str] = None,
        code_font: Optional[str] = None,
    ) -> None:
        """Override canvas-wide prose, math, and code font families.

        Supplied values override theme typography while object-level font
        options still win. Omitted values keep their existing override, and
        an empty family raises ``ValueError``.

        Example:
            scene.canvas.set_fonts(
                font="Inter",
                math_font="New Computer Modern Math",
                code_font="JetBrains Mono",
            )
        """
        ...
    def color(self, role: str) -> Color:
        """Resolve a semantic color from the active theme.

        ``scene.colors.accent`` gives the same color with the role as an
        attribute, which editors complete and type checkers check. Raises
        ``ValueError`` for unknown roles or after ``set_theme(None)``.
        """
        ...
    def palette(self) -> Palette:
        """The active theme's categorical palette, to color your own categories like the charts.

        Example:
            colors = scene.canvas.palette().colors(len(teams))
        """
        ...
    def layout_token(self, name: str) -> float:
        """Resolve a spacing/layout token from the theme or default scale."""
        ...
    def validate_theme(self) -> list[str]:
        """Return readability warnings for the active theme; empty when it passes.

        Raises ``ValueError`` after ``set_theme(None)``.

        Example:
            result = scene.canvas.validate_theme()
        """
        ...
    def set_margin(self, margin: float) -> None:
        """Configure the canvas with set margin.

        Example:
            scene.canvas.set_margin(1.0)
        """
        ...
    def set_safe_area(
        self,
        *,
        top: float = 0.0,
        right: float = 0.0,
        bottom: float = 0.0,
        left: float = 0.0,
    ) -> None:
        """Configure the canvas with set safe area.

        Example:
            scene.canvas.set_safe_area()
        """
        ...
    def set_preset(self, name: Literal["widescreen", "vertical", "square"]) -> None:
        """Replace the logical frame and safe area with a named composition preset.

        Example:
            scene.canvas.set_preset("vertical")
        """
        ...
class Segment:
    def bind(self, **slots: Any) -> Box:
        """Bind this segment's template slots and return its root Box.

        Missing or extra slots raise ``TypeError``; a segment without a
        template raises ``ValueError``.
        """
        ...
    def motion_blur(self, shutter_angle: Optional[float] = 180.0, samples: int = 8, *, phase: Optional[float] = None) -> Segment:
        """Blur this segment's motion in exported frames and snapshots, in place of the scene's.

        The arguments work as in ``scene.canvas.motion_blur``; ``None`` keeps
        the segment sharp. Segments without their own blur use the scene's,
        so each segment can compare a shutter angle or phase. A frame on a
        cut belongs to the segment it enters. Returns the segment; a value
        out of range raises ``ValueError``.

        Example:
            scene.segment("wide").motion_blur(360, samples=16)
        """
        ...

class Bounds:
    """A drawable's box in scene units, returned by ``Drawable.bounds()``."""
    @property
    def x(self) -> float:
        """x of the box center."""
        ...
    @property
    def y(self) -> float:
        """y of the box center."""
        ...
    @property
    def left(self) -> float: ...
    @property
    def right(self) -> float: ...
    @property
    def bottom(self) -> float: ...
    @property
    def top(self) -> float: ...
    @property
    def width(self) -> float:
        """``right - left``."""
        ...
    @property
    def height(self) -> float:
        """``top - bottom``."""
        ...
    @property
    def center(self) -> tuple[float, float]:
        """Middle of the box, usable with ``move_to(*box.center)``."""
        ...

class SceneStop:
    """An interactive stop authored with ``scene.stop``."""
    @property
    def name(self) -> Optional[str]: ...
    @property
    def time(self) -> float:
        """Absolute timeline time in seconds."""
        ...
    @property
    def segment(self) -> str:
        """Name of the segment containing the stop."""
        ...
    @property
    def loop_duration(self) -> Optional[float]:
        """Length of the ambient loop set with ``stop(loop=...)``, if any."""
        ...

class SceneMarker:
    """A named timeline instant authored with ``scene.marker``."""
    @property
    def name(self) -> str:
        """Unique marker name, usable with ``gaanim export --from/--to``."""
        ...
    @property
    def time(self) -> float:
        """Absolute timeline time in seconds."""
        ...
    @property
    def segment(self) -> str:
        """Name of the segment active when the marker was authored."""
        ...

class CameraState:
    """Opaque reusable authored camera state owned by one Scene.

    States are created by ``Camera.state_2d``, ``Camera.state_3d``,
    ``Camera.capture``, or ``Camera.save`` and are consumed by ``Camera.to``.
    """
    ...

class CameraConstraint:
    """Persistent native camera binding with timeline-recorded activation."""
    def enable(self) -> None:
        """Enable the binding at the current timeline cursor."""
        ...
    def disable(self) -> None:
        """Disable the binding at the current timeline cursor."""
        ...

class Camera:
    @property
    def animate(self) -> CameraAnimation: ...
    def state_2d(self, center: tuple[float, float] = (0.0, 0.0), zoom: float = 1.0, rotation: float = 0.0) -> CameraState: ...
    def state_3d(
        self,
        eye: tuple[float, float, float],
        target: tuple[float, float, float],
        up: Optional[tuple[float, float, float]] = None,
        fov_y: float = 0.7853981633974483,
        near: float = 0.1,
        far: float = 1000.0,
        *,
        screen_offset: tuple[float, float] = (0.0, 0.0),
    ) -> CameraState:
        """A perspective camera state looking from ``eye`` at ``target``.

        ``up`` is the scene's up axis (``Scene(up=)``) by default.

        ``screen_offset`` draws ``target`` that far from the middle of the
        frame, in scene units, as ``screen_offset`` sets it; ``to`` moves
        the offset with the rest of the state. Invalid values raise
        ``ValueError``.
        """
        ...
    def state_orbit(
        self,
        target: tuple[float, float, float],
        azimuth: float,
        elevation: float,
        *,
        distance: Optional[float] = None,
        scale: Optional[float] = None,
        up: Optional[tuple[float, float, float]] = None,
        fov_y: float = 0.7853981633974483,
        near: float = 0.1,
        far: float = 1000.0,
        screen_offset: tuple[float, float] = (0.0, 0.0),
    ) -> CameraState:
        """A perspective camera state looking at ``target`` from around it.

        ``azimuth`` turns the eye about ``up`` (the scene's up axis by
        default), in radians, from the side the default camera looks from
        (+z with y up, -y with z up) toward +x;
        ``elevation`` raises it above the plane across ``up``, up to a
        quarter turn, where it looks straight down and the azimuth turns the
        view. Give ``distance``, the eye's distance in world units, or
        ``scale``, the scene units one world unit spans across the plane
        through ``target``, which sets the distance from ``fov_y`` and the
        frame's height. ``screen_offset`` is as in ``state_3d``. Both or
        neither of ``distance`` and ``scale``, a non-positive one, or a zero
        ``up`` raise ``ValueError``.

        Example:
            plan = scene.camera.state_orbit((0, 0, 0), 0.0, math.pi / 2, scale=0.6)
            corner = scene.camera.state_orbit((0, 1, 0), math.radians(35),
                                              math.radians(25), scale=0.8)
            scene.play([scene.camera.animate.to(corner, path="orbit")], duration=2)
        """
        ...
    def capture(self) -> CameraState: ...
    def project(self, point: tuple[float, float, float], state: CameraState) -> tuple[float, float]:
        """Where a camera in ``state`` draws the world ``point`` on the frame.

        The result is in HUD units, the ones ``hud()`` drawables are placed
        in: scene units of the unmoved camera, from the frame's center, y
        up. ``scene.text("A").hud().move_to(*scene.camera.project(p, top))``
        puts a label over ``p`` as seen from ``top``. Only a state from
        ``state_2d`` or ``state_3d`` is known while the scene is written; a
        captured or saved one, a state of another scene or a non-finite
        point raise ``ValueError``. A point behind a perspective camera is
        drawn on its near plane, toward its side.

        Example:
            top = scene.camera.state_3d(eye=(0, 20, 0.01), target=(0, 0, 0))
            x, y = scene.camera.project((2, 0, 1), top)
        """
        ...
    def screen_point(self, target: Endpoint, *, anchor: AnchorName | Anchor | None = None) -> PointRef:
        """A point that is, every frame, where the main camera draws ``target`` on the frame.

        It is in HUD units, so a HUD drawable that follows it stays over
        ``target`` however the camera moves, also when it looks at the scene
        from an angle or in perspective: ``label.hud().follow(
        scene.camera.screen_point(ball))``. ``target`` is any endpoint, a 3D
        point or a drawable. A drawable that is not ``hud()`` would place
        the point in the scene instead, where a moving 2D camera shifts it.

        With ``anchor``, the target must be a Drawable in this Scene.
        The anchor selects an edge, corner or center of its projected
        bounding rectangle. Native meshes use their vertices. Other
        drawables use their bounds, and groups include their descendants.
        A target that is not a Drawable raises TypeError.

        Example:
            tag = scene.text("ball").hud()
            tag.follow(scene.camera.screen_point(ball, anchor=Anchor.TOP),
                       anchor=Anchor.BOTTOM, offset=(0, 0.2))
        """
        ...
    def save(self, name: str) -> CameraState: ...
    def to(self, state: CameraState) -> Camera: ...
    def restore(self, name: str) -> Camera: ...
    @overload
    def pan_to(self, x: float, y: float) -> Camera: ...
    @overload
    def pan_to(self, target: Endpoint) -> Camera: ...
    def zoom_to(self, zoom: ScalarSource) -> Camera: ...
    def frame_to(self, targets: Drawable | Sequence[Drawable], margin: float | tuple[float, float] | tuple[float, float, float, float] | None = None, *, dynamic: bool = False) -> Camera:
        """Cut to the pose that fits ``targets`` with ``margin`` and return the camera.

        ``margin`` works as in ``CameraAnimation.frame_to``: half a scene unit
        on every side when omitted.
        """
        ...
    def rotate_to(self, angle: ScalarSource) -> Camera: ...
    def look_at(self, eye: Optional[Endpoint3D], target: Endpoint3D, up: Optional[tuple[float, float, float]] = None) -> Camera: ...
    def perspective(self, fov_y: float, near: float = 0.1, far: float = 1000.0) -> Camera: ...
    def depth_of_field(
        self,
        focus: Optional[float] = None,
        *,
        aperture: Optional[float] = None,
        max_blur: Optional[float] = None,
    ) -> Camera:
        """Set the depth of field of parallax layers and 3D content at the cursor; returns the camera.

        Each layer created with ``Scene.layer`` blurs by its circle of
        confusion, ``aperture * |1 - focus / depth|`` scene units, at most
        ``max_blur``: layers at the ``focus`` depth stay sharp and the blur
        grows with the distance from it in either direction (a layer at
        ``math.inf`` blurs by ``aperture``). Depths are those of the layers,
        so ``focus=1`` keeps the scene plane sharp. 3D content blurs the same
        way pixel by pixel while the camera stands away from its ``look_at``
        target: a point's depth is its distance along the view in units of
        the camera's distance to the target, so ``focus=1`` keeps the
        target's depth sharp and ``focus=0.5`` what lies halfway to the
        camera. What lies behind a sharp edge does not spread over it, and
        translucent content blurs by what lies behind it. Omitted values
        keep their current value; at first focus is 1, aperture 0 (no blur)
        and max_blur 0.5. Drawables outside layers, and HUD drawables inside
        them, never blur. A layer is blurred
        as one image, through a shader effect on its root that replaces any
        ``shader_effect`` set on the layer itself; drawn offscreen, a blurred
        layer costs more, and so does a blurred 3D image. A focus that is not
        a finite positive depth, or a negative or non-finite ``aperture`` or
        ``max_blur``, raise ``ValueError``.

        Example:
            scene.camera.depth_of_field(focus=1.0, aperture=0.12)
        """
        ...
    def orthographic(self, zoom: float = 1.0) -> Camera: ...
    def reset(self) -> Camera: ...
    def screen_offset(self, x: float, y: float) -> Camera:
        """Draw the center of a perspective camera's view at ``(x, y)`` and return the camera.

        Cuts to what ``CameraAnimation.screen_offset`` animates.
        """
        ...
    def bind_2d(
        self,
        *,
        center: Optional[Endpoint] = None,
        zoom: Optional[ScalarSource] = None,
        rotation: Optional[ScalarSource] = None,
        influence: Optional[ScalarSource] = None,
        enabled: bool = True,
        scope: Literal["scene", "segment"] = "scene",
    ) -> CameraConstraint:
        """Keep the orthographic camera on reactive inputs, every frame.

        ``scope="segment"`` lets the constraint go as the next segment
        starts, as ``bind_3d`` does.
        """
        ...
    def bind_3d(
        self,
        *,
        eye: Optional[Endpoint3D] = None,
        target: Optional[Endpoint3D] = None,
        fov_y: Optional[ScalarSource] = None,
        up: Optional[tuple[ScalarSource, ScalarSource, ScalarSource]] = None,
        screen_offset: Optional[tuple[ScalarSource, ScalarSource]] = None,
        influence: Optional[ScalarSource] = None,
        enabled: bool = True,
        scope: Literal["scene", "segment"] = "scene",
    ) -> CameraConstraint:
        """Keep the perspective camera on reactive inputs, every frame.

        ``eye`` and ``target`` are drawables, anchor points, points, or
        ``(x, y, z)`` whose coordinates may each be a number, a
        ``Parameter``, a ``Variable``, a ``Computed`` or ``scene.time``, so
        animating parameters moves the camera without auxiliary points.
        ``up`` takes such coordinates too (``(0, 1, 0)`` when omitted);
        ``fov_y``, ``influence`` and the two coordinates of
        ``screen_offset`` (see ``CameraAnimation.screen_offset``) are
        scalars. A zero or non-finite ``up``
        raises ``ValueError``; one that a reactive input makes zero leaves
        the camera as it was on that frame.

        The constraint holds until ``disable()``, or, with
        ``scope="segment"``, until the next segment starts: the segment it
        was made in keeps it to its last stop and while a transition shows
        it leave, and the next one starts from the camera without it. Any
        other ``scope`` raises ``ValueError``.

        Example:
            yaw = scene.viz.parameter(0.0)
            eye = (computed(lambda a: 12 * math.sin(a), inputs=[yaw]), 4.0,
                   computed(lambda a: 12 * math.cos(a), inputs=[yaw]))
            scene.camera.bind_3d(eye=eye, target=(0, 0, 0))
        """
        ...
    def inset(
        self,
        target: Endpoint,
        *,
        zoom: float | Parameter = 2.0,
        at: Anchor | tuple[float, float] = Anchor.TOP_RIGHT,
        size: float | tuple[float, float] | None = None,
        aspect: Optional[float] = None,
        shape: Literal["rect", "rounded", "circle"] = "rounded",
        follow: bool = False,
        connectors: bool = True,
        color: Optional[ColorLike] = None,
        fixed: bool = False,
        background: Paint | Literal["canvas"] | None = "canvas",
        exclude: Sequence[Drawable] = (),
        layers: Sequence[str] = (),
    ) -> CameraView:
        """Show an enlarged detail of the scene in an inset screen.

        Creates a screen, a frame on ``target`` that outlines the region the
        screen shows, and two connector lines joining them, and returns the
        view. The frame's scale follows the zoom, so it always outlines what
        the screen shows at its resting size. ``at`` places the screen
        against a corner or edge of the scene frame (``Anchor.CENTER``
        centers it) or centers it on a point; the connectors join the corners
        that face each other from that side. ``size`` is the screen width, or
        the diameter of a circle, and defaults to 30% of the scene width (20%
        for a circle). Rectangles take the scene frame's proportions unless
        ``aspect`` (width over height) or ``size=(width, height)`` sets
        their own, so a tall panel or a toolbar can be framed whole; a
        circle with an aspect, or ``size=(w, h)`` together with ``aspect``,
        raises ``ValueError``.

        ``follow=True`` keeps the frame on a moving ``target``; without it the
        frame is placed once and ``target`` must be a point, a drawable or an
        anchor point. ``fixed=True`` pins the screen to the output frame like
        a HUD overlay, so it stays put while ``scene.camera`` moves. ``color``
        strokes the screen, frame and connectors and defaults to the theme
        accent. ``background``, ``exclude`` and ``layers`` work as in
        ``Drawable.camera_view``; the connectors never appear in the view. A
        zoom or size that is not positive, an unknown ``shape`` or ``at``, or
        a reactive ``target`` without ``follow`` raise ``ValueError``.

        Example:
            view = scene.camera.inset(atom, zoom=4, at=Anchor.TOP_RIGHT)
            scene.play([view.animate.pop_out().duration(0.8)])
            scene.play([view.animate.zoom_to(8).duration(1.5)])
        """
        ...

class Axonometric:
    """An axonometric view of a 3D model and the drawings made with it.

    ``polygon``, ``polyline`` and ``line`` draw model points as ordinary
    flat drawables, styled and animated like any other (``fill``,
    ``fade_in``, ``animate.points``...), with their strokes centered on the
    outline, so a face seen edge-on still draws as a line. ``depth_sort``
    orders them like a painter and ``animate_to`` moves them to another view.
    """
    @property
    def azimuth(self) -> float:
        """Radians the view turns about ``z`` from the front view."""
        ...
    @property
    def elevation(self) -> float:
        """Radians the view rises above the horizon."""
        ...
    @property
    def origin(self) -> tuple[float, float]:
        """Scene point where the model origin is drawn."""
        ...
    @property
    def scale(self) -> float:
        """Scene units per model unit along the least shortened axis."""
        ...
    def point(self, x: float, y: float, z: float) -> tuple[float, float]:
        """Return where the model point ``(x, y, z)`` is drawn, in scene units.

        Example:
            label = scene.text("A").move_to(*iso.point(0, 0, 3))
        """
        ...
    def depth(self, x: float, y: float, z: float) -> float:
        """Return how near the viewer the model point is; larger is nearer."""
        ...
    def polygon(self, points: Sequence[tuple[float, float, float]]) -> Drawable:
        """Draw a polygon through the model points ``points``, such as a face.

        The result is a regular ``polygon`` in scene coordinates. Fewer than
        three points or a non-finite coordinate raise ``ValueError``.

        Example:
            wall = iso.polygon([(0, 0, 0), (5, 0, 0), (5, 0, 3), (0, 0, 3)]).fill(GRAY)
        """
        ...
    def polyline(self, points: Sequence[tuple[float, float, float]], *, closed: bool = False) -> Drawable:
        """Draw a polyline through the model points ``points``.

        ``closed=True`` joins the last point to the first. Fewer than two
        points or a non-finite coordinate raise ``ValueError``.
        """
        ...
    def line(self, start: tuple[float, float, float], end: tuple[float, float, float]) -> Drawable:
        """Draw the segment between two model points, as a polyline of two points.

        Example:
            column = iso.line((0, 0, 0), (0, 0, 3)).stroke(BLACK, 0.06)
        """
        ...
    def depth_sort(self, drawables: Sequence[Drawable], *, z_index: int = 0, view: Optional[Axonometric] = None) -> None:
        """Give ``drawables`` drawn with this projection ``z_index`` values back to front.

        The farthest gets ``z_index``, the next ``z_index + 1``, and so on, as
        seen in the current view, or in ``view``'s when given, such as the
        view the drawings will move to. Where two drawings overlap on screen,
        the one nearer the viewer there draws above; the rest follow their
        mean depth. Call it before the drawings are shown, like ``z_index``.
        A drawable this projection did not draw, a repeated one, or a
        ``z_index`` without room for all of them raise ``ValueError``.

        Example:
            plan.depth_sort([floor, wall, slab, column], z_index=10, view=iso)
        """
        ...
    def animate_to(self, other: Axonometric) -> Composition:
        """Move every drawing of this projection to ``other``'s view.

        Each drawing's vertices travel straight to where ``other`` draws its
        model points, as ``animate.points`` does, all in one composition; set
        its duration with ``defaults(duration=...)``. From then on this
        projection draws with ``other``'s view. A projection that has drawn
        nothing raises ``ValueError``.

        Example:
            plan = scene.geometry.axonometric("plan", origin=(0, -1), scale=0.5)
            scene.play(iso.animate_to(plan).defaults(duration=1.5))
        """
        ...

class CameraView:
    """A second camera shown inside a screen drawable.

    Returned by ``Drawable.camera_view`` and ``Camera.inset``. The camera is
    ``frame``: panning moves it, rotating turns it, and zooming either scales
    it or changes the view's zoom.
    """
    @property
    def screen(self) -> Drawable:
        """The drawable that shows the view."""
        ...
    @property
    def frame(self) -> Drawable:
        """The drawable that plays the camera; animate it like any drawable."""
        ...
    @property
    def connectors(self) -> list[Drawable]:
        """Lines joining the frame to the screen of an inset; empty otherwise."""
        ...
    @property
    def zoom(self) -> Parameter | Computed:
        """The zoom as a reactive value, for readouts and bindings.

        A view created with a number returns a ``Computed``, one created with
        a ``Parameter`` or ``Computed`` returns it. A view whose frame's size
        sets the zoom raises ``ValueError``.

        Example:
            label = scene.viz.readout(view.zoom, format=".1f", prefix="x")
        """
        ...
    @property
    def animate(self) -> CameraViewAnimation:
        """Pure animation proxy; pass its results to ``Scene.play``."""
        ...
    @overload
    def pan_to(self, x: float, y: float) -> CameraView: ...
    @overload
    def pan_to(self, target: tuple[float, float] | Drawable | AnchorPoint) -> CameraView: ...
    def pan_to(self, x: Any, y: Any = None) -> CameraView:
        """Point the camera at ``(x, y)``, a drawable or an anchor point at the cursor.

        Moves the frame's center there and returns this view.
        """
        ...
    def zoom_to(self, zoom: float) -> CameraView:
        """Set the zoom at the current cursor and return this view.

        A frame-sized view scales its frame to reach ``zoom``, measured with
        its ``fit`` against both sizes at that point. A zoom that is not
        positive, or a view that follows a ``Computed`` zoom, raises
        ``ValueError``.
        """
        ...
    def rotate_to(self, radians: ScalarSource) -> CameraView:
        """Turn the camera to ``radians``; the view turns the other way."""
        ...
    def follow(self, target: Endpoint, *, offset: tuple[float, float] | tuple[float, float, float] = (0.0, 0.0)) -> CameraView:
        """Keep the camera on ``target`` plus ``offset`` from now on and return this view.

        From the cursor the frame follows the endpoint every frame, so
        ``pan_to`` has no effect afterwards (earlier moves still play), and ``pop_out``/``pop_in`` start from where a
        followed drawable or anchor point is at that moment. A target the
        main camera draws in 3D (a primitive, a surface, a 3D line, a model,
        one of its parts or a billboard) is followed where that camera draws
        it, also when it looks at the scene from an angle or through a
        perspective; an ``(x, y, z)`` offset is added to its 3D point before
        that camera projects it. A non-finite offset raises ``ValueError``.
        """
        ...
    def snapshot(self) -> Drawable:
        """A copy of the screen that shows, frozen, what the view shows at the cursor.

        The copy keeps that picture wherever it moves and however it scales,
        while the view goes on. It starts hidden, like ``Drawable.hidden``,
        so its first animation, a move out of the screen for instance, is
        its entry. To freeze it the scene is built again and played to the
        snapshot's instant, so a scene with snapshots takes longer to load
        and export. Everything the view showed is frozen: its 3D content,
        drawn through the main camera of that instant with the detail the
        view had, its drawables' shader effects (their shaders read that
        instant's time), mattes and glass, and what the screens it showed
        showed in their own views.

        Example:
            photo = view.snapshot()
            scene.play([photo.animate.move_to(4, -2)])
        """
        ...

class CameraViewAnimation:
    """Animations of a ``CameraView``, each returned as an ``Anim``."""
    @overload
    def pan_to(self, x: float, y: float) -> Anim: ...
    @overload
    def pan_to(self, target: tuple[float, float] | Drawable | AnchorPoint) -> Anim: ...
    def pan_to(self, x: Any, y: Any = None) -> Anim:
        """Pan the camera to ``(x, y)``, a drawable or an anchor point."""
        ...
    def zoom_to(self, zoom: float) -> Anim:
        """Zoom to ``zoom``.

        A view's own zoom changes at a constant perceived speed, a
        ``Parameter`` zoom animates linearly and a frame-sized view scales its
        frame. A zoom that is not positive, or a ``Computed`` zoom, raises
        ``ValueError``.

        Example:
            scene.play([view.animate.zoom_to(6).duration(1.5)])
        """
        ...
    def rotate_to(self, radians: ScalarSource) -> Anim:
        """Turn the camera to ``radians``."""
        ...
    def pop_out(self) -> Anim:
        """Grow the screen out of the region its camera sees into its place.

        Shrunk over that region, the screen shows the scene at its real size,
        so the view pops out of the scene without a jump. Played first, it is
        the view's entry: the screen, and an inset's frame and connectors, stay
        hidden until it starts. After ``pop_in`` it returns the screen to where
        it rested and shows them again.

        Example:
            scene.play([view.animate.pop_out().duration(0.8)])
        """
        ...
    def pop_in(self) -> Anim:
        """Shrink the screen back into the region its camera sees.

        The screen, and an inset's frame and connectors, hide when it lands,
        so a view layer stops showing over the scene; the next ``pop_out``
        shows them again. The frame of a ``camera_view`` belongs to you and
        keeps its visibility.
        """
        ...

class CameraAnimation:
    """Camera moves on ``scene.camera.animate``, each a composable ``Anim``.

    A move lasts one second unless ``.duration()`` sets its length; the
    ``duration`` given to ``scene.play`` replaces that default, as it does
    for other animations. ``shake`` (half a second for the sine shake) and
    ``whip_pan`` (0.4 s) have their own defaults that ``scene.play`` replaces
    the same way; a trauma shake lasts until it decays and ``orthographic``
    switches at once, unless ``.duration()`` says otherwise.
    """
    def to(self, state: CameraState, *, path: Literal["linear", "orbit"] = "linear") -> Anim:
        """Animate to a reusable camera state and return a composable Anim.

        Between an orthographic and a perspective state the move stays in
        perspective, from or to the view that matches the orthographic pose,
        and turns orthographic only at its orthographic end, so 3D content
        stays in front of the eye. With ``path="orbit"``, between two
        perspective states, the eye goes around what it looks at instead:
        it turns about the new state's ``up`` the shorter way, rises from
        one elevation to the other and comes nearer or farther in
        proportion, while the target, the lens and the screen offset ease
        with the same curve. A state owned by another Scene or another
        ``path`` raises ``ValueError``. Configure timing on the returned
        animation.
        """
        ...
    def restore(self, name: str) -> Anim:
        """Animate to a named saved state and return a composable Anim.

        Unknown names raise ``ValueError``.
        """
        ...
    @overload
    def pan_to(self, x: float, y: float) -> Anim:
        """Pan the view so ``(x, y)``, or ``target``, ends at its center.

        A drawable target is centered where it is drawn while the pan plays,
        also when it follows a reactive point, and the camera then stays
        where the target is drawn at the end of the pan (see ``follow``).

        Example:
            scene.camera.animate.pan_to(1.0, 1.0)
        """
        ...
    @overload
    def pan_to(self, target: Endpoint) -> Anim: ...
    def zoom_to(
        self,
        zoom: ScalarSource,
        *,
        interpolation: Literal["exponential", "linear"] = "exponential",
    ) -> Anim:
        """Animate the orthographic zoom; values above one zoom in.

        ``interpolation="exponential"`` (the default) evaluates
        ``z0 * (z1 / z0) ** p`` so the visible area changes by the same ratio
        every frame and a large zoom reads as constant speed.
        ``"linear"`` restores ``z0 + (z1 - z0) * p``. ``p`` is the eased
        progress, so ``.easing(...)`` still shapes the move. A non-positive
        constant zoom or an unknown interpolation raises ``ValueError``.

        Example:
            scene.camera.animate.zoom_to(8.0).duration(1.5)
        """
        ...
    def frame_to(
        self,
        targets: Drawable | Sequence[Drawable],
        margin: float | tuple[float, float] | tuple[float, float, float, float] | None = None,
        *,
        dynamic: bool = False,
        interpolation: Literal["exponential", "linear"] = "exponential",
    ) -> Anim:
        """Pan and zoom so ``targets`` fit the viewport with ``margin``.

        ``margin`` is in scene units: one value, ``(vertical, horizontal)`` or
        four sides in CSS order, half a unit on every side when omitted. With
        ``dynamic=True`` the view keeps framing targets that move while the
        animation plays, and keeps their last framing when it ends.

        With ``interpolation="exponential"`` (the default) the zoom is
        exponential and the pan follows the change of visible width, so the
        view scales about a fixed point instead of drifting before it settles.
        ``"linear"`` interpolates position and zoom independently.

        Example:
            scene.camera.animate.frame_to([circle, label], margin=0.4).duration(1.0)
        """
        ...
    def rotate_to(self, angle: ScalarSource) -> Anim:
        """Configure the camera with rotate to.

        Example:
            scene.camera.rotate_to(1.0)
        """
        ...
    def follow(
        self,
        target: Endpoint,
        *,
        offset: tuple[float, float] | tuple[float, float, float] = (0.0, 0.0),
        offset_space: Literal["world", "local"] = "world",
        lag: float = 0.0,
        turn: bool = False,
    ) -> Anim:
        """Keep ``target`` plus ``offset`` in the center while the animation plays.

        ``offset_space="local"`` turns the offset with the target, and ``lag``
        (seconds) eases the camera onto it from where it started. When the
        animation ends the camera keeps the pose it reached, so the next camera
        move starts there. That pose comes from where the target is as the
        animation ends: as the script moves it, where its glTF animation
        puts a model's part, or where an updater takes it; a scene with
        updaters and camera moves like this one is built once more to find
        that out, so it takes a little longer to load and export.

        The 2D camera pans. A camera that looks at the scene from an angle
        or through a perspective (after ``look_at``, ``orbit`` or
        ``perspective``) follows a target moving in 3D: it moves with the
        target without turning, keeping its distance to it along its line of
        sight, and its target moves too, so a later ``orbit`` circles the
        followed point. ``offset`` may then give a depth, ``(x, y, z)``.
        With ``turn=True`` it stays where it is instead and turns to keep
        the target at the center, as a camera on a tripod does, and ends
        looking at it; the 2D camera pans either way.

        Example:
            scene.play([car.animate.move_to(6, 2), scene.camera.animate.follow(car, lag=0.2)])
            scene.play([ball.animate.move_to_3d(3, 1, -2), scene.camera.animate.follow(ball, turn=True)])
        """
        ...
    def shake(
        self,
        amplitude: Optional[float] = None,
        frequency: Optional[float] = None,
        *,
        trauma: Optional[float] = None,
        decay: Optional[float] = None,
        rotation: Optional[float] = None,
        seed: Optional[int] = None,
    ) -> Anim:
        """Shake the camera deterministically and return it to rest.

        By default the shake follows the trauma model: ``trauma`` (``0..1``,
        default ``0.8``) decays by ``decay`` per second (default ``1.5``) and
        the displacement is proportional to ``trauma ** 2``. Translation (at
        most ``amplitude`` scene units at trauma 1, default ``0.4``) and roll
        (at most ``rotation`` radians, default ``0.02``) come from seeded
        coherent noise sampled at ``frequency`` Hz (default ``12``). The clip
        lasts ``trauma / decay`` seconds (one second when ``decay`` is zero);
        a shorter ``.duration()`` still releases smoothly to rest. The shake
        is a pure function of time, so seeks and exports match playback.

        Passing ``amplitude`` without any of ``trauma``, ``decay``,
        ``rotation`` or ``seed`` keeps the legacy sine shake: ``amplitude``
        is the peak offset, ``frequency`` counts oscillations per clip
        (default ``8``) and the clip lasts 0.5 s, so ``shake(0.2, 6)`` keeps
        its previous look. Negative values, or ``trauma`` above one, raise
        ``ValueError``.

        Example:
            scene.camera.animate.shake(trauma=0.8, decay=1.5, frequency=12, rotation=0.02, seed=0)
        """
        ...
    def follow_path(
        self,
        route: Drawable,
        *,
        orient: bool = False,
        rotate_offset: float = 0.0,
        start: float = 0.0,
        end: float = 1.0,
    ) -> Anim:
        """Move the 2D camera along the path of ``route``.

        The path is read in scene coordinates when the animation plays, as
        ``Anim.move_along`` reads it; ``start`` and ``end`` choose the
        portion as arc-length fractions (``start > end`` travels it
        backwards). With ``orient`` the view also turns so the direction of
        travel points right on screen, plus ``rotate_offset`` radians
        (``-math.pi / 2`` points it up, like a driving view); the turn is
        computed per frame, so it never jumps. Default easing is smooth.
        A route from another scene, ``start`` or ``end`` outside ``[0, 1]``
        or equal, or a non-finite ``rotate_offset`` raise ``ValueError``.

        Example:
            route = scene.geometry.path([(-6, -2), (-2, 2), (2, -2), (6, 2)])
            scene.play([scene.camera.animate.follow_path(route, orient=True).duration(4)])
        """
        ...
    def whip_pan(
        self,
        to: Endpoint | float,
        y: Optional[float] = None,
        *,
        blur: bool = True,
    ) -> Anim:
        """Whip pan to a point or drawable: a fast move eased hard at both ends.

        Takes ``pan_to``'s targets and lasts 0.4 s unless ``.duration`` says
        otherwise; the default easing is an exponential ease in and out,
        which keeps most of the travel in a blink around the middle. With
        ``blur``, exported frames and snapshots of the move get a 360°
        motion blur of 24 sub-frames even when the scene has none; the live
        preview stays sharp, as for ``canvas.motion_blur``.

        Example:
            scene.play([scene.camera.animate.whip_pan(section_b)])
            scene.play([scene.camera.animate.whip_pan(0, 0, blur=False).duration(0.3)])
        """
        ...
    def look_at(
        self,
        eye: Optional[Endpoint3D],
        target: Endpoint3D,
        up: Optional[tuple[float, float, float]] = None,
    ) -> Anim:
        """Aim the camera from ``eye`` toward ``target``.

        A drawable or anchor point as ``eye`` or ``target`` is read where it
        is drawn on every frame, so the camera turns toward a target that
        moves while the animation plays, and ends aimed where it ends as
        authored: later camera moves, an ``orbit`` for instance, start there.
        An ``(x, y, z)`` whose coordinates are ``Parameter``, ``Computed`` or
        ``scene.time`` values is read the same way. To keep a moving target
        at the center all along, use ``follow(target, turn=True)``, or
        ``bind_3d``.

        Args:
            eye: Camera position in world coordinates; ``None`` keeps the
                camera where it stands, so it only turns.
            target: World-space point to look at.
            up: World-up direction at the end. Defaults to ``(0, 1, 0)``. A
                new one turns the image toward it over the animation, as
                the eye and the target move.
        Configure timing afterward on the returned ``Anim``.
        """
        ...

    def orbit(
        self,
        delta_yaw: float,
        delta_pitch: float,
        *,
        dolly: float = 1.0,
    ) -> Anim:
        """Orbit around the current look-at target.

        ``delta_yaw`` and ``delta_pitch`` are radians. ``dolly`` multiplies
        the distance to the target along the way, below ``1`` closer, at a
        constant rate of change: rising over a scene while closing in is one
        move, since ``orbit`` and ``dolly`` both drive the camera pose and
        cannot play together. A ``dolly`` that is not finite and positive
        raises ``ValueError``.

        Example:
            scene.camera.animate.orbit(delta_yaw=0.6, delta_pitch=0.12).duration(1.0)
        """
        ...

    def perspective(
        self,
        fov_y: float,
        near: float = 0.1,
        far: float = 1000.0,
    ) -> Anim:
        """Use perspective projection with a vertical field of view.

        ``fov_y`` is in radians and must be positive. ``near`` and ``far``
        are positive clipping distances with ``near < far``.

        Example:
            scene.camera.animate.perspective(0.785, near=0.1, far=1000.0)
        """
        ...

    def screen_offset(self, x: float, y: float) -> Anim:
        """Move where a perspective camera draws its target to ``(x, y)``.

        ``(x, y)`` is in scene units from the middle of the frame. The lens
        shifts off its axis, as a tilt-shift lens does: the image slides
        without the camera turning, so verticals keep their slant and the
        target stays where it shows while ``orbit`` turns the camera around
        it or ``dolly`` moves it closer, which lets a model sit beside a
        panel of text. ``look_at`` and ``to`` keep the offset; play this
        animation with them to move both, or set it in ``state_3d``.
        ``reset`` brings it back to the middle, and an orthographic camera
        ignores it. Non-finite values raise ``ValueError``.

        Example:
            scene.play([scene.camera.animate.screen_offset(-3.5, 0), scene.camera.animate.orbit(0.6, 0)])
        """
        ...

    def dolly(self, factor: float) -> Anim:
        """Move toward or away from the current target.

        A factor below ``1`` moves closer; a factor above ``1`` moves farther.
        The factor must be finite and positive.

        Example:
            scene.camera.animate.dolly(factor=0.85).duration(0.6)
        """
        ...

    def depth_of_field(
        self,
        focus: Optional[float] = None,
        *,
        aperture: Optional[float] = None,
        max_blur: Optional[float] = None,
    ) -> Anim:
        """Animate the depth of field of parallax layers and 3D content; see ``Camera.depth_of_field``.

        The focus moves in inverse depth, so a rack focus passes evenly
        through near and far layers; aperture and max_blur change linearly.
        Default easing is smooth.

        Example:
            scene.play([scene.camera.animate.depth_of_field(aperture=0.15).duration(0.5)])
        """
        ...
    def focus_to(self, focus: float) -> Anim:
        """Rack focus: move the depth of field's focus to the depth ``focus``.

        Example:
            scene.camera.depth_of_field(focus=0.6, aperture=0.12)
            scene.play([scene.camera.animate.focus_to(3.0).duration(1.5)])
        """
        ...
    def dolly_zoom(self, factor: float) -> Anim:
        """Dolly zoom (the vertigo shot) of a perspective camera.

        The camera moves along its line of sight to ``factor`` times its
        distance from the ``look_at`` target while the field of view changes
        so the plane through the target keeps its size on screen: the
        background stretches away (``factor`` above ``1``) or rushes in.
        The distance changes exponentially. Only 3D content shows it, since
        the 2D layer does not move under a perspective camera. Without
        ``perspective`` or with the camera on its target, it warns and does
        nothing. A ``factor`` that is not finite and positive raises
        ``ValueError``.

        Example:
            scene.camera.perspective(fov_y=0.6)
            scene.camera.look_at(eye=(0, 1, 8), target=(0, 0, 0))
            scene.play([scene.camera.animate.dolly_zoom(1.8).duration(2.0)])
        """
        ...

    def orthographic(self, zoom: float = 1.0) -> Anim:
        """Animate to orthographic projection at ``zoom``, which must be positive.

        From a perspective camera the eye backs away along its view axis
        while the lens narrows, so the target stays centered and depth
        flattens until the projection turns orthographic at the end, with
        the same pose. From an orthographic camera it eases the zoom.
        """
        ...

    def reset(self) -> Anim:
        """Restore the default 2D pose, up vector, target, and projection.

        From a perspective camera the move stays in perspective, toward the
        view that matches the 2D pose, and turns orthographic at its end.
        """
        ...

class Axis:
    """Immutable scale, ticks, labels, crossing, and style specification."""
    @staticmethod
    def linear(minimum: float, maximum: float) -> Axis: ...
    @staticmethod
    def log(minimum: float, maximum: float, base: float = 10.0) -> Axis:
        """Logarithmic axis ticked at every power of ``base`` between its ends, both included."""
        ...
    @staticmethod
    def symlog(
        minimum: float,
        maximum: float,
        *,
        base: float = 10.0,
        threshold: float = 1.0,
    ) -> Axis:
        """Signed logarithmic axis, linear within ``threshold`` of zero.

        It ticks 0 and the powers of ``base`` from ``threshold`` on each side:
        ``Axis.symlog(-100, 100)`` ticks -100, -10, -1, 0, 1, 10 and 100.
        ``ticks(step)`` uses that linear step instead, and a domain inside the
        linear region takes automatic linear steps.
        """
        ...
    @staticmethod
    def power(minimum: float, maximum: float, exponent: float) -> Axis: ...
    @staticmethod
    def time(minimum_timestamp: float, maximum_timestamp: float) -> Axis: ...
    @staticmethod
    def category(values: Sequence[str]) -> Axis: ...
    def ticks(self, step: float) -> Axis: ...
    def auto_ticks(self) -> Axis: ...
    def minor_ticks(self, subdivisions: int) -> Axis: ...
    def numbers(
        self,
        format: Literal["auto", "fixed", "scientific", "percent", "fraction", "pi", "datetime"] = "auto",
        precision: int = 2,
        denominator: int = 4,
        pattern: Optional[str] = None,
    ) -> Axis:
        """Return a copy with the given tick-number format.

        ``precision`` applies to ``fixed``, ``scientific`` and ``percent``;
        ``denominator`` to ``fraction`` and ``pi``, which round to the nearest
        multiple of ``1/denominator`` and reduce it (``denominator=2`` labels
        ``π/2``, ``π``, ``3π/2``, ``2π``). Negative numbers use the
        typographic minus U+2212, and values that round to zero have no sign.
        """
        ...
    def label(
        self,
        text: str,
        *,
        position: Literal["start", "center", "middle", "mid", "end", "top", "bottom"] = "end",
    ) -> Axis:
        """Return a copy with a title clear of ticks.

        ``position`` locates it along the axis. The default ``end`` places an
        upright title beyond the positive endpoint; ``start`` uses the negative
        endpoint. ``center`` (also ``middle``/``mid``) centers x below its tick
        labels and y vertically at the left, rotated 90 degrees. ``top`` and
        ``bottom`` are aliases for vertical-axis endpoints.
        """
        ...
    def crossing(self, value: Literal["auto", "zero", "min", "max", "minimum", "maximum"] | float) -> Axis:
        """Set the value along this axis where the other axis passes.

        ``"min"`` on the y axis puts the x axis at the bottom of the plane,
        and on the x axis puts the y axis at its left edge. ``"auto"`` (the
        default) is zero when the domain holds it, else the end nearest to
        it; a number is clamped to the domain. Returns a new ``Axis``.

        Example:
            plane = scene.viz.cartesian_2d(Axis.linear(0, 10), Axis.linear(-60, 60).crossing("min"))
        """
        ...
    def style(
        self,
        *,
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
        tick_length: Optional[float] = None,
        tick_width: Optional[float] = None,
        tick_color: Optional[ColorLike] = None,
        number_color: Optional[ColorLike] = None,
        label_color: Optional[ColorLike] = None,
    ) -> Axis:
        """Override selected properties; omitted values inherit from the active theme."""
        ...
    @property
    def domain(self) -> tuple[float, float]: ...

class Scale:
    """Immutable channel scale used by :class:`Field` encodings."""
    @staticmethod
    def linear(domain: Optional[tuple[float, float]] = None, *, clamp: bool = False) -> Scale:
        """Create a linear scale with an optional fixed finite domain."""
        ...
    @staticmethod
    def log(domain: Optional[tuple[float, float]] = None, *, base: float = 10.0, clamp: bool = False) -> Scale:
        """Create a positive logarithmic scale with a valid non-unit base."""
        ...
    @staticmethod
    def symlog(domain: Optional[tuple[float, float]] = None, *, base: float = 10.0, threshold: float = 1.0, clamp: bool = False) -> Scale:
        """Create a signed logarithmic scale with a linear zero region."""
        ...
    @staticmethod
    def power(domain: Optional[tuple[float, float]] = None, *, exponent: float = 1.0, clamp: bool = False) -> Scale:
        """Create a signed power scale with a finite non-zero exponent."""
        ...
    @staticmethod
    def time(domain: Optional[tuple[float, float]] = None, *, clamp: bool = False) -> Scale:
        """Create a timestamp scale whose numeric values are seconds."""
        ...
    @staticmethod
    def category(values: Optional[Sequence[str]] = None) -> Scale:
        """Create a categorical scale; omitted values are inferred from data order."""
        ...
    def colors(self, colors: PaletteLike) -> Scale:
        """Return a copy with an explicit ordered color range.

        Takes a ``Palette``, a palette name (``"okabe_ito"``) or colors:
        Color, CSS/hex strings, and RGB/RGBA byte tuples, mixed if you like.
        Invalid colors, unknown names and empty lists raise ValueError. On a
        text field the colors go to the categories in turn, going round like
        a palette; on a numeric field they form a ramp.
        On a heatmap's ``color`` field, the scale's colors and domain replace
        the theme's ``heatmap`` palette for that chart, and ``bands=``
        quantizes over them.
        """
        ...

class Field:
    """Reference a data column and optionally configure its channel scale."""
    def __init__(self, column: str, *, scale: Optional[Scale] = None) -> None:
        """Create a non-empty column encoding."""
        ...

class Value:
    """Wrap a finite number, string, or color as a constant encoding."""
    def __init__(self, value: float | str | Color) -> None:
        """Create a constant channel value; non-finite numbers raise ``ValueError``."""
        ...

class Guide:
    """Configuration for a legend or continuous colorbar."""
    @staticmethod
    def legend(*, title: Optional[str] = None) -> Guide:
        """Create a discrete legend guide.

        On a categorical ``color`` field the legend lists every category with
        a swatch of its color, in ``Scale.category`` order (or first
        appearance in the data) below the optional title.
        """
        ...
    @staticmethod
    def colorbar(*, title: Optional[str] = None) -> Guide:
        """Create a continuous colorbar guide."""
        ...
    @staticmethod
    def disabled() -> Guide:
        """Disable the guide for one encoded channel."""
        ...

EncodingLike: TypeAlias = str | Field | Value
ChartMark: TypeAlias = Literal["point", "line", "step", "area", "bar", "histogram", "box", "violin", "error_bar", "heatmap", "surface", "arc"]

class ChartSpec:
    """Immutable declarative chart spec that snapshots its input data eagerly."""
    def __init__(self, data: DataTable | DataSource | Mapping[str, Sequence[float | str | None]] | Any, *, key: Optional[str] = None) -> None:
        """Capture data and validate a non-null unique key when supplied."""
        ...
    def mark(self, kind: ChartMark, **options: float | str | Color) -> ChartSpec:
        """Return a copy using mark options; bars accept ``label_position`` (``outside``/``inside``), non-negative local ``label_offset``, and ``label_color``.

        ``"arc"`` draws a pie, one slice per row sized by its share of the
        ``theta`` total, clockwise from 12 o'clock. Its options are
        ``inner_radius`` (the fraction of the radius left empty, in
        ``[0, 1)``: a donut above 0), ``pad_angle`` (radians left empty
        between slices), ``start_angle`` (radians, counterclockwise from the
        positive x axis; ``math.pi / 2`` by default), ``radius`` (scene
        units) and ``label_color``. An arc chart has no axes: its ``axes``
        layer is empty.

        Example:
            spec = ChartSpec(data, key="region").mark("arc", inner_radius=0.55).encode(theta="sales", color="region", label="region")
        """
        ...
    def encode(self, *, x: Optional[EncodingLike] = None, y: Optional[EncodingLike] = None, z: Optional[EncodingLike] = None, color: Optional[EncodingLike] = None, size: Optional[EncodingLike] = None, opacity: Optional[EncodingLike] = None, label: Optional[EncodingLike] = None, theta: Optional[EncodingLike] = None, radius: Optional[EncodingLike] = None) -> ChartSpec:
        """Return a copy with validated positional and visual channel encodings.

        For ``point`` marks ``size`` is the radius in scene units in 2D and 3D:
        ``Value(0.1)`` draws radius-0.1 points and the default is 0.06. A
        numeric ``Field`` maps its domain onto radii 0.03 to 0.12 with area
        proportional to the value. A ``radius`` mark option overrides ``size``.

        ``theta`` and ``radius`` belong to ``"arc"`` marks: ``theta`` (required)
        gives each row its share of the circle, and must not be negative;
        missing values take no share. A ``radius`` field draws a rose chart:
        each slice reaches from the inner radius toward the outer one in
        proportion to its value, from 0 to the column's maximum (or over the
        domain of its scale).
        """
        ...
    def axes(self, *, x: Optional[Axis] = None, y: Optional[Axis] = None, z: Optional[Axis] = None) -> ChartSpec:
        """Return a copy with explicit positional axes; omitted axes are inferred.

        Inferred bar axes include the baseline and reserve an outer margin so
        the first and last bars do not touch the plot boundary. Explicit axis
        domains are preserved exactly.
        """
        ...
    def guides(self, *, color: Optional[Guide] = None, size: Optional[Guide] = None, opacity: Optional[Guide] = None) -> ChartSpec:
        """Return a copy with guides derived from the corresponding channel scales."""
        ...
    def validate(self) -> None:
        """Validate required channels, referenced columns, keys, scales, and options."""
        ...
    @property
    def key(self) -> Optional[str]:
        """Return the stable identity column used for semantic transitions."""
        ...
    def __len__(self) -> int: ...

class Random:
    """Seeded, platform-independent random stream created by ``scene.random``."""
    @property
    def seed(self) -> int: ...
    def uniform(self, low: float = 0.0, high: float = 1.0) -> float:
        """Draw a float in ``[low, high)``; ``high < low`` raises ``ValueError``."""
        ...
    def gauss(self, mean: float = 0.0, std: float = 1.0) -> float:
        """Draw a normal deviate; a negative ``std`` raises ``ValueError``."""
        ...
    def integer(self, low: int, high: int) -> int:
        """Draw an integer in ``[low, high)``; an empty range raises ``ValueError``."""
        ...
    def choice(self, items: Sequence[Any]) -> Any:
        """Pick one element; an empty sequence raises ``IndexError``."""
        ...
    def shuffle(self, items: list[Any]) -> None:
        """Shuffle ``items`` in place."""
        ...

class Computed:
    """Opaque deterministic scalar computed from explicit reactive inputs."""

class TimeInput:
    """The scene timeline time, valid only as an explicit reactive input."""

def computed(callback: Callable[..., float], *, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = ()) -> Computed:
    """Create a deterministic scalar whose arguments follow ``inputs`` order.

    Inputs can include other Computed values. Shared dependencies reuse cached
    results for identical input snapshots; changing time or a leaf parameter
    invalidates dependent results. Consumers reject transitive references to
    another Scene. The callback must be synchronous and return a finite scalar.

    Example:
        area = computed(lambda r: math.pi*r*r, inputs=[radius])
        doubled = computed(lambda a: 2*a, inputs=[area])
    """
    ...

@overload
def deg(value: Parameter | Variable | Computed | TimeInput) -> Computed: ...
@overload
def deg(value: float) -> float:
    """Convert ``value`` degrees to the radians that angle parameters take.

    A number gives a number, ``deg(90) == math.pi / 2``. A ``Parameter``,
    ``Variable``, ``Computed`` or ``scene.time`` gives a ``Computed`` that
    follows it, for reactive angles such as ``rotate_to(deg(angle))``. A
    non-finite number raises ``ValueError``; another type, ``TypeError``.

    Example:
        card.rotate_to_3d(deg(-30), deg(45), 0)
        scene.play([scene.camera.animate.orbit(delta_yaw=deg(90), delta_pitch=0)])
        needle.rotate_to(deg(heading))
    """
    ...

class Poll:
    """An audience poll created with ``scene.poll`` or ``scene.quiz``: its
    data, for the scene to present as it likes.

    Values are live while a presentation collects votes and follow the
    scene's rehearsal everywhere else. ``votes``, ``share``, ``percent``,
    ``total`` and ``remaining`` return ``Parameter`` objects: follow them with
    readouts, ``computed`` values, reactive points or anything else that
    accepts a parameter. Presenting a ``.gaanim`` bundle replays what was
    recorded; there, ``bar`` drawables and readouts that show one of these
    parameters directly (``scene.viz.readout(poll.votes(0))``) follow the live
    votes, while drawables driven through ``computed`` keep what was recorded.
    """
    @property
    def id(self) -> str:
        """Stable id of the poll on the relay."""
        ...
    @property
    def question(self) -> str: ...
    @property
    def options(self) -> list[str]: ...
    @property
    def code(self) -> str:
        """Six-character session code phones can type on the relay's page."""
        ...
    @property
    def url(self) -> str:
        """Address the QR code opens, e.g. ``https://relay.example/s/K7M2QX``."""
        ...
    def votes(self, answer: int) -> Parameter:
        """Votes for ``answer`` (0 for the first) as a parameter.

        Raises ``ValueError`` for an answer the poll does not have.
        """
        ...
    def share(self, answer: int) -> Parameter:
        """``answer``'s fraction of all votes, from 0 to 1 (0 without votes)."""
        ...
    def total(self) -> Parameter:
        """Votes for every answer as a parameter; for a quiz, how many
        players answered."""
        ...
    def percent(self, answer: int) -> Parameter:
        """``answer``'s share of all votes, from 0 to 100 (0 without votes).

        Unlike ``computed`` from ``share``, a readout of it stays live when a
        ``.gaanim`` bundle is presented.
        """
        ...
    def answered(
        self,
        *,
        at_least: Optional[int] = None,
        share: Optional[float] = None,
    ) -> Condition:
        """A condition for ``scene.stop(until=...)``: at least ``at_least``
        answers, or answers from at least ``share`` (0 to 1) of the
        audience: the players for a quiz, the phones on the voting page for
        a poll. Never met with nobody there.

        Raises ``ValueError`` unless exactly one of the two is given, or for
        a share outside (0, 1].

        Example:
            scene.stop(until=quiz.answered(at_least=10))
        """
        ...
    def time_up(self) -> Condition:
        """A condition for ``scene.stop(until=...)``: the quiz is out of time
        on the relay's clock. Raises ``ValueError`` for a poll that is not a
        quiz."""
        ...
    def remaining(self) -> Parameter:
        """Seconds left to answer a quiz, as a parameter.

        In previews and exports it runs down with the rehearsal, reaching 0
        at the stop where a presentation waits for the answers; while
        presenting it follows the relay's clock, which ends the quiz. Raises ``ValueError`` for a poll that is not a quiz.

        Example:
            clock = scene.viz.readout(quiz.remaining(), format=".0f", suffix=" s")
        """
        ...
    def reveal(self) -> None:
        """Reveal a quiz's answer at the cursor.

        When a presentation's playhead passes this point, every phone shows
        the correct answer and each player whether it was right, the points
        it earned and its place; the quiz takes no more answers. Written right
        after a ``scene.stop()``, it waits while the presentation rests on the
        stop and reveals when you advance. Raises ``ValueError`` for a poll
        that is not a quiz, or a second reveal.
        """
        ...
    def revealed(self) -> Parameter:
        """0 until the quiz reveals its answer, then 1.

        Bars and percentages shown during the question sway the answers; with
        this a scene keeps them hidden, frozen or covered until ``reveal()``,
        however it likes: ``bar.opacity(quiz.revealed())``. The change is a
        moment of the timeline, the same in previews, exports and live, where
        the presentation reveals when it reaches it. Call it before
        ``reveal()``; raises ``ValueError`` after it, or for a poll that is not
        a quiz.
        """
        ...
    @property
    def is_quiz(self) -> bool:
        """Whether the poll was created with ``scene.quiz``."""
        ...
    @property
    def correct(self) -> Optional[int | list[int]]:
        """A quiz's right answer (0 for the first), or the list of them for a
        multiple choice quiz; ``None`` for a poll."""
        ...
    @property
    def multiple(self) -> bool:
        """Whether players may choose several answers."""
        ...
    @property
    def has_image(self) -> bool:
        """Whether phones show a picture above the question."""
        ...
    def icon(self, answer: int, size: float = 0.6) -> Drawable:
        """The shape ``answer`` has on phones (a triangle, diamond, circle,
        square, star or hexagon), ``size`` units tall, centered on the origin
        and filled with its color, to put on the scene's own tiles.

        On a quiz, phones show the answers in an order of their own and color
        them by place, so the screen's shapes match a poll's but not a quiz's.
        Raises ``ValueError`` for an answer the poll does not have or a
        non-positive size.

        Example:
            poll.icon(0, 0.5).move_to(-5, 1)
        """
        ...
    def color(self, answer: int) -> str:
        """The color ``answer`` has on phones, ``#rrggbb``."""
        ...
    @property
    def time(self) -> Optional[int]:
        """Seconds a quiz gives to answer; ``None`` for a poll."""
        ...
    def bar(
        self,
        answer: int,
        *,
        length: float = 6.0,
        thickness: float = 0.5,
        direction: Literal["right", "left", "up", "down"] = "right",
        scale: Literal["leader", "total"] = "leader",
        radius: float = 0.0,
    ) -> Drawable:
        """A bar whose length follows ``answer``'s votes.

        The drawable's bounds are the full ``length`` by ``thickness`` box,
        centered on its position, so layouts do not move as votes arrive; the
        bar grows from the edge opposite ``direction``. With
        ``scale="leader"`` the leading answer fills its bar; with ``"total"``
        a bar's length is its answer's share. Style, position and animate it
        like any drawable (``create`` grows it in). It also follows live
        votes when a ``.gaanim`` bundle is presented.

        Raises ``ValueError`` for an unknown answer, direction or scale, a
        non-positive length or thickness, or a negative radius.

        Example:
            poll.bar(0, length=5, thickness=0.4, radius=0.2).fill(RED).move_to(1, 1)
        """
        ...
    def qr(self, size: float = 3.0) -> Drawable:
        """The QR code of ``url``, ``size`` scene units on a side.

        One drawable of the dark modules, filled black and centered on its
        position; restyle it like any drawable. Phones read it best on a
        light background with a margin of a few modules. Raises
        ``ValueError`` for a non-positive size.
        """
        ...
    def close(self) -> None:
        """Stop taking votes at the cursor instead of at the end of the
        segment where the poll opened. The values keep their last counts.

        Raises ``ValueError`` if the poll is already closed.
        """
        ...

class Leaderboard:
    """The game's leaderboard from ``scene.leaderboard``: the players of the
    scene's quizzes, best first, as data for the scene to present as it
    likes.

    Every method takes a ``rank`` (0 for the leader) and returns something to
    place and style: ``name`` a live text drawable, ``points`` a parameter,
    ``bar`` a bar drawable. Outside a live presentation they show the
    rehearsal's players; while presenting, the relay's. A rank past the last
    player shows an empty name, 0 points and an empty bar. All of them follow
    the live results when a ``.gaanim`` bundle is presented, including the
    nicknames, whose glyphs the bundle stores.
    """
    def name(
        self,
        rank: int,
        *,
        size: Optional[float] = None,
        weight: Optional[int] = None,
        font: Optional[str] = None,
        align: Literal["left", "center", "right"] = "left",
    ) -> Drawable:
        """The nickname at ``rank`` as live text.

        ``size`` and ``font`` default to the theme's body text, and ``align``
        places the text's left edge, center or right edge on the drawable's
        position, so names of any length line up. Style it like any drawable
        (``fill``, ``fade_in``…); it is filled with the theme's foreground.
        Raises ``ValueError`` for an unknown ``align`` or a non-positive size.

        Example:
            board.name(0, size=0.6, align="left").fill(GOLD).move_to(-3, 1)
        """
        ...
    def points(self, rank: int) -> Parameter:
        """The score of the player at ``rank`` as a parameter.

        Example:
            scene.viz.readout(board.points(0), format=".0f", suffix=" pts")
        """
        ...
    def players(self) -> Parameter:
        """How many players joined, as a parameter."""
        ...
    def correct(self, rank: int) -> Parameter:
        """Quizzes the player at ``rank`` answered right."""
        ...
    def answered(self, rank: int) -> Parameter:
        """Quizzes the player at ``rank`` answered."""
        ...
    def streak(self, rank: int) -> Parameter:
        """Quizzes the player at ``rank`` answered right in a row, up to the
        last one revealed."""
        ...
    def responded(self, rank: int, poll: Poll) -> Parameter:
        """1 once the player at ``rank`` answered ``poll``, else 0."""
        ...
    def chose(self, rank: int, poll: Poll, answer: int) -> Parameter:
        """1 if the player at ``rank`` chose ``answer`` on ``poll``, else 0: who
        voted what, for a multiple choice poll too.

        Example:
            mark.opacity(computed(lambda c: c, inputs=[audience.chose(0, poll, 2)]))
        """
        ...
    def right(self, rank: int, poll: Poll) -> Parameter:
        """1 if the player at ``rank`` answered quiz ``poll`` right, else 0. Raises
        ``ValueError`` for a poll that is not a quiz."""
        ...
    def earned(self, rank: int, poll: Poll) -> Parameter:
        """Points the player at ``rank`` earned on quiz ``poll``."""
        ...
    def answer_time(self, rank: int, poll: Poll) -> Parameter:
        """Seconds the player at ``rank`` took to answer quiz ``poll``, 0 without
        an answer."""
        ...
    def bar(
        self,
        rank: int,
        *,
        length: float = 6.0,
        thickness: float = 0.5,
        direction: Literal["right", "left", "up", "down"] = "right",
        radius: float = 0.0,
    ) -> Drawable:
        """A bar whose length is the score at ``rank`` against the leader's.

        Its bounds are the full ``length`` by ``thickness`` box, centered on
        its position, and it grows from the edge opposite ``direction``.
        Raises ``ValueError`` like ``Poll.bar``.
        """
        ...

class Teams:
    """The game's teams from ``scene.teams``, as data for the scene to present
    as it likes: a battle, a tug of war, two scoreboards.

    Every method takes a ``team`` index, in the order the names were given.
    ``score``, ``players``, ``average`` and ``leader`` return ``Parameter``
    objects and ``bar`` a bar drawable. Outside a live presentation they
    follow the scene's rehearsal, whose players are dealt to teams the same
    way. Live zones tell each player's team to their behavior (``p.team``,
    ``p.team_index``, ``p.team_count``, ``p.team_score``, ``p.team_rank``).
    """
    @property
    def names(self) -> list[str]: ...
    @property
    def colors(self) -> list[str]:
        """``#rrggbb`` per team, as the phones show them."""
        ...
    @property
    def choose(self) -> bool:
        """Whether players choose their team on the phone."""
        ...
    def __len__(self) -> int: ...
    def score(self, team: int) -> Parameter:
        """The points of ``team``'s players added up.

        Raises ``ValueError`` for a team the game does not have.

        Example:
            scene.viz.readout(teams.score(0), format=".0f", suffix=" pts")
        """
        ...
    def players(self, team: int) -> Parameter:
        """How many players ``team`` has."""
        ...
    def average(self, team: int) -> Parameter:
        """``team``'s points per player (0 while it has none): fairer than the
        total when teams are uneven."""
        ...
    def leader(self) -> Parameter:
        """The index of the team leading on points, the first on a tie."""
        ...
    def bar(
        self,
        team: int,
        *,
        length: float = 6.0,
        thickness: float = 0.5,
        direction: Literal["right", "left", "up", "down"] = "right",
        radius: float = 0.0,
    ) -> Drawable:
        """A bar whose length is ``team``'s points against the leading team's.

        Its bounds are the full ``length`` by ``thickness`` box, centered on
        its position, and it grows from the edge opposite ``direction``.
        Raises ``ValueError`` like ``Poll.bar``.
        """
        ...

class Audience:
    """The game's audience from ``scene.audience``: the players in the order
    they joined, as data for the scene to arrange and animate as it likes.

    Each player takes a ``slot``, 0 for the first to join. ``name`` gives a
    live text drawable, ``count``, ``joined`` and ``age`` give parameters to
    drive visibility, placement and entrances. Outside a live presentation
    they show the rehearsal's players as they join; while presenting,
    the relay's. A slot past the last player shows an empty name, ``joined``
    0 and ``age`` 0. Removing a player moves the later ones up one slot.
    """
    @property
    def code(self) -> str:
        """The session code phones type."""
        ...
    @property
    def url(self) -> str:
        """The address phones open to join."""
        ...
    def qr(self, size: float = 3.0) -> Drawable:
        """The QR code of ``url``, ``size`` units on a side, filled black.

        Put it on a light background with a margin so phones read it.
        Raises ``ValueError`` for a non-positive size.
        """
        ...
    def name(
        self,
        slot: int,
        *,
        size: Optional[float] = None,
        weight: Optional[int] = None,
        font: Optional[str] = None,
        align: Literal["left", "center", "right"] = "center",
    ) -> Drawable:
        """The nickname in ``slot`` as live text, like ``Leaderboard.name``.

        Example:
            audience.name(0, size=0.4).move_to(0, -1.2)
        """
        ...
    def count(self) -> Parameter:
        """How many players joined, as a parameter."""
        ...
    def at_least(self, count: int) -> Condition:
        """A condition for ``scene.stop(until=...)``: at least ``count``
        players joined.

        Example:
            scene.stop("sala", until=audience.at_least(5))
        """
        ...
    def joined(self, slot: int) -> Parameter:
        """1 once a player took ``slot``, else 0.

        Example:
            face.opacity(computed(lambda j: j, inputs=[audience.joined(3)]))
        """
        ...
    def age(self, slot: int) -> Parameter:
        """Seconds since the player in ``slot`` joined, up to 60; 0 while
        the slot is empty. Preview players count as joined 60 seconds ago.

        Example:
            pop = computed(lambda a: min(a / 0.4, 1), inputs=[audience.age(3)])
        """
        ...
    def score(self, slot: int) -> Parameter:
        """The points of the player in ``slot``."""
        ...
    def correct(self, slot: int) -> Parameter:
        """Quizzes the player in ``slot`` answered right."""
        ...
    def answered(self, slot: int) -> Parameter:
        """Quizzes the player in ``slot`` answered."""
        ...
    def streak(self, slot: int) -> Parameter:
        """Quizzes the player in ``slot`` answered right in a row, up to the
        last one revealed."""
        ...
    def responded(self, slot: int, poll: Poll) -> Parameter:
        """1 once the player in ``slot`` answered ``poll``, else 0."""
        ...
    def chose(self, slot: int, poll: Poll, answer: int) -> Parameter:
        """1 if the player in ``slot`` chose ``answer`` on ``poll``, else 0: who
        voted what, for a multiple choice poll too.

        Example:
            mark.opacity(computed(lambda c: c, inputs=[audience.chose(0, poll, 2)]))
        """
        ...
    def right(self, slot: int, poll: Poll) -> Parameter:
        """1 if the player in ``slot`` answered quiz ``poll`` right, else 0. Raises
        ``ValueError`` for a poll that is not a quiz."""
        ...
    def earned(self, slot: int, poll: Poll) -> Parameter:
        """Points the player in ``slot`` earned on quiz ``poll``."""
        ...
    def answer_time(self, slot: int, poll: Poll) -> Parameter:
        """Seconds the player in ``slot`` took to answer quiz ``poll``, 0 without
        an answer."""
        ...

class Character(Drawable):
    """A character like the ones phones make, from ``scene.character``: it
    breathes, blinks and plays expressions, the same way it moves on a
    phone. Place, scale and animate it like any drawable.
    """
    @property
    def avatar(self) -> list[int]:
        """Its parts: [body, color, eyes, mouth, extra]."""
        ...
    def express(self, expression: Optional[str] = None, *, loop: bool = False) -> None:
        """Play ``expression`` from the cursor: once, or with ``loop=True``
        until the next one. ``None`` goes back to the character's own face.

        Expressions: ``happy``, ``sad``, ``hurt``, ``winner`` and
        ``surprised``. Glasses and sunglasses stay on through them. Raises
        ``ValueError`` for an unknown expression.

        Example:
            hero.express("winner", loop=True)
        """
        ...
    @staticmethod
    def expressions() -> list[str]:
        """The expressions characters can play."""
        ...

class LiveZone:
    """A part of the scene where the audience plays, from
    ``scene.live_zone``.

    While presenting, each player arrives in it as the character they made
    on their phone, and the zone's behavior poses that character every
    frame. Previews and exports replay the scene's rehearsal the same way
    every time. The behavior is compiled into the scene, so a presented
    ``.gaanim`` runs it without Python. Characters are drawn above the rest
    of the scene, clipped to the zone's bounds.
    """
    @property
    def instructions(self) -> int:
        """How many instructions the compiled behavior runs per player."""
        ...
    def close(self) -> None:
        """Stop the zone at the cursor instead of at the end of the segment
        where it opened. Raises ``ValueError`` if already closed."""
        ...

class Condition:
    """What the audience must do before a stop advances by itself, from
    ``poll.answered``, ``quiz.time_up`` or ``audience.at_least``.

    ``a | b`` holds when either holds and ``a & b`` when both do.
    """
    def __or__(self, other: Condition) -> Condition: ...
    def __and__(self, other: Condition) -> Condition: ...

class Parameter:
    """An animatable scalar usable directly or as an explicit callback input."""
    @property
    def current(self) -> float: ...
    def set(self, value: float) -> None: ...
    @property
    def animate(self) -> Anim:
        """Return a pure proxy; use ``parameter.animate.set(value)`` and pass it to ``Scene.play``."""
        ...
    def add_updater_fn(
        self,
        callback: Callable[[float, float, float], float],
        *,
        reset: Callable[[], None] | None = None,
        fixed_dt: float | None = None,
    ) -> Parameter:
        """Drive the scalar as ``callback(current, dt, elapsed) -> value``.

        Pair ``reset`` with a positive ``fixed_dt`` for deterministic seeking
        and export. Fixed-step drawable simulations run first, so this callback
        can derive a force or readout from their same-frame state. The callback
        must return a finite number.
        """
        ...
    def drive_from_samples(
        self,
        times: Sequence[float],
        values: Sequence[float],
        *,
        interpolation: Literal["linear", "step"] = "linear",
        scale: float = 1.0,
        offset: float = 0.0,
    ) -> Parameter:
        """Drive this parameter's value along a sampled series, natively.

        The value becomes ``offset + scale * sample`` as a pure function of
        timeline time, so computed values, readouts, and reactive plots
        referencing this parameter follow the series without Python callbacks.
        ``times`` are relative to the timeline cursor where this call is made;
        before it the parameter keeps its value or earlier animations.

        Example:
            phase = scene.viz.parameter(0.0)
            phase.drive_from_samples(times, values, scale=2.0 * math.pi)
        """
        ...
    def remove_updater(self) -> None: ...

class Readout(Drawable):
    """A reactive numeric display with equation spacing and baseline-aligned terms."""
    @property
    def label(self) -> Optional[Drawable]: ...
    @property
    def equals(self) -> Optional[Drawable]: ...
    @property
    def number(self) -> Drawable: ...
    @property
    def unit(self) -> Optional[Drawable]: ...
    def move_to(self, x: Any, y: Any = None, anchor: AnchorName | Anchor | TextAnchor | None = None) -> Readout:
        """Position the readout and return it.

        An Anchor places that point of its box at (x, y); without one, its
        center goes there. A TextAnchor places its baseline there, so it lines
        up with Text, and BASELINE_LEFT keeps its start fixed while the number
        changes width. TextAnchor requires x and y; either may be a reactive
        scalar.
        """
        ...

class RollingNumber(Drawable):
    """A numeric wheel display. Animate the value with animate.set or count_to.

    Use visual.animate for position, opacity and other drawable animations.
    Formatting is fixed at creation; movement is deterministic under seeks.
    """
    def move_to(self, x: Any, y: Any = None, anchor: AnchorName | Anchor | TextAnchor | None = None) -> RollingNumber:
        """Position the display and return this counter.

        Anchor uses the complete wheel window, including line_height padding;
        omitted anchor preserves Drawable's visual-center placement. TextAnchor
        uses the font baseline of settled digits, allowing alignment with Text.
        TextAnchor requires x and y; either coordinate may be a reactive scalar.
        """
        ...
    def fill(self, paint: Paint) -> RollingNumber:
        """Set the glyph fill and preserve the counter for fluent chaining."""
        ...
    def opacity(self, op: ScalarSource) -> RollingNumber:
        """Set or bind display opacity and return this counter."""
        ...
    @property
    def parameter(self) -> Parameter:
        """Underlying scalar, usable in computed inputs, readouts and sampled drivers."""
        ...
    @property
    def visual(self) -> Drawable:
        """The display drawable; use visual.animate for geometry and appearance animations."""
        ...
    @property
    def current(self) -> float:
        """Return the underlying Parameter's authoring-side current value."""
        ...
    def set(self, value: float, *, snap: bool = False) -> RollingNumber:
        """Set the numeric value immediately and return self; after declaration this is a reversible cut.

        The value is used exactly: a fraction of the smallest display unit
        leaves a wheel between two digits. ``snap=True`` first rounds it to
        the nearest value shown with ``decimals`` (61.7956 → 61.8 with
        ``decimals=1``), so ``current`` matches the display.
        Raise ValueError for non-finite values or abs(value)*10**decimals >= 1e15.
        """
        ...
    @property
    def animate(self) -> Anim:
        """Scalar animation proxy: animate.set(value).duration(seconds).easing(...)."""
        ...
    def count_to(self, value: float, *, duration: float = 1.0, snap: bool = False) -> Anim:
        """Build a count animation for scene.play; accepts Anim easing and delay modifiers.

        The target is used exactly, with no implicit rounding. ``snap=True``
        rounds it to the nearest value shown with ``decimals`` so the wheels
        settle on clean digits and ``current`` matches the display at the end,
        e.g. ``count_to(61.7956, snap=True)`` ends on 61.8 with ``decimals=1``.
        Raise ValueError for an out-of-range value or non-finite/negative duration.
        """
        ...

class ProgressRing(Drawable):
    """A progress ring or countdown: a track, an arc and a centered label.

    The arc starts at 12 o'clock and fills clockwise with ``current / maximum``
    of a full turn (clamped to ``[0, 1]``); its box is the whole ring, so
    layout does not follow the sweep. Style or animate the parts through
    ``arc``, ``track`` and ``label``, and the whole ring through ``visual``;
    ``animate`` animates the value. The label settles on whole digits: it
    rounds the percentage (a countdown rounds the seconds up) and rolls to
    the next digit as the value crosses it.
    """
    @property
    def visual(self) -> Drawable:
        """The group of track, arc and label; use ``visual.animate`` to move or fade the ring."""
        ...
    def move_to(self, x: Any, y: Any = None, anchor: AnchorName | Anchor | None = None) -> ProgressRing:
        """Position the ring by its center and return this ProgressRing."""
        ...
    def shift_by(self, dx: float, dy: float) -> ProgressRing:
        """Move the ring and return this ProgressRing."""
        ...
    def opacity(self, op: ScalarSource) -> ProgressRing:
        """Set or bind the ring's opacity and return this ProgressRing."""
        ...
    @property
    def parameter(self) -> Parameter:
        """Underlying scalar, usable in computed inputs, readouts and sampled drivers."""
        ...
    @property
    def arc(self) -> Drawable:
        """The progress arc, stroked with round caps."""
        ...
    @property
    def track(self) -> Optional[Drawable]:
        """The full faint circle behind the arc, or ``None`` with ``track=False``."""
        ...
    @property
    def label(self) -> Optional[Drawable]:
        """The rolling-number label, or ``None`` with ``label=False``."""
        ...
    @property
    def maximum(self) -> float:
        """Value that completes the ring: ``1.0`` for rings, the seconds for countdowns."""
        ...
    @property
    def current(self) -> float:
        """Return the authoring-side current value."""
        ...
    def set(self, value: float) -> ProgressRing:
        """Set the value immediately and return self; after declaration this is a reversible cut.

        Raise ValueError for a non-finite value.
        """
        ...
    @property
    def animate(self) -> Anim:
        """Scalar animation proxy of the value: ``animate.set(value).duration(seconds)``.

        Example:
            scene.play([ring.animate.set(0.75).duration(1.2)])
        """
        ...
    def count_down(self, duration: Optional[float] = None) -> Anim:
        """Animate the value to zero at a constant speed.

        ``duration`` defaults to the current value, so a countdown created
        with ``countdown(10)`` runs in real time for ten seconds. Raise
        ValueError for a negative or non-finite duration.

        Example:
            timer = scene.viz.countdown(10)
            scene.play([timer.count_down()])
        """
        ...

class BarRaceAnimation:
    """Animation proxy of a ``BarRace``: ``race.animate.play()``."""
    def play(self) -> Anim:
        """Run from the current position to the last keyframe at a constant rate.

        The default duration is one second per keyframe still to play;
        chain ``.duration(seconds)`` to fit the whole race in a fixed time.

        Example:
            scene.play([race.animate.play().duration(20)])
        """
        ...
    def to(self, position: float) -> Anim:
        """Move to a keyframe ``position`` at a constant rate.

        ``0`` is the first keyframe and fractional positions lie between
        keyframes. Raise ValueError outside ``[0, frame_count - 1]``.
        """
        ...

class BarRace(Drawable):
    """A bar chart race: ranked bars that grow, overtake and leave the top.

    The race is a pure function of one keyframe position: values interpolate
    linearly between keyframes, two bars that cross swap slots with an eased
    motion instead of jumping (every bar has its own slot between crossings), bars leaving the ``top`` ranks fade out
    below the last slot, and the longest bar always spans the bar area. Names
    sit in a column left of the bars, rolling numbers follow each bar's end and
    the ticker in the bottom-right corner shows the keyframe label (whole
    number labels such as years roll; other labels crossfade). Seeking shows
    the same frame as playing up to it.
    """
    @property
    def visual(self) -> Drawable:
        """The group of every row and the ticker; use ``visual.animate`` to move or fade the race."""
        ...
    def move_to(self, x: Any, y: Any = None, anchor: AnchorName | Anchor | None = None) -> BarRace:
        """Position the race by its center and return this BarRace."""
        ...
    def shift_by(self, dx: float, dy: float) -> BarRace:
        """Move the race and return this BarRace."""
        ...
    def opacity(self, op: ScalarSource) -> BarRace:
        """Set or bind the race's opacity and return this BarRace."""
        ...
    @property
    def parameter(self) -> Parameter:
        """Keyframe position, usable in computed inputs, readouts and sampled drivers."""
        ...
    @property
    def position(self) -> float:
        """Authoring-side keyframe position; ``0.0`` until set or animated."""
        ...
    @property
    def frame_count(self) -> int:
        """Number of keyframes."""
        ...
    @property
    def names(self) -> list[str]:
        """Bar names in the order they first appear in ``frames``."""
        ...
    @property
    def ticker(self) -> Optional[Drawable]:
        """The keyframe label, or ``None`` with ``ticker=False``."""
        ...
    def bar(self, name: str) -> Drawable:
        """The row of bar ``name``: its bar, name and value, moving between slots.

        The race moves the row and fades it out below the last shown rank;
        its own opacity stays free, so ``race.bar(name).animate.opacity(0.3)``
        dims it on top of that fade. Raise KeyError for an unknown name.
        """
        ...
    def set(self, position: float) -> BarRace:
        """Jump to a keyframe position and return self; after declaration this is a reversible cut.

        Raise ValueError outside ``[0, frame_count - 1]``.
        """
        ...
    @property
    def animate(self) -> BarRaceAnimation:
        """Animation proxy: ``animate.play()`` runs the race, ``animate.to(position)`` moves to a keyframe."""
        ...

class Treemap(Drawable):
    """A treemap from ``scene.viz.treemap``: nested rectangles whose areas follow the values.

    Every cell is an ordinary rectangle with a key: the names of its path
    joined with ``/`` (``"Europe/France"``), parents before their children.
    Groups are panels with their name at the top; leaves take the color of
    their outermost group, which keeps it by name through ``animate.to``.
    """
    @property
    def keys(self) -> list[str]:
        """The keys of the current cells, parents before their children."""
        ...
    def cell(self, key: str) -> Drawable:
        """The rectangle of the cell ``key``, as a ``Drawable``; ``treemap[key]`` is the same.

        After ``animate.to`` it is the new version's cell. An unknown key
        raises ``KeyError``.

        Example:
            scene.play([treemap.cell("Asia/China").animate.indicate()])
        """
        ...
    def __getitem__(self, key: str) -> Drawable: ...
    @property
    def animate(self) -> TreemapAnimation:
        """Animation proxy: ``Drawable.animate`` plus ``to``."""
        ...

class TreemapAnimation(Anim):
    """Animation proxy of a ``Treemap``: an ``Anim`` with ``to``."""
    def to(self, data: DataTable | DataSource | Mapping[str, Sequence[float | str | None]] | Any) -> Anim:
        """Change the treemap to ``data``, read with the same ``path`` and ``value`` columns.

        Cells whose key both versions have slide and resize to their new
        place; the others fade out and in, and the new version takes over at
        the end. Later changes and ``cell`` start from ``data``. Invalid
        data raises ``ValueError``, as in ``scene.viz.treemap``.

        Example:
            scene.play([treemap.animate.to(gdp_2025).duration(1.2)])
        """
        ...

class Sankey(Drawable):
    """A sankey diagram from ``scene.viz.sankey``: flows between nodes as ribbons.

    Nodes are bars named by their names, laid out in layers by the longest
    chain of flows that leads to them; each flow is a ribbon from its
    source's right edge to its target's left edge, as wide as its value on
    the bars' scale, in its source's color. Labels sit beside the bars,
    facing the middle of the diagram. Nodes keep their colors by name
    through ``animate.to``.
    """
    @property
    def nodes(self) -> list[str]:
        """The node names, in the order they first appear in the flows."""
        ...
    def node(self, name: str) -> Drawable:
        """The bar of the node ``name``; an unknown name raises ``KeyError``."""
        ...
    def flow(self, source: str, target: str) -> Drawable:
        """The ribbon of the flow from ``source`` to ``target``; ``KeyError`` when there is none.

        Example:
            scene.play([sankey.flow("coal", "power").animate.opacity(1.0)])
        """
        ...
    @property
    def animate(self) -> SankeyAnimation:
        """Animation proxy: ``Drawable.animate`` plus ``to``."""
        ...

class SankeyAnimation(Anim):
    """Animation proxy of a ``Sankey``: an ``Anim`` with ``to``."""
    def to(self, flows: DataTable | DataSource | Mapping[str, Sequence[float | str | None]] | Any) -> Anim:
        """Change the diagram to ``flows``, read with the same columns.

        Bars, labels and ribbons that both versions have move and reshape;
        the others fade out and in, and the new version takes over at the
        end. Invalid flows raise ``ValueError``, as in ``scene.viz.sankey``.

        Example:
            scene.play([energy.animate.to(flows_2030).duration(1.5)])
        """
        ...

class Variable(Drawable):
    """A visible ``Parameter`` with an equation-aligned reactive readout group."""
    @property
    def current(self) -> float: ...
    def set(self, value: float) -> None: ...
    @property
    def animate(self) -> Anim:
        """Return a pure scalar animation proxy for ``set(value)``."""
        ...
    def add_updater_fn(
        self,
        callback: Callable[[float, float, float], float],
        *,
        reset: Callable[[], None] | None = None,
        fixed_dt: float | None = None,
    ) -> None:
        """Drive the visible scalar from a callback; deterministic mode requires reset and fixed_dt."""
        ...
    def remove_updater(self) -> None: ...
    @property
    def label(self) -> Optional[Drawable]: ...
    @property
    def equals(self) -> Optional[Drawable]: ...
    @property
    def number(self) -> Drawable: ...
    @property
    def unit(self) -> Optional[Drawable]: ...
    def move_to(self, x: Any, y: Any = None, anchor: AnchorName | Anchor | TextAnchor | None = None) -> Variable:
        """Position the variable and return it, as Readout.move_to does."""
        ...
_ReactiveScalar: TypeAlias = ScalarSource

class CoordinateRef:
    def place(
        self,
        drawable: Drawable,
        *,
        anchor: Optional[AnchorName | Anchor] = None,
        offset: Optional[tuple[float, float]] = None,
    ) -> Drawable:
        """Place ``drawable`` at this coordinate, as ``Drawable.at_coordinate`` does.

        Without ``anchor`` the drawable is centered on the data point (its
        origin goes there); with one, that point of its box goes there, and
        ``offset`` moves it further in scene units: ``anchor="left",
        offset=(0.15, 0)`` sets a label just right of a point, however wide
        it is and whatever the axis scale.

        Example:
            plane.coord(t_max, peak).place(scene.text("max 0.30 g"), anchor="left", offset=(0.15, 0))
        """
        ...

class DataTable:
    def __init__(self, columns: Mapping[str, Sequence[float | str | None]] | Any) -> None: ...
    def __len__(self) -> int: ...
    @property
    def columns(self) -> list[str]: ...

class DataSource:
    def __init__(self, data: DataTable | Mapping[str, Sequence[float | str | None]] | Any, *, key: Optional[str] = None) -> None: ...
    def replace(self, data: DataTable | Mapping[str, Sequence[float | str | None]] | Any) -> None: ...
    def append(self, data: DataTable | Mapping[str, Sequence[float | str | None]] | Any) -> None: ...
    @property
    def version(self) -> int: ...
    def __len__(self) -> int: ...

class ChartAnimation:
    def to(self, target: ChartSpec, *, match_: Literal["key", "index"] = "key", fallback: Literal["error", "crossfade"] = "error") -> Anim:
        """Transition to ``target``, which replaces this chart when the clip ends.

        Same-dimension 2D charts morph their matching marks, axes, and labels
        and fade the rest; 2D↔3D and crossfade transitions fade between the
        charts. Between two arc charts each slice sweeps its angles and radii
        to the slice with its key (its row with ``match_="index"``); a slice
        without a partner closes on, or opens from, its middle angle.
        """
        ...
    def grow(self) -> Composition:
        """The entry of an arc chart: a hand turns clockwise from the start angle.

        Each slice opens in its place as the hand crosses it, the hand easing
        in and out over the whole entry. A slice's label fades in from when
        the hand passes its middle until the slice is complete; the guides
        fade in over the whole entry. Returns a ``Composition`` for
        ``scene.play``; any other chart raises ``ValueError``.

        Example:
            scene.play([chart.animate.grow()], duration=1.5)
        """
        ...

class Chart:
    """Materialized chart with stable marks, axes, grid, and guide layers."""
    def drawable(self) -> Drawable:
        """Return the root drawable used by layout and generic transforms."""
        ...
    def layer(self, name: Literal["marks", "axes", "grid", "guides", "labels"]) -> Drawable:
        """Return one semantic layer; ``axes`` includes grid, axes, ticks, numbers, and axis labels.

        ``grid`` exists when the axes draw one, ``guides`` when the spec has a
        legend or a guide title, and ``labels`` for bar and arc charts with a
        ``label`` encoding. Raise ValueError naming the chart's layers when it lacks the
        requested one.
        """
        ...
    @property
    def animate(self) -> ChartAnimation: ...
    def move_to(self, x: float, y: float) -> Chart:
        """Return a chart handle translated in the 2D canvas plane."""
        ...
    def move_to_3d(self, x: float, y: float, z: float) -> Chart:
        """Return a chart handle translated in world coordinates."""
        ...
    def scale_to(self, factor: float) -> Chart:
        """Return a uniformly scaled chart handle."""
        ...
    def inspect(self, fields: Sequence[str], *, format: Optional[str] = None) -> Chart:
        """Enable preview-only inspection metadata for the selected data fields."""
        ...
    @property
    def inspection_enabled(self) -> bool:
        """Report whether preview inspection was enabled for this handle."""
        ...

class VectorField:
    """A reusable 2D or 3D vector-valued function bound to a coordinate space."""
    @property
    def dimensions(self) -> Literal[2, 3]: ...
    @property
    def evaluation(self) -> Literal["native", "python"]:
        """Report whether symbolic tracing succeeded or Python fallback is used."""
        ...
    def arrows(
        self,
        *,
        resolution: Optional[tuple[int, int] | tuple[int, int, int]] = None,
        min_length: float = 0.0,
        max_length: Optional[float] = None,
        length_scale: float = 1.0,
        width: float = 0.02,
        tip_length: Optional[float] = None,
        tip_width: Optional[float] = None,
        color: Optional[ColorLike] = None,
        colormap: Optional[ColorMapLike] = None,
        color_range: Optional[tuple[float, float]] = None,
    ) -> ArrowVectorField: ...
    def streamlines(
        self,
        *,
        seeds: Optional[tuple[int, int] | tuple[int, int, int]] = None,
        direction: Literal["forward", "backward", "both"] = "both",
        tolerance: float = 1e-4,
        min_step: float = 1e-5,
        max_step: float = 0.1,
        max_time: float = 3.0,
        max_length: Optional[float] = None,
        max_steps: int = 10_000,
        stagnation: float = 1e-10,
        padding: float = 0.05,
        separation: float = 0.035,
        width: float = 0.02,
        opacity: float = 1.0,
        color: Optional[ColorLike] = None,
        colormap: Optional[ColorMapLike] = None,
        color_range: Optional[tuple[float, float]] = None,
    ) -> StreamLines: ...
    def advect(
        self,
        target: Drawable,
        seed: tuple[float, float] | tuple[float, float, float],
        *,
        duration: float = 3.0,
        direction: Literal["forward", "backward", "both"] = "forward",
        tolerance: float = 1e-4,
        min_step: float = 1e-5,
        max_step: float = 0.1,
        max_time: float = 3.0,
        max_length: Optional[float] = None,
        max_steps: int = 10_000,
        stagnation: float = 1e-10,
        padding: float = 0.05,
    ) -> Anim:
        """Advect a drawable's center along one finite seekable trajectory."""
        ...
    def particles(
        self,
        count: int = 32,
        *,
        radius: Optional[float] = None,
        duration: float = 3.0,
        tolerance: float = 1e-4,
        min_step: float = 1e-5,
        max_step: float = 0.1,
        max_time: float = 3.0,
        max_length: Optional[float] = None,
        max_steps: int = 10_000,
        stagnation: float = 1e-10,
        padding: float = 0.05,
        color: Optional[ColorLike] = None,
        colormap: Optional[ColorMapLike] = None,
        color_range: Optional[tuple[float, float]] = None,
        opacity: float = 1.0,
    ) -> FlowParticles: ...

class ArrowVectorField:
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...

class StreamLines:
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...
    def flow(self, duration: float = 2.0, *, time_width: float = 0.15) -> list[Anim]:
        """Animate brighter moving highlights without clipping the persistent base lines."""
        ...

class FlowParticles:
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...
    def flow(self) -> list[Anim]:
        """Return one finite seekable advection clip per retained particle."""
        ...

class CoordinateSpaceAnimation:
    def create(self) -> Anim:
        """Trace coordinate-space vector layers with resolution-independent strokes."""
        ...
    def write(self) -> Anim: ...
    def fade_in(self) -> Anim: ...
    def fade_out(self) -> Anim: ...
    def move_to(self, x: float, y: float) -> Anim: ...
    def scale_to(self, factor: float) -> Anim: ...
    def rotate_to(self, radians: float) -> Anim: ...
    def view_to(self, x_domain: tuple[float, float], y_domain: tuple[float, float]) -> Anim:
        """Animate the data-domain window, keeping axis text and stroke widths.

        The plot area keeps its position; axes, grids, ticks, numbers and
        data marks are clipped to it, and axis titles stay in place. Numbers and
        ``scatter_data`` markers keep their size and proportions.
        Axes, grids and plotted paths keep their stroke widths throughout the zoom.
        Axes with automatic ticks (``Axis.linear(a, b)`` without ``.ticks``)
        regenerate their grid lines, ticks and numbers for the target window:
        the new step cross-fades in while the old one fades out, and a
        zoom-out extends the axis and grid beyond the original domain. Axes
        with a fixed ``.ticks(step)`` keep that step. Style layers before the
        first ``view_to``: regenerated ticks copy the style they find then.
        Returns an unscheduled animation; once played, ``data_to_local``
        follows the new window.
        Raises ValueError for invalid domains or non-linear/time axes.
        """
        ...

class CoordinateSpace:
    """A Cartesian space (``Cartesian2D``) with addressable layers.

    Data marks built from it (``plot``, ``parametric``, ``scatter_data``,
    fields, bars and other statistical marks) are clipped to the plot area,
    also while ``view_to`` changes the window; call ``.no_clip()`` on a mark
    to let it overflow. Objects placed with ``at_coordinate`` are not
    clipped, nor are ``scene.viz.chart`` marks, whose inferred domains
    already fit their data.
    """
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> CoordinateSpaceAnimation: ...
    def move_to(self, x: float, y: float) -> CoordinateSpace: ...
    def scale_to(self, factor: float) -> CoordinateSpace: ...
    def rotate_to(self, radians: float) -> CoordinateSpace: ...
    def view_to(self, x_domain: tuple[float, float], y_domain: tuple[float, float]) -> CoordinateSpace:
        """Set the data-domain window at the cursor and return this space.

        The plot area keeps its position; axes, grids, ticks, numbers and
        data marks are clipped to it, and axis titles stay in place. Numbers and
        ``scatter_data`` markers keep their size and proportions while
        following the view positions.
        Axes, grids and plotted paths retain their authored stroke widths.
        Axes with automatic ticks regenerate their grid lines, ticks and
        numbers for the new window; axes with a fixed ``.ticks(step)`` keep it.
        Curves from ``plot`` without ``domain=`` cover every x window authored
        with ``view_to`` (before or after the curve is declared), so they
        reach the edge of a zoomed-out view; an explicit ``domain=`` is always
        kept. ``plot`` and ``parametric`` curves, reactive ones included, are
        sampled with their tolerance divided by the largest view
        magnification so they stay smooth when zoomed in.
        Raises ValueError unless domains are finite and increasing on linear/time axes.
        """
        ...
    def coord(self, x: float, y: float) -> CoordinateRef: ...
    def data_to_local(self, x: float, y: float) -> tuple[float, float]:
        """Map data to this space's local coordinates through the view at the cursor."""
        ...
    def data_to_scene(self, x: float, y: float) -> PointRef:
        """Return a scene-space point at data ``(x, y)`` for objects outside the space.

        The point is resolved every frame through the live ``view_to`` window
        and the space's own move, scale and rotation, so labels, arrows and
        connectors that are not children of the space keep pointing at the
        data. Use it wherever an ``Endpoint`` is accepted, for example
        ``label.follow(plane.data_to_scene(2, 4), offset=(0, 0.3))``.
        Non-finite or out-of-scale data raises ``ValueError``.
        """
        ...
    def point_ref(self, x: _ReactiveScalar, y: _ReactiveScalar) -> PointRef:
        """Return a scene-space point at reactive data ``(x, y)``, re-read every frame.

        Like ``data_to_scene``, but ``x`` and ``y`` may be numbers, a
        ``Parameter`` (driven by ``drive_from_samples`` or animated), a
        ``Computed`` value or time. The point follows the values, the live
        ``view_to`` window and the space's move, scale and rotation. A value
        the axis cannot map, such as a negative number on a log axis, leaves
        the point where it was.

        Example:
            rho = scene.viz.parameter(0.0).drive_from_samples(times, densities)
            q = scene.viz.parameter(0.0).drive_from_samples(times, flows)
            scene.geometry.dot(0.08).follow(plane.point_ref(rho, q))
        """
        ...
    def local_to_data(self, x: float, y: float) -> tuple[float, float]:
        """Map local coordinates to data through the view at the cursor."""
        ...
    def layer(self, name: Literal["grid", "major_grid", "minor_grid", "axis", "axes", "ticks", "numbers", "labels"]) -> Drawable: ...
    def plot(
        self,
        function: Callable[..., float],
        domain: Optional[tuple[float, float]] = None,
        *,
        samples: Optional[int] = None,
        tolerance: float = 0.0075,
        derivative: Optional[Callable[..., float]] = None,
        inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (),
    ) -> Drawable: ...
    def parametric(self, function: Callable[..., tuple[float, float]], domain: tuple[float, float], *, samples: Optional[int] = None, tolerance: float = 0.0075, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = ()) -> Drawable: ...
    def implicit(self, function: Callable[[float, float], float], *, resolution: tuple[int, int] = (96, 64)) -> Drawable: ...
    def contour(self, function: Callable[[float, float], float], levels: Sequence[float], *, resolution: tuple[int, int] = (96, 64)) -> Drawable: ...
    def field(self, function: Callable[..., tuple[float, float]], *, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = ()) -> VectorField:
        """Evaluate a vector callback from coordinates followed by explicit inputs."""
        ...
    def projections(self, x: float, y: float) -> Drawable: ...
    def secant(self, function: Callable[[float], float], x0: float, x1: float) -> Drawable: ...
    def tangent(self, function: Callable[[float], float], x: float, *, length: Optional[float] = None, dx: Optional[float] = None) -> Drawable: ...
    def normal(self, function: Callable[[float], float], x: float, *, length: Optional[float] = None, dx: Optional[float] = None) -> Drawable: ...
    def area_under(self, function: Callable[[float], float], domain: tuple[float, float], *, samples: int = 160, baseline: float = 0.0) -> Drawable: ...
    def riemann_sum(self, function: Callable[[float], float], domain: tuple[float, float], *, rectangles: int = 12, method: Literal["left", "midpoint", "middle", "right"] = "midpoint", baseline: float = 0.0) -> Drawable: ...
    def plot_data(
        self,
        xs: Sequence[Optional[float]],
        ys: Sequence[Optional[float]],
        *,
        step: bool = False,
        baseline: Optional[float] = None,
        policy: Literal["gap", "drop", "error"] = "gap",
        color: Optional[ColorLike] = None,
        width: Optional[float] = None,
    ) -> Drawable:
        """Plot a raw data series in this space's data coordinates.

        The curve follows the plane, so repositioning the space carries the
        series with it. ``None`` entries mark missing samples; ``policy``
        controls non-finite ones. Pass ``step=True`` for a step chart and
        ``baseline`` (data units) for a filled area.

        Example:
            plane = scene.cartesian_2d(Axis.linear(0, 30), Axis.linear(-0.4, 0.4))
            curve = plane.plot_data(times, accel, color=CYAN, width=0.04)
            scene.play(curve.animate.create().duration(2.0))
        """
        ...
    def scatter_data(
        self,
        xs: Sequence[Optional[float]],
        ys: Sequence[Optional[float]],
        *,
        radius: float = 0.06,
        policy: Literal["gap", "drop", "error"] = "gap",
        color: Optional[ColorLike] = None,
    ) -> Drawable:
        """Plot a data series as scatter dots in this space's data coordinates.

        ``radius`` is in scene units; ``view_to`` moves the dot centers with the
        data window while keeping each marker circular at that radius.

        Example:
            dots = plane.scatter_data(periods, spectral_values, radius=0.07, color=GOLD)
        """
        ...

class NumberLine:
    """A one-dimensional typed coordinate space with scale-aware labels and reactive points."""
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...
    def coord(self, value: float) -> CoordinateRef: ...
    def data_to_local(self, value: float) -> float: ...
    def point_ref(
        self,
        value: _ReactiveScalar,
        *,
        normal_offset: Optional[_ReactiveScalar] = None,
    ) -> PointRef:
        """Map a scalar into a reactive point in the line's local frame.

        ``normal_offset`` is measured perpendicular to the line in local canvas
        units; ``None`` means zero. Continuous scales are supported. A
        categorical axis raises ``ValueError`` for reactive scalar values.
        """
        ...
    def function(
        self,
        function: Callable[..., float],
        domain: Optional[tuple[float, float]] = None,
        *,
        normal_scale: float = 1.2,
        reveal: Optional[_ReactiveScalar] = None,
        samples: Optional[int] = None,
        tolerance: float = 0.0075,
        inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (),
    ) -> Drawable:
        """Plot a scalar Python function perpendicular to this number line.

        Function outputs ``-1`` and ``1`` map to ``-normal_scale`` and
        ``normal_scale`` local canvas units. Coordinates are passed before the
        explicitly declared input values. When ``reveal`` is provided, it is the exact
        data-space end of the visible curve, allowing a point and the path to
        share one ``Parameter`` without arc-length drift. Sampling and
        parameter updates remain in Rust.
        Invalid domains, sampling settings, or non-positive scales raise
        ``ValueError``.
        """
        ...
    def layer(self, name: Literal["axis", "ticks", "numbers", "labels"]) -> Drawable: ...

class PolarSpace:
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...
    def coord(self, radius: float, angle: float) -> CoordinateRef: ...
    def layer(self, name: Literal["grid", "axes", "numbers", "labels"]) -> Drawable:
        """Return a stable polar layer; disabled layers are empty Drawables."""
        ...
    def plot(self, function: Callable[[float], float], domain: tuple[float, float] = (0.0, 6.283185307179586), *, samples: int = 360) -> Drawable: ...

class CoordinateSpace3D:
    def drawable(self) -> Drawable: ...
    @property
    def animate(self) -> Anim: ...
    def layer(self, name: Literal["grid", "axes", "ticks", "numbers", "labels"]) -> Drawable:
        """Return an independently animatable scale-aware 3D axes layer."""
        ...
    def move_to_3d(self, x: float, y: float, z: float) -> CoordinateSpace3D: ...
    def scale_to(self, factor: float) -> CoordinateSpace3D: ...
    def data_to_local(self, x: float, y: float, z: float) -> tuple[float, float, float]: ...
    def local_to_data(self, x: float, y: float, z: float) -> tuple[float, float, float]: ...
    def surface(
        self,
        function: Callable[..., float],
        *,
        resolution: tuple[int, int] = (64, 48),
        inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (),
        vectorized: bool = False,
        color_map: Optional[ColorMapLike] = None,
        material: Optional[Material3D] = None,
    ) -> Drawable:
        """Sample ``z = f(x, y)`` on a grid of ``resolution`` points and draw it as a mesh.

        ``function`` takes x, y and the current values of ``inputs`` (reactive,
        as in ``plot``) and returns z. Vertices are colored by height, lowest to
        highest, with ``color_map``: a ``ColorMap`` or the name of a built-in
        map such as ``"viridis"`` or ``"plasma"``. Without one, a blue, green
        and red ramp.

        ``vectorized=True`` calls ``function`` once for the whole grid, each
        time its inputs change, instead of once per vertex: ``x`` and ``y``
        are read-only numpy arrays with one entry per vertex, the inputs are
        numbers, and it returns an array of heights (or one number for all).
        A NaN height leaves a hole. It needs numpy, and is much faster for
        large or animated grids.

        With a ``material`` the surface is lit by the scene's ``lighting_3d``
        on both sides, keeping its colors, and casts and receives shadows;
        without one it is unlit.

        Example:
            hill = space.surface(lambda x, y: math.exp(-(x * x + y * y)), color_map="magma")
            relief = space.surface(lambda x, y: math.sin(x) * math.cos(y), material=Material3D.matte())
            wave = space.surface(lambda x, y, t: np.sin(x + t) * np.cos(y), inputs=[phase], vectorized=True)
        """
        ...
    def parametric(self, function: Callable[..., tuple[float, float, float]], domain: tuple[float, float], *, samples: int = 320, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = ()) -> Drawable: ...
    def parametric_surface(
        self,
        function: Callable[..., Any],
        u_domain: tuple[float, float],
        v_domain: tuple[float, float],
        *,
        resolution: tuple[int, int] = (64, 48),
        inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (),
        vectorized: bool = False,
        color: Optional[Callable[..., Any]] = None,
        color_inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (),
        color_map: Optional[ColorMapLike] = None,
        color_range: Optional[tuple[float, float]] = None,
        material: Optional[Material3D] = None,
    ) -> Drawable:
        """Sample ``(u, v) -> (x, y, z)`` on a grid of ``resolution`` points and draw it as a mesh.

        ``function`` takes u, v and the current values of ``inputs`` (reactive,
        as in ``surface``) and returns a point in data coordinates; the mesh is
        sampled again only when an input changes, so a surface can bend into
        another. ``color(u, v)`` gives the value each vertex is colored by
        through ``color_map``. Without ``color_inputs`` it is sampled once, so
        the colors stay painted on the same points of the surface however it
        moves; with them, ``color(u, v, *color_inputs)`` is sampled again when
        they change. ``color_range`` is the pair of values at the two ends of
        the map; by default, the lowest and highest value. Without ``color``,
        vertices are colored by height, as in ``surface``.

        ``vectorized=True`` calls ``function`` and ``color`` once for the
        whole grid instead of once per vertex: ``u`` and ``v`` are read-only
        numpy arrays with one entry per vertex, and the inputs are numbers.
        ``function`` returns ``(x, y, z)`` arrays (or one array of shape
        ``(vertices, 3)``) and ``color`` one array, or a number for every
        vertex. A NaN coordinate leaves a hole. It needs numpy, and is much
        faster for large grids.

        With a ``material`` the surface is lit by the scene's ``lighting_3d``
        on both sides, keeping its vertex colors; without one it is unlit.
        Points outside the space's axes leave holes. Domains must be finite
        with start < end, and ``resolution`` at least 2 by 2.

        Example:
            tube = space.parametric_surface(
                lambda u, v, r: (r * np.cos(u), r * np.sin(u), v),
                (0, math.tau),
                (-1, 1),
                inputs=[radius],
                vectorized=True,
                color=lambda u, v: v,
                color_map="viridis",
                material=Material3D(roughness=0.5),
            )
        """
        ...
    def field(self, function: Callable[..., tuple[float, float, float]], *, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = ()) -> VectorField: ...

Cartesian2D: TypeAlias = CoordinateSpace
Cartesian3D: TypeAlias = CoordinateSpace3D
ComplexSpace: TypeAlias = CoordinateSpace

class Image(Drawable):
    """A local raster image with fluent framing and animatable source crop."""
    def frame(self, width: float, height: float, fit: Literal["contain", "cover", "stretch"] = "contain") -> Self:
        """Set a centered destination frame in scene units and return this object.

        Dimensions must be finite and positive. Later calls create reversible
        cuts at the scene cursor. Contain leaves transparent bands.
        """
        ...
    def crop(self, x: float, y: float, width: float, height: float, *, normalized: bool = False) -> Self:
        """Select source pixels within the fixed frame and return this object.

        Coordinates use the original source's top-left origin, with Y down.
        normalized=True uses fractions of its original dimensions. Invalid or
        out-of-bounds rectangles raise ValueError. Later calls are timeline cuts.
        """
        ...
    def quality(self, value: Literal["low", "medium", "high"]) -> Self:
        """Set raster sampling quality at the cursor; return this object.

        Invalid values raise ValueError. Video frame changes preserve quality.
        """
        ...
    def point_ref(self, x: float, y: float, *, normalized: bool = False) -> PointRef:
        """Point at source pixel ``(x, y)``, kept on that detail every frame.

        Pixels count from the source's top-left corner with y down, in the
        file's own resolution; ``normalized=True`` takes fractions of its
        size. The point is read every frame through the frame, the fit and
        the current crop, so it stays on the same detail while
        ``animate.crop`` pans or zooms (a Ken Burns), and it follows the
        image and its groups as they move, scale or turn. Use it wherever a
        ``PointRef`` goes: ``geometry.connector``, ``line``, ``follow``,
        ``camera.pan_to`` or ``camera.inset(..., follow=True)``.
        Non-finite coordinates raise ``ValueError``.

        Example:
            face = photo.point_ref(812, 240)
            scene.geometry.connector(label, face)
        """
        ...
    def region(self, x: float, y: float, width: float, height: float, *, normalized: bool = False) -> Drawable:
        """An invisible drawable over the source pixels ``x, y, width, height``.

        Pixels count as in ``point_ref``, and the region stays on them the
        same way, through crops, zooms and transforms. It draws nothing:
        ``annotate``, ``scene.fx.spotlight``, ``geometry.surrounding_rect``
        and connectors take it as their target, as they would any drawable.
        A region that a crop leaves outside the visible frame lies outside it
        too. An empty rectangle or non-finite values raise ``ValueError``.

        Example:
            face = photo.region(760, 180, 120, 140)
            ring = face.annotate.circle(color=scene.colors.accent)
            scene.play([ring.animate.create()])
        """
        ...
    @property
    def source_width(self) -> int:
        """Original source width in pixels, independent of crop and transforms."""
        ...
    @property
    def source_height(self) -> int:
        """Original source height in pixels, independent of crop and transforms."""
        ...

class Video(Drawable):
    """A local video drawable sharing the scene timeline with embedded audio.

    Use either one legacy Scene.play([video]) activation or finite segments.
    Mixing modes on one instance raises ValueError. Fluent setters retain Video.
    ``MediaLibrary.animated_image`` and ``MediaLibrary.image_sequence`` return
    silent videos of image frames, which play the same way.
    """
    def frame(self, width: float, height: float, fit: Literal["contain", "cover", "stretch"] = "contain") -> Self:
        """Set a centered destination frame in scene units and return this object.

        Dimensions must be finite and positive. Later calls create reversible
        cuts at the scene cursor. Contain leaves transparent bands.
        """
        ...
    def crop(self, x: float, y: float, width: float, height: float, *, normalized: bool = False) -> Self:
        """Select source pixels within the fixed frame and return this object.

        Coordinates use the original source's top-left origin, with Y down.
        normalized=True uses fractions of its original dimensions. Invalid or
        out-of-bounds rectangles raise ValueError. Later calls are timeline cuts.
        """
        ...
    def quality(self, value: Literal["low", "medium", "high"]) -> Self:
        """Set raster sampling quality at the cursor; return this object.

        Invalid values raise ValueError. Video frame changes preserve quality.
        """
        ...
    def point_ref(self, x: float, y: float, *, normalized: bool = False) -> PointRef:
        """Point at source pixel ``(x, y)``, kept on that detail every frame.

        Pixels count from the source's top-left corner with y down, in the
        file's own resolution; ``normalized=True`` takes fractions of its
        size. The point is read every frame through the frame, the fit and
        the current crop, so it stays on the same detail while
        ``animate.crop`` pans or zooms (a Ken Burns), and it follows the
        video and its groups as they move, scale or turn. Use it wherever a
        ``PointRef`` goes: ``geometry.connector``, ``line``, ``follow``,
        ``camera.pan_to`` or ``camera.inset(..., follow=True)``.
        Non-finite coordinates raise ``ValueError``.

        Example:
            face = photo.point_ref(812, 240)
            scene.geometry.connector(label, face)
        """
        ...
    def region(self, x: float, y: float, width: float, height: float, *, normalized: bool = False) -> Drawable:
        """An invisible drawable over the source pixels ``x, y, width, height``.

        Pixels count as in ``point_ref``, and the region stays on them the
        same way, through crops, zooms and transforms. It draws nothing:
        ``annotate``, ``scene.fx.spotlight``, ``geometry.surrounding_rect``
        and connectors take it as their target, as they would any drawable.
        A region that a crop leaves outside the visible frame lies outside it
        too. An empty rectangle or non-finite values raise ``ValueError``.

        Example:
            face = photo.region(760, 180, 120, 140)
            ring = face.annotate.circle(color=scene.colors.accent)
            scene.play([ring.animate.create()])
        """
        ...
    @property
    def source_width(self) -> int:
        """Original source width in pixels, independent of crop and transforms."""
        ...
    @property
    def source_height(self) -> int:
        """Original source height in pixels, independent of crop and transforms."""
        ...
    @property
    def source_duration(self) -> float:
        """Full source duration in seconds, before trim or speed changes."""
        ...
    @property
    def frame_rate(self) -> float:
        """Source frames per second used by deterministic timeline sampling.

        For an animated image, the rate of its shortest frame.
        """
        ...
    def segment(self, *, start: float, end: float, speed: Optional[float] = None, audio: Optional[bool] = None, volume: Optional[float] = None) -> VideoSegment:
        """Declare a finite selection of absolute source seconds for Scene.play.

        Require 0 <= start < end <= source_duration. Omitted controls inherit
        the video's speed, audio and volume, but never its offset/duration/loop.
        Playback lasts (end-start)/speed scene seconds; gaps hold the last frame
        silently. Overlap on this video or use in another scene raises ValueError.
        Creation does not schedule playback. Make a new segment to repeat it.
        """
        ...

class VideoSegment:
    """A single-use, finite Video selection accepted by play and compositions.

    Cannot be stretched. Scheduling is atomic: invalid batches consume nothing.
    """

class Lottie(Drawable):
    """A transformable Lottie JSON or dotLottie composition activated by ``Scene.play``.

    Rendering stays vector-based through Velato/Vello and follows exact scene
    seeks. Unsupported source features may be omitted and are listed in
    ``warnings``. A declaration belongs to one scene and can be activated once.
    ``animate.write()`` and ``animate.create()`` reveal vector contours in
    parallel, then fade in their authored fills and any raster images. These
    introductions do not start source playback; sequence the clip after them
    to animate from its selected first frame.
    """
    @property
    def animation_ids(self) -> list[str]:
        """Animation IDs in manifest order; empty for a JSON source."""
        ...
    @property
    def theme_ids(self) -> list[str]:
        """Available theme IDs in manifest order; empty for JSON."""
        ...
    @property
    def state_machine_ids(self) -> list[str]:
        """Available machine IDs in manifest order; empty for JSON."""
        ...
    def set_theme(self, id: Optional[str] = None) -> Lottie:
        """Apply a static theme at the current cursor; None restores the base.

        Before activation, sets the initial theme. Returns this clip without
        advancing time. Invalid or unsupported themes raise ValueError.
        """
        ...
    def set_input(self, name: str, value: float | int | bool | str) -> Lottie:
        """Set a typed machine input at the cursor, or initially before play.

        Returns this clip without advancing time. Unknown inputs, mismatched
        types and non-finite numbers raise ValueError. Bool is distinct from
        numeric inputs; other Python objects raise TypeError.
        """
        ...
    def fire_event(self, name: str) -> Lottie:
        """Fire a declared event at the current cursor and return this clip.

        Requires activation by Scene.play. Invalid names or inactive clips
        raise ValueError. Same-time commands preserve declaration order and
        replay deterministically when seeking and exporting.
        """
        ...
    @property
    def source_width(self) -> int: ...
    @property
    def source_height(self) -> int: ...
    @property
    def frame_rate(self) -> float: ...
    @property
    def source_duration(self) -> float: ...
    @property
    def warnings(self) -> list[str]: ...

class Geometry:
    """Scene-owned factory for vector, path, boolean, 3D, and reactive geometry."""
    def circle(self, radius: float) -> Drawable:
        """Create a circle of ``radius`` scene units centered at the origin.

        Place it with ``move_to``; style it with ``fill`` and ``stroke``.

        Example:
            planet = scene.geometry.circle(0.5).fill(BLUE).move_to(2, 0)
        """
        ...
    def extrude(
        self,
        source: Drawable,
        depth: float = 0.2,
        *,
        bevel: float = 0.0,
        material: Optional[Material3D] = None,
        tolerance: float = 0.01,
        keep_source: bool = False,
    ) -> Primitive3D:
        """Extrude the area a 2D drawable fills into a closed 3D mesh.

        The outline is read when the scene compiles, so text, equations,
        groups and imported SVGs work, and filled as it is drawn (nonzero
        rule): letters keep their holes. The mesh is ``depth`` deep, centered
        on the source's place in the z = 0 plane with its front facing the
        default camera, and has a front and back cap, side walls and, with
        ``bevel`` > 0, a 45° chamfer of that width on both caps (outlines
        thinner than twice the bevel keep square edges). Curves flatten to
        ``tolerance`` scene units: smaller is smoother and heavier. Without a
        ``material`` the mesh is matte in the source's fill color. The source
        stays a drawable of its own, hidden from the cursor on (2D draws over
        3D) unless ``keep_source``; later changes to it do not reshape the
        mesh. Turn the camera to see the depth. A source from another scene,
        a 3D, image, video or Lottie source, a non-positive ``depth`` or
        ``tolerance``, or a ``bevel`` that is negative or not less than half
        the depth raise ``ValueError``; an outline that encloses no area
        warns and leaves an empty mesh.

        Example:
            logo3d = scene.geometry.extrude(logo, depth=0.3, bevel=0.03, material=Material3D.metal(GOLD))
            word = scene.geometry.extrude(scene.text("HOLA"), depth=0.2)
        """
        ...
    def flat_3d(
        self,
        source: Drawable,
        *,
        material: Optional[Material3D] = None,
        tolerance: float = 0.01,
        keep_source: bool = False,
    ) -> Primitive3D:
        """Turn the area a 2D drawable fills into a flat, lit sheet to place in 3D.

        Like ``extrude`` with no depth: the outline of text, equations,
        shapes, groups or imported SVGs is read when the scene compiles and
        filled with the nonzero rule, so letters keep their holes. The sheet
        lies where the source is, in the z = 0 plane facing the default
        camera, with a face on each side (seen from behind it reads mirrored)
        that light shades and that casts shadows. Use ``move_to_3d`` and
        ``rotate_to_3d`` to put it on a wall, a floor or a face of a solid,
        unlike ``billboard``, which keeps 2D drawables facing the camera.
        Curves flatten to ``tolerance`` scene units. Without a ``material``
        the sheet is matte in the source's fill color. The source stays a
        drawable of its own, hidden from the cursor on unless
        ``keep_source``. A source from another scene, a 3D, image, video or
        Lottie source, or a non-positive ``tolerance`` raise ``ValueError``;
        an outline that encloses no area warns and leaves an empty mesh.

        Example:
            label = scene.geometry.flat_3d(scene.text("x²")).move_to_3d(0, -1, 0).rotate_to_3d(-1.5708, 0, 0)
        """
        ...
    def cube(self, size: float = 2.0, *, material: Optional[Material3D] = None) -> Primitive3D:
        """Create a centered cube with flat faces."""
        ...
    def sphere(self, radius: float = 1.0, *, segments: int = 32, rings: int = 16, material: Optional[Material3D] = None, color_at: Callable[[float, float], ColorLike] | None = None) -> Primitive3D:
        """Create a smooth-shaded UV sphere.

        ``color_at(latitude, longitude)`` runs once per mesh vertex at construction.
        Angles are in radians. Latitude runs from +π/2 at +Y to -π/2 at -Y.
        Longitude starts at +X and increases toward +Z in [0, 2π). The seam
        and poles use longitude zero. The returned colors replace the base
        color and interpolate across triangles while keeping material shading.
        A nonpositive or nonfinite radius, fewer than three segments, or fewer
        than two rings raises ValueError. Callback exceptions propagate.
        """
        ...
    def cylinder(self, radius: float = 1.0, height: float = 2.0, *, segments: int = 32, caps: bool = True, material: Optional[Material3D] = None) -> Primitive3D:
        """Create a Y-up cylinder."""
        ...
    def cone(self, radius: float = 1.0, height: float = 2.0, *, segments: int = 32, cap: bool = True, material: Optional[Material3D] = None) -> Primitive3D:
        """Create a Y-up cone."""
        ...
    def plane(self, width: float = 2.0, height: float = 2.0, *, subdivisions: tuple[int, int] = (1, 1), material: Optional[Material3D] = None) -> Primitive3D:
        """Create an XZ plane with upward-facing normals."""
        ...
    def torus(self, major_radius: float = 1.0, minor_radius: float = 0.3, *, segments: int = 48, rings: int = 24, material: Optional[Material3D] = None) -> Primitive3D:
        """Create a smooth Y-up torus centered at the origin.

        A tube ``minor_radius`` thick runs around a circle of
        ``major_radius`` in the XZ plane, so the torus lies flat like a
        plane; turn it with ``rotate_to_3d`` to stand it up. ``segments``
        divide the circle and ``rings`` the tube around. The mesh is closed,
        so it casts shadows like other solids. Non-positive radii, a
        ``minor_radius`` not less than ``major_radius``, fewer than 3
        ``segments`` or fewer than 3 ``rings`` raise ``ValueError``.

        Example:
            ring = scene.geometry.torus(1.2, 0.35, material=Material3D.metal(GOLD))
        """
        ...
    def arrow_3d(
        self,
        start: tuple[float, float, float],
        end: tuple[float, float, float],
        *,
        shaft_radius: Optional[float] = None,
        head_radius: Optional[float] = None,
        head_length: Optional[float] = None,
        segments: int = 24,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create a lit 3D arrow from ``start`` to ``end`` in world space.

        The arrow is a closed solid: a cylinder shaft capped at ``start`` and
        a cone head ending at ``end``, each with ``segments`` sides. Its sizes
        follow its length unless given in scene units: the shaft radius is
        2.5% of the length, the head's base three times the shaft's radius
        and the head 22% of the length. The drawable sits at the arrow's
        midpoint, so ``move_to_3d`` moves that point, rotations and scales
        turn about it and ``create()`` grows the arrow from it. Equal or
        non-finite points, non-positive sizes, a head not shorter than the
        arrow or not wider than the shaft, or fewer than 3 ``segments`` raise
        ``ValueError``.

        Example:
            velocity = scene.geometry.arrow_3d((0, 0, 0), (2, 1, 1), material=Material3D.matte(RED))
        """
        ...
    def tube(
        self,
        points: Sequence[tuple[float, float, float]],
        radius: float = 0.1,
        *,
        segments: int = 16,
        closed: bool = False,
        caps: bool = True,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create a lit tube of ``radius`` along the polyline through ``points``.

        The cross-section, a circle of ``segments`` sides, follows the path
        with rotation-minimizing frames, so the tube does not twist around
        it; a ``closed`` tube runs back to the first point and its seam meets.
        Corners keep the radius; turns sharper than 35° crease, gentler ones
        (sampled curves) stay smooth. ``caps`` closes the ends of an open
        tube; without them it is an open shell. Repeated points are skipped.
        The drawable sits at the center of the points' box: it is a
        ``Primitive3D`` like any other, so position, rotation, scale, opacity
        and material animate, and ``create()`` grows it from that center.
        Fewer than two distinct points (three when ``closed``), non-finite
        points, a non-positive ``radius`` or fewer than 3 ``segments`` raise
        ``ValueError``.

        Example:
            knot = scene.geometry.tube(points, 0.12, closed=True, material=Material3D.metal(GOLD))
        """
        ...
    def line_3d(
        self,
        start: Endpoint,
        end: Endpoint,
        thickness: float = 0.05,
        *,
        segments: int = 16,
        caps: bool = True,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create a lit 3D line ``thickness`` scene units across from ``start`` to ``end``.

        Each end is a point, ``(x, y, z)`` or ``(x, y)`` at z = 0, or a
        ``Drawable``, ``AnchorPoint`` or ``PointRef`` that the line follows:
        in every frame and seek it runs between where its ends are, like a
        bond between two atoms or an edge of a graph in 3D. It is a cylinder
        of ``segments`` sides, closed at both ends unless ``caps`` is false,
        that light shades and that keeps its thickness however long it gets;
        only its transform changes as it follows, never its mesh. Its ends
        place it, so move them to move it: ``move_to_3d``, ``rotate_to_3d``
        and ``scale`` on the line do nothing, while its opacity, material,
        glow and visibility work as on any ``Primitive3D``. ``create()``
        grows it from ``start`` to ``end`` and ``uncreate()`` takes it back
        to ``start``. Without a ``material`` it is matte white. A
        non-positive or non-finite ``thickness``, fewer than 3 ``segments``,
        or an end that is not finite or belongs to another scene raise
        ``ValueError``; any other end raises ``TypeError``.

        Example:
            atom_a = scene.geometry.sphere(0.3).move_to_3d(-1, 0, 0)
            atom_b = scene.geometry.sphere(0.3).move_to_3d(1, 0, 0)
            bond = scene.geometry.line_3d(atom_a, atom_b, 0.08, material=Material3D.matte(GRAY))
            scene.play([atom_b.animate.move_to_3d(1, 1, 1)])
        """
        ...
    def points_3d(
        self,
        positions: Sequence[tuple[float, float, float]],
        radius: float = 0.05,
        *,
        colors: Optional[Sequence[ColorLike]] = None,
        segments: int = 12,
        rings: int = 8,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create one drawable with a lit sphere of ``radius`` at each of ``positions``.

        The sphere's mesh uploads once and every point draws in one
        instanced draw, so a cloud of thousands of points stays a single
        object that moves, turns and fades as one; ``colors`` gives each
        point its color, in place of the material's (matte white by
        default). ``create()`` grows the points in one after another, in the
        order given, and ``uncreate()`` shrinks them away; ``animate.
        transform_to`` another cloud of as many points moves each point to
        the point at its place in the other list, and blends their colors.
        Positions are in the drawable's own coordinates, so ``move_to_3d``
        places the cloud's origin. Numpy arrays of shape ``(n, 3)`` work.
        No positions, non-finite values, a ``colors`` of another length or a
        non-positive ``radius`` raise ``ValueError``.

        Example:
            cloud = scene.geometry.points_3d(samples, radius=0.04, colors=[GOLD] * len(samples))
            scene.play([cloud.animate.create().duration(2)])
        """
        ...
    def instances(
        self,
        mesh: Primitive3D,
        positions: Sequence[tuple[float, float, float]],
        *,
        scales: Optional[Sequence[float | tuple[float, float, float]]] = None,
        rotations: Optional[Sequence[tuple[float, float, float]]] = None,
        colors: Optional[Sequence[ColorLike]] = None,
        keep_mesh: bool = False,
    ) -> Primitive3D:
        """Create one drawable that draws ``mesh``'s mesh, with its material, at each of ``positions``.

        Each copy is scaled by its entry of ``scales`` (one number, or one
        per axis), turned by its ``rotations`` entry (radians about x, y and
        z, as ``rotate_to_3d``) and colored by its ``colors`` entry, in that
        order, then placed at its position. As ``points_3d``, the mesh
        uploads once and every copy draws in one instanced draw: voxels,
        crystal lattices, forests of arrows. ``mesh`` is a template, hidden
        unless ``keep_mesh``; later changes to it do not reach the copies.
        ``create()``, ``uncreate()`` and ``animate.transform_to`` work as for
        ``points_3d``. A ``mesh`` of another scene, or one that is not a
        solid, ``torus``, ``arrow_3d``, ``tube``, ``mesh`` or ``revolve``
        (an extrusion, ``flat_3d``, ``line_3d``, a surface or copies
        themselves), no positions, non-finite values or lists of another
        length raise ``ValueError``; a scale that is neither a number nor a
        triple raises ``TypeError``.

        Example:
            cube = scene.geometry.cube(0.18, material=Material3D.matte(BLUE))
            voxels = scene.geometry.instances(cube, cells, colors=shades)
        """
        ...
    def mesh(
        self,
        vertices: Sequence[tuple[float, float, float]],
        triangles: Sequence[tuple[int, int, int]],
        *,
        colors: Optional[Sequence[ColorLike]] = None,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create a lit mesh from ``vertices`` and the ``triangles`` that index them.

        Vertices are in the mesh's own coordinates, whose origin stays the
        drawable's: ``move_to_3d`` places it and turns are about it, so a
        part modelled from its pivot turns about the pivot. Each triangle
        faces the side from which its vertices run counterclockwise; a lit
        mesh hides the faces turned away. ``colors`` gives one color per
        vertex, blended across each triangle and kept when the mesh is lit by
        ``material`` (matte white by default). Normals are generated, smooth
        across shared vertices: repeat a vertex for a crease. Numpy arrays of
        shape ``(n, 3)`` work for both sequences. Non-finite vertices, no
        triangles, an index past the vertices or a ``colors`` of another
        length raise ``ValueError``.

        Example:
            tetra = scene.geometry.mesh(
                [(1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1)],
                [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)],
                colors=[RED, GREEN, BLUE, GOLD],
            )
        """
        ...
    def isosurface(
        self,
        field: Callable[[float, float, float], float] | Any,
        level: float = 0.0,
        *,
        x_range: tuple[float, float] = (-1.0, 1.0),
        y_range: tuple[float, float] = (-1.0, 1.0),
        z_range: tuple[float, float] = (-1.0, 1.0),
        resolution: int | tuple[int, int, int] = 48,
        vectorized: bool = False,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create the lit surface where a scalar field equals ``level``.

        ``field(x, y, z)`` is sampled on a grid of ``resolution`` points on
        each side (one count, or one per axis) over the box of ``x_range``,
        ``y_range`` and ``z_range``; ``vectorized=True`` calls it once with
        numpy arrays of every point, and needs numpy. ``field`` may instead
        be a 3D array of
        values indexed ``[x][y][z]``, spread over the same box, whose shape
        sets the resolution. The surface is smooth at any grid (surface
        nets: one vertex per crossed cell, normals from the field's
        gradient) and faces out, toward the side of the level most of the
        box's walls lie on: ``x*x + y*y + z*z`` at ``1`` and a density's
        blob both face out. Where the box cuts it open it is lit on both
        sides. Its origin is the field's: ``move_to_3d`` moves the
        field's origin. It is a ``Primitive3D``: its material animates, and
        ``animate.transform_to`` morphs it into another isosurface. A NaN
        value counts as below the level. Non-finite or empty ranges, fewer
        than 2 or more than 128³ points, a 3D array of another rank or a
        level the field never crosses in the box raise ``ValueError``.

        Example:
            shell = scene.geometry.isosurface(
                lambda x, y, z: x * x + y * y + z * z, 1.0,
                x_range=(-1.5, 1.5), y_range=(-1.5, 1.5), z_range=(-1.5, 1.5),
                material=Material3D.matte(BLUE),
            )
        """
        ...
    def volume(
        self,
        field: Callable[[float, float, float], float] | Any,
        *,
        x_range: tuple[float, float] = (-1.0, 1.0),
        y_range: tuple[float, float] = (-1.0, 1.0),
        z_range: tuple[float, float] = (-1.0, 1.0),
        resolution: int | tuple[int, int, int] = 48,
        vectorized: bool = False,
        color_map: Optional[ColorMapLike] = None,
        value_range: Optional[tuple[float, float]] = None,
        opacity: Sequence[float] = (0.0, 1.0),
        density: float = 4.0,
    ) -> Drawable:
        """Draw a scalar field as a cloud that glows and absorbs light.

        The field is sampled as in ``isosurface``. Each value, placed in
        ``value_range`` (by default from the lowest to the highest value),
        glows in ``color_map``'s color for it (``"viridis"`` by default) and
        is as opaque as ``opacity`` says: its values spread evenly from the
        low end of the range to the high one, with straight lines between
        them, so ``(0, 1)`` hides the low values and ``(0, 0, 1)`` all but
        the top half. A value of full opacity absorbs ``density`` of the
        light behind it per scene unit. Each pixel marches its ray through
        the box from the eye up to what is opaque, so a solid inside the
        cloud shows through the part in front of it. A volume draws after
        the opaque content and before the translucent content. It draws
        nothing outside its box; its origin is the field's, and it moves,
        turns, scales and fades as a drawable. A NaN value is empty. The
        errors of ``isosurface``, ``opacity`` with fewer than two values or
        one outside 0 to 1, a negative or non-finite ``density`` or a
        ``value_range`` that is not two different finite values raise
        ``ValueError``.

        Example:
            cloud = scene.geometry.volume(
                lambda x, y, z: math.exp(-4 * (x * x + y * y + z * z)),
                color_map="magma", opacity=(0.0, 0.2, 1.0), density=6.0,
            )
        """
        ...
    def revolve(
        self,
        profile: Sequence[tuple[float, float]],
        *,
        segments: int = 64,
        material: Optional[Material3D] = None,
    ) -> Primitive3D:
        """Create the lit solid a ``(r, y)`` profile sweeps turning around the y axis, as on a lathe.

        ``r`` is the distance from the axis (at least ``0``) and ``y`` the
        height. List the profile counterclockwise in the (r, y) half-plane,
        up an outer wall, so the surface faces out; starting and ending on
        the axis (``r = 0``) closes the solid. Turns sharper than 35° leave
        an edge and gentler ones (sampled curves) stay smooth; ``segments``
        steps go around. The profile's origin, on the axis, is the
        drawable's: ``move_to_3d`` places it and turns are about it. Fewer
        than two distinct points, a negative ``r``, non-finite points or
        fewer than 3 ``segments`` raise ``ValueError``.

        Example:
            vase = scene.geometry.revolve(
                [(0, 0), (0.6, 0), (0.8, 0.6), (0.4, 1.4), (0.5, 2.0), (0, 2.0)],
                material=Material3D.matte(GOLD),
            )
        """
        ...
    def lighting_3d(self, preset: Literal["studio", "none"] = "studio", intensity: float = 1.0, shadows: bool = True) -> None:
        """Configure the light of lit 3D primitives.

        ``"studio"`` lights them in Gaanim's style, scaled by ``intensity``:
        sky and ground light, a soft key light from the upper left, and a
        faint rim along silhouettes, keeping each material's color readable.
        ``"none"`` leaves only their emission. With ``shadows`` (the
        default), opaque 3D meshes (primitives, surfaces and plots) cast
        shadows from the key light, or from the first four lights of
        ``light_3d``, onto what is lit, sharp where an object touches a
        surface and softer as they part; glowing (emissive) meshes, which may
        hold a light, do not. ``shadows=False`` turns them off.
        Lights from ``light_3d`` replace the key light.

        Example:
            scene.geometry.lighting_3d("studio", intensity=1.2)
        """
        ...
    def transparency_3d(self, mode: Literal["sorted", "order_independent"] = "sorted", *, layers: int = 4) -> None:
        """Choose how translucent 3D content blends with what lies behind it.

        ``"sorted"`` (the default) draws each translucent drawable as one
        layer, its nearest surface, and blends the drawables from back to
        front by their middles: a drawable fades as a whole, without showing
        its own far side, but two that cross blend in one order on both
        sides of where they cross. ``"order_independent"`` blends every
        translucent surface in its depth order at each pixel, up to
        ``layers`` surfaces deep (1 to 16): drawables that cross, a
        translucent sphere in a translucent box and the folds of one
        surface blend in the order they lie, and an open or two-sided mesh
        shows its far side through its near one. Each layer draws the
        translucent content once more, so a deeper stack costs more; what
        lies past the last layer is left out. Outlines filled in the 3D
        world (``in_3d``, billboards) still blend from back to front after
        the surfaces, and blurred drawables apart. A ``layers`` outside 1
        to 16 or another ``mode`` raises ``ValueError``.

        Example:
            scene.geometry.transparency_3d("order_independent", layers=6)
        """
        ...
    def light_3d(
        self,
        kind: Literal["point", "directional", "spot"] = "point",
        *,
        color: Optional[ColorLike] = None,
        intensity: float = 1.0,
        target: tuple[float, float, float] = (0.0, 0.0, 0.0),
        angle: float = 0.5,
        softness: float = 0.25,
    ) -> Drawable:
        """Create a light for lit 3D primitives at the origin and return it.

        The light draws nothing; it is a drawable, so ``move_to_3d`` places it
        and ``animate``, groups and ``follow`` move it. A ``"point"`` light
        shines from its position in every direction; a ``"directional"`` one
        shines along parallel rays from the direction of its position seen
        from the origin, as the sun does; a ``"spot"`` one shines from its
        position toward the world point ``target``, in a cone ``angle``
        radians wide on each side of that line (at most 1.4), fading out over
        the outer ``softness`` of the angle (0 for a hard edge, 1 for a fade
        from the middle). Moving a spot keeps it aimed at ``target``, so it
        sweeps the cone across the scene. While the scene shows lights they
        replace the fixed key light of ``lighting_3d``, whose sky and ground
        light stays, and each shines in ``color`` (white by default) at
        ``intensity``, dimmed by the light's opacity: ``fade_in`` and
        ``fade_out`` switch it on and off. With ``lighting_3d("none")`` only
        the lights light the scene. The first four lights a scene shows cast
        shadows (see ``lighting_3d``): a spot casts them within its cone.
        Surfaces, 3D plots and lines are unlit. A negative or non-finite
        ``intensity``, another ``kind``, a non-finite ``target``, an
        ``angle`` outside (0, 1.4] or a ``softness`` outside 0 to 1 raise
        ``ValueError``. ``target``, ``angle`` and ``softness`` apply to spots.

        Example:
            lamp = scene.geometry.light_3d(color=GOLD, intensity=1.5).move_to_3d(3, 2, 4)
            scene.play([lamp.animate.move_to_3d(-3, 2, 4).duration(2.0)])
            spot = scene.geometry.light_3d("spot", target=(0, 0, 0), angle=0.3).move_to_3d(0, 4, 2)
        """
        ...
    def rect(self, width: float, height: float) -> Drawable:
        """Create a ``width`` by ``height`` rectangle centered at the origin.

        Example:
            panel = scene.geometry.rect(4, 2).fill("#223").move_to(0, 1)
        """
        ...
    def rounded_rect(self, width: float, height: float, radius: float) -> Drawable:
        """Create a ``width`` by ``height`` rectangle with corners of ``radius``, centered at the origin.

        Example:
            card = scene.geometry.rounded_rect(4, 2, 0.2).fill("#223")
        """
        ...
    def surrounding_rect(
        self,
        targets: Drawable | TextSelection | Sequence[Drawable | TextSelection],
        *,
        padding: Padding = 0.12,
        corner_radius: float = 0.08,
    ) -> SurroundingRect:
        """Create a live outline around objects, text parts, or equation parts.

        ``padding`` accepts a scalar, ``(vertical, horizontal)``, or
        ``(top, right, bottom, left)`` in scene units. Targets are combined by
        their world-space axis-aligned bounds. The default theme foreground
        stroke is used with no fill. Invalid dimensions, empty targets, and
        targets from another Scene raise ``ValueError`` or ``TypeError``.
        """
        ...
    def square(self, s: float) -> Drawable:
        """Create a square of side ``s`` centered at the origin.

        Example:
            tile = scene.geometry.square(1.5).stroke(WHITE, 0.03)
        """
        ...
    def dot(self, radius: float) -> Drawable:
        """Create a filled circle of ``radius`` centered at the origin, to mark a point.

        Example:
            mark = scene.geometry.dot(0.08).move_to(1, 2)
        """
        ...
    def ellipse(self, rx: float, ry: float) -> Drawable:
        """Create an ellipse centered at the origin with semi-axes ``rx`` (horizontal) and ``ry`` (vertical).

        Example:
            orbit = scene.geometry.ellipse(3, 1.5).stroke(WHITE, 0.02)
        """
        ...
    @overload
    def line(self, *, length: float, direction: Direction = Direction.RIGHT) -> Drawable:
        """Create a line centered at the origin with length in scene units.

        The default is horizontal. ``direction`` sets its orientation; a later
        ``next_to`` sets placement independently without changing its length.
        Length must be finite and positive; direction must be a finite nonzero
        2D vector. Invalid geometry raises ``ValueError``. Combining this form
        with endpoints or coordinates raises ``TypeError``.

        Example:
            rule = scene.geometry.line(length=3).next_to(title, Direction.DOWN, spacing=0.2)
        """
        ...
    @overload
    def line(self, p1: Endpoint, p2: Endpoint) -> Drawable: ...
    @overload
    def line(self, x1: float, y1: float, x2: float, y2: float) -> Drawable:
        """Create a line between fixed or reactive endpoints.

        The preferred two-argument form accepts 2D/3D tuples, drawables,
        ``PointRef`` values, and ``AnchorPoint`` values. Reference endpoints
        are resolved every frame, so the line follows moving objects. The
        four-coordinate form remains available for compatibility. Invalid
        endpoint shapes or mixed arities raise ``TypeError``.

        Example:
            result = scene.line((-100.0, 0.0), card.anchor_point(Anchor.LEFT))
        """
        ...
    def connector(self, start: Endpoint, end: Endpoint, *, via: Optional[Sequence[Endpoint]] = None, head_length: float = 0.18, head_width: float = 0.15, body_width: float = 0.036, max_head_ratio: Optional[float] = None) -> Drawable:
        """Filled reactive arrow through optional waypoints, in world units.

        Head length is capped to the last nonzero segment; width scales with it.
        References must belong to this Scene. Coincident points are ignored.
        One Drawable supports fill, opacity and create; no obstacle routing.
        """
        ...
    def arrow(self, x1: float, y1: float, x2: float, y2: float, *, head_length: Optional[float] = None, head_width: Optional[float] = None, body_width: Optional[float] = None, max_head_ratio: Optional[float] = None) -> Drawable:
        """Create a solid arrow with optional dimensions in scene units.

        ``fill`` colors the whole arrow: unless ``stroke`` sets one, its
        outline follows the fill. Omitted dimensions use head length 0.18,
        head width 0.15 and body width 0.036. max_head_ratio in (0, 1] caps head length relative to arrow
        length and scales head width proportionally; None leaves it uncapped.
        Nonfinite endpoints or nonpositive/nonfinite dimensions raise
        ValueError. Coincident endpoints produce an empty path.

        Example:
            result = scene.geometry.arrow(-1, 0, 1, 0, head_length=0.18,
                head_width=0.15, body_width=0.036, max_head_ratio=0.3)
        """
        ...
    @overload
    def dashed_line(
        self, p1: Endpoint, p2: Endpoint, *, dash_length: float = 0.16, gap_length: float = 0.10
    ) -> Drawable: ...
    @overload
    def dashed_line(
        self, x1: float, y1: float, x2: float, y2: float, *, dash_length: float = 0.16, gap_length: float = 0.10
    ) -> Drawable:
        """Create a dashed line between the same endpoints ``line`` takes.

        Endpoints are 2D/3D tuples, drawables, ``PointRef`` or ``AnchorPoint``
        values, or four coordinates. A line between drawables or reference
        points follows them every frame. Dashes are ``dash_length`` long and
        ``gap_length`` apart in scene units, from the start; ``create()`` draws
        them one after another. Non-positive lengths raise ``ValueError``;
        other endpoint shapes raise ``TypeError``.

        Example:
            guide = scene.geometry.dashed_line(-3, 0, 3, 0, dash_length=0.2)
            link = scene.geometry.dashed_line(card.anchor_point(Anchor.RIGHT), planet)
        """
        ...
    def double_arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        head_length: Optional[float] = None,
        head_width: Optional[float] = None,
        body_width: Optional[float] = None,
    ) -> Drawable:
        """Create a filled double-headed arrow in scene units.

        Omitted metrics use 0.18 by 0.15 heads with a 0.036 body, as in
        ``arrow``; heads shrink so they never overlap. Pass a thinner
        ``body_width`` for fine dimension lines, or use
        ``scene.mechanics.dimension`` for a full dimension with extension lines.

        Example:
            result = scene.geometry.double_arrow(-3, 0, 3, 0)
        """
        ...
    def points(self, positions: Sequence[tuple[float, float]], radius: float = 0.06) -> Drawable:
        """Create one drawable with a filled circle of ``radius`` at each position.

        Positions are scene coordinates and need no ``Cartesian2D``. Thousands
        of points stay a single object, so ``fill``, ``opacity``, ``move_to``
        and ``animate`` apply to the whole cloud; the theme styles it through
        the ``points`` shape role. An empty list, non-finite positions, or a
        non-positive radius raise ``ValueError``.

        Example:
            section = scene.geometry.points(poincare_points, radius=0.02).fill(GOLD)
        """
        ...
    def axonometric(
        self,
        view: Literal["isometric", "dimetric", "plan", "front", "side"] = "isometric",
        *,
        azimuth: Optional[float] = None,
        elevation: Optional[float] = None,
        origin: tuple[float, float] = (0.0, 0.0),
        scale: float = 1.0,
    ) -> Axonometric:
        """Draw a 3D model as flat shapes seen from an orthographic view.

        The model has ``z`` up and its plan on ``x``/``y``. ``view`` names
        the angles: ``"isometric"``, ``"dimetric"`` (the 2:1 drawing, whose
        receding axes rise one unit every two), ``"plan"``, ``"front"``
        (looking along ``+y``) or ``"side"`` (from ``+x``). ``azimuth``
        (radians about ``z`` from the front view) and ``elevation`` (radians
        above the horizon) replace its angles. A model unit along the least
        shortened axis measures ``scale`` scene units, so an isometric
        drawing keeps every axis at full length, and the model origin is
        drawn at ``origin``. A non-finite angle or origin, a ``scale`` that is
        not positive or another view name raise ``ValueError``.

        Example:
            iso = scene.geometry.axonometric("isometric", origin=(0, -1), scale=0.5)
            slab = iso.polygon([(0, 0, 3), (5, 0, 3), (5, 4, 3), (0, 4, 3)])
        """
        ...
    def polygon(self, points: Sequence[tuple[float, float]]) -> Drawable:
        """Create a closed polygon through ``points``, in order, in scene coordinates.

        Fewer than three points or a non-finite coordinate raise ``ValueError``.

        Example:
            triangle = scene.geometry.polygon([(-1, 0), (1, 0), (0, 1.5)])
        """
        ...
    def star(self, points: int, outer_radius: float, inner_radius: float) -> Drawable:
        """Create a star with ``points`` tips, centered at the origin.

        Tips lie on a circle of ``outer_radius`` and the corners between them
        on one of ``inner_radius``. Fewer than two points or a non-positive
        radius raise ``ValueError``.

        Example:
            badge = scene.geometry.star(5, 1.0, 0.45).fill(GOLD)
        """
        ...
    def regular_polygon(self, sides: int, radius: float) -> Drawable:
        """Create a regular polygon of ``sides`` vertices on a circle of ``radius``, centered at the origin.

        Fewer than three sides or a non-positive radius raise ``ValueError``.

        Example:
            hexagon = scene.geometry.regular_polygon(6, 1.0)
        """
        ...
    def sector(self, cx: float, cy: float, radius: float, start_angle: float, sweep_angle: float) -> Drawable:
        """Create a filled circular sector (a pie slice) of ``radius`` centered at ``(cx, cy)``.

        Angles are in radians, counterclockwise from the positive x axis; a
        negative ``sweep_angle`` turns clockwise. A non-positive radius or a
        non-finite angle raise ``ValueError``.

        Example:
            wedge = scene.geometry.sector(0, 0, 2, 0, math.pi / 3).fill(RED)
        """
        ...
    def annulus(self, outer_radius: float, inner_radius: float) -> Drawable:
        """Create a ring between ``inner_radius`` and ``outer_radius``, centered at the origin.

        Requires ``0 < inner_radius < outer_radius``; otherwise ``ValueError``.

        Example:
            ring = scene.geometry.annulus(1.0, 0.7).fill(TEAL)
        """
        ...
    def brace(self, x1: float, y1: float, x2: float, y2: float, height: float) -> Drawable:
        """Create a curly brace from ``(x1, y1)`` to ``(x2, y2)`` whose tip stands ``height`` away.

        The tip points to the right of the direction from start to end: below
        a brace drawn left to right. A negative ``height`` flips it. Equal
        endpoints or a zero height raise ``ValueError``.

        It is drawn like a typeset brace: straight arms, curls as large as its
        depth and a point, thinning toward its ends (arms 16% of ``height``
        thick, at least 0.02). It is a filled shape with no stroke, so
        ``fill`` colors it; a theme paints it as the ``glyph`` family, in the
        text color.

        Example:
            under = scene.geometry.brace(-2, -1, 2, -1, 0.3).fill(GOLD)
        """
        ...
    def checkmark(self, size: float) -> Drawable:
        """Create a check mark about ``size`` wide, centered near the origin.

        It is a filled outline: color it with ``fill``. A non-positive size
        raises ``ValueError``.

        Example:
            ok = scene.geometry.checkmark(0.6).fill(GREEN)
        """
        ...
    def cross(self, size: float) -> Drawable:
        """Create an X of two strokes spanning a ``size`` square centered at the origin.

        It has no fill and takes the theme's line style, like ``line``;
        restyle it with ``stroke``. A non-positive size raises ``ValueError``.

        Example:
            wrong = scene.geometry.cross(0.6).stroke(RED, 0.08)
        """
        ...
    def right_angle(self, arm_length: float) -> Drawable:
        """Create a right-angle mark: its corner at the origin, arms ``arm_length`` long along +x and +y.

        Rotate and move it onto the corner it marks. It has no fill and takes
        the theme's line style, like ``line``. A non-positive length raises
        ``ValueError``.

        Example:
            mark = scene.geometry.right_angle(0.3).move_to(1.15, 1.15)
        """
        ...
    def arc(self, cx: float, cy: float, radius: float, start_angle: float, sweep_angle: float) -> Drawable:
        """Create an open circular arc of ``radius`` around ``(cx, cy)``.

        It starts at ``start_angle`` and sweeps ``sweep_angle``, in radians
        counterclockwise from the positive x axis.

        Example:
            angle = scene.geometry.arc(0, 0, 0.8, 0, math.pi / 4).stroke(GOLD, 0.03)
        """
        ...
    def ellipse_arc(
        self, cx: float, cy: float, rx: float, ry: float, start_angle: float, sweep_angle: float
    ) -> Drawable:
        """Create an open elliptical arc with radii ``rx`` (x) and ``ry`` (y).

        Angles are in radians counterclockwise from the positive x axis, as
        in ``arc``: half an ellipse is ``sweep_angle=math.pi``, the visible
        rim of a cylinder or a beaker drawn in perspective. Like ``arc`` it
        is born without fill and works with ``tip``, trims and ``create()``.
        Non-positive radii or non-finite values raise ``ValueError``.

        Example:
            rim = scene.geometry.ellipse_arc(0, -1, 1.5, 0.4, math.pi, math.pi).stroke(WHITE, 0.04)
        """
        ...
    def curved_arrow(self, x1: float, y1: float, x2: float, y2: float, angle: float, *, head_length: Optional[float] = None, head_width: Optional[float] = None, body_width: Optional[float] = None, max_head_ratio: Optional[float] = None) -> Drawable:
        """Create a curved arrow between two points deflected by ``angle`` radians.

        The sign of ``angle`` selects the bulge side. Dimensions work as in
        ``arrow``: omitted values use head length 0.18, head width 0.15 and
        body width 0.036 in scene units, and ``max_head_ratio`` in (0, 1] caps
        head length relative to the arc length, scaling head width with it.
        The head still shortens to fit short arcs and narrows on tight radii.
        Nonfinite coordinates or nonpositive/nonfinite dimensions raise
        ValueError.

        Example:
            result = scene.geometry.curved_arrow(-3, 0, 3, 0, 0.9,
                head_length=0.3, head_width=0.24, body_width=0.06)
        """
        ...
    def curved_arrow_arc(self, cx: float, cy: float, radius: float, start_angle: float, sweep_angle: float, *, head_length: Optional[float] = None, head_width: Optional[float] = None, body_width: Optional[float] = None, max_head_ratio: Optional[float] = None) -> Drawable:
        """Create a curved arrow along a circular arc; angles are in radians.

        Accepts the same dimensions, defaults and validation as ``curved_arrow``;
        ``max_head_ratio`` is relative to the arc length ``radius * |sweep_angle|``.

        Example:
            result = scene.geometry.curved_arrow_arc(0, 0, 2.5, 0.2, 1.8)
        """
        ...
    @overload
    def path(self, definition: Sequence[CurvePoint]) -> Drawable:
        """Create an open path through two or more points, in order.

        Example:
            zigzag = scene.geometry.path([(-2, 0), (-1, 1), (0, 0), (1, 1)])
        """
        ...
    @overload
    def path(self, definition: Sequence[CurveCommand]) -> Drawable:
        """Create a path from curve commands, as ``curve`` does.

        Example:
            wave = scene.geometry.path([("move", [(-2, 0)]), ("quad", [(-1, 1.5), (0, 0)])])
        """
        ...
    def polyline(
        self,
        points: Sequence[tuple[ScalarSource, ScalarSource]],
        *,
        closed: bool = False,
    ) -> Drawable:
        """Create a polyline through ``points``, in order, in scene coordinates.

        ``closed=True`` joins the last point to the first. A coordinate may
        be a Parameter, Computed or ``scene.time``: the polyline is then
        redrawn every frame from the current values, which shapes any line
        or outline from signals (an audio trace, a live chart). A point
        whose value cannot be read is left out of that frame.

        Example:
            trend = scene.geometry.polyline([(-3, -1), (-1, 0.5), (1, 0), (3, 2)])
            wave = scene.geometry.polyline([(x, computed(lambda t, x=x: math.sin(x + t), inputs=[scene.time])) for x in range(-6, 7)])
        """
        ...
    def metaballs(
        self,
        balls: Sequence[Drawable],
        *,
        threshold: float = 1.0,
        smoothness: float = 0.4,
    ) -> Drawable:
        """Create the outline of ``balls`` melted together like drops of liquid.

        Each drawable counts as a circle: the center of its bounds and half
        their larger side. The outline follows them every frame as they
        move and scale, so animating the balls animates the blob; the
        balls themselves stop being drawn (opacity 0). Balls closer than
        ``smoothness`` scene units join with a neck (0 is a plain union),
        and ``threshold`` divides every radius (above 1 thins them). The
        result is an ordinary filled path in scene coordinates: style it,
        export it to SVG or give it effects. An empty list, a ball from
        another scene, a non-positive ``threshold`` or a negative
        ``smoothness`` raises ``ValueError``.

        Example:
            drops = [scene.geometry.circle(0.6).move_to(x, 0) for x in (-2, 0, 2)]
            blob = scene.geometry.metaballs(drops, smoothness=0.8).fill(BLUE)
            scene.play([drops[0].animate.move_to(-0.6, 0)])
        """
        ...
    def polyline_3d(
        self,
        points: Sequence[tuple[ScalarSource, ScalarSource, ScalarSource]],
        color: Optional[ColorLike] = None,
        *,
        colors: Optional[Sequence[Color]] = None,
        colormap: Optional[str] = None,
    ) -> Drawable:
        """Create a 3D line strip from world-space points.

        Provide ``color`` for a uniform line, ``colors`` for one color per
        point, or ``colormap`` for ``"inferno"``, ``"viridis"``, or
        ``"plasma"``. The color list must match ``points`` in length. The
        line is as wide on screen as its stroke, ``.stroke(color, width)``
        in scene units, and without one 2 pixels of a 1080-pixel-tall
        output, the same share of the frame at any output size.

        A coordinate may be a Parameter, Computed or ``scene.time``, as in
        ``polyline``: the line is then redrawn every frame from the current
        values. A point whose value cannot be read is left out of that
        frame, with its color. Fewer than two points or a non-finite fixed
        coordinate raise ``ValueError``.

        Example:
            path = scene.polyline_3d(
                [(-2, 0, 0), (0, 1, 1), (2, 0, 0)],
                colormap="viridis",
            )
            drift = scene.viz.parameter(0.0)
            strip = scene.geometry.polyline_3d([(x, drift, 0) for x in range(-3, 4)])
        """
        ...
    def bezier(self, start: tuple[float, float], controls: Sequence[tuple[float, float]], end: tuple[float, float]) -> Drawable:
        """Create a Bezier curve from ``start`` to ``end``.

        One control point makes it quadratic, two make it cubic; any other
        count raises ``ValueError``.

        Example:
            swoosh = scene.geometry.bezier((-2, 0), [(-1, 2), (1, -2)], (2, 0))
        """
        ...
    def curve(self, commands: Sequence[CurveCommand]) -> Drawable:
        """Create a composed curve from ``move``, ``line``, ``quad``, ``cubic``, and close commands.

        Append ``_rel`` to a drawing command to use cursor-relative points.
        Quadratic and cubic controls accept a point, ``None`` (the handle sits
        on its endpoint), or ``"auto"``. A ``quad``'s ``"auto"`` control
        mirrors the previous ``quad``'s control through the cursor; a
        ``cubic``'s first ``"auto"`` control mirrors the previous ``cubic``'s
        second control. After another kind of segment, or as a ``cubic``'s
        second control, ``"auto"`` acts as ``None``. Use ``close`` or
        ``close_smooth`` with an empty argument sequence.
        """
        ...
    def transform_matching_shapes(self, source: Drawable, target: Drawable, *, duration: float = 1.0) -> None:
        """Morph matching pieces of ``source`` into ``target`` and fade the rest.

        Plays at the cursor like ``scene.play`` and advances it by ``duration``.
        ``target`` is hidden until then; at the end it is shown and
        ``source`` hidden, so later animations of ``target`` move what is on
        screen.

        Example:
            scene.geometry.transform_matching_shapes(source, target, duration=1.2)
        """
        ...
    def transform_matching(self, source: Drawable, target: Drawable, *, mode: str = "shapes", duration: float = 1.0) -> None:
        """Auto-matching morph; ``mode`` is ``"shapes"`` or ``"tex"``.

        ``"shapes"`` pairs pieces by shape, place and color, like
        ``transform_matching_shapes``. ``"tex"`` (or ``"text"``) pairs the
        glyphs of two texts or equations by character, in reading order, and
        falls back to shapes when either has no glyphs. Plays at the cursor
        like ``scene.play`` and advances it by ``duration``; at the end
        ``target`` is shown and ``source`` hidden. Another ``mode`` raises
        ``ValueError``.

        Example:
            scene.geometry.transform_matching(source, target, mode="tex")
        """
        ...
    def group(
        self,
        *members: Drawable | Sequence[Drawable],
        origin: tuple[float, float] | tuple[float, float, float] | None = None,
    ) -> Drawable:
        """Gather ``members`` into one drawable that moves, styles and animates as a whole.

        Pass the members one by one, ``group(a, b)``, or as a sequence,
        ``group([a, b])``; anything else raises ``TypeError``.

        A group turns, scales and skews about the center of its members' box,
        and ``move_to`` places that center. ``origin``, a point in scene
        coordinates, takes its place: the group turns about it and
        ``move_to``/``move_to_3d`` put it where they say, as the pivot of a
        rigid body. A top built upright from its tip at ``(0, 0, 0)`` and
        grouped with ``origin=(0, 0, 0)`` tilts about the tip wherever it is
        moved. A non-finite ``origin`` raises ``ValueError``.

        Grouping preserves each member's authored local coordinates, including
        coordinates returned by ``add_updater_fn``. Existing visible members do
        not become hidden merely because the group also contains a deferred
        force or trace; ``write()`` and ``create()`` on the group explicitly
        reveal those deferred descendants.

        Example:
            result = scene.geometry.group([drawable])
            top = scene.geometry.group(cone, disk, origin=(0, 0, 0)).move_to_3d(2, 0, 0)
        """
        ...
    def repeat(
        self,
        shape: Drawable,
        count: int,
        *,
        rotate: float = 0.0,
        scale: float = 1.0,
        offset: tuple[float, float] = (0.0, 0.0),
        opacity: tuple[float, float] = (1.0, 1.0),
        about: Optional[tuple[float, float]] = None,
    ) -> Drawable:
        """``count`` copies of ``shape``, each one step further, like After Effects' Repeater.

        Copy ``i`` is shifted by ``i * offset``, turned by ``i * rotate``
        radians and scaled by ``scale ** i``, about ``about`` when given (so
        petals orbit a flower's center) or about its own pivot. Its opacity
        runs from ``opacity[0]`` for the first copy to ``opacity[1]`` for the
        last. ``shape`` itself becomes copy 0; the copies are the members of
        the returned group, in order, and ``animate.count(n)`` reveals them
        one by one. Group and text shapes are copied with their
        members. ``count`` must be 1-10000; non-finite values, a non-positive
        ``scale``, opacities outside [0, 1] or a shape of another scene raise
        ``ValueError``.

        Example:
            petal = scene.geometry.ellipse(0.25, 0.9).fill(PINK).move_to(0, 1.2)
            flower = scene.geometry.repeat(petal, 12, rotate=math.tau / 12, about=(0, 0), opacity=(1.0, 0.4))
        """
        ...
    def duplicate(self, shape: Drawable, distribution: Distribution) -> Drawable:
        """Copies of ``shape`` at every point of ``distribution``, like Cavalry's Duplicator.

        ``shape`` itself moves to the first point; each copy is centered on
        its point and, for oriented distributions, turned to follow it. The
        copies are the members of the returned group, in order, ready for
        ``stagger``, ``connect`` or per-member styling. A shape of another scene
        raises ``ValueError``.

        Example:
            star = scene.geometry.star(5, 0.12, 0.05).fill(GOLD)
            sky = scene.geometry.duplicate(star, Distribution.random(60, (-7, -3.5, 7, 3.5), seed=3))
        """
        ...
    def connect(
        self,
        points: Drawable | Sequence[Drawable],
        max_distance: float = 1.5,
        *,
        mode: Literal["range", "nearest", "sequential"] = "range",
        neighbors: int = 2,
        fade_by_distance: bool = True,
    ) -> Drawable:
        """Live plexus lines between points, like Cavalry's Connect Shape.

        ``points`` is a group (its members) or a sequence of drawables; each
        point is the center of its bounds, and the lines follow the points as
        they move, in every frame and seek. ``mode`` picks the pairs no longer
        than ``max_distance``: ``"range"`` joins every such pair,
        ``"nearest"`` each point to its ``neighbors`` nearest and
        ``"sequential"`` each point to the next. Hidden points are skipped
        and the pairs come in a fixed order. With ``fade_by_distance`` longer
        links are fainter. The result is a group of thin white lines by default
        (or the theme's line style); restyle it with ``stroke``. Fewer than two
        points, a non-positive ``max_distance`` or ``neighbors`` below 1 raise
        ``ValueError``.

        Example:
            dots = scene.geometry.group([scene.geometry.dot(0.06).move_to(x, y) for x, y in positions])
            links = scene.geometry.connect(dots, max_distance=2.0).stroke(CYAN, 0.02)
        """
        ...
    def union(self, *operands: Drawable, live: bool = False, tolerance: float = 0.0025, rule: Literal["nonzero", "evenodd"] = "nonzero") -> Drawable:
        """Return the union of at least two vector drawables.

        Sources remain available. The result copies the look the first operand
        has when it is made (fill, stroke, opacity and effects); later style
        changes of the operands leave it as it is. With ``live=True`` the
        result follows source path and transform changes. ``tolerance`` is the maximum error, in
        scene units, when curves are flattened; the default ``0.0025`` (about
        0.3 px at 1080p) keeps circles smooth. Invalid scenes, operands,
        rules, or tolerances raise ``ValueError``.
        """
        ...
    def intersection(self, *operands: Drawable, live: bool = False, tolerance: float = 0.0025, rule: Literal["nonzero", "evenodd"] = "nonzero") -> Drawable:
        """Return the shared vector area of at least two drawables."""
        ...
    def difference(self, subject: Drawable, *clips: Drawable, live: bool = False, tolerance: float = 0.0025, rule: Literal["nonzero", "evenodd"] = "nonzero") -> Drawable:
        """Subtract each clip from the subject in deterministic left-to-right order."""
        ...
    def xor(self, *operands: Drawable, live: bool = False, tolerance: float = 0.0025, rule: Literal["nonzero", "evenodd"] = "nonzero") -> Drawable:
        """Return the symmetric difference of at least two vector drawables."""
        ...
    def fill_level(self, mask: Drawable, paint: Paint, level: Optional[ScalarSource] = None, *, direction: Literal["up", "down", "left", "right"] = "up", keep_outline: bool = True) -> Drawable:
        """Create a vector fill clipped to mask; None starts empty.

        A number sets a level in [0, 1]. Parameter, Variable and Computed sources
        bind the level and clamp finite samples to [0, 1]. Foreign sources and
        invalid fixed levels raise ValueError. Animate the source while bound;
        set_fill_level(number) ends the binding reversibly. keep_outline retains
        the mask as a visible outline when requested.
        """
        ...
    def point_on_curve(self, curve: Drawable, tracker: _ReactiveScalar) -> Drawable:
        """Create a hidden dot at the fraction ``tracker`` of ``curve``'s arc length; reveal it in ``scene.play``.

        ``tracker`` is a number, Parameter, Variable or Computed, clamped to
        [0, 1]. The curve is read as it is drawn: moved, turned, scaled or
        animated, or inside a group such as axes, the dot stays on it.

        Example:
            t = scene.viz.parameter(0.0)
            dot = scene.geometry.point_on_curve(curve, t)
        """
        ...
    def tangent_on_curve(self, curve: Drawable, tracker: _ReactiveScalar, length: float = 0.8) -> Drawable:
        """Create a hidden segment along ``curve``'s tangent at ``tracker``; reveal it in ``scene.play``.

        It follows the curve as drawn, like ``point_on_curve``.

        Example:
            tangent = scene.geometry.tangent_on_curve(curve, t, length=1.2)
        """
        ...
    def normal_on_curve(self, curve: Drawable, tracker: _ReactiveScalar, length: float = 0.8) -> Drawable:
        """Create a hidden segment along ``curve``'s normal at ``tracker``; reveal it in ``scene.play``.

        It follows the curve as drawn, like ``point_on_curve``.

        Example:
            normal = scene.geometry.normal_on_curve(curve, t)
        """
        ...
    def curvature_on_curve(self, curve: Drawable, tracker: _ReactiveScalar, window: float = 0.02) -> Drawable:
        """Create a hidden osculating circle of ``curve`` at ``tracker``; reveal it in ``scene.play``.

        The circle passes through three points ``window`` apart along the
        arc length. At the ends of an open curve they slide inward, and on a
        closed curve they wrap across its seam. On a straight stretch the
        circle is not drawn.

        Example:
            t = scene.viz.parameter(0.0)
            circle = scene.geometry.curvature_on_curve(curve, t)
        """
        ...
    def always_redraw_arc(
        self,
        tracker: _ReactiveScalar,
        cx: float,
        cy: float,
        radius: float,
        start_angle: float,
        sweep_scale: float = 1.0,
        sweep_offset: float = 0.0,
    ) -> Drawable:
        """Create an arc arrow whose sweep follows ``tracker``, hidden until revealed in ``scene.play``.

        The arc has ``radius`` around ``(cx, cy)`` and starts at
        ``start_angle``; every frame it sweeps ``tracker * sweep_scale +
        sweep_offset`` radians, counterclockwise. ``tracker`` is a number,
        Parameter, Variable or Computed. Like any solid arrow, ``fill`` colors
        it whole; ``stroke`` sets its outline.

        Example:
            turn = scene.viz.parameter(0.5)
            arc = scene.geometry.always_redraw_arc(turn, 0, 0, 1.5, 0.0)
            scene.play(arc.animate.create(), turn.animate.set(2.0))
        """
        ...
    def traced_path(
        self,
        source: Drawable,
        *,
        dissipating_time: Optional[float] = None,
        max_points: Optional[int] = None,
        min_distance: float = 0.01,
    ) -> Drawable:
        """Trace a moving drawable's position; reveal the trail in ``scene.play``.

        ``dissipating_time`` makes samples expire after the given number of
        seconds. ``max_points`` caps retained samples and ``min_distance``
        filters nearby samples. The trail remains hidden until a ``fade_in``
        animation is included in ``scene.play(...)``.

        Example:
            trail = scene.geometry.traced_path(source, dissipating_time=2.0)
        """
        ...
    def traced_path_3d(
        self,
        source: Drawable,
        *,
        colormap: Optional[str] = None,
        dissipating_time: Optional[float] = None,
        max_points: Optional[int] = None,
        min_distance: float = 0.1,
    ) -> Drawable:
        """Trace a moving drawable's 3D world-space position; reveal it in ``scene.play``.

        ``dissipating_time`` makes samples expire after the given number of
        seconds. ``max_points`` limits retained samples. ``min_distance`` ignores
        samples that are closer than the given world-space distance. The trail
        takes the color and width of ``stroke(color, width)``, or the theme's
        ``plot`` style; a ``colormap`` (``"inferno"``, ``"viridis"`` or
        ``"plasma"``) colors it along time instead.

        Example:
            dot = scene.geometry.dot(0.09).move_to_3d(1, 0, 0)
            dot.add_updater(Updater.orbit(0, 0, 1, 1.5))
            trail = scene.geometry.traced_path_3d(
                dot, colormap="viridis", max_points=600
            )
        """
    def tracking_line(
        self,
        from_: Endpoint,
        to: Endpoint,
    ) -> Drawable:
        """Create a hidden line whose endpoints react in the same frame.

        Endpoints may be fixed tuples, drawable origins, or ``AnchorPoint``
        references inside transformed hierarchies. Reveal the line in
        ``scene.play``.

        Example:
            result = scene.tracking_line(drawable, drawable)
        """
        ...
    def point_ref(self, x: _ReactiveScalar, y: _ReactiveScalar) -> PointRef:
        """Create a non-rendered point whose coordinates react to scalar sources."""
        ...
    def offset_point(self, origin: Endpoint, dx: _ReactiveScalar, dy: _ReactiveScalar) -> PointRef:
        """Create a point offset from a moving origin by reactive scene-space components."""
        ...
    def point_between(self, from_: Endpoint, to: Endpoint, *, alpha: _ReactiveScalar = 0.5, offset: tuple[float, float] = (0.0, 0.0)) -> PointRef:
        """Create an affine point between endpoints plus a world-space offset.

        ``alpha`` is a number, Parameter, Variable or Computed: 0 is ``from_``
        and 1 is ``to``.
        """
        ...
    def polar_point(self, origin: Endpoint, radius: _ReactiveScalar, angle: _ReactiveScalar) -> PointRef:
        """Create a reactive polar point; angle is measured in radians."""
        ...
    def intersect(self, a: ConstructedLine | ConstructedCircle | tuple[Endpoint, Endpoint], b: ConstructedLine | ConstructedCircle | tuple[Endpoint, Endpoint], *, which: Literal[0, 1] = 0) -> PointRef:
        """The point where two lines, a line and a circle, or two circles meet, recomputed every frame.

        A line is one from these constructions (``line_through``,
        ``perpendicular``...) or a pair of points ``(A, B)`` it runs
        through; a circle is one from ``circle_through`` or
        ``circle_around``. Where a line meets a circle, ``which=0`` is the
        point nearer the line's first point and ``1`` the other; two circles
        meet left (``0``) or right (``1``) of the line from the first center
        to the second. Where they do not meet (parallel lines, a line that
        misses the circle) the point has no position, and what is built on
        it hides until it has one again. A ``which`` other than 0 or 1
        raises ``ValueError``; anything that is not a line or a circle,
        ``TypeError``.

        Example:
            G = scene.geometry
            P = G.intersect((A, B), (C, D))
            dot = G.marker(P)
        """
        ...
    def line_through(self, a: Endpoint, b: Endpoint) -> ConstructedLine:
        """The whole line through two points, drawn across the frame and recomputed every frame.

        Like every constructed line it hides while a point it depends on has
        no position, and it shows once a ``play`` reveals it
        (``line.animate.create()``), as ``tracking_line`` does.
        """
        ...
    def perpendicular(self, line: ConstructedLine | tuple[Endpoint, Endpoint], *, through: Endpoint) -> ConstructedLine:
        """The whole line through ``through`` perpendicular to ``line``.

        Example:
            h = scene.geometry.perpendicular((A, B), through=C)
        """
        ...
    def parallel(self, line: ConstructedLine | tuple[Endpoint, Endpoint], *, through: Endpoint) -> ConstructedLine:
        """The whole line through ``through`` parallel to ``line``."""
        ...
    def perpendicular_bisector(self, a: Endpoint, b: Endpoint) -> ConstructedLine:
        """The whole line through the midpoint of ``a`` and ``b``, perpendicular to their segment."""
        ...
    def angle_bisector(self, a: Endpoint, vertex: Endpoint, b: Endpoint) -> ConstructedLine:
        """The whole line that halves the angle at ``vertex`` between ``a`` and ``b``."""
        ...
    def tangents(self, circle: ConstructedCircle, *, from_: Endpoint) -> tuple[ConstructedLine, ConstructedLine]:
        """The two tangents to ``circle`` from a point, hidden while the point is inside it.

        Each runs through ``from_`` and the point where it touches the
        circle. A circle that is not from ``circle_through`` or
        ``circle_around`` raises ``TypeError``.

        Example:
            t1, t2 = scene.geometry.tangents(circle, from_=P)
        """
        ...
    def circle_through(self, a: Endpoint, b: Endpoint, c: Endpoint) -> ConstructedCircle:
        """The circle through three points, recomputed every frame and hidden while they are in a row.

        Example:
            c = scene.geometry.circle_through(A, B, C)
            scene.play([c.animate.create()])
        """
        ...
    def circle_around(self, center: Endpoint, through: Endpoint | float) -> ConstructedCircle:
        """The circle around ``center`` through a point, or of a radius in scene units.

        A radius that is not a positive number raises ``ValueError``.
        """
        ...
    def circumcenter(self, a: Endpoint, b: Endpoint, c: Endpoint) -> PointRef:
        """The center of the circle through three points; no position while they are in a row."""
        ...
    def incenter(self, a: Endpoint, b: Endpoint, c: Endpoint) -> PointRef:
        """The center of the circle inside the triangle that touches its three sides."""
        ...
    def centroid(self, a: Endpoint, b: Endpoint, c: Endpoint) -> PointRef:
        """Where the triangle's medians meet."""
        ...
    def foot(self, point: Endpoint, line: ConstructedLine | tuple[Endpoint, Endpoint]) -> PointRef:
        """The foot of the perpendicular from ``point`` to ``line``."""
        ...
    def marker(self, point: Endpoint, *, radius: float = 0.07) -> Drawable:
        """A dot in the theme's foreground color that follows a point and hides while it has no position.

        Like the constructed lines it shows once a ``play`` reveals it. A
        radius that is not a positive number raises ``ValueError``.

        Example:
            O = scene.geometry.marker(scene.geometry.circumcenter(A, B, C))
        """
        ...

class Typography:
    """Callable scene-owned typography API for structured text, equations, Typst, measurement, and code."""
    def __call__(
        self,
        *content: TextContent,
        role: Optional[TextRole] = None,
        style: Optional[TextStyle] = None,
        flow: Optional[TextFlow] = None,
        font: Optional[str] = None,
        math_font: Optional[str] = None,
        size: Optional[float] = None,
        weight: Optional[int] = None,
        italic: Optional[bool] = None,
        color: Optional[ColorLike] = None,
        opacity: Optional[float] = None,
        letter_spacing: Optional[float] = None,
        word_spacing: Optional[float] = None,
        baseline: Optional[float] = None,
        wrap: Optional[TextWrap] = None,
        text_align: Optional[TextAlign] = None,
        line_spacing: Optional[float] = None,
        max_lines: Optional[int] = None,
        overflow: Optional[TextOverflow] = None,
        direction: Optional[TextDirection] = None,
        hyphenate: Optional[bool] = None,
        lang: Optional[str] = None,
        markup: Optional[bool] = None,
        text_box: Optional[TextBox] = None,
    ) -> Text:
        """Create structured vector text, paragraphs, mathematics, or mixed content.

        ``lang`` (for example ``"es"``) selects language-specific hyphenation
        and typography, as in ``TextFlow``; combine it with ``hyphenate=True``
        for justified Spanish paragraphs. ``text_box`` (``"line"``, ``"cap"``
        or ``"ink"``) is the box a layout places the text by, as in
        ``TextFlow``.

        ``color`` accepts Color, CSS/hex strings, RGB/RGBA byte tuples, or
        None to inherit the style/theme color.

        ``*strong*`` selects bold text and ``_emphasis_`` selects italic text;
        escape literal markers as ``\\*`` and ``\\_``. Markers inside
        ``$...$`` remain math syntax, and ``\\$`` emits a literal dollar.
        ``markup=False`` keeps every ``*`` and ``_`` literal (and their
        backslashes), for technical labels such as ``tb:dist_comp`` or
        ``X1_2``; ``$...$`` math still applies. ``markup=None`` uses the
        theme's ``text_markup`` (``True`` without a theme). With
        ``role="code"`` the text is literal: every ``$``, ``*``, ``_`` and
        backslash shows as written, so ``"$ gaanim init"`` or
        ``"stagger(*grows)"`` need no escaping.

        Without ``flow`` or ``text_align``, the lines of a text with explicit
        line breaks take their horizontal alignment from the anchor of
        ``move_to``: left anchors align left, right anchors align right, and
        centered anchors center. An explicit ``flow`` or ``text_align``
        always wins.
        Unbalanced or crossed markup, unbalanced math, duplicate sibling part
        names, and invalid metrics raise ``ValueError``. Direct keywords
        override reusable style/flow objects. Responsive wrapping consumes the
        box width offer or the scene safe frame; outer box dimensions
        remain Layout properties. Default theme sizes, in scene units, are
        0.64 for title, 0.48 for subtitle/heading, 0.40 for body, 0.32 for
        caption, 0.36 for label/code, and 0.44 for math.

        Example:
            formula = part("formula", "$E = ", part("mass", "m", color=GOLD), " c^2$")
            copy = scene.text("La *energía* es ", formula, role="body", flow=TextFlow(align="justify"))
        """
        ...
    def equation(
        self,
        *content: TextContent,
        role: Optional[TextRole] = None,
        style: Optional[TextStyle] = None,
        flow: Optional[TextFlow] = None,
        font: Optional[str] = None,
        math_font: Optional[str] = None,
        size: Optional[float] = None,
        weight: Optional[int] = None,
        italic: Optional[bool] = None,
        color: Optional[ColorLike] = None,
        opacity: Optional[float] = None,
        letter_spacing: Optional[float] = None,
        word_spacing: Optional[float] = None,
        baseline: Optional[float] = None,
        wrap: Optional[TextWrap] = None,
        text_align: Optional[TextAlign] = None,
        line_spacing: Optional[float] = None,
        max_lines: Optional[int] = None,
        overflow: Optional[TextOverflow] = None,
        direction: Optional[TextDirection] = None,
        hyphenate: Optional[bool] = None,
    ) -> Text:
        """Create a standalone display equation as structured vector text.

        ``color`` accepts Color, CSS/hex strings, RGB/RGBA byte tuples, or
        None to inherit the style/theme color.

        The content is wrapped internally as ``$ ... $`` and accepts the same
        semantic parts, styles, flow options, selections, and animations as
        :meth:`text`. Omit the surrounding math delimiters. The spaces next to
        those delimiters are preserved to select Typst block math. Every
        content boundary becomes ordinary Typst whitespace, so ``"="`` does
        not need a written trailing space. Empty content and invalid
        mathematics raise ``ValueError`` when the equation is created. With
        no explicit role or size, a display equation uses the 44-unit math
        default. The rows of an equation broken with ``\\`` keep Typst's
        gap between rows at ``line_spacing=1``, and each extra unit widens it
        by one em, as between text lines.

        Example:
            equation = scene.equation(
                part("sum_force", "sum F_t"),
                "=",
                parts(mass="m", acceleration="a_t"),
            )
            scene.play([equation.animate.write(by="part").duration(1.0)])
        """
        ...
    def typst(self, source: str | os.PathLike[str], *, width: Optional[str | float | int] = None) -> Drawable:
        """Create a Typst drawable from inline markup or a Typst asset.

        A string is compiled as inline Typst. An ``os.PathLike`` value loads a
        ``.typ`` asset; relative paths use :meth:`assets_dir`. The document
        keeps Typst's own proportions and is scaled so its default 11pt text
        is as large as the ``body`` text role; ``#set text(size: 22pt)`` is
        therefore twice the body size, and table insets and rule widths scale
        with it. Without ``width`` the page fits its content, so
        ``#align(center)`` centers within the content and lines only break
        where the source breaks them. ``width`` is a Typst page width
        (``"16cm"``, ``"800pt"``; a number means points) measured before that
        scaling, for paragraphs that wrap or ``1fr`` columns.

        Its text takes the theme's ``body`` color, as ``scene.text`` does, and
        so do the strokes Typst draws black by default (tables, ``rect``,
        ``line``, CeTZ shapes). The document starts with ``theme``, a
        dictionary of the theme's colors by token (``theme.accent``,
        ``theme.foreground``, ``theme.panel``, ``theme.rule``…). Packages
        made for white paper pick black and white themselves, so pass them
        these colors through their options, such as
        ``plot(style: (labels: (fill: theme.foreground, bg: none)))``.
        Strokes that continue one another, such as a curve a plotting
        package draws one sample at a time, are one piece for ``write``.
        A document can read project files: ``#import`` and ``#include``
        other ``.typ`` files, and data with ``read``, ``json``, ``csv``,
        ``yaml``, ``toml``, ``xml`` or ``cbor``. A path (``"parts.typ"``,
        ``"/palette.typ"``) is looked up in the ``.typ`` asset's folder, then
        the scene's asset folder (without one, ``assets/`` beside the script
        and the script's folder), then the workspace's shared asset
        folders, and cannot leave them. They are read when the document is
        created, so saving one reloads the preview. Images (``image(...)``)
        are not drawn yet.
        Empty inline source raises ``ValueError`` and an unreadable asset
        raises ``RuntimeError``.

        Example:
            from pathlib import Path
            result = scene.typst(Path("assets/title.typ"))
        """
        ...
    def on_path(
        self,
        content: TextContent,
        path: Drawable,
        *,
        align: Literal["start", "center", "end"] = "start",
        orient: bool = True,
        reverse: bool = False,
        offset: float = 0.0,
        role: Optional[TextRole] = None,
        style: Optional[TextStyle] = None,
        font: Optional[str] = None,
        size: Optional[float] = None,
        weight: Optional[int] = None,
        italic: Optional[bool] = None,
        color: Optional[ColorLike] = None,
        opacity: Optional[float] = None,
        letter_spacing: Optional[float] = None,
        word_spacing: Optional[float] = None,
        markup: Optional[bool] = None,
    ) -> Text:
        """Create one line of text whose glyphs follow the path of ``path``.

        Each glyph keeps its shape and spacing: its center on the text's
        baseline is placed on the path at the same arc length it had along
        the line, and with ``orient`` it turns to the path's direction (else
        it stays upright). Glyphs sit on the left of the direction of travel,
        so on a circle, which runs counterclockwise, the text reads around the
        inside; ``reverse=True`` follows the path backward and puts it around
        the outside. ``align`` places the text at the start, middle or end
        of the path, and ``offset`` shifts it by a fraction of the path's
        length (animate it with ``animate.path_offset``). On a closed path
        the text wraps around; on an open one, glyphs past an end continue
        along its last direction.

        The path is read in scene coordinates where ``path`` stands now and
        then belongs to the Text: moving the Text moves it along, and later
        changes to ``path`` do not move the glyphs. ``path`` itself stays an
        ordinary drawable; hide it or give it a stroke. Style arguments are
        those of ``scene.text``; the text never wraps. An unknown ``align``,
        a non-finite ``offset``, a ``path`` from another scene or a group
        (which has no path of its own), or content without visible characters
        raise ``ValueError``.

        Example:
            circle = scene.geometry.circle(2.0).no_fill().stroke(GRAY, 0.02)
            ring = scene.text.on_path("GAANIM · MOTION · ", circle, reverse=True)
            scene.play([ring.animate.path_offset(1.0).duration(4).easing(Easing.LINEAR)])
        """
        ...
    def code(
        self,
        source: str,
        *,
        language: str = "text",
        width: float = 7.6,
        height: float = 3.0,
        font_size: float = 0.2,
        background: Optional[ColorLike] = None,
        color: Optional[ColorLike] = None,
        accent: Optional[ColorLike] = None,
        theme: str | os.PathLike[str] | None = None,
        highlight: bool = True,
        font: Optional[str] = None,
    ) -> Code:
        """Create a code panel: ``source`` in a monospaced block highlighted as ``language``.

        The block sits on a ``width`` by ``height`` rounded panel, centered at
        the origin, with the language name above a rule and the code from the
        panel's left padding. Colors default to the theme's panel, foreground
        and accent.

        ``language`` is a syntax name or file extension (``"python"``,
        ``"rust"``, ``"js"``, ``"typst"``…); keywords, strings, numbers,
        comments, functions and types take the theme's code colors, which the
        ``code``, ``code_keyword``, ``code_string``, ``code_number``,
        ``code_comment``, ``code_function`` and ``code_type`` tokens of
        ``Theme(colors=...)`` override. An unknown language stays plain.
        ``theme`` reads a ``.tmTheme`` file instead, resolved like other
        assets, and its own text and background colors unless ``color`` or
        ``background`` are given. ``highlight=False`` draws every token in
        ``color``. ``font`` picks the monospaced family; without it, or when it
        is missing, the block uses JetBrains Mono, bundled with Gaanim.

        Over a ``background`` the theme's colors do not read on, such as a
        dark panel in a light theme, the default text takes the theme's
        background color (or white or black), and the accent and every token
        move toward it until they read; colors that already read are kept,
        and an explicit ``color`` or ``accent`` is used as given.

        An empty source, a language with characters other than ASCII letters,
        digits, ``-`` or ``_``, an empty ``font``, or a non-positive size raise
        ``ValueError``; a missing ``theme`` file raises ``FileNotFoundError``,
        and one that is not a tmTheme, ``ValueError``.

        The block is a ``Code``: a ``Drawable`` whose source can change with
        ``edit`` and whose lines can be picked out with ``select`` and
        ``animate.highlight``.

        Example:
            snippet = scene.text.code("def area(r):\\n    return 3.14 * r * r", language="python")
            monokai = scene.text.code("x = 1", language="python", theme="assets/monokai.tmTheme")
        """
        ...

class Code(Drawable):
    """A code block from ``scene.text.code``: a ``Drawable`` whose source can change.

    The panel stays as it was made and the code inside it is drawn from the
    current source. ``animate.edit`` turns one source into another token by
    token, ``select`` dims every line but some, and ``animate.highlight``
    tints a word or a line and back. Lines count from 1; in ``text``, a
    word only matches whole words (``"dt"`` is found in ``dt * 2`` but not
    in ``dtype``), and other text matches wherever it occurs.
    """
    @property
    def source(self) -> str:
        """The source the block shows after its latest ``edit``."""
        ...
    @property
    def language(self) -> str:
        """The language the block highlights, as given to ``scene.text.code``."""
        ...
    @property
    def line_count(self) -> int:
        """The number of lines of the current source; a final newline starts no line."""
        ...
    def edit(self, source: str) -> Self:
        """Show ``source`` from the cursor, at once, and return this Code.

        Before the block is first shown this replaces the source it is
        declared with. Afterwards the new code replaces the old at the
        cursor, inside the panel wherever the block has moved, and later
        edits and selections start from it. An empty or blank ``source``
        raises ``ValueError``.

        Example:
            snippet.edit("def area(r):\\n    return math.pi * r ** 2")
        """
        ...
    def select(
        self,
        lines: int | tuple[int, int] | None = None,
        *,
        text: Optional[str] = None,
        dim: float = 0.3,
    ) -> Self:
        """Dim the code outside ``lines`` and ``text`` to ``dim`` at once, and return this Code.

        ``lines`` is one line or a ``(first, last)`` pair, both included;
        ``text`` selects each of its occurrences, and the two can be
        combined. The selected code is shown fully opaque; ``select()`` with
        neither shows every line again. An ``edit`` also shows every line.
        Lines outside the block, a ``text`` that does not occur in it, or a
        ``dim`` outside ``[0, 1]`` raise ``ValueError``.

        Example:
            snippet.select(lines=(2, 3), dim=0.25)
        """
        ...
    @property
    def animate(self) -> CodeAnimation:
        """Animation proxy: ``Drawable.animate`` plus ``edit``, ``select`` and ``highlight``.

        Example:
            scene.play([snippet.animate.edit(new_source).duration(0.8)])
        """
        ...

class CodeAnimation(Anim):
    """Animation proxy of a ``Code``: an ``Anim`` with ``edit``, ``select`` and ``highlight``.

    Each of these returns an ``Anim`` of its own, to pass to ``scene.play``
    and chain with ``.duration()`` or an easing; it cannot be combined with
    property targets in one ``Anim``.
    """
    def edit(self, source: str) -> Anim:
        """Turn the block's code into ``source``, token by token.

        A token is a word (letters, digits and underscores) or any other
        visible character. Lines that stay the same up to their indentation
        keep every token and slide to their new places; between them, the
        changed lines keep the tokens the two versions share in order. Those
        tokens move, the rest fade out, and the new ones fade in. Later
        edits and selections start from ``source``, even before this
        animation plays. An empty or blank ``source`` raises ``ValueError``.

        Example:
            scene.play([snippet.animate.edit("x = compute(y)\\nprint(x)").duration(0.8)])
        """
        ...
    def select(
        self,
        lines: int | tuple[int, int] | None = None,
        *,
        text: Optional[str] = None,
        dim: float = 0.3,
    ) -> Anim:
        """Fade the code outside ``lines`` and ``text`` to ``dim`` and the selected code to full opacity.

        Arguments and errors are those of ``Code.select``; ``select()``
        with neither ``lines`` nor ``text`` brings every line back.

        Example:
            scene.play([snippet.animate.select(lines=2, dim=0.25)])
        """
        ...
    def highlight(self, text: Optional[str] = None, *, lines: int | tuple[int, int] | None = None) -> Anim:
        """Tint ``text`` and ``lines`` with the theme's ``"accent"`` and back, without moving them.

        Glyphs already in the accent take the theme's ``"foreground"``.
        Either ``text`` or ``lines`` is required (``ValueError`` otherwise);
        they select as in ``Code.select``.

        Example:
            scene.play([snippet.animate.highlight("r")])
        """
        ...

class LayoutBuilder:
    """``scene.layout``: boxes, zones, named styles and constraints.

    Box properties (all optional, the same for ``box``/``row``/``column``/
    ``grid``/``stack``, ``BoxStyle`` and ``Box.set``):

    - Container: ``direction``, ``gap``, ``row_gap``, ``column_gap``,
      ``padding``, ``width``, ``height``, ``min_width``, ``max_width``,
      ``min_height``, ``max_height``, ``aspect_ratio``, ``align``,
      ``justify``, ``wrap``, ``columns``, ``rows``, ``auto_flow``, ``within``
      (root boxes only: ``"safe"``, ``"frame"``, a ``Zone`` or a ``Drawable``;
      a zone or a drawable gives the region it covers when the box is built).
    - Item (how the box sits in its parent): ``grow``, ``shrink``, ``basis``,
      ``align_self``, ``row``, ``column``, ``row_span``, ``column_span``,
      ``margin`` (``"auto"`` takes the free space), ``fit``, ``anchor``,
      ``absolute``, ``offset``.
    - Decoration: ``background``, ``border``, ``border_width``, ``radius``
      (``"full"`` for a pill), ``shadow``, ``clip``.
    - Typography inherited by string children: ``color``, ``font``,
      ``font_size``, ``weight``, ``italic``, ``role``, ``text_align``,
      ``line_spacing``, ``letter_spacing``, ``max_lines``, ``overflow``,
      ``markup``, ``text_box`` (``"line"``, ``"cap"`` or ``"ink"``: the box
      the text is measured and placed by).
    - ``class_``: space-separated names registered with ``classes``.

    Lengths are scene units, ``"Npx"`` (design pixels, 1080 per frame height
    by default) or theme layout tokens such as ``"space_md"``.
    """
    def box(self, *children: Any, style: Optional[BoxStyle] = None, **props: Any) -> Box:
        """A box whose children flow in a column; ``direction`` switches to
        ``"row"``, ``"grid"`` or ``"stack"``. Lists are flattened, ``None``
        is skipped and strings become text."""
        ...
    def row(self, *children: Any, style: Optional[BoxStyle] = None, **props: Any) -> Box:
        """A box whose children flow left to right, whatever ``direction`` a ``style`` or class sets."""
        ...
    def column(self, *children: Any, style: Optional[BoxStyle] = None, **props: Any) -> Box:
        """A box whose children flow top to bottom, whatever ``direction`` a ``style`` or class sets."""
        ...
    def grid(self, *children: Any, style: Optional[BoxStyle] = None, **props: Any) -> Box:
        """A box that places its children in grid cells (``columns``/``rows``:
        a count or a list of tracks). Cells stretch by default."""
        ...
    def stack(self, *children: Any, style: Optional[BoxStyle] = None, **props: Any) -> Box:
        """A box that layers its children; each one sits by its ``anchor``."""
        ...
    def classes(self, **styles: BoxStyle) -> None:
        """Name reusable styles, like CSS classes, for ``class_=``."""
        ...
    def zones(self, template: Zones, *, within: Optional[Literal["safe", "frame"] | Zone | Drawable] = None) -> ZoneSet:
        """Apply a Zones template to the safe area (default), the frame, a zone or an object's box."""
        ...
    def scatter(self, items: Sequence[Drawable], region: Optional[Literal["safe", "frame"] | Zone | Drawable] = None, *, avoid: Sequence[Drawable | Zone] = (), gap: Optional[Length] = None, seed: int = 0) -> None:
        """Place ``items`` at seeded positions without overlaps.

        Every item lands inside ``region`` (the safe area by default, or the
        frame, a zone or an object's box) with at least ``gap`` (0.2 by
        default) between items and from the box of each shape in ``avoid``.
        Items keep their size and are only moved, never owned; larger items
        are placed first and each one goes where it has the most room, so
        they spread over the region. The same items, region and ``seed``
        always give the same layout. To keep a figure's outline clear rather
        than its whole box, avoid its parts: ``avoid=[persona.part("cabeza")]``.
        A layout with no room raises ``ValueError`` and moves nothing.

        Example:
            labels = [scene.text.equation(f) for f in formulas]
            scene.layout.scatter(labels, avoid=[character], gap=0.25, seed=1)
        """
        ...
    @property
    def safe(self) -> Zone:
        """The safe area: the frame minus the scene margin."""
        ...
    @property
    def frame(self) -> Zone:
        """The whole frame, edge to edge."""
        ...
    def constrain(self, *constraints: LayoutConstraint) -> ConstraintSet:
        """Register prioritized linear relations between drawable bounds.

        Conflicting required relations or cross-scene references raise
        ``ValueError`` immediately.
        """
        ...
    def check_layout(self) -> list[str]:
        """Resolve the layout so far and return its diagnostics.

        Unsatisfied weak constraints, text composition errors, and decorated
        boxes with zero width or height, each prefixed with the box's path
        such as ``column[2] > row[1]``. ``gaanim check`` reports them too.
        """
        ...

class UI:
    """Scene-owned interface elements for software demonstrations."""
    def pointer(
        self,
        *,
        style: Literal["arrow", "hand", "text"] = "arrow",
        size: float = 1.0,
        color: Optional[ColorLike] = None,
        at: tuple[float, float] | tuple[float, float, float] = (0.0, 0.0),
    ) -> Pointer:
        """A mouse pointer whose tip is its pivot, for showing how a program is used.

        ``style`` is ``"arrow"``, ``"hand"`` or ``"text"`` (an I-beam), ``size``
        scales it and ``color`` fills it (the theme's foreground by default,
        with the background as its outline). The pointer is an ordinary group
        (``pointer.drawable``): fade it in, style it or give it effects as
        any drawable. It keeps track of where its tip is, so its moves chain:

        - ``pointer.animate.to(target)``: move the tip to a point, a
          ``Drawable`` (its ``anchor``) or a ``Zone``; ``arc`` bends the way.
        - ``pointer.animate.click()``: a ripple at the tip and a small press
          (0.44 s).
        - ``pointer.animate.drag(target, obj, duration=1.0)``: the tip and
          ``obj`` travel together.
        - ``pointer.jump(target)``: place the tip without animating.

        A pointer made at a 3D point (``at=(x, y, z)``) faces the camera as a
        billboard and moves between 3D points; one made at a 2D point stays in
        the plane, so a demonstration that crosses from a menu to a 3D model
        uses one of each. ``click`` and ``drag`` raise the press by scaling,
        so a size given to ``pointer.drawable`` is kept.

        An unknown style or anchor, a non-positive size, or a target in the
        other space raise ``ValueError``; a target that is not a point, a
        drawable or a zone raises ``TypeError``.

        Example:
            cursor = scene.ui.pointer(style="arrow", at=(-5, 3))
            scene.play(cursor.animate.to(menu_item).duration(0.8))
            scene.play(cursor.animate.click())
        """
        ...

class MediaLibrary:
    """Scene-owned loader for image, SVG, glTF, video, Lottie, and audio assets."""
    def audio(
        self,
        path: str,
        *,
        duration: Optional[float] = None,
        end: Optional[float] = None,
        volume: float = 1.0,
        fade_in: float = 0.0,
        fade_out: float = 0.0,
    ) -> Audio:
        """Declare a validated audio file for explicit playback.

        The declaration is inert until passed to ``Scene.play``. Playback then
        begins at that call's absolute timeline cursor and follows pause, seek,
        and speed in preview and MP4/WebM export. ``duration`` plays that many
        seconds and makes the play last as long; ``end`` cuts the file at that
        many seconds without lengthening the play, for background music that
        fades out (``fade_out``) under the scenes that follow. ``fade_out``
        needs one of them. Passing both, or invalid paths or timing values,
        raises ``ValueError``.

        Example:
            music = scene.media.audio("music.ogg", end=30.0, fade_out=1.5, volume=0.5)
            scene.play([music, title.animate.write()])
        """
        ...
    def sfx(self, path: str, at: Optional[float] = None, *, volume: float = 1.0) -> None:
        """Place a sound effect at absolute timeline second ``at``.

        ``at`` defaults to the current ``scene.cursor``. Unlike ``audio``, the
        sound needs no ``play``: it is scheduled immediately, plays its whole
        file once with linear gain ``volume``, never moves the cursor and
        never lengthens the timeline. It is mixed on the same track mixer as
        ``audio`` in preview (pause, seek and speed included) and MP4/WebM
        exports. To keep a sound attached to an animation that may move, use
        ``Anim.sound`` instead. A missing file, a negative or non-finite
        ``at`` or ``volume`` raise ``ValueError``.

        Example:
            scene.media.sfx("whoosh.wav", at=scene.cursor)
        """
        ...
    def image(
        self,
        path: str,
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
        fit: str = "contain",
        crop: Optional[tuple[float, float, float, float]] = None,
        quality: Literal["low", "medium", "high"] = "medium",
    ) -> Image:
        """Create a local Image with fluent framing and source metadata.

        With ``width`` and ``height``, ``fit`` decides how the image meets
        that frame, as in ``frame``: ``"contain"`` keeps it whole,
        ``"cover"`` fills the frame and crops the overflow evenly from both
        sides, ``"stretch"`` distorts it.

        ``quality`` selects Vello image sampling: ``"low"`` is nearest-like,
        ``"medium"`` is bilinear-like, and ``"high"`` requests bicubic sampling.
        Invalid fit, crop, dimensions, or quality values raise ``ValueError``.

        Example:
            result = scene.media.image("assets/example.png").frame(8, 4.5)
        """
        ...
    def video(
        self,
        path: str,
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
        fit: Literal["contain", "cover", "stretch"] = "contain",
        crop: Optional[tuple[float, float, float, float]] = None,
        quality: Literal["low", "medium", "high"] = "medium",
        offset: float = 0.0,
        duration: Optional[float] = None,
        loop: bool = False,
        speed: float = 1.0,
        audio: bool = True,
        volume: float = 1.0,
    ) -> Video:
        """Declare a timeline-synchronized MP4 drawable for explicit playback.

        The declaration is inert until included in ``Scene.play``; that call
        fixes the absolute start of both frames and embedded audio. ``offset``
        and ``duration`` select source seconds, ``loop`` repeats that interval,
        and ``speed`` preserves audio pitch. Finite non-looping video contributes
        its selected output duration to the play batch. Requires ``ffmpeg`` and
        ``ffprobe`` and raises ValueError for invalid ranges or RuntimeError for
        media failures.
        """
        ...
    def animated_image(
        self,
        path: str | os.PathLike[str],
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
        fit: Literal["contain", "cover", "stretch"] = "contain",
        crop: Optional[tuple[float, float, float, float]] = None,
        quality: Literal["low", "medium", "high"] = "medium",
        offset: float = 0.0,
        duration: Optional[float] = None,
        loop: bool = True,
        speed: float = 1.0,
    ) -> Video:
        """Declare an animated GIF, WebP or PNG (APNG) as a silent ``Video``.

        Its frames are decoded once and play on the scene timeline like a
        video's: inert until ``Scene.play``, with ``offset``, ``duration``,
        ``loop``, ``speed`` and ``segment`` in source seconds, and a seek
        shows the frame playing reaches. Each frame lasts as long as the file
        says; one of 10 ms or less lasts 100 ms, as browsers show it. It
        loops by default, so ``scene.play([sticker])`` starts it without
        lengthening the play. A still image is one frame. It needs no
        FFmpeg, so it also plays in the web playground and records into
        ``.gaanim`` bundles. A missing file raises ``FileNotFoundError``; a
        file that is not an image, frames that take more than 512 MB
        decoded, or invalid sizes and timing raise ``ValueError``.

        Example:
            sticker = scene.media.animated_image("assets/wave.gif", width=2)
            scene.play([sticker])
        """
        ...
    def image_sequence(
        self,
        frames: str | os.PathLike[str] | Sequence[str | os.PathLike[str]],
        *,
        fps: float = 24.0,
        width: Optional[float] = None,
        height: Optional[float] = None,
        fit: Literal["contain", "cover", "stretch"] = "contain",
        crop: Optional[tuple[float, float, float, float]] = None,
        quality: Literal["low", "medium", "high"] = "medium",
        offset: float = 0.0,
        duration: Optional[float] = None,
        loop: bool = False,
        speed: float = 1.0,
    ) -> Video:
        """Declare numbered image files, shown ``fps`` per second, as a silent ``Video``.

        ``frames`` is a pattern whose file name holds ``%d``, which a number
        of any length takes, or ``%0Nd``, which numbers of exactly N digits
        take (``"render/frame_%04d.png"``), and names the files in increasing
        number; or a sequence of paths, in order. Every file must have the
        first one's size, and each is read when its frame is shown, so long
        sequences do not stay in memory. It plays like ``animated_image``
        (but does not loop by default: a finite sequence lengthens its play
        like a video). A pattern that matches no file or a missing file
        raises ``FileNotFoundError``; a malformed pattern, files of different
        sizes, a non-positive ``fps`` or invalid timing raise ``ValueError``,
        and ``frames`` of another type ``TypeError``.

        Example:
            render = scene.media.image_sequence("assets/spin_%02d.png", fps=12, loop=True)
            scene.play([render])
        """
        ...
    def lottie(
        self,
        path: str,
        *,
        animation_id: Optional[str] = None,
        theme_id: Optional[str] = None,
        state_machine_id: Optional[str] = None,
        width: Optional[float] = None,
        height: Optional[float] = None,
        fit: Literal["contain", "cover", "stretch"] = "contain",
        offset: float = 0.0,
        duration: Optional[float] = None,
        loop: bool = False,
        speed: float = 1.0,
    ) -> Lottie:
        """Load local Lottie JSON or a dotLottie v1/v2 package as a vector drawable.

        Package selectors choose an animation, static theme or state machine.
        ``animation_id`` and ``state_machine_id`` are mutually exclusive; absent
        selectors use the manifest initial content, then the first animation.
        Machine activation does not extend the scene; use ``Scene.wait`` to
        author its duration. Machines reject non-default offset/duration/loop/
        speed options and control playback through their states instead.
        Packaged images are decoded in memory. Invalid packages, selectors,
        themes and unsupported machine features raise ``ValueError``.
        JSON does not accept package selectors.

        ``offset`` and ``duration`` select source seconds; ``speed`` must be
        positive. ``width`` and ``height`` use scene units and ``fit`` follows
        image/video sizing. Solid layers are rendered at the root and inside
        precompositions; external image assets in both locations are resolved
        relative to the JSON file. Linear and radial gradient fills/strokes
        preserve static or animated color and opacity stops. Omitted layer or
        shape-group transform positions default to zero translation and omitted
        scales to 100%. The selected first frame is displayed until the value is
        passed once to ``Scene.play``. Playback follows the scene clock from
        its scheduled start, including backward timeline seeks.
        ``animate.fade_in()``, ``animate.write()``, and ``animate.create()``
        can introduce that first frame before playback. Write/create trace
        vector contours in parallel, then fade in fills and raster images.
        Invalid options raise ``ValueError``; file, JSON, image, and unsafe
        importer failures raise ``RuntimeError`` rather than aborting the scene
        load.
        """
        ...
    def svg(self, path: str) -> Drawable:
        """Import an SVG as a hierarchy of vector paths addressable with ``part(id)``.

        The document is imported at 100 SVG pixels per logical scene unit, the
        same factor the rest of the engine uses (a 0.03 default stroke is a
        3 px stroke), with the document's center on the origin. ``scale_to``
        and ``rotate_to`` pivot on the center of what the SVG draws, so an
        off-center drawing moves the document center away from the origin
        when scaled; place it with ``move_to`` (its visual center) or call
        ``with_pivot(0, 0)`` first. Parts (``part(id)``) are laid out after
        the root, so moving a part never moves the whole SVG. The pixel size is the document
        ``width``/``height``, or the ``viewBox`` when those are absent: a
        360x220 px SVG spans 3.6x2.2 units of the 16x9 frame. Stroke widths,
        gradients, clip paths, text outlines and filter lengths scale with the
        geometry. ``scale_to(factor)`` resizes the whole import, the file's own
        stroke widths included; fluent stroke widths set on the root or on a
        ``part(id)``, fixed or animated, stay in logical scene units and are
        not affected by that scale. Like every stroke, none of them follows a
        later scale animation.

        Example:
            logo = scene.media.svg("assets/logo.svg")  # 120 px -> 1.2 units
            big = scene.media.svg("assets/logo.svg").scale_to(4 / 1.2)  # 4 units wide
        """
        ...
    def gltf(self, path: str, *, scene: str | int | None = None) -> Drawable:
        """Import a glTF 2.0 model (``.gltf`` or ``.glb``) as 3D content.

        Each node becomes a drawable in its rest pose, holding a lit mesh per
        primitive, under a root at the model's origin, in the file's units:
        scale it to the scene with ``scale_to``. ``part(name)`` reaches a
        node, ``animations()`` lists the file's animations and
        ``animation(name)`` plays one. ``scene`` picks one of the file's
        scenes by name or index; by default, its default scene.

        Imported: triangles, normals, vertex colors, the metallic-roughness
        material's factors and base-color texture, normal maps (with the
        file's tangents, or MikkTSpace's), emission, unlit materials, alpha
        modes (opaque, cut out at ``alphaCutoff``, blended), two-sided
        materials, skins of up to 256 joints, morph targets with their
        default weights and names (``morph_targets()``, ``morph()``), and
        animations of node translations, rotations, scales and morph target
        weights. Left out: occlusion and metallic-roughness maps, texture
        transforms, a normal map read through other texture coordinates than
        the base-color texture's, the file's cameras and lights, and the
        outlines of ``Material3D.outlined``. Textures are scaled down to 2048 pixels on their longest side.
        A missing file raises ``FileNotFoundError``; an unknown scene,
        ``ValueError``; a file that is not glTF, ``RuntimeError``.

        Example:
            wolf = scene.media.gltf("Wolf.glb").scale_to(1.7)
            print(wolf.animations())
        """
        ...

class GeoMap:
    """A map: longitude and latitude laid on a rectangle of the scene.

    Made by ``scene.viz.map``. The map is not a drawable: ``polygon``,
    ``polyline``, ``geojson`` and ``graticule`` draw ordinary drawables in
    scene coordinates, styled and animated like any other, and ``point`` and
    ``place`` put other objects at a longitude and latitude. Drawings that
    reach past the map's ``frame`` are clipped to it; ``no_clip()`` lets one
    overflow. Moving a drawing does not move the map: group the drawings to
    move them together.

    Longitudes may be given in any turn: each point takes the copy nearest
    the middle of the map (``-170`` and ``190`` are one meridian), and a ring
    or line that crosses the antimeridian stays whole and shows on both
    edges of a map that reaches it.

    Without a theme style of their own, areas fill with the theme's
    ``header`` color and a thin ``rule`` border, lines take its foreground,
    and the graticule its ``rule`` color; the theme selectors ``map/area``,
    ``map/line``, ``map/graticule``, ``map/labels`` and ``map/frame`` restyle them.
    """
    @property
    def projection(self) -> Literal["mercator", "equirectangular"]:
        """The projection the map was made with."""
        ...
    @property
    def lon(self) -> tuple[float, float]:
        """The west and east edges, in degrees, as ``(west, east)``."""
        ...
    @property
    def lat(self) -> tuple[float, float]:
        """The south and north edges, in degrees, as ``(south, north)``."""
        ...
    @property
    def scale(self) -> float:
        """Scene units per degree of longitude, which a degree of latitude also measures at the equator."""
        ...
    @property
    def frame(self) -> Drawable:
        """The rectangle where the map lies, which clips its drawings.

        It draws nothing until it is given a fill or a stroke: fill it to
        color the sea, or stroke it for a neat line. It was made with the
        map, so it draws below the map's drawings.

        Example:
            atlas.frame.fill(scene.colors.panel)
        """
        ...
    def point(self, lon: float, lat: float) -> tuple[float, float]:
        """Return where ``(lon, lat)`` is drawn, in scene units.

        A non-finite coordinate raises ``ValueError``.

        Example:
            path = [atlas.point(lon, lat) for lon, lat in trench]
        """
        ...
    def place(
        self,
        drawable: Drawable,
        lon: float,
        lat: float,
        *,
        anchor: Optional[AnchorName | Anchor] = None,
        offset: Optional[tuple[float, float]] = None,
    ) -> Drawable:
        """Move ``drawable`` to ``(lon, lat)`` and return the same object.

        Without ``anchor`` its center goes there (a group made about an
        origin, its origin); with one, that point of its box. ``offset``
        moves it further, in scene units. A drawable a layout owns raises
        ``LayoutOwnershipError``; a non-finite coordinate, ``ValueError``.

        Example:
            atlas.place(scene.text("Lima", role="label"), -77.0, -12.0, anchor="left", offset=(0.12, 0))
        """
        ...
    def polygon(self, rings: Sequence[tuple[float, float]] | Sequence[Sequence[tuple[float, float]]]) -> Drawable:
        """Draw a filled polygon of ``(lon, lat)`` points and return it.

        ``rings`` is one ring or several: the first is the outline, a later
        ring inside it cuts a hole and one apart from it adds a part (an
        island), whichever way each ring winds. A ring may repeat its first
        point at its end, as GeoJSON rings do. Neighbors drawn this way share
        their border exactly: the stroke is centered on it. A ring of fewer
        than three points or a non-finite coordinate raises ``ValueError``.

        Example:
            lake = atlas.polygon([(-70.0, -15.2), (-68.8, -15.2), (-68.8, -16.4), (-70.0, -16.4)])
        """
        ...
    def polyline(self, points: Sequence[tuple[float, float]], *, closed: bool = False) -> Drawable:
        """Draw a line through ``(lon, lat)`` points and return it.

        Segments are straight on the map: on a Mercator map, lines of
        constant bearing. ``closed=True`` joins the last point to the first.
        Fewer than two points or a non-finite coordinate raise ``ValueError``.

        Example:
            trench = atlas.polyline([(-81.2, 1.0), (-81.8, -3.5), (-78.2, -12.3), (-71.2, -19.0)])
        """
        ...
    def geojson(
        self,
        source: str | os.PathLike[str] | Mapping[str, Any] | Any,
        *,
        key: Optional[str] = None,
    ) -> GeoFeatures:
        """Draw the features of a GeoJSON document and return them.

        ``source`` is a file path, found like other assets, a GeoJSON
        mapping, or an object with ``__geo_interface__`` (a Shapely geometry,
        a GeoPandas frame). A feature collection, a single feature and a bare
        geometry are read. Each feature becomes one drawable, in the
        document's order: polygons and multipolygons fill like ``polygon``,
        lines stroke like ``polyline``, points become dots, a geometry
        collection becomes a group, and a feature without geometry an empty
        group. Positions are ``[longitude, latitude]``; an elevation after
        them is ignored. Points that move a drawn line less than a quarter
        of a pixel are dropped, and parts the map never shows are left out.

        ``key`` names the property that finds features by name
        (``features["Peru"]``); ``"id"`` also reads each feature's ``id``.
        Every feature needs it, as a string or a number, and no two may share
        it. A missing file raises ``FileNotFoundError``; invalid GeoJSON, a
        bad ring or key, ``ValueError``, and nothing is drawn.

        Example:
            countries = atlas.geojson("andes.geojson", key="name")
            countries["Peru"].fill(scene.colors.accent)
        """
        ...
    def graticule(
        self,
        step: Optional[float | tuple[float, float]] = None,
        *,
        every: Optional[float | tuple[float, float]] = None,
        labels: Optional[Literal["left", "right", "top", "bottom"] | str | Sequence[str]] = None,
        hemispheres: str = "NSEW",
    ) -> Graticule:
        """Draw meridians and parallels, label them and return them.

        Lines are drawn every ``step`` degrees, or a ``(longitude,
        latitude)`` pair of steps; the default is a round step that draws
        about eight lines across the map. Lines on the frame's edges are left
        out. ``every`` labels only the lines at its multiples (by default,
        every line). ``labels`` lists the sides that carry them, as names or
        one comma-separated string: meridians are labeled on ``"top"`` and
        ``"bottom"``, parallels on ``"left"`` and ``"right"``; ``None`` labels
        the left and bottom sides and ``()`` none. Labels sit inside the frame
        beside their line, in the theme's muted color at caption size, and a
        label that would cover another or leave the frame is left out.
        ``hemispheres`` gives the letters of north, south, east and west
        (``"NSEO"`` in Spanish): labels read ``"15°S"``, ``"75°W"``, ``"0°"``
        and ``"180°"``. Invalid steps, sides or letters raise ``ValueError``.

        Example:
            grid = atlas.graticule(5, every=(10, 5), hemispheres="NSEO")
            scene.play(grid.lines.animate.create())
        """
        ...

class Graticule(Drawable):
    """The meridians and parallels of a map: a group of ``lines`` and ``labels``."""
    @property
    def lines(self) -> Drawable:
        """Every meridian and parallel, as one path."""
        ...
    @property
    def labels(self) -> Drawable:
        """The labels, as a group of texts."""
        ...

class GeoFeatures(Drawable):
    """The features of a GeoJSON document drawn on a map, as a group.

    Setters and animations act on every feature; index it by position, or by
    key when ``geojson`` was given ``key=``, for one feature's drawable.

    Example:
        countries = atlas.geojson("andes.geojson", key="name")
        for feature, properties in zip(countries, countries.properties):
            feature.opacity(0.4 + properties["share"])
    """
    def __len__(self) -> int: ...
    def __getitem__(self, key: int | str) -> Drawable:
        """The drawable of the feature at a position or, with ``key=``, of that key.

        An unknown key raises ``KeyError`` and a position out of range ``IndexError``.
        """
        ...
    def __contains__(self, key: int | str) -> bool: ...
    def __iter__(self) -> Iterator[Drawable]: ...
    @property
    def keys(self) -> Optional[list[str]]:
        """Each feature's key, in order, or ``None`` when ``geojson`` had no ``key=``."""
        ...
    @property
    def properties(self) -> list[dict[str, Any]]:
        """Each feature's properties, in order, as new dicts."""
        ...

class Graph(Drawable):
    """A graph or tree from ``scene.viz.graph``: named nodes joined by edges.

    Every node is a group of a circle in the theme's accent and its name,
    named by that name; every edge is a reactive line (an arrow when the
    graph is directed) named ``"from→to"``, which leaves each circle a
    little outside its edge and follows its nodes wherever they move, scale
    or turn. Setters and animations on the graph act on all of it; ``node``
    and ``edge`` give one part to style or animate. An arrow is a filled
    shape and a line a stroke, so ``fill`` colors an arrow and ``stroke`` a
    line.

    Example:
        tree = scene.viz.graph(nodes=["A", "B", "C"], edges=[("A", "B"), ("A", "C")], layout="tree")
        scene.play([tree.edge("A", "B").animate.fill(scene.colors.accent)])
    """
    @property
    def nodes(self) -> list[str]:
        """The node names, in order."""
        ...
    @property
    def edges(self) -> list[tuple[str, str]]:
        """The edges as ``(from, to)`` pairs, in order."""
        ...
    def node(self, name: str) -> Drawable:
        """The node ``name``, its circle and its name, as a ``Drawable``; ``graph[name]`` is the same.

        An unknown name raises ``KeyError``.
        """
        ...
    def __getitem__(self, name: str) -> Drawable: ...
    def edge(self, source: str, target: str) -> Drawable:
        """The first edge from ``source`` to ``target`` (either way when the graph is not directed).

        An edge the graph does not have raises ``KeyError``.
        """
        ...
    @property
    def animate(self) -> GraphAnimation:
        """Animation proxy: ``Drawable.animate`` plus changes of structure."""
        ...

class GraphAnimation(Anim):
    """Animation proxy of a ``Graph``: an ``Anim`` whose changes of structure return a ``Composition``.

    A change lays the whole graph out again with its layout. Nodes that
    stay move to their new places, new nodes and edges fade in at theirs,
    and removed ones fade out, all at once; edges follow their nodes as they
    move. Places are in the graph's own frame, so a graph that moved,
    scaled or turned keeps its parts inside it, and a node moved by hand
    moves by the same change and keeps its offset. New parts stay hidden until the change plays, and later changes,
    ``nodes``, ``edges``, ``node`` and ``edge`` start from the new structure
    at once. ``duration`` sets the length of every part of the change;
    without it, ``Scene.play``'s ``duration`` does. A non-positive
    ``duration`` raises ``ValueError``.
    """
    def to(
        self,
        nodes: Sequence[str],
        edges: Optional[Sequence[tuple[str, str]]] = None,
        *,
        duration: Optional[float] = None,
    ) -> Composition:
        """Change the graph to ``nodes`` and ``edges``, keyed by name.

        An edge both structures have stays, in order: the second edge between
        two nodes stays when the new structure has a second one too.
        Structures ``scene.viz.graph`` rejects raise ``ValueError``.

        Example:
            scene.play([graph.animate.to(["A", "B", "D"], [("A", "B"), ("B", "D")])])
        """
        ...
    def add_node(
        self,
        name: str,
        edges: Optional[Sequence[tuple[str, str]]] = None,
        *,
        duration: Optional[float] = None,
    ) -> Composition:
        """Add the node ``name`` and ``edges`` (which may join any nodes), and lay the graph out again.

        A name the graph has, or edges to unknown nodes, raise ``ValueError``.

        Example:
            scene.play([tree.animate.add_node("D", edges=[("C", "D")])])
        """
        ...
    def remove_node(self, name: str, *, duration: Optional[float] = None) -> Composition:
        """Remove the node ``name`` and its edges, and lay the graph out again.

        An unknown name raises ``KeyError``; removing the last node raises
        ``ValueError``.
        """
        ...
    def add_edge(self, source: str, target: str, *, duration: Optional[float] = None) -> Composition:
        """Add an edge from ``source`` to ``target``, and lay the graph out again.

        Unknown nodes or an edge from a node to itself raise ``ValueError``.
        """
        ...
    def remove_edge(self, source: str, target: str, *, duration: Optional[float] = None) -> Composition:
        """Remove the first edge from ``source`` to ``target`` (either way when not directed), and lay the graph out again.

        An edge the graph does not have raises ``KeyError``.
        """
        ...

class Visualization:
    """Scene-owned API for reactive values, coordinate spaces, charts, and matrices."""
    def progress_ring(
        self, value: float = 0.0, *, radius: float = 1.0, width: float = 0.12,
        color: Optional[ColorLike] = None, track: bool = True, track_color: Optional[ColorLike] = None,
        label: bool = True, decimals: int = 0, label_color: Optional[ColorLike] = None,
        font_size: float = 0.5,
    ) -> ProgressRing:
        """Create a progress ring whose arc fills clockwise with ``value`` in ``[0, 1]``.

        The arc has round caps and ``width`` scene units; ``color=None`` uses the
        theme accent. ``track`` draws a faint full circle behind it
        (``track_color`` overrides its color). ``label`` shows the value as a
        rolling percentage with ``decimals`` (0..6) in the center; ``label_color``
        defaults to the body text color. Sizes must be finite and positive and
        ``value`` finite, or ValueError is raised.

        Example:
            ring = scene.viz.progress_ring(0.0, width=0.12)
            scene.play([ring.animate.set(0.75)])
        """
        ...
    def countdown(
        self, seconds: float, *, radius: float = 1.0, width: float = 0.12,
        color: Optional[ColorLike] = None, track: bool = True, track_color: Optional[ColorLike] = None,
        label: bool = True, label_color: Optional[ColorLike] = None, font_size: float = 0.6,
    ) -> ProgressRing:
        """Create a countdown timer: a full ring with ``seconds`` rolling in its center.

        The ring's value starts at ``seconds`` (its ``maximum``) and the arc
        empties as it falls; run it with ``count_down()``. The other options
        match ``progress_ring``. Raise ValueError unless ``seconds`` and the
        sizes are finite and positive.

        Example:
            timer = scene.viz.countdown(10)
            scene.play([timer.count_down()])
        """
        ...
    def bar_race(
        self, frames: Mapping[Any, Mapping[str, float]] | Sequence[tuple[Any, Mapping[str, float]]], *,
        top: int = 10, rank_smoothing: float = 0.3, value_format: str = "{:,.0f}",
        width: float = 10.0, height: float = 6.0, label_width: Optional[float] = None,
        bar_gap: float = 0.18, colors: Mapping[str, ColorLike] | Sequence[ColorLike] | None = None,
        label_color: Optional[ColorLike] = None, font_size: Optional[float] = None,
        ticker: bool = True, ticker_size: Optional[float] = None, ticker_color: Optional[ColorLike] = None,
    ) -> BarRace:
        """Create a bar chart race centered on the origin, at its first keyframe.

        ``frames`` maps each keyframe label (a year, a date string…) to the
        ``{name: value}`` of that keyframe, in order; a sequence of
        ``(label, {name: value})`` pairs works too. A name missing from a
        keyframe counts as zero there. ``top`` ranks are shown, the leader on
        top. ``rank_smoothing`` is how many keyframes (0 to 2) a swap between
        two bars takes, centered on the moment they cross and shortened so it
        ends before the same two bars cross again; away from crossings every
        bar has its own slot, and ``0`` swaps slots instantly. ``value_format`` is
        a Python format field with optional literal text around it —
        ``"{}"``, ``"{:,.0f}"``, ``"{:_.2f}"`` or ``"${:,.1f} M"`` — shown by a
        rolling number (at most 6 decimals).

        ``width`` and ``height`` size the whole race in scene units;
        ``label_width`` (default 22% of ``width``) is the name column; a
        name wider than it is drawn at a smaller size that fits. ``bar_gap``
        is the empty fraction of each slot. ``colors`` maps names to
        colors or lists colors that go round like a palette; other bars take
        the theme's palette (``Theme(palette=...)``). ``label_color`` defaults to the theme
        foreground, ``font_size`` to 55% of the bar thickness but at most 12%
        of ``height`` (so races with few ranks stay readable), ``ticker_size``
        to 15% of ``height`` and ``ticker_color`` to the theme's muted color.

        Raise ValueError for empty or non-finite data, duplicate names, an
        unsupported ``value_format``, or non-positive sizes, and TypeError for
        frames of another shape.

        Example:
            race = scene.viz.bar_race(frames, top=10, rank_smoothing=0.3, value_format="{:,.0f}")
            scene.play([race.animate.play().duration(20)])
        """
        ...
    def treemap(
        self,
        data: DataTable | DataSource | Mapping[str, Sequence[float | str | None]] | Any,
        *,
        path: str | Sequence[str],
        value: str,
        within: Literal["safe", "frame"] | Zone | Drawable | None = None,
        labels: bool = True,
        gap: float = 0.04,
        padding: float = 0.06,
        colors: Optional[Sequence[ColorLike]] = None,
    ) -> Treemap:
        """A treemap of ``data``: one rectangle per row, nested by the ``path`` columns.

        ``path`` names the columns from the outermost group to the leaf
        (numbers in them read as names); ``value`` is a numeric column, and
        rows with the same path add up, a missing value counting as 0. Each
        group's area is the sum of its rows, and every level is laid out with
        the squarified algorithm, largest first, so cells stay close to
        squares; equal values keep the order of their first row. The treemap
        fills ``within`` (the safe area by default, ``"frame"``, a ``Zone`` or
        a ``Drawable``'s box). ``gap`` separates sibling cells, ``padding``
        keeps room inside each group, and with ``labels`` leaves show their
        names in the middle and groups at their top, smaller when they would
        not fit and left out when even that does not. ``colors`` are the
        outermost groups' colors in order of appearance (the theme's
        categorical palette by default). An empty ``path``, missing columns,
        negative, non-finite or all-zero values, a path that is both a row
        and a group, or a negative ``gap`` or ``padding`` raise ``ValueError``.

        Example:
            gdp = {"region": ["Asia", "Asia", "Europe"], "country": ["China", "Japan", "Germany"], "gdp": [18, 4, 4]}
            treemap = scene.viz.treemap(gdp, path=["region", "country"], value="gdp")
        """
        ...
    def sankey(
        self,
        flows: DataTable | DataSource | Mapping[str, Sequence[float | str | None]] | Any,
        *,
        source: str = "source",
        target: str = "target",
        value: str = "value",
        within: Literal["safe", "frame"] | Zone | Drawable | None = None,
        node_width: float = 0.24,
        node_gap: float = 0.3,
        align: Literal["justify", "left", "right"] = "justify",
        labels: bool = True,
        colors: Optional[Sequence[ColorLike]] = None,
        flow_opacity: float = 0.45,
    ) -> Sankey:
        """A sankey diagram of ``flows``: one ribbon per row between the nodes it names.

        Each row reads its ``source`` and ``target`` node names (numbers
        read as names) and a numeric ``value``; a missing value counts as 0.
        Nodes are laid out in layers by the longest chain of flows that
        leads to them: with ``align="justify"`` the nodes no flow leaves
        go to the last layer, ``"left"`` keeps every node in its own layer and
        ``"right"`` pushes nodes as far right as their flows allow. A node is
        as tall as the larger of what enters and what leaves it, on one scale
        for the whole diagram, and the layers are relaxed a fixed number of
        times so ribbons run as straight as they can; the same flows always
        give the same layout. The bars fill ``within`` (as in ``treemap``),
        ``node_gap`` apart; ribbons take their source's color at
        ``flow_opacity``. ``colors`` are the nodes' colors in order of
        appearance. A flow from a node to itself, flows in a circle, negative,
        non-finite or all-zero values, missing columns, an unknown ``align``,
        a non-positive ``node_width``, a negative ``node_gap``, a region no
        wider than ``node_width`` or a ``flow_opacity`` outside ``[0, 1]``
        raise ``ValueError``.

        Example:
            energy = {"source": ["coal", "gas", "power"], "target": ["power", "power", "homes"], "value": [30, 20, 45]}
            diagram = scene.viz.sankey(energy)
        """
        ...
    def rolling_number(
        self, value: float = 0.0, *, decimals: int = 0, min_digits: int = 1,
        pad: Literal["0", " "] = "0",
        group_separator: str = "", decimal_separator: str = ".",
        prefix: str = "", suffix: str = "", show_plus: bool = False,
        font_family: Optional[str] = None, weight: Optional[int] = None,
        font_size: float = 0.75, digit_spacing: float = 0.02, line_height: float = 1.25,
        mode: str = "odometer", direction: str = "up", color: Optional[ColorLike] = None,
    ) -> RollingNumber:
        """Create a right-anchored rolling counter with fixed-width digit cells.

        decimals is 0..6; min_digits counts reserved integer positions (1..15;
        their sum is at most 15). pad fills the unused ones: "0" draws leading
        zeros, " " leaves blank cells of the same width, so the display keeps
        its width and its prefix stays put as the value grows. Group/decimal separators are zero-or-one/one
        characters. Affixes are single-line, at most 256 UTF-8 bytes combined.
        Sizes and spacing use scene units; line_height is a digit-ink-height multiplier
        of at least 1. All dimensions must be finite, font_size positive and
        digit_spacing non-negative. Invalid options raise ValueError.

        odometer carries higher wheels in the final smallest unit;
        continuous turns all wheels at their place-value speed. direction is
        up or down for increasing magnitude; decreasing values reverse it.
        Negative values roll their magnitude with a static minus sign.
        Fractional smallest units intentionally show a wheel between digits;
        use representable endpoints for settled digits (no implicit rounding).
        In continuous mode, wheels spin freely while count_to/animate.set tweens
        the parameter and settle over the first and last 15% of each tween, so the
        final value reads cleanly; untweened sources (computed values, time, sample
        drivers) keep free continuous wheels.
        font_family=None inherits the scene's body font when compiled, including
        theme typography; an explicit family overrides it with normal font fallback.
        color=None uses the theme's text color, or without a theme the body text
        color chosen for the scene background. Like other drawables without an
        entry animation, the counter is visible from its declaration.
        Families and weight (1..1000) resolve exactly like ``scene.text``: by the
        family stored in each font, including ``Theme(font_files=...)`` and variable
        fonts. Sources driven outside the
        finite abs(value)*10**decimals < 1e15 range display an em dash.
        """
        ...
    @property
    def time(self) -> TimeInput: ...
    def parameter(self, initial: float) -> Parameter: ...
    def chart(
        self,
        spec: ChartSpec,
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
    ) -> Chart:
        """Materialize an immutable declarative chart using batched semantic layers.

        ``width`` and ``height`` set the plot area in scene units, like
        ``cartesian_2d``; text keeps the theme's sizes, unlike ``scale_to``
        on the finished chart. A side left out takes 72% of the frame's
        width or 62% of its height. An arc chart's radius fits the smaller
        side. ``chart.animate.to(...)`` keeps the size. Sides that are not
        finite and positive raise ``ValueError``.

        Example:
            heat = scene.viz.chart(spec, width=6.0, height=2.8)
        """
        ...
    def cartesian_2d(
        self,
        x: Axis,
        y: Axis,
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
        grid: bool = True,
        axes: bool = True,
        ticks: bool = True,
        numbers: bool = True,
        labels: bool = True,
        x_axis: Optional[bool] = None,
        y_axis: Optional[bool] = None,
        x_grid: Optional[bool] = None,
        y_grid: Optional[bool] = None,
        x_ticks: Optional[bool] = None,
        y_ticks: Optional[bool] = None,
        x_numbers: Optional[bool] = None,
        y_numbers: Optional[bool] = None,
        x_labels: Optional[bool] = None,
        y_labels: Optional[bool] = None,
    ) -> Cartesian2D:
        """Create a typed 2D Cartesian space with configurable semantic layers.

        Global switches default to ``True``. A non-``None`` per-axis switch
        overrides its global value. ``numbers`` controls tick text while
        ``labels`` controls titles authored with ``Axis.label``. Disabled
        layers remain addressable as empty ``Drawable`` objects.
        """
        ...
    def cartesian_3d(
        self,
        x: Axis,
        y: Axis,
        z: Axis,
        *,
        size: tuple[float, float, float] = (10.0, 8.0, 6.0),
        grid: bool = True,
        axes: bool = True,
        ticks: bool = True,
        numbers: bool = True,
        labels: bool = True,
        x_axis: Optional[bool] = None,
        y_axis: Optional[bool] = None,
        z_axis: Optional[bool] = None,
        xy_grid: Optional[bool] = None,
        xz_grid: Optional[bool] = None,
        yz_grid: Optional[bool] = None,
        x_ticks: Optional[bool] = None,
        y_ticks: Optional[bool] = None,
        z_ticks: Optional[bool] = None,
        x_numbers: Optional[bool] = None,
        y_numbers: Optional[bool] = None,
        z_numbers: Optional[bool] = None,
        x_labels: Optional[bool] = None,
        y_labels: Optional[bool] = None,
        z_labels: Optional[bool] = None,
        sides: Literal["view", "fixed"] = "view",
    ) -> Cartesian3D:
        """Create typed 3D axes with independently selectable planes and annotations.

        ``size`` is the full world-space extent of the axes box along x, y and
        z in logical scene units (the same units as the camera ``eye``), not
        pixels and not a per-data-unit scale; choose it relative to the camera
        distance. ``xy_grid``, ``xz_grid`` and ``yz_grid`` override ``grid`` when set;
        axis-specific ticks, numbers, and titles follow the same precedence.
        Hidden layers remain available as empty ``Drawable`` objects.

        ``sides`` chooses where the planes and axes sit on the box. With
        ``"view"`` (the default) each grid plane takes the face of the box
        behind its content and each axis, with its ticks, numbers and title,
        an edge of the box's outline: the two axes across the camera's ``up``
        run along the floor's edges nearer the camera, and the vertical axis
        up the outline's left edge. Each title stands beside the middle of its
        axis, past its numbers, and where two axes meet only the first one
        writes its number. They follow the camera every frame and
        jump to the other side when it crosses the plane through the box's
        middle. ``"fixed"`` keeps the planes on the box's lowest faces and the
        axes on the edges from its lowest corner whatever the camera. Any
        other value raises ``ValueError``.
        """
        ...
    def polar(
        self,
        radial: Axis,
        *,
        radius: float = 2.2,
        angle_divisions: int = 12,
        grid: bool = True,
        axes: bool = True,
        numbers: bool = True,
        labels: bool = True,
        rings: Optional[bool] = None,
        spokes: Optional[bool] = None,
    ) -> PolarSpace:
        """Create a polar space with independently selectable rings and spokes.

        ``rings`` and ``spokes`` inherit ``grid`` when omitted. ``labels``
        controls the radial title from ``Axis.label``; ``numbers`` controls
        radial tick text.
        """
        ...
    def map(
        self,
        lat: tuple[float, float],
        lon: Optional[tuple[float, float]] = None,
        *,
        center_lon: Optional[float] = None,
        projection: Literal["mercator", "equirectangular"] = "mercator",
        within: Optional[Literal["safe", "frame"] | Zone | Drawable] = None,
    ) -> GeoMap:
        """Create a map of the latitudes ``lat`` in a region of the scene.

        ``within`` is the region: the safe area (the default), the frame, a
        zone or a drawable's box. ``lat`` gives the south and north edges in
        degrees, in either order. With ``center_lon`` (0 by default), the map
        fills the region: its latitudes fix the scale and the region's width
        sets the west and east edges around that longitude. With ``lon=(west,
        east)`` instead, the map is as large as fits in the region, centered;
        ``east`` may pass 180 for a map across the Pacific.

        ``"mercator"`` keeps the shapes of small areas and stretches them
        toward the poles; its frame reaches 85.05° at most.
        ``"equirectangular"`` spaces parallels evenly, up to the poles. Both
        use one scale for longitude and latitude, so the map keeps its
        proportions. Latitudes that are equal or past those limits, a ``lon``
        whose west is not below its east or that spans more than 360°, a map
        that would span more than 360° (a thin band of latitude in a wide
        region: give ``lon``), both ``lon`` and ``center_lon``, or another
        projection raise ``ValueError``.

        Example:
            atlas = scene.viz.map(lat=(-19, 1), center_lon=-75.5, within=zones["map"])
            countries = atlas.geojson("andes.geojson", key="name")
            scene.play(countries.animate.create())
        """
        ...
    def graph(
        self,
        nodes: Optional[Sequence[str]] = None,
        edges: Optional[Sequence[tuple[str, str]]] = None,
        *,
        layout: Literal["tree", "layered", "circular", "force"] = "layered",
        directed: bool = True,
        seed: int = 0,
        node_radius: float = 0.3,
        labels: bool = True,
        within: Optional[Literal["safe", "frame"] | Zone | Drawable] = None,
    ) -> Graph:
        """Draw a graph of ``nodes`` joined by ``edges`` (``(from, to)`` pairs of names), laid out in ``within``.

        Without ``nodes``, the graph has the nodes its edges name, in the
        order they first appear. Every layout is computed from the nodes and
        edges alone, so the same graph gets the same places in every run and
        every seek:

        - ``"tree"``: a tidy tree, depth going down. Roots are the nodes no
          edge enters (the first node of each part when not ``directed``);
          every other node hangs from the node that reaches it first,
          breadth first, leaves take consecutive columns and parents sit
          above the middle of their children.
        - ``"layered"`` (the default): layers going down after Sugiyama. In a
          directed graph, a node's layer is the length of the longest chain of
          edges that leads to it, and edges that close a cycle count turned
          around; without direction, it is the number of edges from the first
          node of its part. An edge that skips layers keeps a place on each
          layer it crosses, so no node sits in its way, and the nodes of each
          layer are reordered by their neighbors so fewer edges cross.
        - ``"circular"``: the nodes on a circle, the first at the top, then
          clockwise.
        - ``"force"``: edges pull their nodes together and every pair pushes
          apart, from starting places that ``seed`` picks, for a fixed number
          of steps.

        The layout fills ``within`` (the safe area by default, the frame, a
        zone or a drawable's box), up to 2.4 units between neighbors so a
        small graph does not sprawl; trees and layers stretch to the region,
        circles and forces keep their proportions. ``directed`` draws arrows
        from each edge's first node to its second. Nodes are at least
        ``node_radius`` and grow to hold their names; ``labels=False`` leaves
        the names out. No nodes, a repeated name, an edge to an unknown node
        or from a node to itself, a non-positive ``node_radius`` or another
        ``layout`` raise ``ValueError``; ``nodes`` or ``edges`` of another
        shape raise ``TypeError``.

        Example:
            tree = scene.viz.graph(nodes=["A", "B", "C"], edges=[("A", "B"), ("B", "C")], layout="tree")
            scene.play([tree.animate.add_node("D", edges=[("C", "D")])])
        """
        ...
    def complex(
        self,
        x: Optional[Axis] = None,
        y: Optional[Axis] = None,
        *,
        width: Optional[float] = None,
        height: Optional[float] = None,
        grid: bool = True,
        axes: bool = True,
        ticks: bool = True,
        numbers: bool = True,
        labels: bool = True,
        x_axis: Optional[bool] = None,
        y_axis: Optional[bool] = None,
        x_grid: Optional[bool] = None,
        y_grid: Optional[bool] = None,
        x_ticks: Optional[bool] = None,
        y_ticks: Optional[bool] = None,
        x_numbers: Optional[bool] = None,
        y_numbers: Optional[bool] = None,
        x_labels: Optional[bool] = None,
        y_labels: Optional[bool] = None,
    ) -> ComplexSpace:
        """Create a configurable Cartesian complex plane.

        Visibility switches and per-axis precedence match ``cartesian_2d``;
        omitted axes retain the default ``Re`` and ``Im`` titles.
        """
        ...
    def readout(self, source: _ReactiveScalar | Callable[..., float], *, inputs: Sequence[Parameter | Variable | Computed | TimeInput] = (), label: Optional[str] = None, format: str = ".2f", prefix: str = "", suffix: str = "", unit: Optional[str] = None, font_size: Optional[float] = None, color: Optional[ColorLike] = None, invalid: str = "invalid", decimal_separator: str = ".", spacing: Optional[float] = None, reserve: Optional[float] = None, font: Optional[str] = None, weight: Optional[int] = None) -> Readout:
        """Create a native numeric display with equally spaced, baseline-aligned terms.

        The label, equality sign, number, and unit all use ``font_size``;
        omitting it selects the shared 0.48-unit reactive annotation size.
        ``color`` applies to the label, reactive value, and unit and remains in
        effect when the number changes or the timeline seeks. Without it, every
        term uses the theme's text color, or without a theme the body text
        color chosen for the scene background.
        ``font`` and ``weight`` (1 to 1000) set the family and weight of the
        number and of the plain-text label and unit, as in the dimensions;
        a ``$…$`` label keeps the math font. Without them the number uses the
        theme's math font. A weight out of range raises ``ValueError``.
        ``decimal_separator`` replaces the ``.`` between integer and fractional
        digits; ``","`` also turns ``,`` grouping into ``.`` (``1.234,50``).
        It must be one character that is not a digit, sign, space, ``e`` or
        ``%``; otherwise ``ValueError`` is raised.

        ``format`` is a Python format specification for a float, applied as
        ``format(value, format)``: fill and alignment, sign, ``z``, ``#``,
        ``0``, width, ``,`` or ``_`` grouping, precision and the types ``f``,
        ``F``, ``e``, ``E``, ``g``, ``G`` and ``%`` (``"05.2f"`` shows
        ``00.07``). Integer and string types such as ``d`` and malformed
        specifications raise ``ValueError``; use ``".0f"`` for whole numbers.

        ``spacing`` is the space between the label, ``=``, number and unit, in
        scene units; by default a thin space that grows with ``font_size``
        (0.1 at the default size). It is counted as type is set, from each
        term's advance rather than its ink, so the room a font leaves beside
        a glyph stays and the terms look evenly spaced. A ``prefix`` or ``suffix`` belongs to the
        number, so ``suffix=" m"`` keeps its space and ``suffix="%"`` none. A
        negative or non-finite spacing raises ``ValueError``.

        Inside a layout, the readout's cell is as wide as the widest text it
        will show: the values its parameters are set or animated to (a
        poll's ``percent`` reaches 100), and ``reserve``, a value for counts
        with no known maximum, such as ``votes`` (``reserve=999``). The number
        stays right-aligned in that room, so its neighbors do not move while
        it counts. A non-finite ``reserve`` raises ``ValueError``.
        """
        ...
    def variable(self, initial: float, *, label: str, format: str = ".2f", prefix: str = "", suffix: str = "", unit: Optional[str] = None, font_size: Optional[float] = None, color: Optional[ColorLike] = None, invalid: str = "invalid", decimal_separator: str = ".", spacing: Optional[float] = None, reserve: Optional[float] = None, font: Optional[str] = None, weight: Optional[int] = None) -> Variable:
        """Create an animatable scalar displayed as an aligned equation row.

        Every visible term uses ``font_size``, or 0.48 units when omitted.
        ``color`` applies to every visible term, including the changing value.
        ``decimal_separator``, ``spacing``, ``reserve``, ``font`` and
        ``weight`` work as in ``readout`` (for example ``","`` shows ``3,14``).
        """
        ...
    def number_line(
        self,
        axis: Axis,
        *,
        length: Optional[float] = None,
        axis_visible: bool = True,
        ticks: bool = True,
        numbers: bool = True,
        labels: bool = True,
    ) -> NumberLine:
        """Create a typed number line with independently visible components.

        ``numbers`` controls tick text and ``labels`` controls the title from
        ``Axis.label``. Disabled components remain addressable as empty layers.
        ``axis_visible`` avoids colliding with the existing ``axis`` argument.
        """
        ...
    def equalizer(
        self,
        values: Sequence[float | Parameter | Variable | Computed],
        *,
        shape: Literal["bar", "capsule", "dot", "line", "area"] | Callable[[Scene, int, int], Drawable] = "bar",
        layout: Literal["row", "mirror", "radial"] | Callable[[int, int], tuple[float, float, float]] = "row",
        center: tuple[float, float] = (0.0, 0.0),
        width: float = 8.0,
        height: float = 2.0,
        radius: float = 1.5,
        gap: float = 0.25,
        thickness: Optional[float] = None,
        min_length: float = 0.04,
        start_angle: float = 1.5707963267948966,
        fill: Optional[Paint | Sequence[Paint] | FalloffColor | Callable[[int, int], Paint]] = None,
        value_colors: Optional[Sequence[ColorLike]] = None,
        stretch: bool = True,
    ) -> Drawable:
        """Draw one element per value, each as long as its value from 0 to 1.

        ``values`` are signals such as ``Audio.spectrum()`` or
        ``Audio.waveform()``, or any Parameter, Computed or number; values
        outside 0-1 are clamped. Each element grows from ``min_length`` to
        ``height``. Every part can be chosen or replaced:

        - ``shape``: ``"bar"``, ``"capsule"`` (round ends), ``"dot"`` (at the
          tip), ``"line"`` (one curve through the tips) or ``"area"`` (that
          curve filled to the base), or ``shape(scene, index, count)``
          returning any drawable, which is centered on its slot, turned along
          it and stretched to its length (``stretch=False`` scales it whole,
          for icons that should keep their proportions).
        - ``layout``: ``"row"`` (``width`` wide, growing up from the bottom
          of a ``height`` box), ``"mirror"`` (growing both ways from a
          middle line) or ``"radial"`` (around a ``radius`` circle from
          ``start_angle``, clockwise, growing outward), or
          ``layout(index, count)`` returning ``(x, y, angle)``: where the
          element starts and the direction it grows in, in radians.
        - ``fill``: one paint, a list cycled over the elements, a
          ``Falloff`` ramp across the group, or ``fill(index, count)``.
          ``value_colors`` instead colors each element by its own value
          along those colors (signals of time only, such as audio).

        ``gap`` is the fraction of each slot left empty and ``thickness``
        overrides the element width. Returns a group whose members are the
        elements in order, ordinary drawables that take any style, effect
        or animation. The signals also drive shaders: pass them as
        ``PostProcess.shader`` uniforms. An empty ``values``, an unknown
        shape or layout, or invalid sizes raise ``ValueError``.

        Example:
            music = scene.media.audio("pista.mp3")
            bars = scene.viz.equalizer(music.spectrum(32), shape="capsule",
                                       fill=Falloff.index().gradient(BLUE, GOLD))
            ring = scene.viz.equalizer(music.spectrum(48), layout="radial", shape="dot")
        """
        ...
    def timeline(
        self,
        start: float,
        end: float,
        *,
        x_range: tuple[float, float] = (-6.5, 6.5),
        y: float = 0.0,
        breaks: Sequence[tuple[float, float]] = (),
        lane_height: float = 0.6,
        gap: float = 0.2,
        label_width: Optional[float] = None,
        color: Optional[ColorLike] = None,
    ) -> Timeline:
        """Draw an axis of dates from ``start`` to ``end`` whose events stack in lanes.

        The axis runs along ``y`` over ``x_range`` in the theme's
        foreground. ``breaks`` are scale breaks, ``(date, fraction)``: that
        date lies at that fraction of the axis, dates are spread linearly
        between breaks, and each break is drawn as a gap with two slanted
        bars. Dates are numbers, such as years.

        ``timeline.event(date, title, body)`` adds a dot, a stem and a
        label in the first lane of its side (``"above"``, ``"below"`` or
        ``"auto"``) where it does not touch the labels already there; lanes
        are ``lane_height`` apart and labels keep ``gap`` between them. A
        label grows to the right, or to the left when it would pass the end
        of the axis, and a plate of the background color behind it hides
        the stems that pass under it (``knockout=False`` leaves it out).
        ``label_width`` wraps titles and bodies at that width.
        ``timeline.reserve(start, end, side=...)`` keeps dates free for
        what is drawn apart, and ``timeline.x(date)`` gives the scene x of a
        date. Every part (``timeline.axis``, ``event.dot``, ``event.stem``,
        ``event.label``) is an ordinary drawable.

        An end not after the start, breaks that do not go forward, a date
        outside the timeline, an unknown side, a label whose side is
        reserved in every lane over it, or non-positive sizes raise
        ``ValueError``.

        Example:
            line = scene.viz.timeline(1980, 2026, breaks=[(2016, 0.55)])
            first = line.event(1985, "Masonry", "First tests", side="above")
            scene.play([line.axis.animate.create(), *[part.animate.fade_in() for part in first.parts]])
        """
        ...
    def array(
        self,
        values: Sequence[Any],
        *,
        cell_size: float = 0.9,
        gap: float = 0.12,
        indices: bool = False,
        format: Callable[[Any], str] | None = None,
    ) -> Array:
        """An array of cells, each a box and its value, to explain an algorithm.

        ``indices=True`` writes each slot's index under it, and
        ``array.pointer("i", 0)`` adds a named arrow below that
        ``i.animate.move_to(k)`` slides. ``array.animate.compare(i, j)``,
        ``swap(i, j)``, ``insert(index, value)`` and ``remove(index)`` return a
        ``Composition`` to play, alone or with other animations; a swap moves
        the two cells, so every cell keeps its identity, and ``item(k)``,
        ``cell(k)`` (the box) and ``label(k)`` follow the cells as the
        operations left them. ``format`` turns a value into its text
        (``str`` by default). The cells are 0.9 units square with 0.12 between
        them, in the theme's ``panel`` and ``rule`` colors. Place the array
        with ``place``/``move_to`` before its first operation and before
        adding pointers. A size that is not positive, or a negative gap,
        raises ``ValueError``.

        Example:
            arr = scene.viz.array([5, 2, 9, 1], indices=True).place(zone)
            i = arr.pointer("i", 0)
            scene.play([arr.animate.compare(0, 1)])
            scene.play([arr.animate.swap(0, 1), i.animate.move_to(1)])
            arr.cell(3).fill(scene.colors.success)
        """
        ...
    def stack(
        self,
        values: Sequence[Any] = (),
        *,
        cell_size: float = 0.9,
        gap: float = 0.08,
        format: Callable[[Any], str] | None = None,
    ) -> Stack:
        """A stack of cells, bottom first, that grows upward.

        ``stack.animate.push(value)`` drops a cell on top and ``pop()`` lifts
        the top one off, each a ``Composition``. Place it before the first
        push. Popping an empty stack raises ``IndexError``.

        Example:
            stack = scene.viz.stack(["a", "b"]).place(zone)
            scene.play([stack.animate.push("c")])
        """
        ...
    def queue(
        self,
        values: Sequence[Any] = (),
        *,
        cell_size: float = 0.9,
        gap: float = 0.12,
        format: Callable[[Any], str] | None = None,
    ) -> Queue:
        """A queue of cells, front on the left.

        ``queue.animate.enqueue(value)`` adds a cell at the back and
        ``dequeue()`` takes the front one out on the left while the rest move
        up, each a ``Composition``. Dequeuing an empty queue raises
        ``IndexError``.

        Example:
            queue = scene.viz.queue([1, 2]).place(zone)
            scene.play([queue.animate.dequeue()])
        """
        ...
    def linked_list(
        self,
        values: Sequence[Any],
        *,
        cell_size: float = 0.9,
        gap: float = 0.7,
        format: Callable[[Any], str] | None = None,
    ) -> LinkedList:
        """Nodes holding ``values``, each linked to the next by an arrow.

        ``nodes.animate.insert_after(index, value)`` makes room and links a
        new node after node ``index``; ``remove(index)`` unlinks one and
        closes the gap. Nodes keep their identity, and ``arrow(k)`` is the
        arrow out of node ``k``.

        Example:
            nodes = scene.viz.linked_list([3, 8]).place(zone)
            scene.play([nodes.animate.insert_after(0, 5)])
        """
        ...
    def matrix(
        self,
        data: Any,
        *,
        row_gap: float = 0.24,
        column_gap: float = 0.24,
        delimiter_gap: float = 0.12,
        delimiters: Literal["brackets", "parentheses", "braces", "bars", "double_bars", "none"] = "brackets",
        delimiter_size: float | None = None,
        delimiter_weight: int = 300,
        row_labels: Sequence[Any] | None = None,
        column_labels: Sequence[Any] | None = None,
        label_mode: Literal["math", "text"] = "math",
        cell_mode: Literal["math", "text"] = "math",
        entry_style: Any | None = None,
        label_style: Any | None = None,
        cell_factory: Callable[[Any, int, int], Drawable] | None = None,
        numeric_format: str = "g",
        fractions: Literal["stacked", "inline"] = "stacked",
    ) -> Matrix:
        """Create a selectable Layout-backed matrix.

        ``data`` must be a non-empty rectangular sequence or a SymPy matrix.
        Entries remain individual drawables; rows, columns, blocks and
        diagonals can therefore be animated independently.
        ``row_gap`` and ``column_gap`` control automatic tracks. Delimiters
        accept a size and CSS-like weight from 100 through 900; without a
        size they span the rows, following the size of ``entry_style`` and
        the gap between rows. Labels default to Typst math;
        ``cell_mode``/``label_mode`` may select plain text.
        ``cell_factory(value, row, column)`` can return a custom Drawable.
        Exact rationals are stacked fractions, or with ``fractions="inline"``
        written ``3/2`` on one line, as tall as the other entries. Invalid
        dimensions, labels, modes, weights, delimiters, fractions or
        factories raise ``ValueError``/``TypeError``. Returns
        :class:`gaanim.Matrix`.
        """
        ...

class BulletList(Drawable):
    """A bullet list from ``scene.slides.bullets``: one ``Drawable`` whose points stay addressable.

    Each point is a group of its bullet and its text, so it can be styled,
    animated or revealed on its own while the list moves, fades and is
    placed as a whole.
    """
    @property
    def items(self) -> tuple[Drawable, ...]:
        """One ``Drawable`` per point, each its bullet and its text, in order.

        Example:
            steps.items[1].fill(scene.colors.accent)
        """
        ...
    def build(
        self,
        *,
        dim: Optional[float] = None,
        duration: float = 0.4,
        names: Optional[Sequence[str]] = None,
        stop: bool = True,
    ) -> None:
        """Reveal the points one per presentation step, from the current cursor.

        Each point fades in over ``duration`` seconds, then ``scene.stop``
        pauses under its name: by default its text, cut to 40 characters, or
        the matching entry of ``names``. Points stay hidden until their step,
        even when the list is already on screen. With ``dim``, the previous
        point fades to that opacity as the next one appears, so the current
        one stands out; ``None`` leaves them as they are. ``stop=False``
        plays the steps one after another without pausing. A ``dim`` outside
        0..1, a non-positive ``duration``, or ``names`` of another length or
        with an empty name raise ``ValueError``.

        Example:
            steps = scene.slides.bullets(["Measure", "Model", "Verify"], width=6)
            steps.build(dim=0.35)
        """
        ...

class SlideTable(Drawable):
    """A table from ``scene.slides.table``: one ``Drawable`` whose header, rows and cells stay addressable.

    Rows and columns count from 0 over the data, without the header row;
    negative indices count from the end. A column is its index or its
    header text.
    """
    @property
    def shape(self) -> tuple[int, int]:
        """``(rows, columns)`` of the data, without the header row."""
        ...
    @property
    def header(self) -> Drawable:
        """The header row: a ``Drawable`` holding the header texts."""
        ...
    def header_cell(self, column: int | str) -> Drawable:
        """The header text of ``column``."""
        ...
    def row(self, index: int) -> Drawable:
        """Data row ``index``: a ``Drawable`` holding its cell texts.

        An index out of range raises ``IndexError``.

        Example:
            scene.play([table.row(0).animate.fill(scene.colors.accent)])
        """
        ...
    def cell(self, row: int, column: int | str) -> Drawable:
        """The text of data row ``row`` in ``column``.

        An index out of range raises ``IndexError`` and an unknown header
        ``KeyError``.

        Example:
            table.cell(1, "Load").fill(scene.colors.success)
        """
        ...
    def column(self, column: int | str) -> tuple[Drawable, ...]:
        """The cell texts of ``column``, top to bottom, header excluded."""
        ...
    def build(
        self,
        *,
        by: Literal["row", "column"] = "row",
        dim: Optional[float] = None,
        duration: float = 0.4,
        names: Optional[Sequence[str]] = None,
        stop: bool = True,
    ) -> None:
        """Reveal the data rows (or columns) one per presentation step, from the current cursor.

        The header, the background and the rules stay as they are; each row
        (or each column's cells) fades in over ``duration`` seconds, then
        ``scene.stop`` pauses under its name: by default the row's first
        cell (or the column's header), cut to 40 characters, or the matching
        entry of ``names``. Cells stay hidden until their step. ``dim``,
        ``stop`` and the errors are those of ``BulletList.build``; ``by``
        other than ``"row"`` or ``"column"`` raises ``ValueError``.

        Example:
            table = scene.slides.table(["Case", "Load"], [["A", "12 kN"], ["B", "18 kN"]])
            scene.play([table.animate.fade_in()])
            table.build(by="row", dim=0.5)
        """
        ...

class SlideKit:
    """Scene-owned editorial component and presentation-branding toolkit."""
    def brand(
        self,
        *,
        logo: Optional[str] = None,
        footer: Optional[str] = None,
        slide_numbers: bool = True,
        number_anchor: Optional[AnchorName | Anchor] = None,
        rule: bool = True,
        show_on_cover: bool = False,
        logo_scale: float = 1.0,
    ) -> None:
        """Configure the logo, rule, footer and slide number drawn in every segment.

        The logo (SVG or raster) is fitted to 0.6 scene units tall and then
        multiplied by ``logo_scale``; it sits in the top-right safe corner
        above the slide content. The slide number follows the footer at the
        bottom left; ``number_anchor`` puts it on its own at that point of the
        safe frame instead, such as ``Anchor.BOTTOM_RIGHT`` beside a progress
        bar along the bottom.

        Example:
            scene.slides.brand(logo="assets/logo.svg", footer="LAB · 2026")
        """
        ...
    def target(self, seconds: Optional[float]) -> None:
        """Plan how many seconds the whole talk should last, or none.

        Presenter View counts it down while presenting and colors the time
        left; ``scene.segment(..., target=)`` plans each slide. A length set
        in Presenter View or with ``gaanim --present --duration`` takes its
        place. Raises ``ValueError`` unless it is a positive number.

        Example:
            scene.slides.target(20 * 60)
        """
        ...
    def badge(
        self,
        text: str,
        *,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        padding: tuple[float, float] = (0.18, 0.10),
        radius: Optional[float] = None,
        font_size: Optional[float] = None,
        min_width: Optional[float] = None,
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
        font: Optional[str] = None,
        weight: Optional[int] = None,
        style: Optional[TextStyle] = None,
        markup: Optional[bool] = None,
    ) -> Drawable:
        """Create an auto-sized editorial badge at the scene origin.

        ``radius=None`` produces a pill. Semantic variants inherit Theme color
        tokens; explicit colors override them. Empty text or invalid finite
        geometry raises ``ValueError``. Position the returned group with
        ``.move_to(...)`` and animate it like any other ``Drawable``.

        The label uses the theme's ``label`` role. ``style`` overlays any
        ``TextStyle`` on it; ``font``, ``weight`` and ``font_size`` override
        that style, and a ``style`` color overrides the variant text color.
        ``markup=False`` keeps ``*`` and ``_`` literal, as in ``scene.text``.
        The panel is sized from the same text that is drawn. An invalid
        ``weight`` or unbalanced markup raises ``ValueError``.

        Example:
            tag = scene.slides.badge("READY", variant="success").move_to(-3, 1.8)
            code = scene.slides.badge("_vel_max", font="Cascadia Mono", weight=600, markup=False)
            scene.play(tag.animate.grow_from_center())
        """
        ...
    def chip(
        self,
        text: str,
        *,
        dot: bool = True,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        padding: tuple[float, float] = (0.14, 0.08),
        radius: Optional[float] = None,
        font_size: Optional[float] = None,
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
        font: Optional[str] = None,
        weight: Optional[int] = None,
        style: Optional[TextStyle] = None,
        markup: Optional[bool] = None,
    ) -> Drawable:
        """Create a compact auto-sized chip with an optional semantic dot.

        The result starts at the origin and is a normal animatable group.
        Unknown variants/appearances, empty text, or invalid geometry raise
        ``ValueError``. ``font``, ``weight``, ``style`` and ``markup`` style
        the label exactly as in :meth:`badge`.

        Example:
            chip = scene.slides.chip("Live", variant="danger", appearance="solid")
        """
        ...
    def card(
        self,
        title: str,
        body: Optional[str] = None,
        footer: Optional[str] = None,
        *,
        width: float = 4.2,
        min_height: float = 1.8,
        padding: tuple[float, float] = (0.28, 0.24),
        gap: float = 0.14,
        radius: float = 0.18,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create an auto-height card with title, body, and footer text slots.

        Text wraps inside ``width`` using semantic Theme roles. Empty supplied
        slots or invalid dimensions raise ``ValueError``.

        Example:
            card = scene.slides.card("Result", "The solver converged.", "12 ms")
        """
        ...
    def banner(
        self,
        title: str,
        subtitle: Optional[str] = None,
        *,
        position: Literal["top", "bottom"] = "top",
        width: Optional[float] = None,
        margin: float = 0.32,
        padding: tuple[float, float] = (0.28, 0.18),
        gap: float = 0.08,
        radius: float = 0.14,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create an auto-height banner anchored to a safe top or bottom edge.

        ``width=None`` fills the safe frame minus ``margin``. Empty text,
        invalid placement strings, and invalid dimensions raise ``ValueError``.

        Example:
            notice = scene.slides.banner("Simulation complete", position="bottom")
        """
        ...
    def lower_third(
        self,
        title: str,
        subtitle: Optional[str] = None,
        *,
        kicker: Optional[str] = None,
        side: Literal["left", "right"] = "left",
        width: float = 5.2,
        margin: float = 0.32,
        padding: tuple[float, float] = (0.28, 0.20),
        gap: float = 0.08,
        radius: float = 0.16,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create a lower-third anchored to a safe bottom corner.

        Kicker, title, and subtitle use Theme text roles. Invalid side names,
        empty supplied slots, or invalid dimensions raise ``ValueError``.

        Example:
            speaker = scene.slides.lower_third("Ada Lovelace", "Mathematician")
        """
        ...
    def stat_card(
        self,
        value: str,
        label: str,
        *,
        delta: Optional[str] = None,
        width: float = 2.8,
        min_height: float = 1.7,
        padding: tuple[float, float] = (0.24, 0.20),
        gap: float = 0.08,
        radius: float = 0.18,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create an auto-height metric card with value, label, and delta.

        The value and delta use the semantic variant tone. Empty fields or
        invalid dimensions raise ``ValueError``.

        Example:
            metric = scene.slides.stat_card("98%", "Accuracy", delta="+4.2%", variant="success")
        """
        ...
    def quote_card(
        self,
        quote: str,
        attribution: Optional[str] = None,
        *,
        width: float = 6.2,
        padding: tuple[float, float] = (0.32, 0.28),
        gap: float = 0.16,
        radius: float = 0.18,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create a wrapped quotation card with optional attribution.

        Empty supplied text or invalid dimensions raise ``ValueError``; the
        returned group supports all normal ``Drawable`` animations.

        Example:
            quote = scene.slides.quote_card("Simplicity is prerequisite for reliability.", "E. Dijkstra")
        """
        ...
    def section_header(
        self,
        title: str,
        *,
        kicker: Optional[str] = None,
        subtitle: Optional[str] = None,
        width: float = 7.2,
        align: Literal["left", "center", "right"] = "left",
        rule: bool = False,
        padding: tuple[float, float] = (0.24, 0.18),
        gap: float = 0.10,
        radius: float = 0.12,
        variant: Literal["neutral", "accent", "success", "warning", "danger"] = "neutral",
        appearance: Literal["soft", "solid", "outline"] = "soft",
        color: Optional[ColorLike] = None,
        background: Optional[ColorLike] = None,
        border: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create a section heading with optional kicker and subtitle.

        ``align`` controls all text slots. The horizontal accent rule is hidden
        by default and can be enabled with ``rule=True``. Unknown
        alignment/style strings, empty supplied slots, or invalid dimensions
        raise ``ValueError``.

        Example:
            heading = scene.slides.section_header("Method", kicker="02", align="left")
        """
        ...
    def callout(
        self,
        text: str,
        target: Drawable,
        *,
        offset: tuple[float, float] = (1.6, 0.96),
        width: float = 2.4,
        height: float = 0.72,
        background: Optional[ColorLike] = None,
        color: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create a note that follows ``target``: a rounded card with ``text``, joined to it by a line.

        The card sits ``offset`` from the target's center and keeps that offset
        while the target moves. It is ``width`` by ``height``, in the theme's
        panel and foreground colors unless ``background`` and ``color`` say
        otherwise. Empty text or non-positive sizes raise ``ValueError``.

        Example:
            note = scene.slides.callout("Peak load", beam, offset=(1.5, 1.0))
        """
        ...
    def title_card(
        self,
        title: str,
        subtitle: Optional[str] = None,
        *,
        width: float = 7.6,
        height: float = 3.2,
        panel: bool = False,
        background: Optional[ColorLike] = None,
        color: Optional[ColorLike] = None,
        accent: Optional[ColorLike] = None,
    ) -> Drawable:
        """Create a centered title with an accent rule under it and an optional subtitle.

        With ``panel=True`` it sits on a ``width`` by ``height`` rounded panel.
        Colors default to the theme's panel, foreground and accent. An empty
        title or subtitle, or non-positive sizes, raise ``ValueError``.

        Example:
            cover = scene.slides.title_card("Thermal analysis", "Final report", panel=True)
        """
        ...
    def bullets(
        self,
        items: Sequence[str],
        *,
        width: float = 7.2,
        gap: float = 0.68,
        bullet_radius: float = 0.08,
        bullet_color: Optional[ColorLike] = None,
        color: Optional[ColorLike] = None,
    ) -> BulletList:
        """Create a bullet list ``width`` wide, centered at the origin, one item every ``gap``.

        Bullets of ``bullet_radius`` take the theme accent and the text its
        foreground unless ``bullet_color`` and ``color`` say otherwise. Each
        item is left-aligned, starting just after its bullet, and wraps to
        the rest of ``width``. An empty list or non-positive sizes raise
        ``ValueError``. The list is one ``Drawable``; ``items`` gives each
        point and ``build`` reveals them one per presentation step.

        Example:
            steps = scene.slides.bullets(["Measure", "Model", "Verify"], width=6)
            steps.build(dim=0.35)
        """
        ...
    def table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        *,
        width: float = 7.6,
        row_height: float = 0.58,
        header_background: Optional[ColorLike] = None,
        rule_color: Optional[ColorLike] = None,
        color: Optional[ColorLike] = None,
    ) -> SlideTable:
        """Create a table centered at the origin: a header row over ``rows``, ``width`` wide.

        Columns share the width equally and rows are ``row_height`` tall.
        Every row needs one cell per header. Empty headers or cells, or
        non-positive sizes, raise ``ValueError``. The table is one
        ``Drawable``; ``row``, ``column`` and ``cell`` give its parts and
        ``build`` reveals the rows one per presentation step.

        Example:
            results = scene.slides.table(["Case", "Load"], [["A", "12 kN"], ["B", "18 kN"]])
            results.build(by="row")
        """
        ...

class Fx:
    """Scene-owned effects: whole-frame emphasis, particle emitters and effect presets."""
    def particles(
        self,
        emitter: Emitter | tuple[float, float] | Drawable | None = None,
        *,
        rate: float = 30.0,
        duration: Optional[float] = None,
        lifetime: float | tuple[float, float] | None = None,
        speed: float | tuple[float, float] | None = None,
        direction: float = 1.5707963267948966,
        spread: float = 6.283185307179586,
        gravity: tuple[float, float] = (0.0, 0.0),
        drag: float = 0.0,
        size: float | tuple[float, float] | None = None,
        size_end: float = 1.0,
        fade: float = 0.3,
        spin: float | tuple[float, float] | None = None,
        flutter: float = 0.0,
        shape: Literal["circle", "square", "rect", "triangle", "streak"] = "circle",
        color: ColorLike | Sequence[ColorLike] | Brush | None = None,
        seed: int = 0,
    ) -> Drawable:
        """Create a deterministic particle emitter and return it as a drawable.

        Particles leave ``emitter`` (an ``Emitter``, an ``(x, y)`` point or a
        drawable to follow; the origin by default) continuously, ``rate`` per
        second from the cursor, for ``duration`` seconds (``None`` never
        stops; ``rate=0`` emits only bursts), and in bursts from
        ``Drawable.burst`` and ``animate.burst``. Each particle is a closed-form
        function of the timeline time and of its index and ``seed``, so a seek
        shows exactly what playback shows, and a frame only evaluates the
        particles alive then.

        Ranges accept a number or a ``(low, high)`` pair; each particle draws
        inside them. ``lifetime`` (0.6 to 1.2 s by default) must be positive.
        ``speed`` (1 to 2 units/s) heads within ``spread`` radians around
        ``direction`` (up by default; ``spread`` defaults to a full turn).
        ``gravity`` accelerates every particle and ``drag`` slows it linearly
        (per second). ``size`` (0.03 to 0.06 units) is the diameter or side and
        scales to ``size * size_end`` by the end of each life; the last
        ``fade`` fraction of each life fades it out. ``spin`` is a rotation
        speed in radians per second (a single number spins either way up to
        it) and ``flutter`` sways particles sideways by that many units.
        ``shape`` is ``"circle"``, ``"square"``, ``"rect"`` (a 2:1 strip),
        ``"triangle"`` or ``"streak"`` (a spark stretched along its velocity).
        ``color`` is one color (white by default), a sequence of colors each
        particle picks from, or a gradient ``Brush`` each particle takes a
        color along. Opacity, fades and transforms of the returned drawable
        apply to all its particles.

        Invalid values, more than 16 colors, ``rate * lifetime`` above 100000
        or a drawable of another scene raise ``ValueError``; an unknown
        ``shape`` raises ``ValueError``.

        Example:
            sparks = scene.fx.particles(Emitter.circle(0.2).at(logo), rate=60, speed=(2, 4), gravity=(0, -3), drag=0.8, color=[GOLD, RED], seed=9)
        """
        ...
    def confetti(
        self,
        origin: Emitter | tuple[float, float] | Drawable | None = None,
        count: int = 120,
        *,
        seed: int = 0,
        colors: ColorLike | Sequence[ColorLike] | Brush | None = None,
        speed: float | tuple[float, float] | None = None,
        direction: float = 1.5707963267948966,
        spread: float = 0.9,
        gravity: tuple[float, float] = (0.0, -6.0),
        lifetime: float | tuple[float, float] | None = None,
        size: float | tuple[float, float] | None = None,
    ) -> Drawable:
        """Throw ``count`` pieces of confetti from ``origin`` at the cursor and return the emitter.

        A preset of ``particles``: paper strips (``shape="rect"``, 0.12 to 0.2
        units) leave upward within ``spread`` radians of ``direction`` at 6 to
        10 units/s, spin, sway and fall under ``gravity`` with drag for 2.6 to
        3.6 s, in a festive palette unless ``colors`` is given. ``count=0``
        throws nothing until ``burst``/``animate.burst``, which throw more of
        the same confetti. The same ``seed`` throws the same confetti.
        ``count`` above 100000 or invalid values raise ``ValueError``.

        Example:
            confetti = scene.fx.confetti(origin=(0, -4), count=120, seed=2)
        """
        ...
    def spotlight(self, target: Drawable | TextSelection | Sequence[Drawable | TextSelection], *, dim: float = 0.7, padding: Optional[Padding] = None, corner_radius: float = 0.1) -> Anim:
        """Dim everything outside ``target`` while an overlay with a hole around it fades in and out.

        The overlay is black and reaches ``dim`` opacity (in ``(0, 1]``) halfway
        through the animation, then fades back out: ``duration`` sets the
        whole cycle, and an easing such as ``Easing.SMOOTH`` keeps it dimmed at
        the end. The hole is a live frame around the target's bounds,
        ``padding`` away (0.2 by default) and rounded by ``corner_radius``; it
        follows the target if it moves. A text selection gets one hole per
        line it spans, around its glyphs only, which turns with a rotated
        text, as ``marker`` bands do. A sequence of targets cuts one hole
        around each, and holes that overlap merge: group the targets to light
        their joint box instead. The returned animation plays on the
        overlay. An empty sequence, a ``dim`` out of range or a target of
        another scene raises ``ValueError``.

        Example:
            scene.play([scene.fx.spotlight(card, dim=0.7).duration(1.5)])
        """
        ...

class Mechanics:
    """Scene-owned technical drawing and mechanism toolkit."""
    def dimension(self, x1: float, y1: float, x2: float, y2: float, offset: float) -> Drawable:
        """Create a static technical dimension offset perpendicularly by ``offset``.

        Uses 0.02-unit extension lines and the default ``double_arrow`` heads
        in scene units.

        Example:
            result = scene.mechanics.dimension(-3, 0, 3, 0, 0.6)
        """
        ...
    def bar_between(
        self,
        from_: Endpoint,
        to: Endpoint,
        *,
        width: float = 0.08,
    ) -> Drawable:
        """Create a round-capped reactive bar between two endpoints.

        ``width`` is measured in scene units and must be finite and positive.
        The returned drawable remains fully styleable.
        """
        ...
    def spring_between(
        self,
        from_: Endpoint,
        to: Endpoint,
        coils: int = 8,
        amplitude: float = 0.12,
        crossing: float = 0.0,
        start_straight: float = 0.12,
        end_straight: float = 0.12,
    ) -> Drawable:
        """Create a hidden reactive helical spring; reveal it in ``scene.play``.

        Endpoints may also be ``AnchorPoint`` references inside transformed
        groups. The native helix is regenerated every frame, preserving its
        radius while its pitch deforms with the distance.
        ``crossing`` ranges from 0 to 1: higher values make each turn fold
        back briefly, creating e-like visual crossings.
        ``start_straight`` and ``end_straight`` are non-negative scene-unit
        lengths of the straight segments at each endpoint; both default to 0.12.
        They are shortened proportionally when the endpoints are too close.
        Non-finite or negative straight lengths raise ``ValueError``.

        Example:
            spring = scene.spring_between((0, 0), drawable)
        """
        ...
    def dimension_between(
        self,
        from_: Endpoint,
        to: Endpoint,
        offset: float,
        *,
        label: Optional[str] = None,
        show_value: bool = False,
        value: Optional[_ReactiveScalar] = None,
        format: str = ".2f",
        unit: Optional[str] = None,
        scale: float = 1.0,
        label_gap: float = 0.10,
        label_orientation: Literal["upright", "aligned"] = "upright",
        font_size: Optional[float] = None,
        color: Optional[ColorLike] = None,
        line_width: float = 0.03,
        extension_style: Literal["solid", "dashed"] = "solid",
        dash_length: float = 0.12,
        gap_length: float = 0.08,
        side: Optional[Literal["left", "right", "above", "below"]] = None,
        font: Optional[str] = None,
        weight: Optional[int] = None,
        label_style: Optional[TextStyle] = None,
    ) -> Dimension:
        """Create a reactive technical dimension and optional annotation.

        The line follows fixed points, drawable origins, or anchored points.
        ``label`` remains symbolic; ``show_value`` adds the current XY distance
        multiplied by ``scale`` and formatted with ``format``/``unit``. Passing
        ``value`` (a number, ``Parameter``, ``Variable``, or ``Computed``)
        implies the numeric readout and takes precedence over both measured
        distance and ``scale`` while the dimension geometry keeps following its
        endpoints.
        ``label_orientation`` keeps text horizontal or aligned while avoiding
        upside-down labels. ``label_gap`` separates the line from the nearest
        edge of the annotation, so an upright label on a steep line moves out
        by its half width. ``color`` initializes the extension lines,
        solid triangular arrowheads and the complete annotation, including its
        reactive value. Math labels and reactive values share one 0.48-unit typographic baseline by default, including
        subscripted formulas. ``line_width`` controls the filled line geometry
        and sizes the arrowheads (six line widths long, capped for short spans);
        dashed extensions use ``dash_length`` and ``gap_length``.

        Without ``side``, the sign of ``offset`` picks the side relative to
        the ``from_`` → ``to`` direction (positive is to its left).
        ``side`` fixes it in scene terms instead, and ``offset`` becomes
        only the distance: the dimension stays on that side even when the
        endpoints swap or move past each other. When the line runs along the
        requested direction (``"above"`` on a vertical dimension), the
        offset is used as a positive distance.

        Like other annotations, the dimension is visible from its
        declaration; an entry animation such as ``fade_in`` or ``create``
        keeps it hidden until it starts.

        ``label_style`` overlays a ``TextStyle`` on the label, the value and
        the unit; ``font`` and ``weight`` override it, and ``font_size``
        overrides its size. Its color, when set, overrides ``color`` for the
        text only. Unset fields use the theme's body text. Invalid metrics,
        extension styles, orientation, side, or weight raise ``ValueError``.

        Example:
            width = scene.dimension_between(
                left, right, 0.45, label="$W_f$", show_value=True, unit="mm"
            )
            height = scene.mechanics.dimension_between(
                base, top, 0.45, side="right", show_value=True,
                font="Cascadia Mono", weight=600,
            )
        """
        ...
    def angle_between(
        self,
        vertex: Endpoint,
        from_: AngleRay,
        to: AngleRay,
        *,
        radius: float = 0.64,
        label: Optional[str] = None,
        show_value: bool = False,
        format: str = ".1f",
        unit: Literal["deg", "rad"] = "deg",
        sweep: Literal["minor", "major", "cw", "ccw"] = "minor",
        arrowheads: Literal["none", "start", "end", "both"] = "both",
        label_gap: float = 0.12,
        label_orientation: Literal["upright", "aligned"] = "upright",
        show_extensions: bool = True,
        font_size: Optional[float] = None,
        color: Optional[ColorLike] = None,
    ) -> AngleDimension:
        """Create a same-frame angular dimension from fixed directions or endpoints.

        ``color`` applies to the arc, arrows, label, reactive value, and unit.
        All annotation terms default to the shared 0.48-unit reactive size.
        Degenerate rays hide the geometry; invalid modes or metrics raise ``ValueError``.
        """
        ...
    def vector_between(self, from_: Endpoint, to: Endpoint, *, label: Optional[str] = None, show_value: bool = False, format: str = ".1f", unit: Optional[str] = None, scale: float = 1.0, label_gap: float = 0.14, font_size: Optional[float] = None, color: Optional[ColorLike] = None) -> ForceVector:
        """Create a reactive vector with accessible shaft, solid head, and readout parts.

        ``color`` applies to the vector and every readout term, including the
        reactive numeric value after updates and seeks. Labels, values, and
        units default to 0.48 scene units.
        """
        ...
    def force_at(self, origin: Endpoint, magnitude: _ReactiveScalar, *, direction: _ReactiveScalar = 0.0, visual_scale: float = 1.0, label: Optional[str] = None, show_value: bool = False, format: str = ".1f", unit: str = "N", label_gap: float = 0.14, font_size: Optional[float] = None, color: Optional[ColorLike] = None) -> ForceVector:
        """Create a reactive force from physical magnitude and direction in radians.

        ``visual_scale`` converts physical units into scene units and must be
        positive. The optional readout reports the physical magnitude, and
        ``color`` also applies to that changing number. Its complete annotation
        row defaults to 0.48 scene units.
        """
        ...
    def force_from_components(self, origin: Endpoint, fx: _ReactiveScalar, fy: _ReactiveScalar, *, visual_scale: float = 1.0, label: Optional[str] = None, show_value: bool = False, format: str = ".1f", unit: str = "N", label_gap: float = 0.14, font_size: Optional[float] = None, color: Optional[ColorLike] = None) -> ForceVector:
        """Create a reactive force from physical X/Y components relative to a moving origin.

        ``color`` applies to the force and the complete reactive readout, whose
        terms default to 0.48 scene units.
        """
        ...
    def support_at(self, point: Endpoint, *, kind: Literal["fixed", "pin", "roller", "simple", "guided", "prismatic", "cable", "spring"] = "pin", direction: Optional[Direction] = None, size: float = 0.48, ground_length: float = 0.70, color: Optional[ColorLike] = None) -> Support:
        """Create a theme-aware vector support following ``point``.

        Direction runs from the base toward the connection; sizes are scene units.
        """
        ...
    def fixed_support(self, point: Endpoint, *, direction: Optional[Direction] = None, size: float = 0.48, ground_length: float = 0.70, color: Optional[ColorLike] = None) -> Support:
        """Create a fixed or ceiling support with plate and consistent hatching."""
        ...
    def pin_support(self, point: Endpoint, *, direction: Optional[Direction] = None, size: float = 0.48, ground_length: float = 0.70, color: Optional[ColorLike] = None) -> Support:
        """Create a triangular pinned support with a circular joint."""
        ...
    def roller_support(self, point: Endpoint, *, direction: Optional[Direction] = None, size: float = 0.48, ground_length: float = 0.70, color: Optional[ColorLike] = None) -> Support:
        """Create a triangular support on two aligned rollers."""
        ...
    def guided_support(self, point: Endpoint, *, direction: Optional[Direction] = None, size: float = 0.48, ground_length: float = 0.70, color: Optional[ColorLike] = None) -> Support:
        """Create a guided carriage support aligned with ``direction``."""
        ...
    def joint_at(self, point: Endpoint, *, kind: Literal["revolute", "prismatic"] = "revolute", axis: Optional[Direction] = None, size: float = 0.36, color: Optional[ColorLike] = None) -> Drawable:
        """Create a standalone reactive revolute or prismatic joint symbol."""
        ...
    def gear(self, radius: float, teeth: int, *, bore_radius: float = 0.08, color: Optional[ColorLike] = None) -> Drawable:
        """Create an editorial gear silhouette; geometry is illustrative, not manufacturing involute."""
        ...
    def rack(self, length: float, teeth: int, *, color: Optional[ColorLike] = None) -> Drawable:
        """Create an editorial straight rack with evenly spaced teeth."""
        ...
    def cam_profile(self, samples: Sequence[tuple[float, float]], *, bore_radius: float = 0.08, color: Optional[ColorLike] = None) -> Drawable:
        """Create a closed radial cam from ``(angle_radians, radius)`` samples."""
        ...
    def contact_on_curve(self, curve: Drawable, tracker: _ReactiveScalar, *, tangent_length: float = 0.8, normal_length: float = 0.8) -> Drawable:
        """Group a reactive contact point, tangent, and normal on a sampled curve."""
        ...
    def moment_about(self, center: Endpoint, radius: float, *, direction: Literal["cw", "ccw"] = "ccw", label: Optional[str] = None, color: Optional[ColorLike] = None) -> Drawable:
        """Create a curved moment arrow that follows a reactive center."""
        ...
    def coordinate_frame_at(self, origin: Endpoint, x_direction: Direction, *, length: float = 0.70, labels: Optional[tuple[str, str]] = None, color: Optional[ColorLike] = None) -> Drawable:
        """Create a reactive orthogonal 2D coordinate frame at an endpoint."""
        ...

GOLD: Color
CORAL: Color
BLUE: Color
WHITE: Color
BLACK: Color
RED: Color
GREEN: Color
YELLOW: Color
ORANGE: Color
PURPLE: Color
PINK: Color
GRAY: Color
CYAN: Color
NAVY: Color
TEAL: Color

class AssetManager:
    """Scene-owned project asset resolution, preload, and reload controller."""
    def assets_dir(self, path: str) -> None:
        """Set the folder that resolves relative image, SVG, audio and model paths.

        A relative ``path`` is resolved against the process working
        directory, not the calling script; use ``load_project()`` or build the
        path from ``__file__`` for launch-independent scripts. A missing folder
        raises ValueError.

        Example:
            scene.assets.assets_dir(str(Path(__file__).parent / "assets"))
        """
        ...
    def preload(self, paths: Sequence[str]) -> None:
        """Validate local assets and cache raster, Lottie JSON and .lottie resources.

        dotLottie packages preload their default animation or state machine.
        Example:
            scene.preload(["assets/example.svg"])
        """
        ...
    def load_project(self, path: str | None = None) -> None:
        """Load a project manifest and set its asset directory.

        With no path, uses the nearest ``gaanim.toml``: in the folder of the
        calling Python file or, failing that, in its parent folders (as git
        finds ``.git``), so a module inside a project package loads the
        project's manifest. In a workspace, with no path, it loads the project
        of the script being run and the workspace's shared asset folders,
        when the nearest manifest is that project's or the workspace's, so a
        shared module that calls it does not point the scene at the
        workspace root.
        An explicit relative path is resolved against the process working
        directory. ``assets_dir`` is resolved relative to the selected
        manifest and defaults to ``"assets"`` when the manifest omits it, as in
        the CLI and editor. Raises RuntimeError if the manifest cannot be read
        and ValueError if ``assets_dir`` is not a quoted string or the folder
        does not exist.

        Example:
            scene.assets.load_project()
        """
        ...
    def reload_assets(self) -> None:
        """Clear raster, Lottie JSON and dotLottie package asset caches.

        Existing clips retain their resources; subsequent loads see disk changes.
        Example:
            scene.reload_assets()
        """
        ...

class Scene:
    @property
    def time(self) -> TimeInput:
        """Return absolute timeline seconds as an explicit reactive input.

        This is the same source as ``scene.viz.time``. Pass it to ``computed``
        or an absolute property setter; it follows exact seeks and export.
        """
        ...
    def random(self, seed: int = 0) -> Random:
        """Return a seeded random stream for placing and varying objects.

        The same seed always yields the same values on every platform, so
        scenes stay reproducible across previews and exports.

        Example:
            rng = scene.random(seed=42)
            dots = [scene.geometry.dot().move_to(rng.uniform(-6, 6), rng.uniform(-3, 3)) for _ in range(40)]
        """
        ...
    def noise(
        self,
        *,
        frequency: float = 1.0,
        amplitude: float = 1.0,
        octaves: int = 1,
        seed: int = 0,
        center: float = 0.0,
    ) -> Computed:
        """Return smooth seeded noise over timeline time as a reactive scalar.

        The value is ``center`` plus fractal simplex noise within
        ``[-amplitude, amplitude]``; ``frequency`` sets how fast it changes
        and ``octaves`` (1 to 8) adds finer detail. It is evaluated natively
        each frame without calling Python, and playback, seeks and export
        agree. Invalid values raise ``ValueError``.

        Example:
            drift = scene.noise(frequency=0.6, amplitude=0.3, octaves=3, seed=5)
            logo.rotate_to(computed(lambda v: 0.1 * v, inputs=[drift]))
        """
        ...
    def __init__(
        self,
        *,
        frame: tuple[float, float] = (16.0, 9.0),
        background: Optional[BackgroundLike] = None,
        margin: Optional[float] = None,
        theme: ThemeName | Theme | None = "technical",
        post: Optional[PostProcess | Sequence[PostProcess]] = None,
        design_resolution: float = 1080.0,
        up: Literal["y", "z"] = "y",
    ) -> None:
        """Create a resolution-independent scene in logical units.

        ``design_resolution`` is the frame height, in design pixels, that
        layout lengths such as ``"24px"`` refer to.

        ``up`` is the 3D world's vertical axis. With ``"z"``, as engineering
        and architecture models use, 3D coordinates are read with z up and
        the plan in x/y: ``state_3d``, ``state_orbit``, ``look_at``,
        ``bind_3d`` and ``camera_view_3d`` take z as their default up, an
        orbit's azimuth turns about z from the -y side (the front that faces
        the camera), cylinders, cones and tori stand along z and planes lie
        on the x/y floor, and the fixed key light and the sky light from
        above z. Coordinates are never converted: ``move_to_3d``,
        ``line_3d``, ``camera.project`` and the rest take them as written.
        The 2D camera and 2D content are unchanged. Another value raises
        ``ValueError``.

        ``frame`` is ``(16, 9)`` by default, centered at the origin. Geometry,
        margins, text sizes, strokes, and effects use the same logical unit;
        output pixels are selected by the editor or exporter. ``post`` applies
        a ``PostProcess``, or a sequence chained in order, to every segment
        that does not override it.

        Scenes use the ``"technical"`` theme by default: a neutral near-black
        background (``#121212``) with light text and axes and accent-filled
        shapes. ``theme`` accepts another built-in name or alias
        (``ThemeName``) or a ``Theme``. An explicit ``background`` always wins
        over the theme background, and explicit fills, strokes and text
        colors override theme values. ``theme=None`` opts out: a plain white
        canvas whose unstyled objects are white too, so set colors or a
        contrasting ``background``.
        Non-finite or non-positive frame dimensions, invalid WGSL, and unknown
        themes raise ``ValueError``. The former ``Scene(width, height)`` pixel
        API is not accepted.
        """
        ...
    @property
    def canvas(self) -> Canvas:
        """Read the canvas value from this Scene.

        Example:
            value = scene.canvas
        """
        ...
    @property
    def colors(self) -> ThemeColors:
        """The active theme's colors by role, as attributes: ``scene.colors.accent``.

        Example:
            dot = scene.geometry.circle(0.4).fill(scene.colors.accent)
        """
        ...
    @property
    def camera(self) -> Camera:
        """Read the camera value from this Scene.

        Example:
            value = scene.camera
        """
        ...
    def segment(
        self,
        name: str,
        transition: Optional[Transition] = None,
        *,
        notes: Optional[str] = None,
        template: Optional[Callable[..., Box]] = None,
        background: Optional[BackgroundLike] = None,
        post: Optional[PostProcess | Sequence[PostProcess] | Literal[False]] = None,
        target: Optional[float] = None,
        step_rate: Optional[float] = None,
        camera: Literal["keep", "reset"] = "keep",
        skip: bool = False,
    ) -> Segment:
        """Create and activate a named structural segment.

        ``background`` accepts the same color, brush, or shader background as
        ``Scene`` and only applies while this segment is active. When omitted,
        the segment uses the scene background. ``post`` replaces the scene
        post-process while this segment is active (a sequence chains passes, an
        empty one disables it); ``False`` draws the segment without
        post-processing and ``None`` inherits ``scene.canvas.post``. Any other
        value raises ``TypeError``. ``target`` is how many seconds you plan to
        spend on the segment when presenting: Presenter View compares the time
        spent on it with the plan. ``notes`` are the speaker notes Presenter
        View shows; a line ``[stop]`` or ``[stop name]`` in them marks where
        you advance. The narration script's ``## name`` section, when it has
        one, replaces them (see ``narration_script``). ``step_rate`` plays the
        segment in stepped time, like stop-motion: every frame shows the world
        at the last of ``step_rate`` steps a second, counted from the
        segment's start and again from each of its stops, so a stop and the
        segment's end show their finished frame. Animations, updaters, the
        camera, video, particles and the time of shader backgrounds and
        post-processing all step; audio and the playhead keep running
        smoothly. See ``Drawable.step_rate`` to step one drawable.
        ``camera="reset"`` starts the segment from the scene's 2D view: every
        camera constraint lets go and the camera resets at once, after a
        stop at that instant, while the segment before keeps its camera as a
        transition shows it leave. ``skip=True`` makes a backup segment, such
        as an appendix or an answer to an expected question: a presentation's
        steps and playback pass over it, and only a link
        (``Drawable.link_to``) visits it; previews, videos and PDF decks keep
        it in its place. Empty or duplicate names, a transition on
        the first segment, a target that is not a positive number of
        seconds, a step rate that is not a positive number, a ``camera``
        other than ``"keep"`` or ``"reset"``, and a narration script that
        cannot be read raise ``ValueError``.

        Example:
            result = scene.segment("example", background="#0f172a")
            collage = scene.segment("collage", step_rate=12)
            summary = scene.segment("summary", Transition.cross_fade(0.4), camera="reset")
            backup = scene.segment("Trial details", skip=True)
        """
        ...
    def link(self, from_: Segment, to: Segment, transition: Transition) -> None:
        """Schedule link on the scene timeline.

        Example:
            scene.link(intro, details, Transition.cut())
        """
        ...
    def reuse(self, object: Drawable, *others: Drawable) -> None:
        """Adopt drawables into the active segment at the current timeline cursor.

        At a segment boundary, a drawable visible in the preceding segment stays
        fixed while the automatic transition runs, then becomes content of the
        active segment. Calling this after ``play()`` or ``wait()`` takes effect
        at that instant. Reusing a persistent drawable keeps it persistent while
        registering it as active segment content.

        Raises:
            ValueError: If any drawable belongs to another ``Scene``.
        """
        ...
    def layer(self, depth: float) -> ParallaxLayer:
        """Create an empty 2.5D parallax layer at ``depth``.

        Depth is measured in units of the scene plane's distance from the
        camera: members added with ``ParallaxLayer.add`` move by
        ``1 / depth`` of the 2D camera's pan and zoom by ``zoom ** (1 / depth)``,
        while rotation applies to every layer alike. ``depth=1`` behaves
        like the rest of the scene, ``depth=3`` drifts at a third of the
        camera speed, ``depth=0.6`` sweeps past faster, and ``math.inf``
        never pans or zooms, like ``Drawable.hud`` except for rotation.
        Shake, follow and bindings move layers too; a member made a HUD with
        ``Drawable.hud`` still stays on screen. Farther layers draw
        behind nearer ones: the layer's ``z_index`` defaults to
        ``round(-100 * ln(depth))`` within ±900, and its members add their
        own. Under a perspective camera layers stay put, since real depth
        already gives parallax. A depth that is not positive raises
        ``ValueError``.

        Example:
            far = scene.layer(depth=3.0).add(mountains)
            near = scene.layer(depth=0.6).add(trees)
            scene.play([scene.camera.animate.pan_to(6, 0).duration(3)])
        """
        ...
    def drive_from_samples(
        self,
        times: Sequence[float],
        values: Sequence[float],
        property: Literal["x", "y", "z", "rotation", "scale", "opacity"] = "x",
        *,
        targets: Sequence[tuple[Drawable, float]],
        interpolation: Literal["linear", "step"] = "linear",
        offset: float = 0.0,
        absolute: bool = False,
    ) -> None:
        """Drive several drawables along one sampled series, each at its own scale.

        Each ``(drawable, scale)`` in ``targets`` is driven as
        ``drawable.drive_from_samples(times, values, property, scale=scale,
        offset=offset, absolute=absolute)`` would drive it, but the series is
        checked and kept once and shared by every target: the floors of a
        building moving with one mode shape, each by its own factor, without
        copying a long series per floor. Empty ``targets``, the ``"signal"``
        property, a non-finite scale or an invalid series raise
        ``ValueError``.

        Example:
            scene.drive_from_samples(times, drift, "x", targets=[(model.part(f"floor_{i}"), phi[i]) for i in range(8)])
        """
        ...
    def z_layers(self, *names: str, default: Optional[str] = None) -> None:
        """Name the scene's draw layers, from the back to the front.

        ``Drawable.z_layer`` puts a drawable in one of them: it then draws
        above every drawable of the layers behind it, whatever their
        ``z_index``, which only orders drawables within a layer. Drawables
        without a layer draw in ``default``, the first layer when omitted, so
        an overlay can sit above any ``z_index`` the rest of the scene uses.
        A scene names its layers once (naming the same ones again is
        allowed); no names, an empty or repeated name, a ``default`` that is
        not one of them, or different layers raise ``ValueError``.

        Example:
            scene.z_layers("background", "content", "overlay", default="content")
            cursor = scene.geometry.dot(0.1).z_layer("overlay")
        """
        ...
    def persist(self, object: Drawable, *others: Drawable) -> None:
        """Keep drawables global, visible, and animatable across future segments.

        Persistence begins at the current cursor and is not retroactive. Global
        drawables are excluded from automatic ``cross_fade``, ``slide``, and
        other segment transitions. With equal ``z_index``, a persistent drawable
        draws above segment content, during transitions and outside them; a
        lower ``z_index`` keeps it below (a persistent grid with
        ``z_index(-1)``), except during a shader transition, which composites
        it above the blend. An invisible drawable remains invisible until an
        explicit entry animation changes its opacity.

        A drawable that was not on screen before the current segment and is
        persisted at its start enters with that segment: its incoming
        transition reveals it like the rest of the segment, and it becomes
        global when the transition ends. To keep it out of that transition,
        create and persist it before ``scene.segment(...)``.

        Raises:
            ValueError: If any drawable belongs to another ``Scene``.
        """
        ...
    def release(self, object: Drawable, *others: Drawable) -> None:
        """End persistence and attach drawables to the active segment.

        When called at the beginning of a segment, a persistent drawable stays
        fixed during its incoming transition and becomes local when that
        transition finishes. ``release`` never hides or removes the drawable;
        its next segment transition treats it as ordinary outgoing content.

        Raises:
            ValueError: If any drawable belongs to another ``Scene``.
        """
        ...
    def wait(self, seconds: float) -> None:
        """Schedule wait on the scene timeline.

        Example:
            scene.wait(1.0)
        """
        ...
    def thumbnail(self, time: Optional[float] = None) -> None:
        """Choose the frame a ``.gaanim`` file shows as its cover image.

        ``time`` is an instant of the timeline in seconds; ``None`` takes the
        cursor, so calling it right after building the key shot marks that
        shot. Without it the cover is the frame shown at the first
        ``scene.stop()``, or the fullest frame of the first segment. File
        managers show the cover once ``gaanim register`` has associated the
        files. A negative or non-finite ``time`` raises ``ValueError``.

        Example:
            scene.play(diagram.animate.create())
            scene.thumbnail()
        """
        ...
    def tempo(self, bpm: float, offset: float = 0.0, *, beats_per_bar: int = 4) -> None:
        """Set a musical tempo for cutting on the beat.

        Beat 0 is at ``offset`` seconds of the timeline (where the music's
        first beat falls). ``beats`` converts beats to seconds and
        ``wait_until(beat=...)`` moves the cursor to a beat; the editor draws
        a line at every bar on the seek bar. A non-positive ``bpm``, a negative
        ``offset`` or ``beats_per_bar`` below 1 raises ``ValueError``.

        Example:
            scene.tempo(128, offset=0.12)
            scene.play(logo.animate.grow_from_center().duration(scene.beats(2)))
            scene.wait_until(bar=2)
        """
        ...
    def beats(self, n: float) -> float:
        """Seconds that ``n`` beats last at the tempo set with ``tempo``.

        Raises ``ValueError`` without a tempo.
        """
        ...
    def wait_until(
        self,
        *,
        beat: Optional[float] = None,
        bar: Optional[float] = None,
        seconds: Optional[float] = None,
    ) -> None:
        """Move the cursor to a beat or the start of a bar of the tempo, or to an instant.

        Give exactly one of ``beat`` (0 is the tempo's ``offset``), ``bar``
        (``bar=2`` is beat ``2 * beats_per_bar``) or ``seconds``, an instant
        of the whole timeline as ``scene.cursor`` counts it. A beat or an
        instant already behind the cursor raises ``ValueError`` saying how
        much too long the shot before it is, instead of silently drifting.
        ``beat`` and ``bar`` also raise without a tempo.

        Example:
            scene.wait_until(seconds=jam_start)
            scene.play(caption.animate.fade_in())
        """
        ...
    def stop(
        self,
        name: Optional[str] = None,
        *,
        loop: Optional[Playable | Sequence[Playable]] = None,
        until: Optional[Condition] = None,
    ) -> None:
        """Pause interactive playback at the current timeline position.

        At a segment boundary, the completed outgoing segment remains visible
        until playback advances; no trailing ``wait`` is required. A stop
        written while the segment's entry transition still runs waits for it
        to end, advancing the cursor, so a presentation never rests on a slide
        halfway in. Export ignores stops and renders the timeline
        continuously. After a recorded ``live_take`` starts, a stop instead
        waits for as long as the speaker paused there while recording.

        ``loop`` adds an ambient animation, accepted like ``scene.play``: it
        is played right after the stop, advancing the cursor by its length,
        and while a presentation rests on the stop it repeats instead of
        freezing, so a continuous motion keeps going as the speaker talks.
        The next step leaves the loop and plays on from its end; going back
        skips it. Export and ``gaanim --diff`` play it once. Make the loop end
        where it starts for a seamless repeat. Raises ``ValueError`` for an
        empty loop.

        ``until`` makes the stop advance by itself: while presenting, once
        the audience meets the condition, a presentation that reached the
        stop going forward moves on as if the speaker pressed next. Going
        back to it does not, and previews and exports treat it as an
        ordinary stop. Presenter View shows how far the audience is. It
        works the same when a ``.gaanim`` bundle is presented.

        Example:
            scene.stop("dos-placas", loop=sequence(
                arrow.animate.shift_by(0.6, 0).duration(0.75),
                arrow.animate.shift_by(-0.6, 0).duration(0.75),
            ))
            scene.stop(until=quiz.answered(share=0.8) | quiz.time_up())
        """
        ...
    def rehearsal(
        self,
        players: int | Sequence[str] = 12,
        *,
        seed: int = 0,
        arrive: Optional[float] = None,
        skill: float | Sequence[float] = 0.6,
        speed: float = 0.5,
    ) -> None:
        """Describe the made-up audience that plays the scene outside a live
        presentation, so previews, exports and snapshots show a real session.

        Every poll, quiz, leaderboard, audience and live zone reads it the
        way it reads a presentation: players join, answers arrive, quiz
        clocks run down and scores climb, all from one crowd, so the numbers
        agree everywhere. It plays at the scene's own pace: players join
        between ``scene.audience()`` and the room's first stop (or over
        ``arrive`` seconds), and each poll's answers arrive between its
        opening and the stop where a presentation would wait for them.

        ``players`` is how many (named Ana, Beto, Caro…) or their nicknames,
        in joining order. ``skill`` is how often they answer a quiz right
        and ``speed`` how early they answer (both 0 to 1); each player is a
        little better or faster than the next. In a game with teams
        (``scene.teams``), ``skill`` may give one value per team, to rehearse
        an uneven battle. ``seed`` picks another crowd:
        other join times, answers and characters. The same arguments always
        play the same session. Without a call, 12 players with these
        defaults rehearse. Tune single questions with ``rehearse=`` on
        ``poll`` and ``quiz``.

        Raises ``ValueError`` for no players or more than 200, an empty or
        repeated nickname, a ``skill`` or ``speed`` outside 0–1, or a negative
        ``arrive``, and ``TypeError`` for ``players`` that is neither.

        Example:
            scene.rehearsal(24, seed=3, skill=0.7)
        """
        ...
    def poll(
        self,
        question: str,
        options: Sequence[str],
        *,
        multiple: bool = False,
        image: Optional[str | os.PathLike[str]] = None,
        rehearse: Optional[Sequence[float]] = None,
    ) -> Poll:
        """Open an audience poll at the cursor and return its data.

        The poll draws nothing: it gives the scene what it needs to present
        the question its own way (see ``Poll``). While a presentation
        (``gaanim --present``, from the script or a ``.gaanim`` bundle) is
        between here and ``poll.close()``, or the end of this segment, the
        relay takes votes for it and the poll's values follow them. Phones
        join once per presentation: the session code is fixed for the
        project, so the QR code is ordinary scene content.

        Outside a live presentation the scene's rehearsal
        (``scene.rehearsal``) votes, leaning some random way; ``rehearse``
        gives one weight per answer to lean it (``[1, 3]`` makes the second
        three times as popular). ``multiple=True`` lets each phone choose
        several answers: ``votes`` count every choice, and ``total`` and
        ``share`` count the phones that answered. ``image`` is a picture
        (relative to the script) phones show above the question, scaled to
        1024 pixels; show it in the scene with ``scene.media.image``. The
        relay comes from
        ``GAANIM_POLL_RELAY``, the project's ``[polls] relay`` or
        ``gaanim relay use``; without one a ``UserWarning`` says so and the QR
        code leads nowhere. ``question`` and each answer are trimmed.

        Raises ``ValueError`` for an empty question or answer, a repeated
        answer, fewer than 2 or more than 6 answers, or ``rehearse`` weights
        that are not one per answer, are negative or are all zero.

        Example:
            poll = scene.poll("¿Qué crece más rápido?", ["x²", "2ˣ"], rehearse=[1, 2])
            qr = poll.qr(3.0).move_to(-4, 0)
            bar = poll.bar(1, length=6).fill(GOLD).move_to(2, 0)
            scene.stop()
        """
        ...
    def quiz(
        self,
        question: str,
        options: Sequence[str],
        correct: int,
        *,
        time: int = 20,
        points: int = 1000,
        image: Optional[str | os.PathLike[str]] = None,
        rehearse: Optional[float | Sequence[float]] = None,
    ) -> Poll:
        """Open a quiz at the cursor, as in Kahoot, and return its data.

        A quiz is a poll with a ``correct`` answer (0 for the first). Phones
        join the game with a nickname, have ``time`` seconds by the relay's
        clock to answer once, and a correct answer earns
        ``points × (1 − elapsed / time / 2)``: all of them at once, half at
        the last moment. Call ``reveal()`` where the answer should show on the
        phones; ``remaining()`` counts the seconds down, and
        ``scene.leaderboard`` gives the players' standings. It takes answers in
        the same window as a poll and presents like one.

        ``correct`` may be a list: the quiz is multiple choice, and an answer
        is right (and earns points) only when it chose every right answer and
        no other. ``image`` works as in ``poll``.

        The rehearsal answers it by the players' skill; ``rehearse`` sets the
        share that gets this question right (``0.3`` for a hard one), or one
        weight per answer like ``poll``.

        Raises ``ValueError`` like ``poll``, and for a ``correct`` answer the
        quiz does not have, ``time`` outside 5–300 seconds, ``points``
        outside 100–10000 or a ``rehearse`` share outside 0–1.

        Example:
            quiz = scene.quiz("¿Derivada de x²?", ["x", "2x", "x²/2"], correct=1,
                              time=20, rehearse=0.4)
            clock = scene.viz.readout(quiz.remaining(), format=".0f")
            scene.wait(20)
            quiz.reveal()
            scene.stop()
        """
        ...
    def question(self, question: Question) -> Poll:
        """Open a question loaded with ``gaanim.load_questions``: a quiz when
        it has right answers, else a poll, with its time, points, picture
        and rehearsal.

        Example:
            from gaanim import load_questions

            for q in load_questions("preguntas.md"):
                scene.segment(q.text)
                quiz = scene.question(q)
                scene.text(q.text, size=0.6).move_to(0, 3)
                scene.stop()
        """
        ...
    def teams(
        self,
        names: Sequence[str],
        *,
        choose: bool = False,
        colors: Optional[Sequence[str]] = None,
    ) -> Teams:
        """Play the game in teams, and return their data.

        Each player joins one of ``names``: the relay deals each new player
        to the smallest team, or with ``choose`` the phone asks which one to
        join. Phones show their team in its color (``colors``, ``#rrggbb``
        per team; pink, blue, orange, green, purple and teal by default) and
        tell the winning team at the end. A player's points count for the
        team; ``Teams`` gives each team's score, players and average, and
        live zones tell each player's team to their behavior, so the scene
        designs the battle. The rehearsal deals its players the same way.

        Raises ``ValueError`` for fewer than 2 or more than 6 teams, an empty,
        long (over 20 characters) or repeated name, colors that are not one
        ``#rrggbb`` per team, or a second, different set of teams.

        Example:
            teams = scene.teams(["Rojo", "Azul"], colors=["#ff4f8b", "#2fb8ff"])
            for team, x in [(0, -4), (1, 4)]:
                scene.text(teams.names[team], size=0.6).move_to(x, 3)
                scene.viz.readout(teams.score(team), format=".0f").move_to(x, 2)
        """
        ...
    def roster(self, ask: str, *, required: bool = True) -> None:
        """Ask each player for one more thing when joining, such as a
        student code or a full name, besides the nickname.

        Phones show a field labeled ``ask`` on the join form; with
        ``required`` (the default) a player cannot join without it. The
        answer never reaches the screen: it appears only in the results a
        presentation saves (``resultados/`` in the project's output folder)
        and in ``gaanim relay results``, so a teacher can match nicknames to
        students. Players who joined before keep playing; they give it the
        next time they join.

        Raises ``ValueError`` for an empty label or one over 40 characters,
        or a second, different ``ask`` in the same scene.

        Example:
            scene.roster("Código de alumno")
        """
        ...
    def leaderboard(self) -> Leaderboard:
        """The game's leaderboard: the players of the scene's quizzes, as data.

        Draws nothing: ``name``, ``points``, ``players`` and ``bar`` give the
        pieces to lay out a list, a podium or anything else. Outside a live
        presentation it ranks the rehearsal's players by the points their
        made-up answers earned.

        Example:
            board = scene.leaderboard()
            for rank in range(3):
                y = 1 - rank
                board.name(rank, size=0.5).move_to(-3, y)
                scene.viz.readout(board.points(rank), format=".0f").move_to(3, y)
        """
        ...
    def live_zone(
        self,
        audience: Audience,
        behavior: Callable[[Player], Pose],
        *,
        bounds: tuple[float, float, float, float] = (-8.0, -4.5, 8.0, 4.5),
        size: float = 1.2,
        squash: float = 0.04,
        max_stretch: float = 1.4,
        lean: float = 0.05,
        max_lean: float = 0.35,
        follow: float = 1.0,
        look: float = 0.4,
        names: bool = False,
        name_size: float = 0.24,
        name_color: str = "#ffffff",
        name_gap: float = 0.08,
        name_weight: Optional[int] = 700,
        state: Optional[Mapping[str, float]] = None,
        update: Optional[Callable[[Player], State]] = None,
    ) -> LiveZone:
        """A live zone at the cursor, running until ``zone.close()`` or the
        end of the segment: while presenting, each player of ``audience``
        arrives in it as their character, and ``behavior(p)`` poses it
        every frame.

        ``behavior`` is a plain Python function of the player that returns
        ``gaanim.live.pose(...)``. It may use ``math``, ``if``, conditional
        expressions, ``for ... in range(N)``, module constants and helper
        functions; it is compiled now, so the ``.gaanim`` runs it without
        Python. ``p`` has ``t``, ``time``, ``joined``, ``index``,
        ``count``, ``rank``, ``score``, ``leader``, ``previous_rank``,
        ``rank_since``, ``previous_score``, ``score_since``, the team fields
        ``team``, ``team_index``, ``team_count``, ``team_score`` and
        ``team_rank`` (see ``scene.teams``; without teams everyone is in team
        0) and ``random(k)``; see ``gaanim.live``.

        ``bounds`` is (x0, y0, x1, y1): characters are clipped to it. They
        are ``size`` units tall at scale 1.

        The engine also deforms characters from how their poses move,
        measured by evaluating the behavior just before and after each
        frame: they stretch along their velocity by ``1 + squash * speed``
        (keeping their area, up to ``max_stretch``) and lean into
        horizontal motion by ``lean * speed`` radians (up to ``max_lean``).
        Hanging extras (bunny ears, hats, sprouts) swing behind the motion
        like a spring, ``follow`` times as much as the catalog tunes it,
        and the eyes look toward the motion by ``look`` per unit of speed.
        Pass 0 to turn any off; ``pose(sx=, sy=, lean=, look_x=, look_y=)``
        sets your own.

        ``state`` keeps numbers per player from one moment to the next (up to
        8, e.g. ``{"lives": 3, "energy": 0.0}``, where each starts), and
        ``update(p)`` computes the next ones every ``gaanim.live.STEP``
        (1/60 s): it returns ``gaanim.live.state(lives=...)``, and the
        numbers it leaves out keep their value. The behavior and the update
        read them as ``p.state.lives``. The zone steps them from its
        opening, so previews, seeks and exports replay them exactly. Give
        both or neither.

        ``names=True`` draws each player's nickname ``name_gap`` below
        their feet, ``name_size`` tall in ``name_color``, whenever their
        pose has ``show_name`` (the default); the glyphs travel with the
        zone, so a ``.gaanim`` draws names without fonts. Previews and exports replay
        the scene's rehearsal: its players arrive as they join the room, or
        as the zone opens, and rank by their made-up scores. Raises
        ``gaanim.live.BehaviorError`` (a ``ValueError``) pointing at the
        line the compiler does not support, and ``ValueError`` for empty
        bounds, a non-positive size, an unknown expression, ``state``
        without ``update`` (or the other way around), more than 8 kept
        numbers or names that are not Python names.

        Example:
            from gaanim.live import pose

            def stand_in_line(p):
                return pose(-6 + p.index * 1.2, -3, express="happy")

            zone = scene.live_zone(audience, stand_in_line)
        """
        ...
    def character(
        self,
        avatar: Optional[Sequence[int]] = None,
        *,
        name: str = "",
        size: float = 2.0,
    ) -> Character:
        """A character like the ones phones make, at the origin, ``size``
        units tall (hats and ears included).

        ``avatar`` is [body, color, eyes, mouth, extra]; without one it is
        read from ``name``, the nickname that also sets how it blinks. It
        breathes and blinks along the timeline, so seeks and exports are
        exact. Raises ``ValueError`` for a part out of range or a
        non-positive size.

        Example:
            hero = scene.character([1, 0, 4, 2, 1], name="Ana").move_to(-3, 0)
            scene.wait(1)
            hero.express("happy")
        """
        ...
    def audience(self) -> Audience:
        """The game's audience: the players in the order they joined, as data.

        Draws nothing: ``name``, ``count``, ``joined`` and ``age`` give the
        pieces to fill a lobby, an arena or anything else. A scene that uses
        it asks each phone for a nickname as soon as the page opens, so the
        room fills before the first question. Outside a live presentation
        the rehearsal's players join here, one after another, until the
        room's first stop.

        Example:
            audience = scene.audience()
            for slot in range(12):
                x, y = (slot % 6 - 2.5) * 2, 1 - slot // 6 * 1.5
                audience.name(slot, size=0.4).move_to(x, y)
        """
        ...
    def voiceover(
        self,
        key: str,
        *,
        text: Optional[str] = None,
        volume: float = 1.0,
    ) -> Voiceover:
        """Start a voiceover block at the cursor, timed by a narration take.

        The take is ``narration/<key>.wav`` (or ``.flac``, ``.mp3``, ``.m4a``,
        ``.aac``, ``.ogg``, ``.opus``) inside the asset directory, or beside
        the script when no asset directory is set. The editor's recorder
        writes it. A recorded take plays from the cursor and sets the block's
        length; until then the length is estimated from the block's text at
        about 150 words per minute, so the scene can be edited before
        recording. The text is ``text``, else the ``## <key>`` section of the
        narration script (``narration/script.md``, loaded automatically, or
        the file given to ``narration_script``), else the active segment's
        ``notes``; it is shown as the teleprompter while recording. With a
        script loaded, a key without a section warns. Leaving the ``with``
        block waits for the rest of the take, and ``render()`` extends the
        timeline so no take is cut off.

        Raises:
            ValueError: If ``key`` is not a plain file name (letters, digits,
                ``-``, ``_``, ``.``), is already used by this scene, the
                volume is negative, or the take cannot be read.

        Example:
            with scene.voiceover("intro", text="Hoy vemos la derivada") as vo:
                scene.play(title.animate.write())
                vo.wait_until("derivada")
                scene.play(curve.animate.create())
        """
        ...
    def narration_script(self, path: str) -> None:
        """Read the talk's script and voiceover texts from a Markdown file.

        Each ``## name`` heading holds the speaker notes of the segment of
        that name (ignoring case), which replace its ``notes=``, or the text
        of ``voiceover("name")``. A line ``[stop]`` or ``[stop name]`` marks
        where you advance: Presenter View's prompter and the live take's
        teleprompter cut the notes there, and voiceovers do not read it. A
        ``# Title`` ends a section, ``###`` headings are notes that are not
        read, and HTML comments are ignored. A relative path resolves in the
        asset directory (or beside the script without one). Without this
        call, ``narration/script.md`` is loaded automatically when it exists.
        Call it before the voiceovers that use it; segments read it wherever
        it is called. Saving the file reloads the scene in the editor.

        Raises:
            ValueError: If the file cannot be read, or a ``##`` heading is
                empty or appears twice.

        Example:
            scene.narration_script("guion.md")
            with scene.voiceover("intro") as vo:
                vo.wait_until("derivada")
        """
        ...
    def live_take(self, key: str = "live", *, volume: float = 1.0) -> None:
        """Start the scene's live take at the cursor.

        Record it from the editor's narration panel by presenting the scene
        and talking over it: playback pauses at every later ``stop()`` until
        you advance. With ``narration/<key>.*`` recorded, the take plays from
        here and each later ``stop()`` becomes a wait as long as the pause
        you made there, so the timeline plays straight through in sync with
        your voice. Without a take, stops stay interactive.

        Raises:
            ValueError: If the scene already has a live take, ``key`` is not
                a plain file name or is used by a voiceover, or the take
                cannot be read.

        Example:
            scene.live_take("clase")
            scene.play([title.animate.write()])
            scene.stop()
        """
        ...
    @property
    def cursor(self) -> float:
        """Current authoring cursor in absolute timeline seconds.

        Example:
            scene.play([title.animate.write()])
            reveal_time = scene.cursor
        """
        ...
    @property
    def stops(self) -> list[SceneStop]:
        """Stops authored so far, in timeline order, with absolute times.

        Read it at the end of the script, before ``render()``, to capture a
        snapshot at every pause. ``gaanim --diff --example <SCRIPT>
        --capture-stops`` does the same without script changes.

        Example:
            if "GAANIM_SNAPSHOTS" in os.environ:
                scene.snapshots(os.environ["GAANIM_SNAPSHOTS"], [s.time for s in scene.stops])
        """
        ...
    def marker(self, name: str) -> None:
        """Name the current cursor on the global timeline.

        A marker is metadata only: it neither pauses playback nor moves the
        cursor. The editor draws it on the seek bar (click it to jump there)
        and ``gaanim export --from <name> --to <name>`` accepts it in place
        of seconds. Names are trimmed and unique per scene; an empty name, a
        duplicate or a name that parses as a number raises ``ValueError``.

        Example:
            scene.play(intro)
            scene.marker("climax")
        """
        ...
    @property
    def markers(self) -> list[SceneMarker]:
        """Markers authored so far, in timeline order, with absolute times."""
        ...
    def play(
        self,
        items: Playable | Sequence[Playable],
        *,
        duration: Optional[float] = None,
        easing: Optional[Easing] = None,
        advance: bool = True,
    ) -> None:
        """Atomically schedule a leaf, implicit parallel batch, or composition tree.

        ``duration`` and ``easing`` are defaults overridden by explicit ``Anim``
        or nested group configuration. Reused, foreign, duplicate, or temporally
        overlapping channel writes raise ``ValueError`` without partial changes.

        The cursor moves to the end of the batch. With ``advance=False`` (or
        ``launch``) it stays where it was: the animations start and keep
        running while later waits, plays, cuts and segments are scheduled over
        them, e.g. a rotation that spans several cuts. Animating the same
        channel of the same object before a launched animation ends raises
        ``ValueError``. The video ends at the cursor, so a launched animation
        still running there is cut; ``gaanim check`` warns about it. Objects
        of a segment still leave the screen at its end unless ``persist``
        keeps them.
        """
        ...
    def launch(
        self,
        items: Playable | Sequence[Playable],
        *,
        duration: Optional[float] = None,
        easing: Optional[Easing] = None,
    ) -> None:
        """``play(items, advance=False)``: start at the cursor without moving it.

        Example:
            scene.launch(mandala.animate.rotate_by(math.tau).duration(8.0))
            for shape in shapes:
                scene.play(shape.animate.fade_in().duration(1.0))
        """
        ...
    def fade_out_all(self, seconds: float) -> None:
        """Configure or query the scene with fade out all.

        Example:
            scene.fade_out_all(1.0)
        """
        ...
    def render(self) -> None:
        """Render the scene output.

        Example:
            scene.render()
        """
        ...
    def snapshots(self, directory: str, times: Sequence[float]) -> int:
        """Ask the attached Gaanim diff host to capture exact timeline seeks.

        ``directory`` must be the path supplied in ``GAANIM_SNAPSHOTS`` by
        ``gaanim --diff``. Returns the number of captured frames and raises
        ``RuntimeError`` when no snapshot host is attached or the path differs.
        """
        ...
    # Reactive geometry helpers
    @property
    def geometry(self) -> Geometry:
        """Return the scene-owned geometry capability."""
        ...

    @property
    def text(self) -> Typography:
        """Return the scene-owned text capability."""
        ...

    @property
    def layout(self) -> LayoutBuilder:
        """Return the scene-owned layout capability."""
        ...

    @property
    def sections(self) -> SceneSections:
        """Return section navigation: ``agenda`` and ``progress_rail``."""
        ...

    @property
    def media(self) -> MediaLibrary:
        """Return the scene-owned media capability."""
        ...

    @property
    def ui(self) -> UI:
        """Return the scene-owned interface capability: ``pointer``."""
        ...

    @property
    def viz(self) -> Visualization:
        """Return the scene-owned viz capability."""
        ...

    @property
    def slides(self) -> SlideKit:
        """Return the scene-owned slides capability."""
        ...

    @property
    def mechanics(self) -> Mechanics:
        """Return the scene-owned mechanics capability."""
        ...

    @property
    def fx(self) -> Fx:
        """Return the scene-owned screen effects, such as ``fx.spotlight``."""
        ...

    @property
    def assets(self) -> AssetManager:
        """Return the scene-owned assets capability."""
        ...
