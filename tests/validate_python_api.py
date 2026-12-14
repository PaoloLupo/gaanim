"""Check that the shipped Python stub matches the embedded PyO3 surface."""

from __future__ import annotations

import ast
import importlib
import inspect
import math
from pathlib import Path
import sys
import typing


ROOT = Path(__file__).resolve().parents[1]
STUB = ROOT / "crates" / "gaanim_python" / "gaanim" / "gaanim_core.pyi"
TEXT_API_CLASSES = {
    "TextAnchor",
    "TextStyle",
    "TextFlow",
    "TextSelection",
    "TextQuery",
    "Text",
}
EDITORIAL_SCENE_MEMBERS = {
    "badge",
    "chip",
    "card",
    "banner",
    "lower_third",
    "stat_card",
    "quote_card",
    "section_header",
}
REMOVED_TEXT_SCENE_MEMBERS = {
    "title",
    "subtitle",
    "paragraph",
    "transform_equation",
    "copy_equation_terms",
    "expand_equation",
    "replace_term",
    "step_equation",
    "transform_matching_tex",
    "transform_matching_text",
    "focus_equation",
    "brace_label",
    "annotate_tag",
}
REMOVED_TEXT_DRAWABLE_MEMBERS = {
    "color_by",
    "select",
    "tag",
    "indicate_tag",
    "cancel_term",
    "reveal_fragment",
    "write_by_term",
}


def declared_members(node: ast.ClassDef) -> set[str]:
    members = {
        child.name
        for child in node.body
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    members.update(
        child.target.id
        for child in node.body
        if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name)
    )
    return members


def is_type_alias(node: ast.AnnAssign) -> bool:
    """Return whether an annotated assignment declares a type alias."""
    annotation = node.annotation
    return (
        isinstance(annotation, ast.Name) and annotation.id == "TypeAlias"
    ) or (
        isinstance(annotation, ast.Attribute) and annotation.attr == "TypeAlias"
    )


def documented_text_api_failures(tree: ast.Module) -> list[str]:
    """Require useful docs and runnable examples for the new text callables."""
    failures: list[str] = []
    for node in tree.body:
        callables: list[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]] = []
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name in {"part", "parts"}
        ):
            callables.append((node.name, node))
        elif isinstance(node, ast.ClassDef) and node.name in TEXT_API_CLASSES:
            for child in node.body:
                if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if child.name.startswith("_") and child.name != "__init__":
                    continue
                if any(
                    isinstance(decorator, ast.Name) and decorator.id in {"property", "overload"}
                    for decorator in child.decorator_list
                ):
                    continue
                callables.append((f"{node.name}.{child.name}", child))
        elif isinstance(node, ast.ClassDef) and node.name == "Typography":
            callables.extend(
                (f"Typography.{child.name}", child)
                for child in node.body
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
                and child.name in {"__call__", "equation"}
            )

        for name, callable_node in callables:
            doc = ast.get_docstring(callable_node, clean=False)
            if not doc:
                failures.append(f"{name} is missing a docstring")
            elif "Example:" not in doc:
                failures.append(f"{name} is missing an Example: block")
    return failures


def documented_editorial_api_failures(tree: ast.Module) -> list[str]:
    """Require user-facing stub docs and examples for every editorial factory."""
    failures: list[str] = []
    slide_kit = next(
        (node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "SlideKit"),
        None,
    )
    if slide_kit is None:
        return ["SlideKit is missing from the Python stub"]
    methods = {
        child.name: child
        for child in slide_kit.body
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for name in EDITORIAL_SCENE_MEMBERS:
        method = methods.get(name)
        if method is None:
            failures.append(f"SlideKit.{name} is missing from the stub")
            continue
        doc = ast.get_docstring(method, clean=False)
        if not doc:
            failures.append(f"SlideKit.{name} is missing a docstring")
        elif "Example:" not in doc:
            failures.append(f"SlideKit.{name} is missing an Example: block")
    return failures


def validate_stub_type_aliases(module: object, tree: ast.Module) -> list[str]:
    """Every public stub alias exists at runtime with the stub's own value.

    ``from gaanim.gaanim_core import Paint`` type-checks against the stub, so
    it must also work when a script runs, and mean the same thing.
    """
    failures: list[str] = []
    namespace = {**vars(typing), **vars(module)}
    for node in tree.body:
        if not (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and is_type_alias(node)
            and not node.target.id.startswith("_")
        ):
            continue
        name = node.target.id
        runtime = getattr(module, name, None)
        if runtime is None:
            failures.append(f"gaanim_core.{name} is a stub alias missing at runtime")
            continue
        expected = eval(compile(ast.Expression(node.value), str(STUB), "eval"), namespace)
        if runtime != expected:
            failures.append(f"gaanim_core.{name} is {runtime!r} at runtime, not the stub's {expected!r}")
    package = importlib.import_module("gaanim")
    for name in ("ColorLike", "ColorMapLike", "Paint", "BackgroundLike"):
        if getattr(package, name, None) is not getattr(module, name, None) or name not in package.__all__:
            failures.append(f"gaanim.{name} is not exported at runtime")
    return failures


def validate_runtime_type_aliases(module: object) -> list[str]:
    """Public aliases documented for annotations must resolve at runtime."""
    failures: list[str] = []
    package = importlib.import_module("gaanim")
    playable = getattr(package, "Playable", None)
    if playable is None or "Playable" not in package.__all__:
        return ["gaanim.Playable is not exported at runtime"]
    scene = module.Scene(frame=(16, 9))
    anim = scene.geometry.dot(0.1).animate.fade_in()
    if not isinstance(anim, playable) or not isinstance(module.parallel(anim), playable):
        failures.append("gaanim.Playable does not match Anim and Composition")
    if isinstance(1.0, playable):
        failures.append("gaanim.Playable accepted a non-playable value")
    for name in ("NavigationState", "SectionLike", "SectionTarget", "SegmentCamera"):
        if getattr(package, name, None) is None or name not in package.__all__:
            failures.append(f"gaanim.{name} is not exported at runtime")
    if typing.get_args(getattr(package, "NavigationState", None)) != ("done", "current", "upcoming"):
        failures.append("gaanim.NavigationState does not list done, current and upcoming")
    if typing.get_args(getattr(package, "SegmentCamera", None)) != ("keep", "reset"):
        failures.append("gaanim.SegmentCamera does not list keep and reset")
    axonometric = getattr(package, "Axonometric", None)
    if axonometric is not module.Axonometric or "Axonometric" not in package.__all__:
        failures.append("gaanim.Axonometric is not exported at runtime")
    elif not isinstance(scene.geometry.axonometric("isometric"), axonometric):
        failures.append("scene.geometry.axonometric() did not return gaanim.Axonometric")
    return failures


def validate_timeline_cursor_contract(module: object) -> list[str]:
    """Expose the authoring cursor and absolute stop times to scripts."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    if scene.cursor != 0.0 or scene.stops != []:
        failures.append("a new Scene must start at cursor 0 without stops")
    scene.wait(1.5)
    scene.stop("reveal")
    scene.segment("details")
    scene.wait(0.5)
    scene.stop()
    stops = scene.stops
    if abs(scene.cursor - 2.0) > 1e-9:
        failures.append("Scene.cursor did not follow waits across segments")
    if [(stop.name, stop.time, stop.segment) for stop in stops] != [
        ("reveal", 1.5, stops[0].segment if stops else None),
        (None, 2.0, "details"),
    ] or not all(isinstance(stop, module.SceneStop) for stop in stops):
        failures.append("Scene.stops did not report named/anonymous stops in absolute time")
    return failures


def validate_timeline_labels_contract(module: object) -> list[str]:
    """TM-05: composition labels, relative insert positions and scene markers."""
    failures: list[str] = []
    if not callable(getattr(module, "label", None)):
        return ["label"]
    scene = module.Scene(frame=(16, 9))
    geometry = scene.geometry
    title = geometry.dot(4).animate.fade_in().duration(0.8)
    subtitle = geometry.dot(4).animate.fade_in().duration(0.4)
    plan = (
        module.sequence(title, module.label("hit"), subtitle, gap=0.1)
        .insert(geometry.dot(4).animate.fade_in().duration(1.0), at="hit+0.15")
        .insert(geometry.dot(4).animate.fade_in().duration(0.5), at="<")
        .insert(geometry.dot(4).animate.fade_in().duration(0.2), at="-=0.3")
        .insert(geometry.dot(4).animate.fade_in().duration(0.2), at=0.25)
    )
    schedule = plan.schedule()
    labels = schedule.labels
    starts = [round(entry.start, 6) for entry in schedule.entries]
    if not isinstance(labels, dict) or list(labels) != ["hit"] or abs(labels["hit"] - 0.9) > 1e-9:
        failures.append("Schedule.labels did not resolve the sequence label")
    if starts != [0.0, 0.9, 1.05, 1.05, 1.75, 0.25]:
        failures.append(f"Composition.insert positions resolved to {starts}")
    for position in ("", "<x", "+0.2", "-1", "+=abc"):
        try:
            plan.insert(geometry.dot(4).animate.fade_in(), at=position)
        except ValueError:
            continue
        failures.append(f"Composition.insert accepted malformed position {position!r}")
    unknown = plan.insert(geometry.dot(4).animate.fade_in(), at="missing")
    try:
        unknown.schedule()
    except ValueError as error:
        if "missing" not in str(error) or "hit" not in str(error):
            failures.append("unknown label errors must name the label and list defined labels")
    else:
        failures.append("Composition.schedule accepted an unknown label")
    try:
        module.label("")
    except ValueError:
        pass
    else:
        failures.append("label('') was accepted")
    scene.play(plan)

    if scene.markers != []:
        failures.append("a Scene must start without markers")
    scene.marker("climax")
    scene.wait(0.5)
    scene.marker("end")
    markers = scene.markers
    expected_climax = round(plan.schedule().span, 6)
    if [(marker.name, round(marker.time, 6)) for marker in markers] != [
        ("climax", expected_climax),
        ("end", round(expected_climax + 0.5, 6)),
    ] or not all(isinstance(marker, module.SceneMarker) for marker in markers):
        failures.append("Scene.markers did not report named markers in absolute time")
    for bad in ("climax", "", "2.5"):
        try:
            scene.marker(bad)
        except ValueError:
            continue
        failures.append(f"Scene.marker accepted {bad!r}")
    return failures


def validate_theme_typography_contract(module: object) -> list[str]:
    """Theme font directories and the theme-wide markup default."""
    failures: list[str] = []
    if module.Theme().text_markup is not True:
        failures.append("Theme().text_markup must default to True")
    literal = module.Theme(text_markup=False)
    if module.Theme(literal).text_markup is not False:
        failures.append("a derived Theme did not keep text_markup")
    scene = module.Scene(frame=(16, 9), theme=literal)
    # Unbalanced markers are only valid when markup is off.
    scene.text("tb:dist_comp *x")
    scene.text("_a").bounds()
    scene.slides.badge("_vel_max")
    try:
        scene.text("*x", markup=True)
    except ValueError:
        pass
    else:
        failures.append("an explicit markup=True did not override the theme")
    try:
        module.Theme(font_dir="this/font/dir/does/not/exist")
    except OSError:
        pass
    else:
        failures.append("Theme(font_dir=...) accepted a missing directory")
    import warnings

    mono = str(ROOT / "crates/gaanim_text/assets/fonts/JetBrainsMono-Variable.ttf")
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        module.Theme(font_files={"MyAlias": mono})
        module.Theme(font_files={"jetbrains mono": mono})
    messages = [str(warning.message) for warning in caught]
    if len(messages) != 1 or "'JetBrains Mono'" not in messages[0].replace('"', "'"):
        failures.append(
            "Theme(font_files=...) did not name the file's own family once for a key "
            f"that is not it: {messages}"
        )
    return failures


def stub_theme_names(tree: ast.Module) -> list[str]:
    """Names listed by the stub's ``ThemeName`` literal."""
    for node in tree.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "ThemeName"
            and isinstance(node.value, ast.Subscript)
        ):
            elements = node.value.slice
            items = elements.elts if isinstance(elements, ast.Tuple) else [elements]
            return [item.value for item in items if isinstance(item, ast.Constant)]
    return []


def stub_theme_color_roles(tree: ast.Module) -> list[str]:
    """Roles the stub's ``ThemeColors`` class lists as ``Color`` properties."""
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "ThemeColors":
            return [
                item.name
                for item in node.body
                if isinstance(item, ast.FunctionDef)
                and any(isinstance(d, ast.Name) and d.id == "property" for d in item.decorator_list)
                and isinstance(item.returns, ast.Name)
                and item.returns.id == "Color"
            ]
    return []


def validate_theme_colors_contract(module: object, tree: ast.Module) -> list[str]:
    """``scene.colors`` reads the active theme's roles as attributes and by subscript."""
    failures: list[str] = []
    rgba = lambda color: (color.r, color.g, color.b, color.a)  # noqa: E731
    roles = stub_theme_color_roles(tree)
    if not roles:
        return ["the stub does not declare ThemeColors role properties"]
    scene = module.Scene(frame=(16, 9))
    colors = scene.colors
    if not isinstance(colors, module.ThemeColors):
        failures.append("scene.colors is not a ThemeColors")
    for role in roles:
        if rgba(getattr(colors, role)) != rgba(scene.canvas.color(role)):
            failures.append(f"scene.colors.{role} differs from canvas.color({role!r})")
        if rgba(colors[role]) != rgba(scene.canvas.color(role)):
            failures.append(f"scene.colors[{role!r}] differs from canvas.color({role!r})")
    if sorted(colors) != sorted(roles) or len(colors) != len(roles):
        failures.append(f"the default theme's roles {sorted(colors)} differ from the stub's {sorted(roles)}")
    if "accent" not in colors or "brand" in colors:
        failures.append("`in` does not list the theme's roles")
    try:
        colors["brand"]
    except KeyError:
        pass
    else:
        failures.append("scene.colors resolved an unknown role")
    if colors.palette.colors(3) != scene.canvas.palette().colors(3):
        failures.append("scene.colors.palette differs from canvas.palette()")
    before = rgba(colors.background)
    scene.canvas.set_theme("paper")
    if rgba(colors.background) == before or rgba(colors.background) != rgba(scene.canvas.color("background")):
        failures.append("scene.colors did not follow set_theme")
    branded = module.Scene(frame=(16, 9), theme=module.Theme(colors={"brand": "#123456"}))
    if "brand" not in branded.colors or rgba(branded.colors["brand"]) != (0x12, 0x34, 0x56, 0xFF):
        failures.append("scene.colors did not read a role the theme adds")
    plain = module.Scene(theme=None)
    if "accent" in plain.colors or len(plain.colors) != 0:
        failures.append("a scene without a theme lists color roles")
    for read in (lambda: plain.colors.accent, lambda: plain.colors["accent"]):
        try:
            read()
        except ValueError:
            pass
        else:
            failures.append("scene.colors resolved a role without a theme")
    return failures


def validate_default_theme_contract(module: object, tree: ast.Module) -> list[str]:
    """New scenes use the technical theme; explicit choices and None still win."""
    failures: list[str] = []
    names = stub_theme_names(tree)
    if not names:
        return ["the stub does not declare the ThemeName literal"]
    missing = sorted(set(module.Theme.schemes()) - set(names))
    if missing:
        failures.append(f"ThemeName is missing built-in themes: {missing}")
    for name in names:
        try:
            module.Theme(name)
            module.Scene(theme=name)
        except ValueError:
            failures.append(f"ThemeName lists {name!r}, which the runtime rejects")
    scene = module.Scene(frame=(16, 9))
    if scene.canvas.theme != "technical":
        failures.append(f"Scene() theme is {scene.canvas.theme!r}, expected 'technical'")
    if scene.canvas.validate_theme():
        failures.append("the default theme reports readability warnings")
    scene.canvas.color("accent")
    if module.Scene(background="#ff0000").canvas.theme != "technical":
        failures.append("an explicit background removed the default theme")
    plain = module.Scene(theme=None)
    if plain.canvas.theme is not None:
        failures.append("Scene(theme=None) kept a theme")
    try:
        plain.canvas.color("accent")
    except ValueError:
        pass
    else:
        failures.append("canvas.color resolved a role without a theme")
    scene.canvas.set_theme(None)
    if scene.canvas.theme is not None:
        failures.append("set_theme(None) did not remove the theme")
    scene.canvas.set_theme("paper")
    if scene.canvas.theme != "paper":
        failures.append("set_theme('paper') did not replace the theme")
    return failures


def validate_stub_attribute_writability(module: object, tree: ast.Module) -> list[str]:
    """Stub attributes declared writable must accept assignment at runtime.

    ``name: T`` in a class body promises a settable attribute; read-only
    runtime getters must be declared with ``@property`` instead. Also checks
    that the RGBA channel getters stay declared and return 8-bit integers.
    """
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    instances = {"Canvas": scene.canvas, "Color": module.Color(1, 2, 3, 4)}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef) or node.name not in instances:
            continue
        instance = instances[node.name]
        for child in node.body:
            if not (isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name)):
                continue
            name = child.target.id
            try:
                setattr(instance, name, getattr(instance, name))
            except AttributeError:
                failures.append(f"{node.name}.{name} is read-only; declare it as a @property")
            except (TypeError, ValueError):
                pass
    color_members = next(
        (declared_members(node) for node in tree.body
         if isinstance(node, ast.ClassDef) and node.name == "Color"),
        set(),
    )
    color = instances["Color"]
    for channel, expected in zip("rgba", (1, 2, 3, 4)):
        if channel not in color_members:
            failures.append(f"Color.{channel} is missing from the stub")
        if getattr(color, channel, None) != expected:
            failures.append(f"Color.{channel} did not return {expected}")
    return failures


def validate_data_structures_contract(module: object) -> list[str]:
    """Arrays, stacks, queues and linked lists keep their cells' identity."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    arr = scene.viz.array([5, 2, 9], indices=True)
    if type(arr).__name__ != "Array":
        failures.append("scene.viz.array must return an Array")
    first, second = arr.item(0), arr.item(1)
    pointer = arr.pointer("i", 0)
    scene.play([arr.animate.compare(0, 1)])
    scene.play([arr.animate.swap(0, 1), pointer.animate.move_to(1)])
    if arr.values != [2, 5, 9] or arr.item(0) is not second or arr.item(1) is not first:
        failures.append(f"swap must exchange values and cells: {arr.values!r}")
    if pointer.index != 1:
        failures.append(f"a moved pointer must report its index: {pointer.index}")
    scene.play([arr.animate.insert(1, 7)])
    scene.play([arr.animate.remove(-1)])
    if arr.values != [2, 7, 5] or len(arr) != 3:
        failures.append(f"insert and remove must update the values: {arr.values!r}")
    for call, error_type in (
        (lambda: arr.item(3), IndexError),
        (lambda: arr.animate.swap(1, 1), ValueError),
        (lambda: arr.pointer("  "), ValueError),
        (lambda: scene.viz.array([1], cell_size=0), ValueError),
        (lambda: scene.viz.stack().animate.pop(), IndexError),
        (lambda: scene.viz.queue().animate.dequeue(), IndexError),
    ):
        try:
            call()
            failures.append(f"expected {error_type.__name__}")
        except error_type:
            pass
    stack = scene.viz.stack(["a"])
    scene.play([stack.animate.push("b")])
    scene.play([stack.animate.pop()])
    queue = scene.viz.queue([1, 2])
    scene.play([queue.animate.enqueue(3)])
    scene.play([queue.animate.dequeue()])
    nodes = scene.viz.linked_list([3, 8])
    scene.play([nodes.animate.insert_after(0, 5)])
    if stack.values != ["a"] or queue.values != [2, 3] or nodes.values != [3, 5, 8]:
        failures.append(f"stack, queue and list values: {stack.values!r} {queue.values!r} {nodes.values!r}")
    if not isinstance(nodes.arrow(1), module.Drawable):
        failures.append("LinkedList.arrow must give the arrow between nodes")
    return failures


def validate_constructions_contract(module: object) -> list[str]:
    """Ruler-and-compass constructions return reactive points, lines and circles."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    G = scene.geometry
    A, B, C = (G.dot(0.1).move_to(x, y) for x, y in ((-2, -1), (2, -1), (0, 2)))
    lines = [
        G.line_through(A, B), G.perpendicular((A, B), through=C), G.parallel((A, B), through=C),
        G.perpendicular_bisector(A, B), G.angle_bisector(B, A, C),
    ]
    if not all(isinstance(line, module.ConstructedLine) and isinstance(line, module.Drawable) for line in lines):
        failures.append("constructed lines must be ConstructedLine drawables")
    circle = G.circle_through(A, B, C)
    if not isinstance(circle, module.ConstructedCircle):
        failures.append("circle_through must return a ConstructedCircle")
    points = [
        G.intersect(lines[0], lines[1]), G.intersect(lines[0], circle, which=1), G.intersect(circle, G.circle_around(A, 1.5)),
        G.circumcenter(A, B, C), G.incenter(A, B, C), G.centroid(A, B, C), G.foot(C, (A, B)), circle.center,
    ]
    if not all(isinstance(point, module.PointRef) for point in points):
        failures.append("constructed points must be PointRef")
    t1, t2 = G.tangents(circle, from_=(5, 0))
    if not isinstance(t1, module.ConstructedLine) or not isinstance(G.marker(points[3]), module.Drawable):
        failures.append("tangents and marker must return drawables")
    for call, error_type in (
        (lambda: G.intersect(lines[0], lines[1], which=2), ValueError),
        (lambda: G.intersect((0.0, 1.0), lines[1]), TypeError),
        (lambda: G.tangents(lines[0], from_=A), TypeError),
        (lambda: G.circle_around(A, -1.0), ValueError),
        (lambda: G.marker(A, radius=0), ValueError),
    ):
        try:
            call()
            failures.append(f"expected {error_type.__name__}")
        except error_type:
            pass
    return failures


def validate_links_contract(module: object) -> list[str]:
    """Drawables link to segments or addresses, and backup segments exist."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    scene.segment("Results")
    card = scene.slides.card("Details")
    backup = scene.segment("Backup", skip=True)
    if card.link_to(backup) is not card:
        failures.append("Drawable.link_to must return the same drawable")
    for target in ("https://doi.org/10.1000/182", "Results", "mailto:ana@example.org"):
        try:
            card.link_to(target)
        except Exception as error:  # noqa: BLE001
            failures.append(f"link_to({target!r}) must be accepted: {error!r}")
    for target, error_type in ((42, TypeError), ("  ", ValueError)):
        try:
            card.link_to(target)
            failures.append(f"link_to({target!r}) must raise {error_type.__name__}")
        except error_type:
            pass
    other = module.Scene(frame=(16, 9)).segment("Elsewhere")
    try:
        card.link_to(other)
        failures.append("link_to a segment of another scene must raise ValueError")
    except ValueError:
        pass
    try:
        scene.segment("Plain", skip=False)
    except Exception as error:  # noqa: BLE001
        failures.append(f"segment(skip=False) must be accepted: {error!r}")
    return failures


def validate_slide_builds_contract(module: object) -> list[str]:
    """Bullet lists and slide tables keep their parts and build one step each."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    steps = scene.slides.bullets(["Measure", "Model", "Verify"], width=6)
    table = scene.slides.table(["Case", "Load"], [["A", "12 kN"], ["B", "18 kN"]])
    if not (isinstance(steps, module.BulletList) and isinstance(steps, module.Drawable)):
        failures.append("SlideKit.bullets must return a BulletList Drawable")
    if not (isinstance(table, module.SlideTable) and isinstance(table, module.Drawable)):
        failures.append("SlideKit.table must return a SlideTable Drawable")
    if len(steps.items) != 3 or not all(isinstance(item, module.Drawable) for item in steps.items):
        failures.append(f"BulletList.items must give one Drawable per point: {steps.items!r}")
    if table.shape != (2, 2):
        failures.append(f"SlideTable.shape must count data rows only: {table.shape!r}")
    parts = (
        table.header, table.header_cell("Load"), table.row(0), table.row(-1),
        table.cell(1, 1), table.cell(1, "Load"), *table.column("Case"),
    )
    if not all(isinstance(part, module.Drawable) for part in parts) or len(table.column(0)) != 2:
        failures.append("SlideTable parts must be Drawables, columns without the header")
    for call, error in (
        (lambda: table.row(2), IndexError),
        (lambda: table.cell(0, "Weight"), KeyError),
        (lambda: table.cell(0, 1.5), TypeError),
        (lambda: steps.build(dim=1.5), ValueError),
        (lambda: steps.build(duration=0), ValueError),
        (lambda: steps.build(names=["a", "b"]), ValueError),
        (lambda: steps.build(names=["a", " ", "c"]), ValueError),
        (lambda: table.build(by="cell"), ValueError),
    ):
        try:
            call()
        except error:
            pass
        else:
            failures.append(f"slide builds accepted invalid input; expected {error.__name__}")
    if scene.stops:
        failures.append("a rejected build must not author stops")
    long = scene.slides.bullets(["A point whose text runs well past forty characters"])
    steps.build(dim=0.35)
    table.build(by="row", stop=False)
    table.build(by="column", names=["first", "second"])
    long.build()
    names = [stop.name for stop in scene.stops]
    expected = ["Measure", "Model", "Verify", "first", "second", "A point whose text runs well past forty…"]
    if names != expected:
        failures.append(f"slide builds authored stops {names!r}, expected {expected!r}")
    times = [stop.time for stop in scene.stops]
    if times != sorted(times) or not math.isclose(times[0], 0.4, abs_tol=1e-6):
        failures.append(f"each build step must play before its stop: {times!r}")
    return failures


def validate_editorial_contract(module: object) -> list[str]:
    """Exercise the editorial kit without starting the renderer."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9), margin=0.48)
    signature = inspect.signature(module.SlideKit.section_header)
    if signature.parameters["rule"].default is not False:
        failures.append("Scene.section_header must hide its rule by default")
    components = (
        scene.slides.badge("Ready", variant="success"),
        scene.slides.chip("Live", variant="danger", appearance="solid"),
        scene.slides.card("Result", "The solver converged.", "12 ms"),
        scene.slides.banner("Simulation complete", position="bottom"),
        scene.slides.lower_third("Ada Lovelace", "Mathematician", kicker="Speaker"),
        scene.slides.stat_card("98%", "Accuracy", delta="+4.2%", variant="success"),
        scene.slides.quote_card("Clarity matters.", "Gaanim"),
        scene.slides.section_header("Method", kicker="02", align="center"),
    )
    if not all(isinstance(component, module.Drawable) for component in components):
        failures.append("one or more editorial factories did not return Drawable")
    animations = [component.animate.fade_in().duration(0.1) for component in components]
    if not all(isinstance(animation, module.Anim) for animation in animations):
        failures.append("one or more editorial groups did not preserve Drawable animations")
    else:
        scene.play(animations)

    invalid_calls = (
        lambda: scene.slides.badge(""),
        lambda: scene.slides.badge("x", variant="unknown"),
        lambda: scene.slides.chip("x", appearance="glass"),
        lambda: scene.slides.card("x", width=20.0, padding=(12.0, 4.0)),
        lambda: scene.slides.banner("x", position="center"),
        lambda: scene.slides.lower_third("x", side="center"),
        lambda: scene.slides.stat_card("", "label"),
        lambda: scene.slides.quote_card("x", width=float("nan")),
        lambda: scene.slides.section_header("x", align="justify"),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("an editorial factory accepted invalid authored input")
    styled = (
        scene.slides.badge("_vel_max", font="Libertinus Serif", weight=700, markup=False),
        scene.slides.chip(
            "*draft", style=module.TextStyle(italic=True, letter_spacing=0.02), markup=False
        ),
    )
    if not all(isinstance(component, module.Drawable) for component in styled):
        failures.append("styled badge/chip labels did not return Drawable")
    for call in (
        lambda: scene.slides.badge("_offset"),
        lambda: scene.slides.chip("x", weight=0),
    ):
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("badge/chip accepted unbalanced markup or an invalid weight")
    def width(text):
        return text.bounds().width

    plain = width(scene.text("Ready", role="label"))
    bold = width(scene.text("Ready", role="label", weight=700))
    tracked = width(
        scene.text("Ready", role="label", style=module.TextStyle(letter_spacing=0.1))
    )
    literal = width(scene.text("*Ready*", role="label", markup=False))
    if not (tracked > plain and literal > bold > 0.0):
        failures.append(
            f"Drawable.bounds ignored text weight, style or markup: "
            f"{plain} {bold} {tracked} {literal}"
        )
    if hasattr(module.Typography, "measure"):
        failures.append("removed Typography.measure remains public")
    box = scene.geometry.rect(2, 1).move_to(3, -1).bounds()
    if not (
        math.isclose(box.width, 2)
        and math.isclose(box.height, 1)
        and math.isclose(box.x, 3)
        and math.isclose(box.y, -1)
    ):
        failures.append(f"Drawable.bounds measured a 2x1 rect at (3, -1) as {box!r}")
    if hasattr(module.Scene, "caption"):
        failures.append("removed Scene.caption remains public")
    try:
        scene.slides.badge("legacy", 0.0, 0.0)
    except (TypeError, AttributeError):
        pass
    else:
        failures.append("Scene.badge still accepts legacy positional coordinates")
    return failures


def validate_visualization_contract(module: object) -> list[str]:
    """Exercise the native builders without starting the renderer."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    x_axis = module.Axis.linear(-4.0, 4.0).ticks(1.0).label("x")
    y_axis = module.Axis.symlog(-10.0, 10.0, threshold=1.0).label("y", position="top")
    space = scene.viz.cartesian_2d(x_axis, y_axis, width=520.0, height=280.0)

    selective = scene.viz.cartesian_2d(
        x_axis,
        y_axis,
        width=520.0,
        height=280.0,
        grid=False,
        axes=False,
        ticks=False,
        numbers=False,
        labels=False,
        x_grid=True,
        y_axis=True,
    )
    for layer_name in ("grid", "minor_grid", "axes", "ticks", "numbers", "labels"):
        if not isinstance(selective.layer(layer_name), module.Drawable):
            failures.append(f"disabled Cartesian layer {layer_name!r} is not addressable")

    complex_space = scene.viz.complex(
        grid=False,
        axes=False,
        ticks=False,
        numbers=False,
        labels=False,
        x_labels=True,
    )
    if not isinstance(complex_space.layer("labels"), module.Drawable):
        failures.append("ComplexSpace did not apply Cartesian visibility options")

    polar = scene.viz.polar(
        module.Axis.linear(0.0, 4.0).ticks(1.0).label("r"),
        grid=False,
        rings=True,
        axes=False,
        numbers=False,
        labels=False,
    )
    for layer_name in ("grid", "axes", "numbers", "labels"):
        if not isinstance(polar.layer(layer_name), module.Drawable):
            failures.append(f"disabled polar layer {layer_name!r} is not addressable")

    line = scene.viz.number_line(
        module.Axis.linear(0.0, 4.0).ticks(1.0).label("t"),
        axis_visible=False,
        ticks=False,
        numbers=False,
        labels=False,
    )
    for layer_name in ("axis", "ticks", "numbers", "labels"):
        if not isinstance(line.layer(layer_name), module.Drawable):
            failures.append(f"disabled number-line layer {layer_name!r} is not addressable")

    amplitude = scene.viz.parameter(1.0)
    space.plot(lambda x, value: value * math.sin(x), inputs=[amplitude])
    space.plot(
        lambda x, value: value * math.sin(x),
        derivative=lambda x, value: value * math.cos(x),
        inputs=[amplitude],
    )
    readout = scene.viz.readout(lambda value: value * 2.0, inputs=[amplitude], label="$a$")
    variable = scene.viz.variable(1.0, label="$k$")
    if not isinstance(readout, module.Drawable) or not isinstance(variable, module.Drawable):
        failures.append("reactive readouts must be Drawable instances")
    if hasattr(module, "Expr") or hasattr(module, "_Expr") or hasattr(module, "ValueTracker"):
        failures.append("legacy reactive classes remain public")
    if not isinstance(module.computed(lambda value: value, inputs=[amplitude]), module.Computed):
        failures.append("computed() did not return Computed")
    try:
        module.computed(lambda: 1.0, inputs=[amplitude])
        failures.append("computed() accepted a callback with the wrong arity")
    except TypeError:
        pass
    async def asynchronous(value: float) -> float:
        return value
    try:
        module.computed(asynchronous, inputs=[amplitude])
        failures.append("computed() accepted an asynchronous callback")
    except TypeError:
        pass
    foreign = module.Scene().viz.parameter(2.0)
    try:
        scene.viz.readout(lambda value: value, inputs=[foreign])
        failures.append("readout accepted a Parameter from another Scene")
    except ValueError:
        pass
    space.parametric(
        lambda t, scale: (t, scale * t * t),
        (-1.0, 1.0),
        samples=32,
        inputs=[amplitude],
    )
    space.implicit(lambda px, py: px * px + py * py - 1.0, resolution=(16, 16))
    field = space.field(lambda px, py: (-py, px))
    arrows = field.arrows(resolution=(4, 4), colormap="viridis")
    streams = field.streamlines(seeds=(4, 3), max_time=0.4)
    if field.dimensions != 2 or field.evaluation != "python":
        failures.append("2D VectorField did not retain its Python callback evaluator")
    if not isinstance(arrows.drawable(), module.Drawable):
        failures.append("ArrowVectorField did not materialize a Drawable")
    if not streams.flow(0.5):
        failures.append("StreamLines.flow did not produce finite animations")
    field.advect(scene.geometry.dot(2.0), (1.0, 0.0), duration=0.5, max_time=0.4)
    particles = field.particles(3, duration=0.5, max_time=0.3)
    if not particles.flow() or not isinstance(particles.drawable(), module.Drawable):
        failures.append("FlowParticles did not expose drawable and flow handles")
    for aggregate in (arrows, streams, particles):
        for method in (
            "create", "write", "fade_in", "fade_out", "uncreate", "unwrite",
            "grow_from_center", "shrink_to_center",
        ):
            animation = getattr(aggregate.animate, method)().duration(0.1)
            if not isinstance(animation, module.Anim):
                failures.append(
                    f"{type(aggregate).__name__}.animate.{method} did not return Anim"
                )
            if hasattr(aggregate, method):
                failures.append(f"legacy {type(aggregate).__name__}.{method} remains public")
    if len(module.ColorMap.names("matplotlib")) != 39:
        failures.append("Matplotlib ColorMap catalog is incomplete")
    if len(module.ColorMap.names("scientific")) != 39:
        failures.append("Scientific ColorMap catalog is incomplete")
    space.tangent(lambda value: value * value, 1.0)
    space.riemann_sum(lambda value: value * value, (0.0, 2.0), rectangles=4)

    chart_spec = module.ChartSpec(
        {"id": ["a", "b"], "x": [0.0, 1.0], "y": [1.0, 2.0]}, key="id"
    ).mark("line").encode(x="x", y="y")
    chart = scene.viz.chart(chart_spec)
    if not isinstance(chart.drawable(), module.Drawable):
        failures.append("Scene.chart did not materialize a Drawable hierarchy")
    try:
        chart.animate.grow()
    except ValueError:
        pass
    else:
        failures.append("ChartAnimation.grow accepted a line chart")

    shares = {"id": ["a", "b", "c"], "share": [3.0, 2.0, 1.0]}
    pie_spec = module.ChartSpec(shares, key="id").mark("arc", inner_radius=0.5).encode(theta="share", color="id", label="id")
    pie = scene.viz.chart(pie_spec)
    if not isinstance(pie.animate.grow(), module.Composition):
        failures.append("ChartAnimation.grow did not return a Composition")
    if not isinstance(pie.layer("labels"), module.Drawable):
        failures.append("an arc chart with a label encoding has no labels layer")
    if not isinstance(pie.animate.to(pie_spec.encode(theta="share")), module.Anim):
        failures.append("ChartAnimation.to between arc charts did not return Anim")
    for invalid in ({"inner_radius": 1.0}, {"pad_angle": -0.1}):
        try:
            module.ChartSpec(shares).mark("arc", **invalid).encode(theta="share").validate()
        except ValueError:
            pass
        else:
            failures.append(f"arc mark accepted {invalid}")

    okabe = module.Palette("okabe_ito")
    if len(okabe) != 7 or okabe.name != "okabe_ito" or "tab20" not in module.Palette.names():
        failures.append("Palette did not resolve the built-in okabe_ito palette")
    if len({repr(color) for color in okabe.colors(21)}) != 21:
        failures.append("Palette repeated a color past its last one")
    if repr(okabe.rotate(1)[0]) != repr(okabe[1]) or repr(okabe.reversed()[0]) != repr(okabe[6]):
        failures.append("Palette.rotate or Palette.reversed reordered the colors wrongly")
    if len(module.Palette.from_colormap("viridis", 4)) != 4:
        failures.append("Palette.from_colormap did not take its count of colors")
    for invalid in ("no-such-palette", []):
        try:
            module.Palette(invalid)
        except ValueError:
            pass
        else:
            failures.append(f"Palette accepted {invalid!r}")
    if not isinstance(scene.canvas.palette(), module.Palette):
        failures.append("Canvas.palette did not return a Palette")
    module.Scale.category().colors("dark2")
    module.Scale.category().colors(okabe)
    module.Theme("gaanim", palette="tableau10")

    coordinate = space.coord(1.0, 2.0)
    coordinate.place(scene.geometry.dot(3.0))
    local = space.data_to_local(1.0, 2.0)
    round_trip = space.local_to_data(*local)
    if abs(round_trip[0] - 1.0) > 1e-9 or abs(round_trip[1] - 2.0) > 1e-9:
        failures.append("CoordinateSpace data/local round trip failed")
    scene_point = space.data_to_scene(1.0, 2.0)
    if not isinstance(scene_point, module.PointRef):
        failures.append("CoordinateSpace.data_to_scene did not return a PointRef")
    scene.geometry.dot(3.0).follow(scene_point, offset=(0.0, 0.3))
    try:
        space.data_to_scene(float("nan"), 0.0)
    except ValueError:
        pass
    else:
        failures.append("CoordinateSpace.data_to_scene accepted non-finite data")

    linear_space = scene.viz.cartesian_2d(
        module.Axis.linear(-4.0, 4.0),
        module.Axis.linear(-3.0, 3.0),
    )
    view_animation = linear_space.animate.view_to((-2.0, 2.0), (-1.5, 1.5))
    if not isinstance(view_animation, module.Anim):
        failures.append("CoordinateSpace.animate.view_to did not return Anim")
    for method, args in (
        ("create", ()),
        ("write", ()),
        ("fade_in", ()),
        ("fade_out", ()),
        ("move_to", (10.0, 20.0)),
        ("scale_to", (1.2,)),
        ("rotate_to", (0.1,)),
    ):
        result = getattr(linear_space.animate, method)(*args)
        if method in {"create", "write", "fade_in", "fade_out"}:
            result = result.duration(0.25)
        if not isinstance(result, module.Anim):
            failures.append(f"CoordinateSpace.animate.{method} did not return Anim")
    if hasattr(linear_space, "animate_view"):
        failures.append("legacy CoordinateSpace.animate_view remains public")

    space_3d = scene.viz.cartesian_3d(
        module.Axis.linear(-2.0, 2.0),
        module.Axis.linear(-2.0, 2.0),
        module.Axis.linear(-2.0, 2.0),
        size=(4.0, 4.0, 4.0),
        grid=False,
        axes=False,
        ticks=False,
        numbers=False,
        labels=False,
        xy_grid=True,
        z_axis=True,
    )
    for layer_name in ("grid", "axes", "ticks", "numbers", "labels"):
        if not isinstance(space_3d.layer(layer_name), module.Drawable):
            failures.append(f"disabled 3D layer {layer_name!r} is not addressable")
    space_3d.surface(
        lambda px, py, scale: scale * (px * px - py * py),
        resolution=(8, 8),
        inputs=[amplitude],
    )
    space_3d.surface(lambda px, py: px * py, resolution=(4, 4), material=module.Material3D.matte())
    try:
        space_3d.surface(lambda px, py: px * py, resolution=(4, 4), material="matte")
    except TypeError:
        pass
    else:
        failures.append("CoordinateSpace3D.surface accepted a material that is not a Material3D")
    space_3d.parametric(
        lambda t, scale: (t, scale * t * t, t * t * t),
        (-1.0, 1.0),
        samples=16,
        inputs=[amplitude],
    )
    field_3d = space_3d.field(lambda px, py, pz: (-py, px, -pz))
    field_3d.arrows(resolution=(2, 2, 2), colormap="batlow")
    field_3d.streamlines(seeds=(2, 2, 2), max_time=0.25)
    field_3d.particles(2, duration=0.4, max_time=0.2)

    for removed in ("axes", "number_plane", "axes_3d", "polar_plane", "complex_plane"):
        if hasattr(module.Scene, removed):
            failures.append(f"v1 Scene.{removed} remains public")
    for removed in ("line", "step", "area", "scatter", "bars", "histogram", "box_plot", "violin", "error_bars", "heatmap"):
        if hasattr(module.CoordinateSpace, removed):
            failures.append(f"tabular CoordinateSpace.{removed} remains public")
    if hasattr(module.CoordinateSpace, "function"):
        failures.append("legacy CoordinateSpace.function alias remains public")

    for removed in ("plot", "get_graph", "function_graph", "parametric_curve", "bar_chart"):
        if hasattr(module.Scene, removed):
            failures.append(f"legacy Scene.{removed} remains public")
    removed_visualization_compat = {
        module.Geometry: (
            "_legacy_function_graph",
            "_legacy_parametric_curve",
            "_legacy_axes",
            "_legacy_axes_3d",
            "_legacy_plot",
            "_legacy_get_graph",
            "_legacy_plot_parametric_curve",
        ),
        module.Visualization: ("_legacy_bar_chart",),
        module.Drawable: (
            "_legacy_coords_to_point",
            "_legacy_point_to_coords",
            "_legacy_get_x_axis",
            "_legacy_get_y_axis",
            "_legacy_get_axes",
            "_legacy_add_coordinates",
            "_legacy_get_graph",
        ),
    }
    for owner, names in removed_visualization_compat.items():
        for removed in names:
            if hasattr(owner, removed):
                failures.append(f"legacy {owner.__name__}.{removed} remains public")
    for removed in REMOVED_TEXT_SCENE_MEMBERS:
        if hasattr(module.Scene, removed):
            failures.append(f"removed Scene.{removed} remains public")
    for removed in REMOVED_TEXT_DRAWABLE_MEMBERS:
        if hasattr(module.Drawable, removed):
            failures.append(f"removed Drawable.{removed} remains public")

    compact_parts = module.parts(mass_left="m", gravity="g sin(theta)")
    if not isinstance(compact_parts, module.TextParts):
        failures.append("parts() did not return TextParts")
    compact_text = scene.text("$-", compact_parts, "$")
    if len(compact_text.parts) != 2:
        failures.append("TextParts did not preserve both ordered semantic entries")
    for name in ("mass_left", "gravity"):
        if name not in compact_text.parts:
            failures.append(f"TextParts entry {name!r} was not expanded by Scene.text")
        if not isinstance(compact_text[name], module.TextSelection):
            failures.append(f"TextParts entry {name!r} was not selectable")

    nested_compact = module.part(
        "formula", "$", module.parts(left="a", right="b"), "$"
    )
    nested_text = scene.text(nested_compact)
    for path in ("formula.left", "formula.right"):
        if path not in nested_text.parts:
            failures.append(f"TextParts did not expand inside part(): {path}")

    if compact_text.become("$", module.parts(first="x", second="y"), "$") is not None:
        failures.append("Text.become with TextParts did not preserve its None return")
    for name in ("first", "second"):
        if name not in compact_text.parts:
            failures.append(f"Text.become did not install TextParts entry {name!r}")

    equation = scene.text.equation(
        module.part("sum_force", "sum F_t"),
        "=",
        module.parts(mass="m", acceleration="a_t"),
        size=42,
    )
    if not isinstance(equation, module.Text):
        failures.append("Scene.equation did not return Text")
    for name in ("sum_force", "mass", "acceleration"):
        if name not in equation.parts:
            failures.append(f"Scene.equation lost semantic part {name!r}")
        if not isinstance(equation[name], module.TextSelection):
            failures.append(f"Scene.equation part {name!r} was not selectable")
    if not isinstance(equation.animate.write().duration(0.5), module.Anim):
        failures.append("Scene.equation did not preserve Text animations")
    codex_equation = scene.text.equation(
        module.parts(gravity="g sin(theta)", acceleration="theta''")
    )
    codex_animations = (
        codex_equation["gravity"].animate.indicate().duration(0.3),
        codex_equation["acceleration"].animate.fill(module.GOLD).duration(0.3),
    )
    if not all(isinstance(animation, module.Anim) for animation in codex_animations):
        failures.append("Typst/Codex semantic selections did not return animations")
    else:
        scene.play(list(codex_animations))
    try:
        scene.text.equation()
    except ValueError:
        pass
    else:
        failures.append("Scene.equation accepted empty content")
    try:
        scene.text.equation("a dot.circle b")
    except ValueError:
        pass
    else:
        failures.append("Scene.equation accepted invalid mathematics")

    for invalid_parts in (
        lambda: module.parts(),
        lambda: module.parts(**{"": "m"}),
        lambda: module.parts(empty=""),
    ):
        try:
            invalid_parts()
        except ValueError:
            pass
        else:
            failures.append("parts() accepted empty names or content")
    try:
        module.parts(mass=1)
    except TypeError:
        pass
    else:
        failures.append("parts() accepted a non-string value")
    mapped_parts = scene.text(module.parts({"tb:dist": "d", "x-1": "x"}))
    if len(mapped_parts.parts) != 2 or any(
        name not in mapped_parts.parts for name in ("tb:dist", "x-1")
    ):
        failures.append("parts(mapping) did not create parts with string names")
    try:
        module.parts({"a": "x"}, b="y")
    except ValueError:
        pass
    else:
        failures.append("parts() accepted a mapping mixed with keyword entries")

    formula = module.part(
        "formula", "$E = ", module.part("mass", "m", color=module.GOLD), " c^2$"
    )
    text = scene.text("Energy: ", formula)
    if not isinstance(text, module.Text):
        failures.append("Scene.text did not return Text")
    if not isinstance(text["formula"]["mass"], module.TextSelection):
        failures.append("nested semantic text selection did not return TextSelection")
    if "mass" not in text.parts or "formula.mass" not in text.parts:
        failures.append("Text.parts membership did not resolve semantic part names")
    if not isinstance(text["formula"]["mass"].fill(module.RED), module.TextSelection):
        failures.append("TextSelection.fill did not preserve the semantic selection")
    configured_write = text.animate.write().duration(0.6)
    if not isinstance(configured_write, module.Anim):
        failures.append("Text.write did not support post-effect duration configuration")
    else:
        scene.play([configured_write])
    selection_anim = text["formula"]["mass"].animate.indicate()
    if not isinstance(text["formula"]["mass"].animate, module.TextSelectionAnimation):
        failures.append("TextSelection.animate did not return its typed proxy")
    if not isinstance(selection_anim, module.Anim):
        failures.append("TextSelection.indicate did not return Anim")
    else:
        scene.play([selection_anim])
    selection_color = text["formula"]["mass"].animate.fill(module.RED).duration(0.4)
    selection_opacity = text["formula"]["mass"].animate.opacity(0.6).duration(0.4)
    selection_compound = text["formula"]["mass"].animate.fill(module.BLUE).opacity(0.8)
    if not all(
        isinstance(anim, module.Anim)
        for anim in (selection_color, selection_opacity, selection_compound)
    ):
        failures.append("TextSelection color/opacity animations did not return Anim")
    else:
        scene.play([selection_color, selection_opacity])
        scene.play([selection_compound])
    try:
        text["formula"]["mass"].animate.scale_by(2.0)
    except (TypeError, AttributeError):
        pass
    else:
        failures.append("TextSelection.animate accepted an unsupported scale target")
    target_text = scene.text(
        "Energy: ",
        module.part(
            "formula", "$E = ", module.part("mass", "m", color=module.BLUE), " c^2$"
        ),
    )
    text_transition = text.animate.transform_to(target_text)
    if not isinstance(text_transition, module.Anim):
        failures.append("Text.animate.transform_to did not return Anim")
    else:
        scene.play([text_transition])
    border_fill = text.animate.draw_border_then_fill().duration(0.3)
    if not isinstance(border_fill, module.Anim):
        failures.append("Text.animate.draw_border_then_fill did not return Anim")
    if hasattr(text, "draw_border_then_fill"):
        failures.append("legacy Text.draw_border_then_fill remains public")
    chained_text = scene.text("Chain").fill(module.WHITE).move_to(
        0.0, 0.0, module.Anchor.TOP_LEFT
    )
    if not isinstance(chained_text, module.Text):
        failures.append("Text fluent styling or positioning erased the Text subtype")
    scaled_equation = scene.text.equation("x^2 d x").scale_by(3).move_to(0.0, 0.0)
    if not isinstance(scaled_equation, module.Text):
        failures.append("Text.scale_by erased the Text subtype before baseline positioning")
    baseline_text = scene.text("Baseline").move_to(
        0.0, 0.0, anchor=module.TextAnchor.BASELINE_LEFT
    )
    baseline_equation = scene.text.equation("x_1 = 2").move_to(
        0.0, 0.0, anchor=module.TextAnchor.BASELINE_RIGHT
    )
    if not all(isinstance(value, module.Text) for value in (baseline_text, baseline_equation)):
        failures.append("TextAnchor positioning did not preserve Text/Equation handles")
    anchored_drawable = scene.geometry.rect(40.0, 20.0).move_to(20.0, 10.0, anchor=module.Anchor.RIGHT)
    if not isinstance(anchored_drawable, module.Drawable):
        failures.append("Drawable.at with an anchor did not return Drawable")
    reference_drawable = scene.geometry.dot(6.0).move_to(-25.0, 15.0)
    centered_drawable = scene.geometry.rect(40.0, 20.0).move_to(reference_drawable)
    if not isinstance(centered_drawable, module.Drawable):
        failures.append("Drawable.at with a reference did not return Drawable")
    centered_text = scene.text("Centered").move_to(reference_drawable)
    if not isinstance(centered_text, module.Text):
        failures.append("Text.at with a reference erased the Text subtype")
    centered_primitive = scene.geometry.cube().move_to(reference_drawable)
    if not isinstance(centered_primitive, module.Primitive3D):
        failures.append("Primitive3D.at with a reference erased the Primitive3D subtype")
    try:
        scene.geometry.rect(40.0, 20.0).move_to(reference_drawable, anchor=module.Anchor.TOP)
    except TypeError:
        pass
    else:
        failures.append("Drawable.at accepted an anchor with a reference")
    try:
        scene.geometry.rect(40.0, 20.0).move_to(10.0)
    except TypeError:
        pass
    else:
        failures.append("Drawable.at accepted a numeric x without y")
    try:
        scene.geometry.rect(40.0, 20.0).move_to(
            0.0, 0.0, anchor=module.TextAnchor.BASELINE_CENTER
        )
    except TypeError:
        pass
    else:
        failures.append("Drawable.at accepted a TextAnchor")
    if not isinstance(
        anchored_drawable.move_to(80.0, 40.0, anchor=module.Anchor.TOP_RIGHT),
        module.Drawable,
    ):
        failures.append("Drawable.move_to with an anchor did not remain immediate")
    if not isinstance(
        anchored_drawable.animate.move_to(80.0, 40.0, anchor=module.Anchor.TOP_RIGHT),
        module.Anim,
    ):
        failures.append("Anim.move_to with an anchor did not return Anim")
    try:
        scene.text("$unbalanced")
    except ValueError:
        pass
    else:
        failures.append("Scene.text accepted an unbalanced math delimiter")
    inline_markup = scene.text(
        "Normal, _emphasis_, *strong*, *_both_*, snake_case y $x_1 * 5$."
    )
    if not isinstance(inline_markup, module.Text):
        failures.append("Scene.text inline markup did not return Text")
    try:
        scene.text("*unbalanced")
    except ValueError:
        pass
    else:
        failures.append("Scene.text accepted unbalanced inline markup")
    return failures


def validate_layout_detach_contract(module: object) -> list[str]:
    """A reused layout child can detach and regain positional operations."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    scene.segment("cover", background=module.BLUE)
    title = scene.text("Reusable title", role="title")
    body = scene.text("Body")
    page = scene.layout.column(title, body, width="fill", align="center")
    scene.segment("detail", module.Transition.cross_fade(0.2))
    scene.reuse(title)
    page.detach(title)
    try:
        movement = title.move_to(0.0, 120.0)
    except module.LayoutOwnershipError:
        failures.append("Box.detach did not release positional ownership")
    else:
        if not isinstance(movement, module.Text):
            failures.append("a detached child move_to was not immediate")
    return failures


def validate_reactive_connector_contract(module: object) -> list[str]:
    """Exercise anchored endpoints, bars, springs, and rich dimensions."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    frame = scene.geometry.rect(240.0, 120.0)
    # Trackers, arcs and point_between take any reactive scalar.
    base = scene.viz.parameter(0.2)
    doubled = module.computed(lambda value: 2 * value, inputs=[base])
    curve = scene.geometry.polyline([(-2, 0), (2, 0)])
    for name, make in (
        ("point_on_curve", lambda tracker: scene.geometry.point_on_curve(curve, tracker)),
        ("tangent_on_curve", lambda tracker: scene.geometry.tangent_on_curve(curve, tracker)),
        ("normal_on_curve", lambda tracker: scene.geometry.normal_on_curve(curve, tracker)),
        ("curvature_on_curve", lambda tracker: scene.geometry.curvature_on_curve(curve, tracker)),
        ("always_redraw_arc", lambda tracker: scene.geometry.always_redraw_arc(tracker, 0, 0, 1, 0)),
        ("point_between", lambda tracker: scene.geometry.point_between((0, 0), (1, 0), alpha=tracker)),
    ):
        for tracker in (doubled, base, 0.5):
            try:
                make(tracker)
            except (TypeError, ValueError) as error:
                failures.append(f"{name} refused {type(tracker).__name__}: {error}")
    for line in [
        scene.geometry.line(length=3.0).next_to(frame, module.Direction.DOWN, spacing=0.2),
        scene.geometry.line(length=2.0, direction=module.Direction.UP),
        scene.geometry.line((0.0, 0.0), (1.0, 0.0)),
        scene.geometry.line(0.0, 0.0, 1.0, 0.0),
    ]:
        if not isinstance(line, module.Drawable):
            failures.append("Geometry.line did not return a Drawable")
    for kwargs in [
        {"length": value} for value in [0.0, -1.0, math.inf, math.nan]
    ] + [
        {"length": 2.0, "direction": module.Direction.custom(0.0, 0.0, 0.0)},
        {"length": 2.0, "direction": module.Direction.custom(1.0, 0.0, 1.0)},
    ]:
        try:
            scene.geometry.line(**kwargs)
        except ValueError:
            pass
        else:
            failures.append(f"Geometry.line accepted invalid geometry: {kwargs}")
    for args, kwargs in [
        ((), {}),
        ((3.0,), {}),
        ((), {"direction": module.Direction.UP}),
        (((0.0, 0.0), (1.0, 0.0)), {"length": 2.0}),
        ((0.0, 0.0, 1.0, 0.0), {"length": 2.0}),
        (((0.0, 0.0), (1.0, 0.0)), {"direction": module.Direction.UP}),
    ]:
        try:
            scene.geometry.line(*args, **kwargs)
        except TypeError:
            pass
        else:
            failures.append("Geometry.line accepted mixed or incomplete arguments")
    corner = frame.anchor_point(module.Anchor.TOP_RIGHT, offset=(5.0, -3.0))
    if not isinstance(corner, module.AnchorPoint):
        failures.append("Drawable.anchor_point did not return AnchorPoint")

    bar = scene.mechanics.bar_between((-180.0, 120.0), corner, width=9.0)
    spring = scene.mechanics.spring_between(
        frame, corner, coils=6, amplitude=10.0, start_straight=8.0, end_straight=14.0
    )
    if not isinstance(bar, module.Drawable) or not isinstance(spring, module.Drawable):
        failures.append("reactive bar or spring did not return Drawable")
    try:
        scene.mechanics.spring_between((0.0, 0.0), (100.0, 0.0), start_straight=-1.0)
    except ValueError:
        pass
    else:
        failures.append("Scene.spring_between accepted a negative start_straight")

    dimension = scene.mechanics.dimension_between(
        frame.anchor_point(module.Anchor.LEFT),
        frame.anchor_point(module.Anchor.RIGHT),
        45.0,
        label="$W_f$",
        show_value=True,
        format=".1f",
        unit="mm",
        scale=0.5,
        label_gap=12.0,
        label_orientation="aligned",
        extension_style="dashed",
        line_width=3.0,
        dash_length=12.0,
        gap_length=8.0,
    )
    if not isinstance(dimension, module.Dimension):
        failures.append("Scene.dimension_between did not return Dimension")
    elif not all(
        isinstance(part, module.Drawable)
        for part in (
            dimension.line,
            dimension.extensions,
            dimension.label,
            dimension.number,
            dimension.unit,
        )
    ):
        failures.append("Dimension did not expose its line/label/number/unit parts")

    physical_width = scene.viz.parameter(2.5)
    semantic_dimension = scene.mechanics.dimension_between(
        frame.anchor_point(module.Anchor.LEFT),
        frame.anchor_point(module.Anchor.RIGHT),
        65.0,
        label="$W$",
        value=physical_width,
        format=".1f",
        unit="m",
        scale=100.0,
    )
    if not isinstance(semantic_dimension.number, module.Drawable):
        failures.append("dimension_between(value=parameter) did not imply a number readout")
    value_animation = physical_width.animate.set(4.0).duration(0.4)
    if not isinstance(value_animation, module.Anim):
        failures.append("dimension value Parameter did not remain animatable")
    else:
        scene.play([value_animation])

    try:
        scene.mechanics.dimension_between((0.0, 0.0), (1.0, 0.0), 10.0, value="invalid")
    except TypeError:
        pass
    else:
        failures.append("Scene.dimension_between accepted an invalid semantic value")

    for side in ("left", "right", "above", "below"):
        scene.mechanics.dimension_between(
            (0.0, 0.0), (0.0, 1.0), -0.5, side=side, show_value=True,
            font="Cascadia Mono", weight=600,
            label_style=module.TextStyle(italic=True),
        )
    for invalid in (
        {"line_width": 0.0},
        {"extension_style": "dots"},
        {"dash_length": 0.0},
        {"gap_length": float("nan")},
        {"side": "up"},
        {"weight": 0},
    ):
        try:
            scene.mechanics.dimension_between((0.0, 0.0), (1.0, 0.0), 10.0, **invalid)
        except ValueError:
            pass
        else:
            failures.append(f"Scene.dimension_between accepted invalid options: {invalid}")

    try:
        scene.mechanics.dimension_between((0.0, 0.0), (1.0, 0.0), 10.0, scale=0.0)
    except ValueError:
        pass
    else:
        failures.append("Scene.dimension_between accepted a non-positive scale")
    return failures


def validate_camera_rig_contract(module: object) -> list[str]:
    """Exercise the semantic camera facade and removed compatibility surface."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    marker = scene.geometry.dot(5.0)
    parameter = scene.viz.parameter(1.0)
    point = scene.geometry.point_ref(
        module.computed(lambda value: value * 20.0, inputs=[parameter]),
        10.0,
    )

    state_2d = scene.camera.state_2d(center=(12.0, -8.0), zoom=1.25, rotation=0.1)
    state_3d = scene.camera.state_3d((4.0, 3.0, 8.0), (0.0, 0.0, 0.0), fov_y=0.8)
    captured = scene.camera.capture()
    saved = scene.camera.save("overview")
    if not all(
        isinstance(state, module.CameraState)
        for state in (state_2d, state_3d, captured, saved)
    ):
        failures.append("camera state factories did not return CameraState")

    constraint = scene.camera.bind_2d(center=point, zoom=parameter)
    if not isinstance(constraint, module.CameraConstraint):
        failures.append("Camera.bind_2d did not return CameraConstraint")
    constraint.disable()
    constraint.enable()
    scene.camera.bind_3d(eye=(4.0, 3.0, 8.0), target=point, fov_y=0.8).disable()

    immediate = (
        scene.camera.pan_to(point), scene.camera.zoom_to(parameter),
        scene.camera.rotate_to(module.computed(lambda value: value * 0.1, inputs=[parameter])),
        scene.camera.frame_to([marker], margin=(10.0, 20.0), dynamic=True),
        scene.camera.look_at((4.0, 3.0, 8.0), point), scene.camera.orthographic(1.0),
        scene.camera.reset(), scene.camera.to(state_2d), scene.camera.restore("overview"),
    )
    if not all(isinstance(value, module.Camera) for value in immediate):
        failures.append("one or more direct camera operations were not immediate")
    animations = (
        scene.camera.animate.pan_to(point), scene.camera.animate.zoom_to(parameter),
        scene.camera.animate.follow(point, offset=(2.0, 3.0), lag=0.2),
        scene.camera.animate.shake(), scene.camera.animate.to(state_2d),
    )
    if not all(isinstance(animation, module.Anim) for animation in animations):
        failures.append("one or more camera rig operations did not return Anim")

    for removed in (
        "camera_pan_to",
        "camera_zoom_to",
        "camera_frame_to",
        "camera_rotate_to",
        "camera_follow",
        "camera_shake",
    ):
        if hasattr(module.Scene, removed):
            failures.append(f"removed Scene.{removed} remains public")

    invalid_calls = (
        lambda: scene.camera.perspective(3.141592653589793),
        lambda: scene.camera.look_at((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        lambda: scene.camera.bind_2d(center=point, influence=1.5),
        lambda: scene.camera.state_2d(zoom=0.0),
        lambda: scene.camera.restore("missing"),
        lambda: scene.camera.save(""),
        lambda: module.Scene(frame=(16, 9)).camera.to(state_2d),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("camera validation accepted an invalid authored value")
    return failures


def validate_camera_motion_contract(module: object) -> list[str]:
    """Exercise trauma shake, exponential zoom, paths, whip pans and dolly zooms (CA-01 to CA-03)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    marker = scene.geometry.dot(0.2)
    camera = scene.camera.animate
    animations = (
        camera.shake(trauma=0.8, decay=1.5, frequency=12, rotation=0.02, seed=0),
        camera.shake(0.2, 6),
        camera.shake(amplitude=0.3, seed=4),
        camera.zoom_to(8.0, interpolation="exponential"),
        camera.zoom_to(2.0, interpolation="linear"),
        camera.frame_to(marker, 0.5, interpolation="linear"),
        camera.follow_path(scene.geometry.circle(2.0), orient=True, rotate_offset=0.5, start=0.2, end=0.9),
        camera.whip_pan((6.0, 0.0)),
        camera.whip_pan(6.0, 0.0, blur=False),
        camera.whip_pan(marker),
        camera.dolly_zoom(1.5),
    )
    if not all(isinstance(animation, module.Anim) for animation in animations):
        failures.append("camera shake/zoom interpolation did not return Anim")
    invalid_calls = (
        lambda: camera.shake(trauma=1.5),
        lambda: camera.shake(decay=-1.0),
        lambda: camera.shake(-0.1, 4.0),
        lambda: camera.zoom_to(2.0, interpolation="cubic"),
        lambda: camera.frame_to(marker, interpolation="log"),
        lambda: camera.follow_path(module.Scene(frame=(16, 9)).geometry.circle(1.0)),
        lambda: camera.follow_path(marker, start=0.5, end=0.5),
        lambda: camera.follow_path(marker, start=-0.1),
        lambda: camera.follow_path(marker, orient=True, rotate_offset=float("inf")),
        lambda: camera.dolly_zoom(0.0),
        lambda: camera.dolly_zoom(float("nan")),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("camera motion accepted an invalid shake or interpolation")
    return failures


def validate_parallax_layer_contract(module: object) -> list[str]:
    """Exercise parallax layers and their depth of field (CA-04, CA-05)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    far = scene.layer(depth=3.0)
    if not isinstance(far, module.ParallaxLayer) or not isinstance(far, module.Drawable):
        failures.append("Scene.layer did not return a ParallaxLayer drawable")
    if far.depth != 3.0:
        failures.append("ParallaxLayer.depth does not report its depth")
    member = scene.geometry.dot(0.2)
    if far.add(member, scene.geometry.dot(0.1)) is not far:
        failures.append("ParallaxLayer.add did not chain")
    scene.layer(depth=float("inf"))
    if scene.camera.depth_of_field(focus=1.0, aperture=0.1, max_blur=0.4) is None:
        failures.append("Camera.depth_of_field did not return the camera")
    focus = scene.camera.animate.focus_to(3.0)
    if not isinstance(focus, module.Anim) or not isinstance(
        scene.camera.animate.depth_of_field(aperture=0.0), module.Anim
    ):
        failures.append("depth of field animations did not return Anim")
    # A rack focus runs alongside a camera move: it has a channel of its own.
    try:
        scene.play([scene.camera.animate.pan_to(1.0, 0.0), scene.camera.animate.focus_to(2.0)])
    except ValueError as error:
        failures.append(f"a rack focus cannot run with a pan: {error}")
    for call in (
        lambda: scene.camera.depth_of_field(focus=0.0),
        lambda: scene.camera.depth_of_field(focus=float("inf")),
        lambda: scene.camera.depth_of_field(aperture=-0.1),
        lambda: scene.camera.animate.focus_to(float("nan")),
        lambda: scene.camera.animate.depth_of_field(max_blur=-1.0),
    ):
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("depth of field accepted an invalid value")
    other = module.Scene(frame=(16, 9))
    invalid_calls = (
        lambda: scene.layer(depth=0.0),
        lambda: scene.layer(depth=-1.0),
        lambda: scene.layer(depth=float("nan")),
        lambda: far.add(far),
        lambda: far.add(scene.layer(depth=2.0)),
        lambda: far.add(other.geometry.dot(0.2)),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("parallax layers accepted an invalid depth or member")
    return failures


def validate_text_on_path_contract(module: object) -> list[str]:
    """Exercise text on a path (TX-06)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    circle = scene.geometry.circle(2.0)
    ring = scene.text.on_path("GAANIM · ", circle, align="center", reverse=True, offset=0.1)
    if not isinstance(ring, module.Text):
        failures.append("Typography.on_path did not return a Text")
    if ring.path_offset(0.2) is not ring:
        failures.append("Text.path_offset did not chain")
    if not isinstance(ring.animate.path_offset(1.0), module.Anim):
        failures.append("Anim.path_offset did not return an Anim")
    plain = scene.text("plain")
    other = module.Scene(frame=(16, 9))
    invalid_calls = (
        lambda: scene.text.on_path("x", circle, align="middle"),
        lambda: scene.text.on_path("x", circle, offset=float("nan")),
        lambda: scene.text.on_path("x", other.geometry.circle(1.0)),
        lambda: scene.text.on_path("x", scene.geometry.group([scene.geometry.dot(0.1)])),
        lambda: scene.text.on_path("   ", circle),
        lambda: plain.path_offset(0.5),
        lambda: plain.animate.path_offset(0.5),
        lambda: ring.animate.path_offset(float("inf")),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("text on a path accepted an invalid argument or target")
    return failures


def validate_rough_notation_contract(module: object) -> list[str]:
    """Exercise hand-drawn notations (AN-01)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    card = scene.geometry.rect(2.0, 1.0)
    eq = scene.text.equation("E = ", module.part("rhs", "m c^2"))
    annotate = card.annotate
    if not isinstance(annotate, module.Annotations):
        failures.append("Drawable.annotate is not an Annotations namespace")
    marks = (
        annotate.underline(color=module.RED, roughness=1.0, passes=2, seed=1),
        annotate.box(padding=0.1),
        annotate.circle(padding=(0.2, 0.3)),
        annotate.strike_through(roughness=0.0),
        annotate.crossed_off(passes=1),
        annotate.bracket("right"),
        annotate.bracket(["left", "top"], width=0.05, color=module.BLUE),
        eq["rhs"].annotate.underline(),
    )
    if not all(isinstance(mark, module.Drawable) for mark in marks):
        failures.append("an annotation did not return a Drawable")
    if not isinstance(marks[0].animate.create(), module.Anim):
        failures.append("an annotation cannot be drawn on with create()")
    invalid_calls = (
        lambda: annotate.box(roughness=-1.0),
        lambda: annotate.box(roughness=float("nan")),
        lambda: annotate.box(passes=0),
        lambda: annotate.box(passes=9),
        lambda: annotate.box(width=0.05),
        lambda: annotate.box(color=module.RED, width=0.0),
        lambda: annotate.box(padding=-0.1),
        lambda: annotate.bracket("middle"),
        lambda: annotate.bracket([]),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("annotations accepted an invalid argument")
    return failures


def validate_extrude_contract(module: object) -> list[str]:
    """Exercise 3D extrusion (CA-06)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    sources = (
        scene.geometry.circle(1.0),
        scene.text("HOLA"),
        scene.geometry.group([scene.geometry.square(1.0), scene.geometry.star(5, 1.0, 0.4)]),
    )
    for source in sources:
        mesh = scene.geometry.extrude(source, 0.3, bevel=0.05, material=module.Material3D.metal(module.GOLD))
        if not isinstance(mesh, module.Primitive3D):
            failures.append("Geometry.extrude did not return a Primitive3D")
        if mesh.material(module.Material3D.matte(module.BLUE)) is not mesh:
            failures.append("an extruded mesh does not take a material")
    kept = scene.geometry.extrude(scene.geometry.square(1.0), keep_source=True, tolerance=0.02)
    if not isinstance(kept.animate.material(module.Material3D()), module.Anim):
        failures.append("an extruded mesh cannot animate its material")
    other = module.Scene(frame=(16, 9))
    square = scene.geometry.square(1.0)
    invalid_calls = (
        lambda: scene.geometry.extrude(square, 0.0),
        lambda: scene.geometry.extrude(square, -1.0),
        lambda: scene.geometry.extrude(square, 0.2, bevel=-0.01),
        lambda: scene.geometry.extrude(square, 0.2, bevel=0.1),
        lambda: scene.geometry.extrude(square, 0.2, tolerance=0.0),
        lambda: scene.geometry.extrude(scene.geometry.cube(), 0.2),
        lambda: scene.geometry.extrude(other.geometry.square(1.0), 0.2),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("Geometry.extrude accepted an invalid argument")
    return failures


def validate_primitives_3d_contract(module: object) -> list[str]:
    """Exercise the torus, 3D arrows, tubes, 3D lines and flat sheets."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    gold = module.Material3D.metal(module.GOLD)
    atom = scene.geometry.sphere(0.3).move_to_3d(1, 0, 0)
    meshes = (
        scene.geometry.torus(1.2, 0.3, segments=24, rings=12, material=gold),
        scene.geometry.arrow_3d((0, 0, 0), (2, 1, 1)),
        scene.geometry.arrow_3d((0, 0, 0), (0, 3, 0), shaft_radius=0.05, head_radius=0.2, head_length=0.5),
        scene.geometry.tube([(0, 0, 0), (1, 1, 0), (2, 0, 1)], 0.1),
        scene.geometry.tube([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0)], closed=True, caps=False),
        scene.geometry.line_3d((0, 0, 0), (1, 2, 3)),
        scene.geometry.line_3d((-1, 0), atom, 0.1, segments=6, caps=False, material=gold),
        scene.geometry.flat_3d(scene.text("HOLA"), material=gold),
        scene.geometry.flat_3d(scene.geometry.annulus(1.0, 0.5), keep_source=True, tolerance=0.02),
    )
    for mesh in meshes:
        if not isinstance(mesh, module.Primitive3D):
            failures.append("a 3D primitive factory did not return a Primitive3D")
        elif not isinstance(mesh.animate.material(module.Material3D()), module.Anim):
            failures.append("a 3D primitive cannot animate its material")
    other = module.Scene(frame=(16, 9))
    invalid_calls = (
        lambda: scene.geometry.torus(1.0, 1.0),
        lambda: scene.geometry.torus(1.0, 0.2, rings=2),
        lambda: scene.geometry.torus(-1.0, 0.2),
        lambda: scene.geometry.arrow_3d((0, 0, 0), (0, 0, 0)),
        lambda: scene.geometry.arrow_3d((0, 0, 0), (1, 0, 0), head_length=1.0),
        lambda: scene.geometry.arrow_3d((0, 0, 0), (1, 0, 0), shaft_radius=0.2, head_radius=0.1),
        lambda: scene.geometry.arrow_3d((0, 0, 0), (1, 0, 0), segments=2),
        lambda: scene.geometry.tube([(0, 0, 0)]),
        lambda: scene.geometry.tube([(0, 0, 0), (1, 0, 0)], closed=True),
        lambda: scene.geometry.tube([(0, 0, 0), (1, 0, 0)], 0.0),
        lambda: scene.geometry.tube([(0, 0, 0), (float("nan"), 0, 0)]),
        lambda: scene.geometry.line_3d((0, 0, 0), (1, 0, 0), 0.0),
        lambda: scene.geometry.line_3d((0, 0, 0), (1, 0, 0), segments=2),
        lambda: scene.geometry.line_3d((0, 0, 0), (float("nan"), 0, 0)),
        lambda: scene.geometry.line_3d((0, 0, 0), other.geometry.sphere(0.3)),
        lambda: scene.geometry.flat_3d(scene.geometry.square(1.0), tolerance=0.0),
        lambda: scene.geometry.flat_3d(scene.geometry.cube()),
        lambda: scene.geometry.flat_3d(other.geometry.square(1.0)),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("a 3D primitive factory accepted an invalid argument")
    try:
        scene.geometry.line_3d((0, 0, 0), "atom")
    except TypeError:
        pass
    else:
        failures.append("Geometry.line_3d accepted an end that is not an endpoint")
    if not isinstance(scene.geometry.line_3d((0, 0, 0), atom).animate.create(), module.Anim):
        failures.append("a 3D line cannot animate its creation")
    ball, box = scene.geometry.sphere(1.0), scene.geometry.cube(2.0)
    for morph in (ball.animate.transform_to(box), box.animate.replacement_transform_to(atom)):
        if not isinstance(morph, module.Anim):
            failures.append("a 3D mesh cannot transform into another")
    for target in (scene.geometry.circle(1.0), scene.geometry.surface(lambda x, y: x * y)):
        try:
            ball.animate.transform_to(target)
        except ValueError:
            pass
        else:
            failures.append("a 3D mesh transformed into a drawable that is not one lit as it is")
    # 2D effects draw on 3D content too, and keep it a Primitive3D.
    soft = scene.geometry.sphere(0.5).shadow(module.BLACK, 0.1, -0.1, 0.05).blur(0.1).glow(module.RED)
    if not isinstance(soft, module.Primitive3D):
        failures.append("a 3D primitive with a shadow, blur and glow is no longer a Primitive3D")
    for anim in (soft.animate.blur(0.0), soft.animate.shadow(None)):
        if not isinstance(anim, module.Anim):
            failures.append("a 3D primitive cannot animate its shadow or blur")
    return failures


def validate_mesh_copies_contract(module: object) -> list[str]:
    """Exercise point clouds and copies of a mesh: their lists, plays and errors."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    row = [(x, 0, 0) for x in range(4)]
    column = [(0, y, 0) for y in range(4)]
    cube = scene.geometry.cube(0.3)
    drawables = (
        scene.geometry.points_3d(row),
        scene.geometry.points_3d(column, 0.1, colors=[module.GOLD] * 4, segments=6, rings=4),
        scene.geometry.instances(cube, row, scales=[0.5, (1, 2, 1), 1, 2], rotations=[(0, 0, 1)] * 4),
        scene.geometry.instances(cube, column, colors=[module.BLUE] * 4, keep_mesh=True),
    )
    for drawable in drawables:
        if not isinstance(drawable, module.Primitive3D):
            failures.append("a point cloud or copies did not return a Primitive3D")
        elif not isinstance(drawable.animate.create(), module.Anim):
            failures.append("copies cannot animate their creation")
    for morph in (
        drawables[0].animate.transform_to(drawables[1]),
        drawables[2].animate.transform_to(drawables[3]),
        drawables[0].animate.transform_to(drawables[2]),
    ):
        if not isinstance(morph, module.Anim):
            failures.append("copies cannot transform into as many copies")
    other = module.Scene(frame=(16, 9))
    rod = scene.geometry.line_3d((0, 0, 0), (1, 0, 0))
    invalid_calls = (
        lambda: scene.geometry.points_3d([]),
        lambda: scene.geometry.points_3d(row, 0.0),
        lambda: scene.geometry.points_3d(row, colors=[module.GOLD]),
        lambda: scene.geometry.points_3d([(float("nan"), 0, 0)]),
        lambda: scene.geometry.instances(cube, []),
        lambda: scene.geometry.instances(cube, row, scales=[1.0]),
        lambda: scene.geometry.instances(drawables[2], row),
        lambda: scene.geometry.instances(rod, row),
        lambda: scene.geometry.instances(scene.geometry.circle(1.0), row),
        lambda: scene.geometry.instances(other.geometry.cube(1.0), row),
        lambda: drawables[0].animate.transform_to(scene.geometry.points_3d(row[:3])),
        lambda: drawables[0].animate.transform_to(cube),
    )
    for call in invalid_calls:
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("a point cloud or copies accepted an invalid argument")
    try:
        scene.geometry.instances(cube, row, scales=["big"] * 4)
    except TypeError:
        pass
    else:
        failures.append("Geometry.instances accepted a scale that is neither a number nor a triple")
    return failures


def validate_gltf_contract(module: object) -> list[str]:
    """Import the sample wolf: its nodes, animations, plays and errors."""
    failures: list[str] = []
    assets = ROOT / "docs/fixtures/assets"
    scene = module.Scene(frame=(16, 9))
    wolf = scene.media.gltf(str(assets / "Wolf.glb"))
    animations = wolf.animations()
    expected = ["Death", "Headbutt", "Idle", "Idle_Eating", "Jump_Loop", "Jump_Start", "Run", "Walk"]
    if list(animations) != expected:
        failures.append(f"the wolf's animations are {animations!r}")
    elif not all(duration > 0 for duration in animations.values()):
        failures.append("a glTF animation has no duration")
    if not {"Wolf", "Head", "Tail"} <= set(wolf.parts()):
        failures.append(f"the wolf's nodes are not among its parts: {wolf.parts()!r}")
    if not isinstance(wolf.animation("Walk", loop=True, transition=0.4), module.Anim):
        failures.append("Drawable.animation does not return an Anim")
    if scene.geometry.cube(1.0).animations():
        failures.append("a drawable that is not a glTF model has animations")
    copy = wolf.copy()
    if list(copy.animations()) != list(animations) or copy.parts() != wolf.parts():
        failures.append("Drawable.copy lost the glTF nodes or animations")
    for expected_error, operation in (
        (KeyError, lambda: wolf.animation("Swim")),
        (TypeError, lambda: scene.geometry.cube(1.0).animation("Walk")),
        (ValueError, lambda: wolf.animation("Walk", speed=0)),
        (ValueError, lambda: wolf.animation("Walk", transition=-1)),
        (ValueError, lambda: wolf.animation("Walk", duration=float("nan"))),
        (FileNotFoundError, lambda: scene.media.gltf(str(assets / "missing.glb"))),
        (ValueError, lambda: scene.media.gltf(str(assets / "Wolf.glb"), scene=3)),
        (ValueError, lambda: scene.media.gltf(str(assets / "Wolf.glb"), scene="Nowhere")),
        (RuntimeError, lambda: scene.media.gltf(str(assets / "robot.svg"))),
        (TypeError, lambda: scene.media.gltf(str(assets / "Wolf.glb"), scene=1.5)),
    ):
        if not raises_error(expected_error, operation):
            failures.append(f"a glTF call did not raise {expected_error.__name__}")
    failures.extend(validate_morph_target_contract(module, scene, assets))
    return failures


def validate_morph_target_contract(module: object, scene: object, assets: Path) -> list[str]:
    """Name, set and animate the morph targets of the sample ball."""
    failures: list[str] = []
    blob = scene.media.gltf(str(assets / "Blob.glb"))
    if blob.morph_targets() != ("Squash", "Spikes", "Lean"):
        failures.append(f"the ball's morph targets are {blob.morph_targets()!r}")
    if blob.part("Blob").morph_targets() != blob.morph_targets():
        failures.append("a glTF node does not list its mesh's morph targets")
    if blob.copy().morph_targets() != blob.morph_targets():
        failures.append("Drawable.copy lost the glTF morph targets")
    if scene.media.gltf(str(assets / "Wolf.glb")).morph_targets() != ():
        failures.append("a model without morph targets lists some")
    if blob.morph("Squash", 0.4).morph("Spikes", 1.5) is not blob:
        failures.append("Drawable.morph did not return the same drawable")
    if not isinstance(blob.animate.morph("Lean", -1.0).morph("Squash", 0.0).scale_to(1.2), module.Anim):
        failures.append("Anim.morph does not combine with other property targets")
    for expected_error, operation in (
        (KeyError, lambda: blob.morph("Twist", 1.0)),
        (KeyError, lambda: blob.animate.morph("Twist", 1.0)),
        (TypeError, lambda: scene.geometry.cube(1.0).morph("Squash", 1.0)),
        (TypeError, lambda: scene.geometry.cube(1.0).animate.morph("Squash", 1.0)),
        (ValueError, lambda: blob.morph("Squash", float("nan"))),
        (ValueError, lambda: blob.animate.morph("Squash", float("inf"))),
    ):
        if not raises_error(expected_error, operation):
            failures.append(f"a morph target call did not raise {expected_error.__name__}")
    return failures


def validate_transparency_3d_contract(module: object) -> list[str]:
    """Choose how translucent 3D content blends."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    if scene.geometry.transparency_3d("order_independent", layers=6) is not None:
        failures.append("Geometry.transparency_3d returned a value")
    scene.geometry.transparency_3d()
    for operation in (
        lambda: scene.geometry.transparency_3d("depth_peeling"),
        lambda: scene.geometry.transparency_3d("order_independent", layers=0),
        lambda: scene.geometry.transparency_3d("order_independent", layers=17),
    ):
        if not raises_error(ValueError, operation):
            failures.append("a transparency_3d call did not raise ValueError")
    return failures


def validate_spot_light_contract(module: object) -> list[str]:
    """Aim spot lights and reject cones they cannot shine in."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    spot = scene.geometry.light_3d("spot", target=(0, -1, 0), angle=0.4, softness=0.5)
    if not isinstance(spot.move_to_3d(0, 4, 2), module.Drawable):
        failures.append("a spot light does not move as a drawable")
    for operation in (
        lambda: scene.geometry.light_3d("spot", angle=0.0),
        lambda: scene.geometry.light_3d("spot", angle=1.5),
        lambda: scene.geometry.light_3d("spot", softness=1.5),
        lambda: scene.geometry.light_3d("spot", target=(0, float("nan"), 0)),
        lambda: scene.geometry.light_3d("lamp"),
    ):
        if not raises_error(ValueError, operation):
            failures.append("a light_3d call did not raise ValueError")
    return failures


def validate_fields_3d_contract(module: object) -> list[str]:
    """Draw scalar fields as isosurfaces and volumes."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    ball = lambda x, y, z: x * x + y * y + z * z  # noqa: E731
    shell = scene.geometry.isosurface(ball, 0.5, resolution=12)
    if not isinstance(shell, module.Primitive3D):
        failures.append("Geometry.isosurface did not return a Primitive3D")
    values = [[[x + y + z for z in range(4)] for y in range(4)] for x in range(4)]
    if not isinstance(scene.geometry.isosurface(values, 4.5), module.Primitive3D):
        failures.append("Geometry.isosurface did not take a 3D array of values")
    cloud = scene.geometry.volume(ball, resolution=(8, 6, 4), opacity=(0.0, 0.5, 1.0), density=2.0)
    if not isinstance(cloud, module.Drawable):
        failures.append("Geometry.volume did not return a Drawable")
    for operation in (
        lambda: scene.geometry.isosurface(ball, 5.0, resolution=8),
        lambda: scene.geometry.isosurface(ball, resolution=1),
        lambda: scene.geometry.isosurface(ball, x_range=(1.0, -1.0)),
        lambda: scene.geometry.isosurface([[1.0, 2.0]], 1.5),
        lambda: scene.geometry.volume(ball, resolution=8, opacity=(1.0,)),
        lambda: scene.geometry.volume(ball, resolution=8, opacity=(0.0, 2.0)),
        lambda: scene.geometry.volume(ball, resolution=8, density=-1.0),
        lambda: scene.geometry.volume(ball, resolution=8, value_range=(1.0, 1.0)),
    ):
        if not raises_error(ValueError, operation):
            failures.append("an isosurface or volume call did not raise ValueError")
    return failures


def validate_deform_contract(module: object) -> list[str]:
    """A displacement field deforms a drawable and its members, eased or scaled by a parameter."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    top = scene.geometry.circle(0.1).move_to_3d(0.0, 2.0, 0.0)
    bottom = scene.geometry.circle(0.1).move_to_3d(0.0, 0.0, 0.0)
    beam = scene.geometry.line_3d(top, bottom, 0.05)
    column = scene.geometry.cylinder(0.2, 2.0).move_to_3d(2.0, 1.0, 0.0)
    model = scene.geometry.group(top, bottom, beam, column)
    if model.deform(lambda x, y, z: (0.1 * y, 0.0, 0.0)) is not model:
        failures.append("Drawable.deform did not return the drawable")
    sway = model.animate.deform(lambda x, y, z: (0.3 * y, 0.0, 0.0))
    if not isinstance(sway, module.Anim):
        failures.append("animate.deform did not return an Anim")
    scene.play(sway.duration(0.5))
    scene.play(model.animate.deform(None).duration(0.3))
    amplitude = scene.viz.parameter(0.0)
    model.deform(lambda x, y: (y, 0.0), amount=amplitude)
    scene.play(amplitude.animate.set(0.5).duration(0.4))
    fresh = scene.geometry.group(scene.geometry.circle(0.1))
    fresh.deform(lambda x, y, z: (0.0, 0.0, 0.0), samples=(3, 3, 1), region=((-1, -1, 0), (1, 1, 0)))
    for description, call, error in (
        ("a field that is not callable", lambda: model.deform(5), TypeError),
        ("a field of the wrong length", lambda: model.deform(lambda x, y, z: (1.0, 2.0)), ValueError),
        ("a field that is not finite", lambda: model.deform(lambda x, y, z: (math.nan, 0.0, 0.0)), ValueError),
        ("zero samples", lambda: scene.geometry.group(scene.geometry.circle(0.1)).deform(lambda x, y, z: (0, 0, 0), samples=0), ValueError),
        ("two samples", lambda: scene.geometry.group(scene.geometry.circle(0.1)).deform(lambda x, y, z: (0, 0, 0), samples=(1, 2)), TypeError),
        ("an inverted region", lambda: scene.geometry.group(scene.geometry.circle(0.1)).deform(lambda x, y, z: (0, 0, 0), region=((1, 1, 1), (0, 0, 0))), ValueError),
    ):
        if not raises_error(error, call):
            failures.append(f"deform accepted {description}")
    return failures


def validate_in_3d_contract(module: object) -> list[str]:
    """Exercise 2D drawables placed in the 3D world."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    text = scene.text("HOLA")
    if text.in_3d() is not text:
        failures.append("Drawable.in_3d did not return the same drawable")
    lit = scene.text.equation("e^(i pi)").in_3d(module.Material3D.matte(module.BLUE))
    if not isinstance(lit.rotate_to_3d(-1.0, 0.0, 0.0).move_to_3d(0.0, 1.0, -2.0), module.Drawable):
        failures.append("a drawable placed in 3D does not move and turn in 3D")
    group = scene.geometry.group([scene.geometry.square(1.0), scene.geometry.circle(0.5)]).in_3d()
    if not isinstance(group, module.Drawable):
        failures.append("a group cannot be placed in 3D")
    # A drawing laid on a plane of the model.
    plan = scene.geometry.square(1.0)
    if plan.in_3d(plane="xz", origin=(0.0, 5.0, 0.0)) is not plan:
        failures.append("Drawable.in_3d(plane=, origin=) did not return the same drawable")
    scene.geometry.square(1.0).in_3d(plane=((0, 1, 0), (0, 0, 1)), origin=(2.0, 0.0, 0.0))
    for call, error in (
        (lambda: scene.geometry.square(1.0).in_3d(plane="xw"), ValueError),
        (lambda: scene.geometry.square(1.0).in_3d(plane=((1, 0, 0), (2, 0, 0))), ValueError),
        (lambda: scene.geometry.square(1.0).in_3d(plane=3), TypeError),
        (lambda: scene.geometry.square(1.0).in_3d(origin=(math.nan, 0.0, 0.0)), ValueError),
    ):
        if not raises_error(error, call):
            failures.append(f"in_3d(plane=, origin=) did not raise {error.__name__} for a bad value")
    # A world with z up: camera states and orbits take z as their up.
    upright = module.Scene(frame=(16, 9), up="z")
    front = upright.camera.state_orbit((0.0, 0.0, 0.0), 0.0, 0.0, distance=10.0)
    above, right = upright.camera.project((0.0, 0.0, 1.0), front), upright.camera.project((1.0, 0.0, 0.0), front)
    if not (above[1] > 0.1 and abs(above[0]) < 1e-6 and right[0] > 0.1):
        failures.append(f"an orbit with z up does not look at the -y front with z up: {above}, {right}")
    look = upright.camera.state_3d((0.0, -10.0, 0.0), (0.0, 0.0, 0.0))
    if not upright.camera.project((0.0, 0.0, 1.0), look)[1] > 0.1:
        failures.append("state_3d in a z-up scene does not take z as its up")
    level = scene.camera.state_orbit((0.0, 0.0, 0.0), 0.0, 0.0, distance=10.0)
    if not scene.camera.project((0.0, 1.0, 0.0), level)[1] > 0.1:
        failures.append("an orbit with y up no longer takes y as its up")
    upright.geometry.cylinder(0.5, 2.0)
    upright.geometry.plane(2.0, 2.0)
    if not raises_error(ValueError, lambda: module.Scene(up="x")):
        failures.append("Scene accepted up='x'")
    tag = scene.text("load").move_to_3d(1.0, 2.0, -3.0)
    if tag.billboard(offset=(0.0, 0.3), anchor="bottom") is not tag:
        failures.append("Drawable.billboard(offset=, anchor=) did not return the same drawable")
    if scene.text("node").billboard(anchor=module.Anchor.LEFT) is None:
        failures.append("Drawable.billboard(anchor=Anchor.LEFT) failed")
    for call, error in (
        (lambda: scene.text("x").billboard(offset=(math.inf, 0.0)), ValueError),
        (lambda: scene.text("x").billboard((0.0, 0.3)), TypeError),
        (lambda: scene.text("x").billboard(anchor="middle-ish"), ValueError),
    ):
        try:
            call()
            failures.append(f"Drawable.billboard did not raise {error.__name__}")
        except error:
            pass
    return failures


def validate_camera_framing_contract(module: object) -> list[str]:
    """Exercise screen_offset and reactive coordinates of the 3D camera."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    camera = scene.camera
    camera.perspective(0.8)
    if camera.screen_offset(-3.0, 0.5) is None:
        failures.append("Camera.screen_offset did not return the camera")
    if not isinstance(camera.animate.screen_offset(2.0, 0.0), module.Anim):
        failures.append("CameraAnimation.screen_offset did not return an Anim")
    state = camera.state_3d((0, 2, 10), (0, 0, 0), screen_offset=(-3.0, 0.0))
    if not isinstance(camera.animate.to(state), module.Anim):
        failures.append("a state_3d with screen_offset cannot be animated to")
    yaw = scene.viz.parameter(0.0)
    eye = (
        module.computed(lambda a: 12 * math.sin(a), inputs=[yaw]),
        4.0,
        module.computed(lambda a: 12 * math.cos(a), inputs=[yaw]),
    )
    tilt = (module.computed(lambda a: 0.2 * a, inputs=[yaw]), 1.0, 0.0)
    shift = (module.computed(lambda a: -2.0 * a, inputs=[yaw]), 0.0)
    if camera.bind_3d(eye=eye, target=(0, 0, 0), up=tilt, screen_offset=shift) is None:
        failures.append("Camera.bind_3d did not take reactive coordinates")
    if not isinstance(camera.animate.look_at(eye, (0, yaw, 0)), module.Anim):
        failures.append("CameraAnimation.look_at did not take reactive coordinates")
    other = module.Scene(frame=(16, 9))
    foreign = other.viz.parameter(1.0)
    for call, error in (
        (lambda: camera.screen_offset(math.nan, 0.0), ValueError),
        (lambda: camera.state_3d((0, 2, 10), (0, 0, 0), screen_offset=(math.inf, 0)), ValueError),
        (lambda: camera.bind_3d(eye=(foreign, 1.0, 2.0)), ValueError),
        (lambda: camera.bind_3d(target=(0, 0, 0), up=(0, 0, 0)), ValueError),
        (lambda: camera.bind_3d(eye=("a", 1.0, 2.0)), TypeError),
    ):
        try:
            call()
            failures.append(f"camera framing did not raise {error.__name__}")
        except error:
            pass
    return failures


def validate_camera_shots_contract(module: object) -> list[str]:
    """Exercise orbit shots, orbit moves and cameras scoped to a segment."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    camera = scene.camera
    scene.segment("model")
    plan = camera.state_orbit((0, 0, 0), 0.0, math.pi / 2, scale=0.6)
    corner = camera.state_orbit(
        (0, 1, 0), math.radians(35), math.radians(25), distance=12.0, screen_offset=(-3, 0)
    )
    for state in (plan, corner):
        if not isinstance(state, module.CameraState):
            failures.append("Camera.state_orbit did not return a CameraState")
    x, y = camera.project((0, 1, 0), corner)
    if abs(x + 3.0) > 1e-6 or abs(y) > 1e-6:
        failures.append(f"an orbit shot's target is not at its screen offset: {(x, y)}")
    if not isinstance(camera.animate.to(corner, path="orbit"), module.Anim):
        failures.append("CameraAnimation.to(path='orbit') did not return an Anim")
    rig = camera.bind_3d(eye=(6, 4, 10), target=(0, 0, 0), scope="segment")
    if not isinstance(rig, module.CameraConstraint):
        failures.append("Camera.bind_3d(scope='segment') did not return a CameraConstraint")
    if camera.bind_2d(center=(1, 0), scope="segment") is None:
        failures.append("Camera.bind_2d(scope='segment') did not return a CameraConstraint")
    scene.wait(0.5)
    scene.stop("model-end")
    if scene.segment("flat", module.Transition.cross_fade(0.4), camera="reset") is None:
        failures.append("Scene.segment(camera='reset') did not return a Segment")
    scene.wait(0.5)
    from gaanim import Section, SectionStep

    step = SectionStep(name="one", build=lambda scene: scene.wait(0.2), camera="reset")
    section = Section("shots", [step], camera="keep")
    if step.camera != "reset" or section.camera != "keep":
        failures.append("Section and SectionStep did not keep their camera")
    if len(section.build(scene)) != 1:
        failures.append("a Section with a camera did not build its step")
    for call, error in (
        (lambda: camera.state_orbit((0, 0, 0), 0.0, 0.2), ValueError),
        (lambda: camera.state_orbit((0, 0, 0), 0.0, 0.2, distance=4.0, scale=1.0), ValueError),
        (lambda: camera.state_orbit((0, 0, 0), 0.0, 0.2, scale=-1.0), ValueError),
        (lambda: camera.state_orbit((0, 0, 0), 0.0, 0.2, distance=4.0, up=(0, 0, 0)), ValueError),
        (lambda: camera.animate.to(corner, path="arc"), ValueError),
        (lambda: camera.bind_3d(eye=(6, 4, 10), scope="slide"), ValueError),
        (lambda: scene.segment("bad", camera="off"), ValueError),
        (lambda: SectionStep(name="two", build=lambda scene: None, camera="off"), ValueError),
        (lambda: Section("bad", [step], camera="off"), ValueError),
    ):
        try:
            call()
            failures.append(f"camera shots did not raise {error.__name__}")
        except error:
            pass
    return failures


def validate_deg_contract(module: object) -> list[str]:
    """Exercise deg(), which converts degrees to radians for angle parameters."""
    failures: list[str] = []
    if module.deg(180) != math.pi or module.deg(-45.0) != math.radians(-45.0):
        failures.append("deg() did not convert degrees to radians")
    if not isinstance(module.deg(90), float):
        failures.append("deg() of a number did not return a float")
    scene = module.Scene(frame=(16, 9))
    angle = scene.viz.parameter(30.0)
    sources = {
        "Parameter": angle,
        "Variable": scene.viz.variable(10.0, label="$k$"),
        "Computed": module.computed(lambda value: value, inputs=[angle]),
        "scene.time": scene.time,
    }
    for name, source in sources.items():
        if not isinstance(module.deg(source), module.Computed):
            failures.append(f"deg() of a {name} did not return Computed")
    needle = scene.geometry.rect(2.0, 0.1).rotate_to(module.deg(angle))
    card = scene.geometry.square(1.0).rotate_to_3d(module.deg(-30), module.deg(angle), 0)
    if not isinstance(needle, module.Drawable) or not isinstance(card, module.Drawable):
        failures.append("rotations did not take angles from deg()")
    for value, error in (("90", TypeError), (math.inf, ValueError)):
        try:
            module.deg(value)
            failures.append(f"deg() accepted {value!r}")
        except error:
            pass
    foreign = module.deg(module.Scene().viz.parameter(1.0))
    try:
        needle.rotate_to(foreign)
        failures.append("deg() let a parameter of another Scene through")
    except ValueError:
        pass
    return failures


def validate_matrix_contract(module: object) -> list[str]:
    """Exercise matrix construction, selectors, ordering, and mutations."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    matrix = scene.viz.matrix([[1, 2, 3], [4, 5, 6]], delimiters="parentheses")
    if matrix.shape != (2, 3):
        failures.append("Scene.matrix returned the wrong shape")
    if not isinstance(matrix[0, 0], module.Drawable):
        failures.append("a matrix cell is not a Drawable")
    if matrix[1, :].coordinates != ((1, 0), (1, 1), (1, 2)):
        failures.append("matrix row selection returned wrong coordinates")
    if matrix.diagonal().coordinates != ((0, 0), (1, 1)):
        failures.append("matrix diagonal selection returned wrong coordinates")
    ordered = matrix.entries.animate.write(order="spiral_in", stagger=0.01).duration(0.1)
    if len(ordered) != 6 or not all(isinstance(animation, module.Anim) for animation in ordered):
        failures.append("matrix ordered animation did not return one Anim per cell")
    if hasattr(matrix.entries.animate, "color") or hasattr(matrix.entries.animate, "ease"):
        failures.append("matrix selection animation still exposes legacy styling or easing")
    target = scene.viz.matrix([[1, 2, 3], [4, 5, 7]])
    morph = matrix.morph_to(target, stagger=0.01).duration(0.2).easing(module.Easing.SMOOTH)
    if not isinstance(morph, type(ordered)):
        failures.append("Matrix.morph_to did not return a configurable compound animation")
    try:
        matrix.morph_to(target, duration=0.2)
    except TypeError:
        pass
    else:
        failures.append("Matrix.morph_to still accepts an embedded duration")
    random_a = module.MatrixOrder.order(2, 3, matrix.entries.coordinates, "random", 7)
    random_b = module.MatrixOrder.order(2, 3, matrix.entries.coordinates, "random", 7)
    if random_a != random_b:
        failures.append("matrix random order is not reproducible")
    replacement = matrix.set(0, 1, "x")
    if not isinstance(replacement, module.Drawable):
        failures.append("Matrix.set did not return the replacement Drawable")
    if matrix.place(scene.layout.safe) is not matrix:
        failures.append("Matrix.place returned its layout box instead of the Matrix")
    root = matrix.drawable
    matrix.insert_row(0, [0, 0, 0]).become([[1, 2], [3, 4]])
    if matrix.drawable is not root or matrix.shape != (2, 2):
        failures.append("Matrix edits replaced the root that keeps its place")
    try:
        scene.viz.matrix([[1, 2], [3]])
    except ValueError:
        pass
    else:
        failures.append("Scene.matrix accepted ragged data")
    return failures


def validate_matrix_logical_units(module: object) -> list[str]:
    """Keep matrix spacing and delimiters in logical units so small matrices fit the frame.

    Pixel-sized defaults (24-unit gaps, 180-unit brackets) once pushed every
    entry of a 3x3 matrix outside a 16x9 frame and drew a frame-filling
    parenthesis for a 2x2 one.
    """
    failures: list[str] = []
    matrix_module = importlib.import_module("gaanim.matrix")
    tree = ast.parse(STUB.read_text(encoding="utf-8"), filename=str(STUB))
    documented: dict[str, float] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "Visualization":
            for member in node.body:
                if isinstance(member, ast.FunctionDef) and member.name == "matrix":
                    for arg, default in zip(member.args.kwonlyargs, member.args.kw_defaults):
                        if isinstance(default, ast.Constant) and isinstance(default.value, float):
                            documented[arg.arg] = default.value
    frame_width, frame_height = 16.0, 9.0
    scene = module.Scene(frame=(frame_width, frame_height))
    for size in (2, 3):
        data = [[row * size + column + 1 for column in range(size)] for row in range(size)]
        for delimiters, glyph in (("brackets", "["), ("parentheses", "(")):
            matrix = scene.viz.matrix(
                data,
                delimiters=delimiters,
                row_labels=[f"r_{row}" for row in range(size)],
                column_labels=[f"c_{column}" for column in range(size)],
            )
            options = matrix._options
            for name in ("row_gap", "column_gap", "delimiter_gap"):
                expected = documented.get(name)
                if expected is None:
                    failures.append(f"Visualization.matrix stub does not document a {name} default")
                elif not math.isclose(options[name], expected):
                    failures.append(
                        f"matrix default {name}={options[name]} differs from the documented {expected}"
                    )
            def measure(text):
                bounds = text.bounds()
                return bounds.width, bounds.height

            delimiter_width, delimiter_height = measure(
                scene.text(glyph, size=matrix_module._auto_delimiter_size(size, options))
            )
            cells = [measure(scene.text(f"${value}$")) for row in data for value in row]
            cell_width = max(width for width, _ in cells)
            cell_height = max(height for _, height in cells)
            label_width = measure(scene.text("$r_0$"))[0]
            extent_width = (
                label_width + 2 * delimiter_width + size * cell_width + (size + 2) * options["column_gap"]
            )
            extent_height = max(
                delimiter_height,
                (size + 1) * cell_height + size * options["row_gap"],
            )
            label = f"{size}x{size} {delimiters} matrix"
            if not extent_width < frame_width / 2 or not extent_height < frame_height / 2:
                failures.append(
                    f"a default {label} spans about {extent_width:.2f}x{extent_height:.2f} "
                    f"units, beyond half of a {frame_width:g}x{frame_height:g} frame"
                )
            if delimiter_height < size * cell_height:
                failures.append(f"the automatic delimiter of a {label} is shorter than its entries")
    return failures


def validate_python_module_stubs() -> list[str]:
    """The stubs of the pure-Python modules declare what their code takes.

    For every public class and function a stub declares that the code
    defines (a stub may name a type only for typing, as ``TailwindPalette``):
    a dataclass's fields, a class's constructor parameters and a function's
    parameters match the code's, by name and kind. Every public type alias
    of the code (a ``Literal`` or a union) is declared too.
    """
    import dataclasses
    import importlib
    import inspect
    import types

    def stub_parameters(function: ast.FunctionDef) -> list[str]:
        arguments = function.args
        names = [arg.arg for arg in arguments.posonlyargs + arguments.args]
        if arguments.vararg is not None:
            names.append("*" + arguments.vararg.arg)
        names += [f"{arg.arg}=" for arg in arguments.kwonlyargs]
        if arguments.kwarg is not None:
            names.append("**" + arguments.kwarg.arg)
        return [name for name in names if name not in ("self", "cls")]

    def code_parameters(function: object) -> list[str]:
        names = []
        for parameter in inspect.signature(function).parameters.values():
            if parameter.name in ("self", "cls"):
                continue
            prefix, suffix = {
                inspect.Parameter.VAR_POSITIONAL: ("*", ""),
                inspect.Parameter.VAR_KEYWORD: ("**", ""),
                inspect.Parameter.KEYWORD_ONLY: ("", "="),
            }.get(parameter.kind, ("", ""))
            names.append(prefix + parameter.name + suffix)
        return names

    failures: list[str] = []
    for module_name in ("sections", "templates", "matrix", "colors", "pointer", "timeline"):
        stub = STUB.with_name(f"{module_name}.pyi")
        tree = ast.parse(stub.read_text(encoding="utf-8"), filename=str(stub))
        code = importlib.import_module(f"gaanim.{module_name}")
        declared: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.Assign):
                declared.update(target.id for target in node.targets if isinstance(target, ast.Name))
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                declared.add(node.target.id)
            elif isinstance(node, (ast.ClassDef, ast.FunctionDef)):
                declared.add(node.name)
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef)) or node.name.startswith("_"):
                continue
            where = f"{module_name}.pyi {node.name}"
            runtime = getattr(code, node.name, None)
            if runtime is None:
                continue
            if isinstance(node, ast.FunctionDef):
                if stub_parameters(node) != code_parameters(runtime):
                    failures.append(
                        f"{where} takes {stub_parameters(node)}, the code {code_parameters(runtime)}"
                    )
            elif dataclasses.is_dataclass(runtime):
                fields = [
                    member.target.id
                    for member in node.body
                    if isinstance(member, ast.AnnAssign) and isinstance(member.target, ast.Name)
                ]
                expected = [field.name for field in dataclasses.fields(runtime)]
                if fields != expected:
                    failures.append(f"{where} has fields {fields}, the code {expected}")
            else:
                init = next(
                    (
                        member
                        for member in node.body
                        if isinstance(member, ast.FunctionDef) and member.name == "__init__"
                    ),
                    None,
                )
                if init is not None and stub_parameters(init) != code_parameters(runtime.__init__):
                    failures.append(
                        f"{where}.__init__ takes {stub_parameters(init)}, "
                        f"the code {code_parameters(runtime.__init__)}"
                    )
        for name, value in vars(code).items():
            if name.startswith("_") or name in declared:
                continue
            origin = typing.get_origin(value)
            if origin is typing.Literal or origin in (typing.Union, types.UnionType):
                failures.append(f"{module_name}.pyi does not declare the alias {name}")
    return failures


def validate_matrix_stub_typing() -> list[str]:
    """Keep the matrix facade drawable-compatible and derivations specialized."""
    matrix_stub = STUB.with_name("matrix.pyi")
    tree = ast.parse(matrix_stub.read_text(encoding="utf-8"), filename=str(matrix_stub))
    matrix_class = next(
        (node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Matrix"),
        None,
    )
    if matrix_class is None:
        return ["matrix.pyi does not declare Matrix"]
    failures: list[str] = []
    if not any(isinstance(base, ast.Name) and base.id == "Drawable" for base in matrix_class.bases):
        failures.append("Matrix stub does not expose delegated Drawable methods")
    algebra_methods = {
        "add", "subtract", "matmul", "hadamard", "scale_by", "transpose",
        "determinant", "inverse", "rank", "trace", "rref", "lu", "qr", "eigen",
    }
    for member in matrix_class.body:
        if isinstance(member, ast.FunctionDef) and member.name in algebra_methods:
            if not isinstance(member.returns, ast.Subscript):
                failures.append(f"Matrix.{member.name} returns an unspecialized MatrixDerivation")
    return failures


def validate_camera_view_contract(module) -> list[str]:
    """Closed shapes show a second camera; views pan, zoom, pop and follow."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    frame = scene.geometry.rect(1.6, 0.9).move_to(-4, 0)
    marker = scene.geometry.dot(0.1).view_layer("xray")
    screen = scene.geometry.rounded_rect(6.4, 3.6, 0.2).move_to(3, 0)
    zoom = scene.viz.parameter(2.0)
    views = {
        "defaults": screen.camera_view(frame),
        "fit/exclude": screen.camera_view(frame, fit="cover", exclude=[marker]),
        "color background": screen.camera_view(frame, background="#101820"),
        "brush background": screen.camera_view(frame, background=module.Brush.solid(module.BLUE)),
        "no background": screen.camera_view(frame, background=None, fit="stretch"),
        "explicit zoom": scene.geometry.circle(0.5).camera_view(center=(1, 1), zoom=3, layers=["xray"]),
        "parameter zoom": scene.geometry.circle(0.5).camera_view(frame, zoom=zoom),
        "inset": scene.camera.inset(frame, zoom=4, at=module.Anchor.TOP_LEFT),
        "fixed circle inset": scene.camera.inset((1, 1), shape="circle", at=(5, -2), fixed=True, connectors=False),
        "following inset": scene.camera.inset(frame.anchor_point(module.Anchor.CENTER), follow=True),
    }
    for label, view in views.items():
        if not isinstance(view, module.CameraView):
            failures.append(f"camera view ({label}) is not a CameraView")
            continue
        if not isinstance(view.screen, module.Drawable) or not isinstance(view.frame, module.Drawable):
            failures.append(f"CameraView ({label}) lost its screen or frame")
        animate = view.animate
        for name, anim in (
            ("pan_to", animate.pan_to(1, 0)),
            ("pan_to endpoint", animate.pan_to(marker)),
            ("rotate_to", animate.rotate_to(0.2)),
            ("pop_out", animate.pop_out()),
            ("pop_in", animate.pop_in()),
            ("zoom_to", animate.zoom_to(5)),
        ):
            if not isinstance(anim, module.Anim):
                failures.append(f"CameraView.animate.{name} ({label}) did not return Anim")
        if view.pan_to(0.5, 0.5).zoom_to(3).rotate_to(0.1) is not view:
            failures.append(f"CameraView setters ({label}) must return the view")
    if len(views["inset"].connectors) != 2 or views["fixed circle inset"].connectors:
        failures.append("Camera.inset created the wrong connectors")
    if not isinstance(views["explicit zoom"].zoom, module.Computed):
        failures.append("an explicit CameraView.zoom must be a Computed")
    if not isinstance(views["parameter zoom"].zoom, module.Parameter):
        failures.append("a Parameter CameraView.zoom must return the Parameter")
    if views["defaults"].follow(marker) is not views["defaults"]:
        failures.append("CameraView.follow must return the view")
    if not isinstance(screen.no_camera_view(), module.Drawable):
        failures.append("Drawable.no_camera_view did not return Drawable")
    if not isinstance(marker.view_layer(None), module.Drawable):
        failures.append("Drawable.view_layer did not return Drawable")
    foreign = module.Scene(frame=(16, 9)).geometry.rect(1, 1)
    for label, call in (
        ("text screen", lambda: scene.text("zoom").camera_view(frame)),
        ("group screen", lambda: scene.geometry.group([marker]).camera_view(frame)),
        ("own frame", lambda: screen.camera_view(screen)),
        ("foreign frame", lambda: screen.camera_view(foreign)),
        ("foreign exclude", lambda: screen.camera_view(frame, exclude=[foreign])),
        ("unknown fit", lambda: screen.camera_view(frame, fit="fill")),
        ("unknown background", lambda: screen.camera_view(frame, background="scene")),
        ("frame and center", lambda: screen.camera_view(frame, center=(0, 0))),
        ("zero zoom", lambda: screen.camera_view(zoom=0)),
        ("empty layer", lambda: screen.camera_view(frame, layers=[" "])),
        ("empty view layer", lambda: marker.view_layer("")),
        ("frame-sized zoom readout", lambda: views["defaults"].zoom),
        ("negative zoom_to", lambda: views["defaults"].zoom_to(-1)),
        ("unknown inset shape", lambda: scene.camera.inset(frame, shape="star")),
        ("zero inset size", lambda: scene.camera.inset(frame, size=0)),
        ("reactive inset target", lambda: scene.camera.inset(scene.geometry.offset_point((0, 0), 1, 1))),
    ):
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append(f"camera views accepted a {label}")
    return failures


def validate_vector_geometry_contract(module) -> list[str]:
    """Exercise the public varargs, clipping, and fill-level contracts."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    left = scene.geometry.circle(60).move_to(-25, 0)
    right = scene.geometry.circle(60).move_to(25, 0)

    for name, result in (
        ("union", scene.geometry.union(left, right)),
        ("intersection", scene.geometry.intersection(left, right)),
        ("difference", scene.geometry.difference(left, right)),
        ("xor", scene.geometry.xor(left, right)),
    ):
        if not isinstance(result, module.Drawable):
            failures.append(f"Scene.{name} did not return Drawable")

    live = scene.geometry.union(left, right, live=True)
    try:
        live.move_to(0, 0)
    except ValueError:
        pass
    else:
        failures.append("live boolean accepted an independent position")

    clipped = scene.geometry.rect(100, 80).clip(left, invert=True)
    if not isinstance(clipped, module.Drawable):
        failures.append("Drawable.clip(invert=True) did not return Drawable")

    level = scene.geometry.fill_level(left.opacity(0), module.BLUE, 0.25, keep_outline=True)
    if not isinstance(level.set_fill_level(0.5), module.Drawable):
        failures.append("Drawable.set_fill_level did not return Drawable")
    if not isinstance(level.animate.fill_level(0.75), module.Anim):
        failures.append("Anim.fill_level did not return Anim")

    for align in ("inside", "center", "outside"):
        if not isinstance(scene.geometry.rect(1, 1).stroke(module.WHITE, 0.1, align=align), module.Drawable):
            failures.append(f"Drawable.stroke(align={align!r}) did not return Drawable")
    halo = scene.text("halo").stroke(module.WHITE, 0.1, align="outside")
    if not isinstance(halo, module.Text):
        failures.append("Text.stroke(align='outside') did not return Text")

    for call in (
        lambda: scene.geometry.union(left),
        lambda: scene.geometry.fill_level(left, module.BLUE, -0.1),
        lambda: level.animate.fill_level(1.1),
        lambda: scene.geometry.rect(1, 1).stroke(module.WHITE, 0.1, align="outer"),
    ):
        try:
            call()
        except ValueError:
            pass
        else:
            failures.append("vector geometry API accepted invalid input")
    return failures


def validate_composable_properties_contract(module) -> list[str]:
    """Exercise ownership, bindings and custom validation through the real host."""
    failures: list[str] = []

    def rejected(label, action, errors=(ValueError, TypeError, RuntimeError)):
        try:
            action()
        except errors:
            return
        failures.append(label)

    scene = module.Scene()
    radius = scene.viz.parameter(1.0)
    area = module.computed(lambda r: r*r, inputs=[radius])
    doubled = module.computed(lambda a: 2*a, inputs=[area])
    timed = module.computed(lambda a, t: a+t, inputs=[doubled, scene.time])
    scene.viz.readout(timed)
    dot = scene.geometry.circle(0.2).move_to(radius, area).opacity(0.8)
    rejected("relative translation accepted a linked position", lambda: dot.shift_by(1, 0))
    rejected("native animation accepted a linked position", lambda: scene.play(dot.animate.move_to(0, 0)))
    scene.play(dot.animate.opacity(0.5))
    dot.move_to(0, 0)
    scene.play(dot.animate.move_to(radius, area))

    foreign = module.Scene().viz.parameter(1.0)
    hidden_foreign = module.computed(lambda a: a, inputs=[module.computed(lambda a: a, inputs=[foreign])])
    rejected("nested computed bypassed readout ownership", lambda: scene.viz.readout(hidden_foreign))
    rejected("nested computed bypassed setter ownership", lambda: dot.opacity(hidden_foreign))
    rejected("nested computed bypassed animated target ownership", lambda: dot.animate.opacity(hidden_foreign))
    other = module.Scene().geometry.circle(0.2)
    rejected("animated anchor accepted another Scene", lambda: dot.animate.move_to(other.anchor_point()))

    text = scene.text("Reactive")
    if text.move_to(radius, area).opacity(doubled).scale_to(radius) is not text:
        failures.append("reactive text setters lost the Text handle")
    text.move_to(0, 0).opacity(1).scale_to(1)

    native = dot.animate.custom(lambda alpha: {"position": (alpha, alpha*alpha), "opacity": 1-alpha/2}, channels=("position", "opacity"))
    scene.play(module.parallel(native.duration(1), dot.animate.fill(module.BLUE)))
    rejected("custom mixed with a native setter", lambda: dot.animate.custom(lambda a: {"opacity": a}, channels=("opacity",)).opacity(0.5))
    rejected("custom accepted duplicate channels", lambda: dot.animate.custom(lambda a: {"opacity": a}, channels=("opacity", "opacity")))
    rejected("custom accepted unknown channels", lambda: dot.animate.custom(lambda a: {"unknown": a}, channels=("unknown",)))
    rejected("custom accepted a wrong callback signature", lambda: dot.animate.custom(lambda: {}, channels=("opacity",)))

    async def async_callback(alpha):
        return {"opacity": alpha}
    rejected("custom accepted an async callback", lambda: dot.animate.custom(async_callback, channels=("opacity",)))
    for value in ({}, {"opacity": math.nan}, {"opacity": 0.5, "scale": 1.0}):
        rejected("custom accepted invalid callback values", lambda value=value: scene.play(dot.animate.custom(lambda a: value, channels=("opacity",))))

    def mutate_drawable(alpha):
        dot.fill(module.GOLD)
        return {"opacity": 0.5}

    def mutate_parameter(alpha):
        radius.set(9)
        return {"opacity": 0.5}

    def mutate_scene(alpha):
        scene.geometry.circle(0.1)
        return {"opacity": 0.5}

    for callback in (mutate_drawable, mutate_parameter, mutate_scene):
        rejected("custom callback mutated authoring state", lambda callback=callback: scene.play(dot.animate.custom(callback, channels=("opacity",))))
    rejected("custom callback read a locked scene", lambda: scene.play(dot.animate.custom(lambda a: {"opacity": scene.canvas.frame_width}, channels=("opacity",))))
    rejected("custom callback read mutable parameter state", lambda: scene.play(dot.animate.custom(lambda a: {"opacity": radius.current}, channels=("opacity",))))
    if radius.current == 9:
        failures.append("rejected custom callback changed its Parameter")

    paint = module.Brush.linear([module.BLUE, module.GOLD], start=(-1, 0), end=(1, 0))
    scene.play(dot.animate.fill(color=paint).stroke(color=paint, width=0.05))
    target = scene.geometry.circle(0.2).move_to(1, 1)
    scene.play(dot.animate.move_to(target).opacity(1))

    # Entrances and exits multiply a reactive opacity; a fixed target does not.
    for enter in (lambda m: m.animate.fade_in(), lambda m: m.animate.write(), lambda m: m.animate.create()):
        mark = scene.text("=").opacity(module.computed(lambda r: 1 / (1 + r), inputs=[radius]))
        scene.play(enter(mark).duration(0.2))
        scene.play(mark.animate.fade_out().duration(0.2))
    rejected("a fixed opacity target took a reactive opacity over", lambda: scene.play(mark.animate.opacity(0.5)))

    # Vertices travel rigidly, and the count can change.
    corners = [(-1, -0.6), (1, -0.6), (0.3, 1.0)]
    shape = scene.geometry.polygon(corners)
    scene.play(shape.animate.points([(-x, -y) for x, y in corners], path="rigid", about=(0, 0)).duration(0.2))
    scene.play(shape.animate.points([(-1, -1), (1, -1), (1, 1), (-1, 1)], path="rigid").duration(0.2))
    shape.points([(0, 0), (1, 0), (0, 1)])
    rejected("points accepted an unknown path", lambda: shape.animate.points(corners, path="curved"))
    rejected("points accepted about without a rigid path", lambda: shape.animate.points(corners, about=(0, 0)))
    rejected("points accepted an empty list", lambda: shape.animate.points([]))
    return failures


def validate_composition_contract(module) -> list[str]:
    failures: list[str] = []
    for legacy in ("AnimationGroup", "Succession", "LaggedStart"):
        if hasattr(module, legacy):
            failures.append(f"legacy composition helper {legacy} remains public")

    scene = module.Scene(frame=(16, 9))
    dot = scene.geometry.dot(8)
    first = dot.animate.shift_by(20, 0).duration(1.0)
    second = dot.animate.shift_by(20, 0).duration(1.0)
    overlapping = module.parallel(first, second)
    try:
        scene.play(overlapping)
    except ValueError:
        pass
    else:
        failures.append("parallel same-channel animations were not rejected")

    plan = module.sequence(first, second).defaults(easing=module.Easing.LINEAR)
    schedule = plan.schedule()
    if not isinstance(plan, module.Composition):
        failures.append("sequence did not return Composition")
    if not isinstance(schedule, module.Schedule) or schedule.span != 2.0:
        failures.append("sequence schedule did not resolve the expected span")
    if len(schedule.entries) != 2 or schedule.entries[1].start != 1.0:
        failures.append("sequence schedule offsets are incorrect")
    if not isinstance(schedule.entries[0].path, tuple):
        failures.append("ScheduleEntry.path is not immutable")
    scene.play(plan)

    single = scene.geometry.circle(6).animate.fade_in().duration(0.1)
    scene.play(single)
    try:
        scene.play(scene.geometry.circle(6).animate.fade_in(), lag=0.1)
    except TypeError:
        pass
    else:
        failures.append("Scene.play still accepts legacy lag=")

    stretched = module.stagger(
        scene.geometry.dot(4).animate.fade_in(),
        scene.geometry.dot(4).animate.fade_in(),
        each=0.5,
    ).stretch(3.0)
    if stretched.schedule().span != 3.0:
        failures.append("Composition.stretch did not produce the requested span")
    return failures


def validate_motion_wave_contract(module) -> list[str]:
    """Keyframes, throw/inertia, speed ramps and path modifiers check their input."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    ball = scene.geometry.circle(0.3).move_to(-3, 0)

    def check(label, ok):
        if not ok:
            failures.append(label)

    check("keyframes accepted times that do not end at 1", raises_error(
        ValueError, lambda: ball.animate.keyframes([0, 0.5], position=[None, (1, 1)])))
    check("keyframes accepted a length mismatch", raises_error(
        ValueError, lambda: ball.animate.keyframes([0, 0.5, 1], position=[None, (1, 1)])))
    check("keyframes accepted two easings for one segment", raises_error(
        ValueError, lambda: ball.animate.keyframes(
            [0, 1], opacity=[1, 0], easing=[module.Easing.LINEAR, module.Easing.SMOOTH])))
    check("keyframes accepted values= on a drawable", raises_error(
        ValueError, lambda: ball.animate.keyframes([0, 1], values=[0, 1])))
    check("keyframes combined with a property setter", raises_error(
        ValueError, lambda: ball.animate.keyframes([0, 1], opacity=[1, 0]).fill(module.RED)))
    check("keyframes rejected repeat", not raises_error(
        Exception, lambda: ball.animate.keyframes([0, 1], opacity=[1, 0]).repeat(2, yoyo=True)))

    throw = ball.animate.throw((0.0, 4.9), gravity=9.8)
    check("throw without a floor did not last until it falls back", abs(module.parallel(throw).schedule().span - 1.0) < 1e-9)
    check("throw accepted a downward start without a floor", raises_error(
        ValueError, lambda: ball.animate.throw((1.0, -1.0))))
    check("throw accepted a start below its floor", raises_error(
        ValueError, lambda: ball.animate.throw((1.0, 1.0), floor=5.0)))
    check("throw accepted restitution 1", raises_error(
        ValueError, lambda: ball.animate.throw((1.0, 1.0), floor=-3.0, restitution=1.0)))
    check("inertia accepted zero friction", raises_error(
        ValueError, lambda: ball.animate.inertia(2.0, friction=0.0)))
    check("inertia accepted a malformed snap", raises_error(
        TypeError, lambda: ball.animate.inertia(2.0, snap=["x"])))

    steps = [scene.geometry.dot(4).animate.fade_in().duration(1.0) for _ in range(2)]
    slow = module.sequence(*steps).speed_ramp(0.5)
    check("speed_ramp(0.5) did not double the span", abs(slow.schedule().span - 4.0) < 1e-9)
    check("speed_ramp accepted a zero speed", raises_error(
        ValueError, lambda: module.sequence(scene.geometry.dot(4).animate.fade_in()).speed_ramp({0.5: 0.0})))
    check("speed_ramp accepted a key outside [0, 1]", raises_error(
        ValueError, lambda: module.sequence(scene.geometry.dot(4).animate.fade_in()).speed_ramp({1.5: 1.0})))
    check("time_remap accepted an overshooting easing", raises_error(
        ValueError, lambda: module.sequence(scene.geometry.dot(4).animate.fade_in()).time_remap(
            module.Easing.back(mode="in_out"))))

    star = scene.geometry.star(5, 1.0, 0.5)
    zigzag = star.modifiers.zigzag(0.0, 3)
    check("zigzag does not name its size", list(zigzag.names) == ["size"])
    check("a modifier animated a number it does not have", raises_error(
        ValueError, lambda: zigzag.animate.radius(0.2)))
    check("modifier animate did not return an Anim", isinstance(zigzag.animate.size(0.1), module.Anim))
    check("pucker_bloat accepted an amount beyond 1", raises_error(
        ValueError, lambda: star.modifiers.pucker_bloat(1.5)))
    check("offset accepted an unknown join", raises_error(
        ValueError, lambda: star.modifiers.offset(0.1, join="square")))
    check("zigzag accepted zero ridges", raises_error(ValueError, lambda: star.modifiers.zigzag(0.1, 0)))
    return failures


def validate_easing_contract(module) -> list[str]:
    failures: list[str] = []
    preset_names = (
        "LINEAR", "SMOOTH", "DOUBLE_SMOOTH", "THERE_AND_BACK",
        "LINGERING", "RUNNING_START", "EXPONENTIAL_DECAY", "NOT_QUITE_THERE",
    )
    curve_names = (
        "QUADRATIC", "CUBIC", "QUARTIC", "QUINTIC", "EXPONENTIAL",
        "SINE", "CIRCULAR", "BACK", "ELASTIC", "BOUNCE",
    )
    for name in preset_names:
        if not isinstance(getattr(module.Easing, name, None), module.Easing):
            failures.append(f"Easing.{name} is missing or has the wrong type")
    for name in curve_names:
        if not isinstance(getattr(module.EasingCurve, name, None), module.EasingCurve):
            failures.append(f"EasingCurve.{name} is missing or has the wrong type")

    curves = [getattr(module.EasingCurve, name) for name in curve_names]
    easings = [
        *(module.Easing.ease_in(curve) for curve in curves),
        *(module.Easing.ease_out(curve) for curve in curves),
        *(module.Easing.ease_in_out(curve) for curve in curves),
        module.Easing.spring(stiffness=90, damping=12),
        module.Easing.steps(4),
        module.Easing.mirror(module.Easing.SMOOTH),
        module.Easing.there_and_back(pause=0.25),
        module.Easing.cubic_bezier(0.25, 0.1, 0.25, 1.0),
    ]
    if not all(isinstance(easing, module.Easing) for easing in easings):
        failures.append("one or more Easing factories returned the wrong type")

    for call in (
        lambda: module.Easing.spring(stiffness=0, damping=12),
        lambda: module.Easing.spring(stiffness=90, damping=-1),
        lambda: module.Easing.spring(stiffness=math.nan, damping=12),
        lambda: module.Easing.steps(0),
        lambda: module.Easing.steps(-1),
        lambda: module.Easing.there_and_back(pause=-0.1),
        lambda: module.Easing.there_and_back(pause=1.1),
        lambda: module.Easing.cubic_bezier(-0.1, 0, 0.5, 1),
        lambda: module.Easing.cubic_bezier(0.1, 0, 1.1, 1),
        lambda: module.Easing.cubic_bezier(0.1, math.inf, 0.9, 1),
    ):
        try:
            call()
        except (TypeError, ValueError, OverflowError):
            pass
        else:
            failures.append("an Easing factory accepted invalid input")

    try:
        module.Easing()
    except TypeError:
        pass
    else:
        failures.append("Easing unexpectedly exposes a public constructor")
    try:
        module.Easing.SMOOTH.custom = 1
    except (AttributeError, TypeError):
        pass
    else:
        failures.append("Easing instances are mutable")

    for call in (
        lambda: module.Easing.ease_in("cubic"),
        lambda: module.Easing.mirror("smooth"),
        lambda: module.Easing.spring(stiffness="fast", damping=12),
        lambda: module.Easing.steps(1.5),
    ):
        try:
            call()
        except (TypeError, ValueError):
            pass
        else:
            failures.append("an Easing factory accepted an incorrect type")

    scene = module.Scene(frame=(16, 9))
    dot = scene.geometry.dot(8)
    anim = dot.animate.shift_by(10, 0)
    for legacy in (
        "ease", "rate", "smooth", "spring", "linear", "steps", "color",
        "stroke_color",
    ):
        if hasattr(anim, legacy):
            failures.append(f"Anim still exposes legacy member {legacy}")
    for legacy in ("at_anchor", "color"):
        if hasattr(dot, legacy):
            failures.append(f"Drawable still exposes legacy member {legacy}")

    for call in (
        lambda: anim.easing("smooth"),
        lambda: scene.play([anim], rate="linear"),
        lambda: module.sequence(anim).defaults(rate="linear"),
        lambda: module.sequence(anim).schedule(easing=module.Easing.LINEAR),
        lambda: dot.animate.fade_in(0.2),
        lambda: scene.text("x").animate.write(0.2),
        lambda: scene.viz.parameter(0).animate.set(1, 0.2),
        lambda: scene.camera.animate.pan_to(0, 0, 0.2),
        lambda: scene.geometry.circle(r=8),
        lambda: scene.geometry.rect(w=10, h=10),
    ):
        try:
            call()
        except (AttributeError, TypeError):
            pass
        else:
            failures.append("a removed easing, duration, or abbreviated API was accepted")

    for invalid_seconds in (-1.0, math.nan, math.inf):
        try:
            anim.duration(seconds=invalid_seconds)
        except ValueError:
            pass
        else:
            failures.append("Anim.duration accepted invalid seconds")
        try:
            anim.delay(seconds=invalid_seconds)
        except ValueError:
            pass
        else:
            failures.append("Anim.delay accepted invalid seconds")
    return failures


def validate_scene_capability_surface(module) -> list[str]:
    """Keep Scene limited to orchestration and scene-owned capabilities."""
    expected = {
        "assets", "camera", "canvas", "colors", "fx", "geometry", "layout", "mechanics",
        "media", "slides", "text", "ui", "viz", "fade_out_all", "link", "persist", "z_layers", "layer",
        "play", "release", "render", "reuse", "sections", "segment", "snapshots", "stop",
        "wait", "time", "cursor", "stops", "random", "noise",
        "voiceover", "live_take", "narration_script", "marker", "markers",
        "launch", "tempo", "beats", "wait_until", "thumbnail", "drive_from_samples",
        "rehearsal", "teams", "roster", "question", "poll", "quiz", "leaderboard", "audience", "character", "live_zone",
    }
    actual = {name for name in dir(module.Scene) if not name.startswith("_")}
    failures = []
    if actual != expected:
        failures.append(
            f"Scene public surface differs: missing={sorted(expected - actual)}, "
            f"unexpected={sorted(actual - expected)}"
        )

    timed = module.Scene(frame=(16, 9))
    timed.tempo(120, offset=0.5)
    if abs(timed.beats(2) - 1.0) > 1e-9:
        failures.append("Scene.beats did not convert beats to seconds")
    spinner = timed.geometry.circle(1)
    timed.launch(spinner.animate.rotate_by(1.0).duration(4.0))
    if timed.cursor != 0.0:
        failures.append("Scene.launch moved the cursor")
    timed.wait_until(beat=1)
    if abs(timed.cursor - 1.0) > 1e-9:
        failures.append("Scene.wait_until(beat=1) did not reach 1.0 s")
    try:
        timed.wait_until(beat=0)
    except ValueError:
        pass
    else:
        failures.append("Scene.wait_until accepted a beat behind the cursor")
    timed.wait_until(seconds=2.5)
    if abs(timed.cursor - 2.5) > 1e-9:
        failures.append("Scene.wait_until(seconds=2.5) did not reach 2.5 s")
    try:
        timed.wait_until(seconds=1.0)
    except ValueError:
        pass
    else:
        failures.append("Scene.wait_until accepted an instant behind the cursor")
    try:
        timed.wait_until(beat=8, seconds=4.0)
    except ValueError:
        pass
    else:
        failures.append("Scene.wait_until accepted both beat= and seconds=")

    scene = module.Scene(frame=(16, 9))
    first = scene.geometry.circle(20)
    second = scene.geometry.circle(20).move_to(10, 0)
    if not isinstance(scene.geometry.union(first, second), module.Drawable):
        failures.append("repeated geometry capability access did not share the Scene model")

    foreign = module.Scene(frame=(16, 9)).geometry.circle(20)
    try:
        scene.geometry.union(first, foreign)
    except ValueError:
        pass
    else:
        failures.append("a capability accepted a drawable owned by another Scene")
    return failures


def validate_section_and_arrow_contract(module) -> list[str]:
    from gaanim import Section, SectionStep

    failures = []
    scene = module.Scene(frame=(16, 9))
    seen = []
    def body(original):
        if original is not scene:
            failures.append("Section replaced the native Scene")
        arrow = original.geometry.arrow(0, 0, 2, 0, head_length=0.18,
            head_width=0.15, body_width=0.036, max_head_ratio=0.3).no_stroke()
        original.play(arrow.animate.create(), duration=0.1)
        original.stop()
        original.wait(0.1)
        original.stop()

    section = Section("contract", [SectionStep(name="one", build=body),
        SectionStep(name="two", build=body, notes="notes")])
    for _ in range(2):
        handles = section.build(scene, on_enter=lambda s, p: seen.append(p))
        if not all(isinstance(handle, module.Segment) for handle in handles):
            failures.append("Section did not return native segment handles")
    if [p.fraction for p in seen] != [0.5, 1, 0.5, 1]:
        failures.append("Section entry progress changed with internal stops")
    for kwargs in ({"head_length": 0}, {"head_width": float("nan")},
                   {"body_width": -1}, {"max_head_ratio": 1.1},
                   {"max_head_ratio": 0}):
        try:
            scene.geometry.arrow(0, 0, 1, 0, **kwargs)
        except ValueError:
            pass
        else:
            failures.append(f"arrow accepted invalid dimensions: {kwargs}")
        for name, args in (("curved_arrow", (0, 0, 1, 0, 0.8)),
                           ("curved_arrow_arc", (0, 0, 1, 0, 1.2))):
            try:
                getattr(scene.geometry, name)(*args, **kwargs)
            except ValueError:
                pass
            else:
                failures.append(f"{name} accepted invalid dimensions: {kwargs}")
    for name, args in (("curved_arrow", (0, 0, 1, 0, 0.8)),
                       ("curved_arrow_arc", (0, 0, 1, 0, 1.2))):
        getattr(scene.geometry, name)(*args, head_length=0.3, head_width=0.24,
                                      body_width=0.06, max_head_ratio=0.3)
    return failures


def validate_section_navigation_contract(module) -> list[str]:
    from gaanim import Agenda, ProgressRail, Section, SectionStep

    failures = []
    scene = module.Scene(frame=(16, 9))
    step = SectionStep(name="one", build=lambda scene: scene.wait(0.1))
    sections = [Section("intro", [step], title="Introducción"), Section("method", [step, step])]

    def row(scene, entry, state):
        number = scene.text(f"{entry.index + 1:02d}").move_to(0, 0)
        return scene.geometry.group([number, scene.text(entry.title).move_to(0.6, 0)])

    agenda = scene.sections.agenda(sections, item=row, pitch=0.6,
                                   marker=lambda scene: scene.geometry.rect(0.05, 0.4))
    if not isinstance(agenda, Agenda) or not isinstance(agenda.root, module.Drawable):
        failures.append("scene.sections.agenda did not return an Agenda with a root drawable")
    if agenda.current is not None or agenda.items("upcoming") != tuple(
            agenda.item(i) for i in range(2)):
        failures.append("an agenda without current did not start upcoming")
    rail = scene.sections.progress_rail(sections, segmented=True, captions=True)
    if not isinstance(rail, ProgressRail) or len(rail.fills) != 2 or len(rail.captions) != 2:
        failures.append("a segmented rail did not build one fill and caption per section")
    seen = []

    def enter(scene, progress):
        seen.append(rail.fraction(progress))
        scene.play(rail.animate.to(progress), duration=0.1)

    for section in sections:
        scene.play([agenda.animate.focus(section), rail.animate.enter(section)], duration=0.1)
        section.build(scene, on_enter=enter)
    if agenda.state("intro") != "done" or agenda.current.key != "method":
        failures.append("agenda focus did not move the current entry")
    if seen != [0.5, 0.75, 1.0]:
        failures.append(f"rail fractions did not follow section progress: {seen}")
    agenda.advance(-5)
    if agenda.current.key != "intro":
        failures.append("agenda.advance did not clamp to the first entry")
    eased = agenda.animate.advance(easing=module.Easing.SNAPPY)
    if not isinstance(eased, module.Composition) or agenda.current.key != "method":
        failures.append("agenda.animate.advance(easing=...) did not return an eased Composition")
    scene.play(eased, duration=0.1)
    for build in (lambda: scene.sections.agenda([]),
                  lambda: scene.sections.agenda(["a", "a"]),
                  lambda: scene.sections.agenda(["a"], styles={"active": None}),
                  lambda: scene.sections.progress_rail(segmented=True),
                  lambda: scene.sections.progress_rail(["a"], length=0)):
        try:
            build()
        except ValueError:
            pass
        else:
            failures.append("section navigation accepted invalid options")
    try:
        agenda.focus("missing")
    except KeyError:
        pass
    else:
        failures.append("agenda.focus accepted an unknown key")
    return failures


def validate_reactive_fill_level_contract(module) -> list[str]:
    from gaanim import computed

    scene = module.Scene(frame=(16, 9))
    amount = scene.viz.parameter(0)
    fraction = computed(lambda value: value / 100, inputs=[amount])
    mask = scene.geometry.rect(2, 2)
    fill = scene.geometry.fill_level(mask, "blue", fraction, keep_outline=False)
    failures = []
    try:
        fill.animate.fill_level(0.5)
    except ValueError:
        pass
    else:
        failures.append("bound fill accepted a conflicting level animation")
    scene.play(amount.animate.set(80), duration=1)
    fill.set_fill_level(0.4)
    scene.play(fill.animate.fill_level(0.6), duration=1)
    fill.set_fill_level(amount)
    foreign = module.Scene(frame=(16, 9)).viz.parameter(0.3)
    for operation in (lambda: fill.set_fill_level(foreign),
                      lambda: scene.geometry.fill_level(mask, "blue", foreign),
                      lambda: mask.set_fill_level(amount),
                      lambda: fill.set_fill_level(float("nan"))):
        try:
            operation()
        except ValueError:
            pass
        else:
            failures.append("reactive fill accepted an invalid target/source")
    return failures


def validate_polyline_connector_contract(module):
    failures = []
    scene = module.Scene(frame=(16, 9))
    left = scene.geometry.rect(2, 1).move_to(-3, 0)
    right = scene.geometry.rect(2, 1).move_to(3, 0)
    connector = scene.geometry.connector(
        left.anchor_point(module.Anchor.RIGHT), right.anchor_point(module.Anchor.LEFT),
        via=[(0, -1)], max_head_ratio=0.3,
    )
    scene.play(connector.animate.create().duration(0.2))
    scene.play(right.animate.shift_by(0, 1).duration(0.2))
    scene.geometry.connector(left, right)
    scene.geometry.connector((0, 0), (0, 0), via=[(0, 0)])
    foreign = module.Scene(frame=(16, 9)).geometry.rect(1, 1)
    for operation in (
        lambda: scene.geometry.connector(foreign, right),
        lambda: scene.geometry.connector(left, right, via=[foreign.anchor_point(module.Anchor.LEFT)]),
        lambda: scene.geometry.connector(left, right, head_length=0),
        lambda: scene.geometry.connector(left, right, body_width=float("nan")),
        lambda: scene.geometry.connector(left, right, max_head_ratio=1.1),
        lambda: scene.geometry.connector((float("nan"), 0), right),
    ):
        try:
            operation()
        except ValueError:
            pass
        else:
            failures.append("connector accepted invalid dimensions or foreign endpoints")
    return failures


def validate_chalk_quantity_and_arc_contract(module):
    failures = []
    scene = module.Scene(frame=(16, 9))
    box = scene.geometry.rect(2, 1)
    if box.chalk(seed=2) is not box:
        failures.append("Drawable.chalk did not return the same drawable")
    title = scene.text("Pizarra")
    scene.play(box.animate.write().duration(0.2))
    scene.play(title.animate.write(brush="chalk", seed=3).duration(0.2))
    for operation in (
        lambda: title.animate.write(brush="crayon"),
        lambda: box.chalk(roughness=-1),
        lambda: box.chalk(roughness=float("nan")),
    ):
        if not raises_error(ValueError, operation):
            failures.append("chalk accepted an unknown brush or an invalid roughness")
    if module.quantity(181, "L") != '181 thin upright("L")':
        failures.append("quantity(181, 'L') did not space number and unit")
    if module.quantity(3.14159, "rad", decimals=2, decimal_separator=",") != '3upright(",")14 thin upright("rad")':
        failures.append("quantity ignored decimals or the decimal separator")
    for operation in (lambda: module.quantity(1, "m^x"), lambda: module.quantity(True, "m")):
        if not raises_error((ValueError, TypeError), operation):
            failures.append("quantity accepted a malformed unit or a bool")
    cards = [scene.geometry.rect(0.8, 0.4) for _ in range(6)]
    scene.layout.scatter(cards, scene.layout.safe, avoid=[box], gap=0.1, seed=3)
    for operation, error in (
        (lambda: scene.layout.scatter([scene.geometry.rect(40, 1)]), ValueError),
        (lambda: scene.layout.scatter(cards, gap=-1), ValueError),
        (lambda: scene.layout.scatter("abc"), TypeError),
        (lambda: scene.layout.scatter([module.Scene(frame=(16, 9)).geometry.rect(1, 1)]), ValueError),
    ):
        if not raises_error(error, operation):
            failures.append("layout.scatter accepted an impossible or invalid layout")
    scene.geometry.ellipse_arc(0, 0, 2, 0.5, 0, 3.14159)
    if not raises_error(ValueError, lambda: scene.geometry.ellipse_arc(0, 0, 0, 1, 0, 1)):
        failures.append("ellipse_arc accepted a zero radius")
    return failures


def validate_audio_signals_contract(module):
    failures = []
    track = Path(__file__).resolve().parent.parent / "docs/fixtures/assets/ritmo.ogg"
    scene = module.Scene(frame=(16, 9))
    music = scene.media.audio(str(track))
    signals = [music.level(), music.band(20, 150, smoothing=0.5), music.pulse(0.1)]
    if not all(isinstance(signal, module.Computed) for signal in signals):
        failures.append("audio signals are not Computed values")
    dot = scene.geometry.circle(0.3)
    dot.scale_to(module.computed(lambda b: 1 + b, inputs=[signals[1]]))
    dot.add_updater(module.Updater.rotate(signals[0]))
    dot.add_updater(module.Updater.wiggle(position=signals[2]))
    group = scene.geometry.group([scene.geometry.circle(0.1), scene.geometry.circle(0.1)])
    group.drive("fill", module.Falloff.source(signals[1]).gradient("#000000", "#ffffff"))
    if music.start is not None:
        failures.append("Audio.start is set before the clip plays")
    beats = music.beats()
    if beats != sorted(beats) or len(beats) < 20:
        failures.append("Audio.beats did not find the ordered onsets of ritmo.ogg")
    if abs(music.duration - 8.0) > 0.01:
        failures.append("Audio.duration is not the file length")
    scene.play(music)
    if music.start != 0.0:
        failures.append("Audio.start is not the play time")
    parameter = scene.viz.parameter(1.0)
    for operation in (
        lambda: music.band(200, 100),
        lambda: music.band(20000, 21000),
        lambda: music.level(smoothing=1.0),
        lambda: music.pulse(0),
        lambda: module.Falloff.source(module.computed(lambda p: p, inputs=[parameter])),
        lambda: module.Updater.rotate(module.computed(lambda p: p, inputs=[parameter])),
    ):
        if not raises_error(ValueError, operation):
            failures.append("audio signals accepted an invalid band, smoothing, decay or source")
    # The kick drum sounds on every beat at 120 BPM from second 2.
    kicks = music.beats(low=40, high=120)
    if not 10 <= len(kicks) < len(beats) or any(abs((k - 2.0) / 0.5 - round((k - 2.0) / 0.5)) > 0.1 for k in kicks):
        failures.append(f"Audio.beats(low=, high=) did not keep only the kicks: {kicks}")
    if not isinstance(music.pulse(0.1, low=40, high=120), module.Computed):
        failures.append("Audio.pulse(low=, high=) is not a Computed")
    tempo = music.tempo()
    phase = tempo.offset % 0.5
    if abs(tempo.bpm - 120) > 1 or min(phase, 0.5 - phase) > 0.04 or tempo.confidence < 0.3:
        failures.append(f"Audio.tempo missed 120 BPM on the kicks: {tempo!r}")
    data = music.analysis()
    detector = dict(low=40, high=120, threshold=0.3, min_gap=0.8)
    sparse = music.beats(**detector)
    if (sparse != kicks[::2] or sparse != data.onsets(**detector)
            or not isinstance(music.pulse(**detector), module.Computed)):
        failures.append("custom band onset settings disagree across beats, pulse and analysis")
    auto = music.grid()
    if (not isinstance(auto, module.AudioGrid) or auto.bpm != tempo.bpm
            or auto.offset != tempo.offset or auto.confidence != tempo.confidence):
        failures.append("Audio.grid did not use the estimated tempo")
    pattern = music.grid(bpm=120, offset=2)
    if (pattern.confidence is not None or pattern.beats_per_bar != 4
            or pattern.times(steps=[0]) != [2.0, 4.0, 6.0]
            or pattern.times(2, steps=[1, 3, 5, 7]) != [2.25 + i * 0.5 for i in range(12)]
            or len(pattern.times(4)) != 48 or pattern.times(steps=[]) != []
            or not isinstance(pattern.pulse(4, steps=(0, 6, 10), decay=0.12), module.Computed)
            or not isinstance(pattern.phase(), module.Computed)):
        failures.append("AudioGrid manual tempo, bar steps or reactive signals are wrong")
    for operation in (
        lambda: music.grid(bpm=float("nan")),
        lambda: music.grid(bpm=401),
        lambda: music.grid(offset=-1),
        lambda: music.grid(beats_per_bar=0),
        lambda: pattern.times(0),
        lambda: pattern.times(65),
        lambda: pattern.times(steps=[-1]),
        lambda: pattern.pulse(2, steps=[8]),
        lambda: pattern.pulse(decay=0),
        lambda: music.beats(threshold=1.1),
        lambda: music.pulse(threshold=float("nan")),
        lambda: data.onsets(min_gap=-0.1),
    ):
        if not raises_error(ValueError, operation):
            failures.append("audio accepted invalid onset or grid settings")
    frames = len(data.times)
    if not (len(data.level) == frames == len(data.spectrum) == len(data.band(40, 120))
            and len(data.frequencies) == len(data.spectrum[0]) == 96
            and abs(data.duration - 8.0) < 0.01 and data.onsets() and data.onsets(low=40, high=120)):
        failures.append("Audio.analysis arrays do not line up")
    if (len(data.level_db) != frames or max(data.level_db) > 6.0 or min(data.level_db) < -120.0
            or not isinstance(music.level(range_db=24), module.Computed)):
        failures.append("Audio.level(range_db=) or AudioData.level_db is wrong")
    for operation in (
        lambda: music.level(range_db=0),
        lambda: music.level(range_db=200),
        lambda: music.tempo(min_bpm=0),
        lambda: music.tempo(min_bpm=150, max_bpm=100),
        lambda: music.pulse(0.1, low=40),
        lambda: music.beats(high=100),
        lambda: data.band(200, 100),
        lambda: music.spectrum(8, normalize="loud"),
    ):
        if not raises_error(ValueError, operation):
            failures.append("audio analysis accepted an invalid tempo range, band or normalize")
    scope = music.samples(32, span=0.02)
    if len(scope) != 32 or not all(isinstance(point, module.Computed) for point in scope):
        failures.append("Audio.samples does not return one Computed per point")
    for operation in (lambda: music.samples(1), lambda: music.samples(16, span=0)):
        if not raises_error(ValueError, operation):
            failures.append("Audio.samples accepted invalid points or span")
    spectro = """
fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {
    let e = gaanim_audio_spectrum(uv.x, 1.0 - uv.y) + gaanim_audio_level(0.0) + gaanim_audio_band(40.0, 120.0, 0.5);
    return vec4<f32>(gaanim_scene(uv).rgb + vec3<f32>(e * gaanim_uniforms.gain), 1.0);
}
"""
    try:
        post = module.PostProcess.shader(spectro, uniforms={"gain": 0.2}, audio=music)
        scene.canvas.post = post
        scene.geometry.circle(1).shader_effect(post)
    except Exception as error:
        failures.append(f"PostProcess.shader(audio=) failed: {error}")
    if not raises_error(ValueError, lambda: module.PostProcess.shader(spectro, uniforms={"gaanim_audio_time": 0}, audio=music)):
        failures.append("PostProcess.shader(audio=) accepted the reserved uniform name")
    background = """
fn gaanim_background(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {
    return vec4<f32>(gaanim_uniforms.bass + gaanim_audio_level(0.0), 0.0, gaanim_uniforms.fixed, 1.0);
}
"""
    try:
        scene.canvas.background = module.Background.shader(
            background, uniforms={"bass": music.band(30, 120), "fixed": 0.2}, audio=music)
        blend = scene.viz.parameter(0.0)
        scene.segment("reactive", module.Transition.shader(
            "fn transition(uv: vec2<f32>) -> vec4<f32> { return mix(gaanim_from(uv), gaanim_to(uv), gaanim_uniforms.mix_amount); }",
            0.5, uniforms={"mix_amount": blend}))
    except Exception as error:
        failures.append(f"reactive background or transition uniforms failed: {error}")
    for operation in (
        lambda: module.Background.shader(background, uniforms={"bass": 0.0, "fixed": 0.0, "gaanim_audio_time": 0.0}, audio=music),
        lambda: module.Background.shader(background, uniforms={"1bad": 0.0}),
        lambda: module.Background.shader(background),
    ):
        if not raises_error(ValueError, operation):
            failures.append("Background.shader accepted a reserved, invalid or undeclared uniform")
    if len(music.spectrum(8, normalize="global")) != 8:
        failures.append("Audio.spectrum(normalize='global') does not return one Computed per band")
    return failures


def validate_copy_and_offset_contract(module):
    failures = []
    assets = Path(__file__).resolve().parent.parent / "docs/fixtures/assets"
    scene = module.Scene(frame=(16, 9))
    robot = scene.media.svg(str(assets / "robot.svg"))
    copy = robot.copy()
    if copy.parts() != robot.parts():
        failures.append("Drawable.copy lost the SVG parts")
    head = robot.part("head").bounds().center
    copy.part("head").shift_by(1, 0)
    if robot.part("head").bounds().center != head:
        failures.append("Drawable.copy shares parts with the original")
    if not isinstance(scene.text("a").copy(), module.Text):
        failures.append("Text.copy is not a Text")
    dot = scene.geometry.circle(0.2)
    dot.animate.keyframes([0, 0.5, 1], offset=[None, (1, 0), None])
    if not raises_error(ValueError, lambda: dot.animate.keyframes(
            [0, 1], position=[None, (1, 0)], offset=[None, (1, 0)])):
        failures.append("keyframes accepted position and offset together")
    if "#h(0pt)" not in module.quantity(1600, "kg/m^3"):
        failures.append("quantity leaves a gap around the unit slash")
    return failures


def validate_timeline_contract(module):
    """Timeline dates map through their breaks and labels stack in lanes that do not overlap."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    line = scene.viz.timeline(1980, 2026, x_range=(-6, 6), y=-0.5, breaks=[(2016, 0.5)])
    if (line.x(1980), line.x(2016), line.x(2026)) != (-6.0, 0.0, 6.0):
        failures.append(f"timeline dates did not map through the break: {line.x(1980), line.x(2016), line.x(2026)}")
    if not isinstance(line.axis, module.Drawable):
        failures.append("the timeline axis is not a drawable")
    first = line.event(1990, "First", "a body line", side="above")
    second = line.event(1991, "Second", side="above")
    if second.lane <= first.lane:
        failures.append(f"a label that would touch the one before did not go to a further lane: {first.lane, second.lane}")
    a, b = first.label.bounds(), second.label.bounds()
    if not (b.bottom >= a.top or b.top <= a.bottom):
        failures.append("two labels on the same side overlap")
    if first.title.bounds().left < line.x(1990) - 0.1 or first.side != "above":
        failures.append("a label did not grow to the right of its stem")
    late = line.event(2025, "Near the end", side="below")
    if abs(late.title.bounds().right - line.x(2025)) > 0.1:
        failures.append("a label near the end of the axis did not grow to the left")
    alternate = [line.event(year, str(year)).side for year in (2000, 2008)]
    if alternate[0] == alternate[1]:
        failures.append(f"auto events as near on both sides did not alternate: {alternate}")
    line.reserve(2017, 2024, side="above")
    if line.event(2020, "Reserved above").side != "below":
        failures.append("an auto event took a side whose lanes were reserved")
    if not all(isinstance(part, module.Drawable) for part in first.parts):
        failures.append("the parts of an event are not drawables")
    scene.play([line.axis.animate.create(), *[part.animate.fade_in() for part in first.parts]])
    for description, operation in (
        ("an end before the start", lambda: scene.viz.timeline(2000, 1990)),
        ("a break that goes back", lambda: scene.viz.timeline(1980, 2026, breaks=[(2016, 0.5), (2010, 0.7)])),
        ("a break at the end", lambda: scene.viz.timeline(1980, 2026, breaks=[(2026, 0.9)])),
        ("a date outside the timeline", lambda: line.event(1970, "Too early")),
        ("an unknown side", lambda: line.event(2000, "x", side="left")),
        ("a negative lane", lambda: line.reserve(2000, 2001, side="above", lane=-1)),
        ("a side reserved in every lane", lambda: line.event(2021, "Blocked", side="above")),
        ("a zero lane height", lambda: scene.viz.timeline(0, 1, lane_height=0)),
    ):
        if not raises_error(ValueError, operation):
            failures.append(f"timeline accepted {description}")
    return failures


def validate_audio_viz_contract(module):
    failures = []
    track = Path(__file__).resolve().parent.parent / "docs/fixtures/assets/ritmo.ogg"
    scene = module.Scene(frame=(16, 9))
    music = scene.media.audio(str(track))
    spectrum = music.spectrum(12, smoothing=0.3)
    wave = music.waveform(24, span=1.5, low=20, high=150)
    if len(spectrum) != 12 or not all(isinstance(value, module.Computed) for value in spectrum):
        failures.append("Audio.spectrum does not return one Computed per band")
    if len(wave) != 24:
        failures.append("Audio.waveform does not return one Computed per point")
    for shape in ("bar", "capsule", "dot", "line", "area"):
        for layout in ("row", "mirror", "radial"):
            scene.viz.equalizer(spectrum, shape=shape, layout=layout)
    scene.viz.equalizer(spectrum, fill=module.Falloff.index().gradient("#000000", "#ffffff"))
    scene.viz.equalizer(spectrum, value_colors=["#000000", "#ffffff"], stretch=False,
                        shape=lambda s, i, n: s.geometry.circle(0.1),
                        layout=lambda i, n: (i * 0.5, 0.0, 1.5707963))
    scene.geometry.polyline([(0, spectrum[0]), (1, 0.5), (scene.time, 1)], closed=True)
    for operation in (
        lambda: music.spectrum(0),
        lambda: music.waveform(1),
        lambda: music.waveform(8, low=100),
        lambda: scene.viz.equalizer([]),
        lambda: scene.viz.equalizer(spectrum, shape="hexagon"),
        lambda: scene.geometry.circle(1).echo(3, start=2.0, end=1.0),
    ):
        if not raises_error(ValueError, operation):
            failures.append("audio visualizers accepted an invalid count, band, shape or window")
    return failures


def validate_shader_effect_contract(module):
    failures = []
    scene = module.Scene(frame=(16, 9))
    amount = scene.viz.parameter(0.0)
    circle = scene.geometry.circle(1)
    if circle.shader_effect(module.PostProcess.grain(), margin=0.5) is not circle:
        failures.append("Drawable.shader_effect does not return the drawable")
    circle.shader_effect([module.PostProcess.pixelate(8), module.PostProcess.shader(
        "fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> "
        "{ return gaanim_scene(uv) * gaanim_uniforms.amount; }", uniforms={"amount": amount})])
    circle.shader_effect(None)
    scene.geometry.group([scene.text("a"), scene.geometry.square(1)]).shader_effect(
        module.PostProcess.chromatic_aberration(0.02))
    if not raises_error(ValueError, lambda: circle.shader_effect(module.PostProcess.grain(), margin=-1)):
        failures.append("Drawable.shader_effect accepted a negative margin")
    if not raises_error(TypeError, lambda: circle.shader_effect("ripple")):
        failures.append("Drawable.shader_effect accepted a string")
    return failures


def validate_shader_uniform_mappings(module, tree: ast.Module) -> list[str]:
    """Shader ``uniforms=`` accept any mapping, and the stub says so.

    A ``dict`` is invariant in its values, so typing the parameter as
    ``dict[str, float | Parameter | ...]`` rejected a ``dict[str, Computed]``
    of audio signals in pyright.
    """
    import types

    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    amount = scene.viz.parameter(0.5)
    uniforms = types.MappingProxyType({"amount": amount, "gain": 2.0})
    post = (
        "fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> "
        "{ return gaanim_scene(uv) * gaanim_uniforms.amount * gaanim_uniforms.gain; }"
    )
    background = (
        "fn gaanim_background(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> "
        "{ return vec4<f32>(uv, gaanim_uniforms.amount * gaanim_uniforms.gain, 1.0); }"
    )
    transition = (
        "fn transition(uv: vec2<f32>) -> vec4<f32> "
        "{ return mix(gaanim_from(uv), gaanim_to(uv), progress * gaanim_uniforms.amount * gaanim_uniforms.gain); }"
    )
    for name, build in (
        ("PostProcess.shader", lambda: module.PostProcess.shader(post, uniforms=uniforms)),
        ("Background.shader", lambda: module.Background.shader(background, uniforms=uniforms)),
        ("Transition.shader", lambda: module.Transition.shader(transition, 1.0, uniforms=uniforms)),
    ):
        try:
            build()
        except Exception as error:  # noqa: BLE001 - report any rejection
            failures.append(f"{name} rejected a non-dict mapping of uniforms: {error}")
    if module.PostProcess.shader(post, uniforms=uniforms).uniforms != ["amount", "gain"]:
        failures.append("PostProcess.shader did not keep the mapping's uniform order")

    for node in tree.body:
        if not (isinstance(node, ast.ClassDef) and node.name in {"Background", "PostProcess", "Transition"}):
            continue
        for child in node.body:
            if isinstance(child, ast.FunctionDef) and child.name == "shader":
                for arg in child.args.kwonlyargs:
                    if arg.arg == "uniforms" and "Mapping[" not in ast.unparse(arg.annotation):
                        failures.append(f"{node.name}.shader types uniforms as {ast.unparse(arg.annotation)}")
    return failures


def validate_matte_metaballs_glass_contract(module):
    failures = []
    scene = module.Scene(frame=(16, 9))
    title = scene.text("A")
    stripes = scene.geometry.rect(2, 1)
    for mode in ("alpha", "alpha_inverted", "luma", "luma_inverted"):
        if stripes.matte(title, mode) is not stripes:
            failures.append("Drawable.matte does not return the drawable")
    stripes.matte(None)
    balls = [scene.geometry.circle(0.5).move_to(x, 0) for x in (-1, 0, 1)]
    blob = scene.geometry.metaballs(balls, threshold=1.2, smoothness=0.5)
    if not isinstance(blob, module.Drawable):
        failures.append("Geometry.metaballs does not return a Drawable")
    card = scene.geometry.rounded_rect(3, 2, 0.3)
    if card.glass(blur=0.2, saturation=1.2, refraction=0.1, edge=0.5) is not card:
        failures.append("Drawable.glass does not return the drawable")
    card.backdrop_blur(0.3).no_glass()
    card.glass(dispersion=0.5, bevel=0.2, transparency=0.6, twist=-0.5)
    if blob.liquid_glass(refraction=0.4) is not blob:
        failures.append("Drawable.liquid_glass does not return the drawable")
    for operation in (
        lambda: stripes.matte(title, "chroma"),
        lambda: stripes.matte(stripes),
        lambda: stripes.matte(module.Scene(frame=(16, 9)).geometry.circle(1)),
        lambda: scene.geometry.metaballs([]),
        lambda: scene.geometry.metaballs(balls, threshold=0),
        lambda: scene.geometry.metaballs(balls, smoothness=-1),
        lambda: card.glass(blur=-1),
        lambda: card.glass(edge=1.5),
        lambda: card.liquid_glass(dispersion=2),
        lambda: card.liquid_glass(bevel=-0.1),
        lambda: card.glass(transparency=1.5),
        lambda: card.glass(twist=3),
    ):
        if not raises_error(ValueError, operation):
            failures.append("mattes, metaballs or glass accepted an invalid argument")
    return failures


def raises_error(expected, operation):
    try:
        operation()
    except expected:
        return True
    except Exception:
        return False
    return False


def validate_falloff_contract(module):
    """Falloffs build, combine and connect to channels with checked arguments."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    cursor = scene.geometry.circle(0.1).move_to(-3, 0)
    grid = scene.geometry.duplicate(
        scene.geometry.circle(0.15).fill("#3b82f6"), module.Distribution.grid(6, 3, 0.6)
    )
    near = module.Falloff.distance(cursor, radius=2.0, falloff="smooth")
    for name, build in (
        ("constant", lambda: module.Falloff.constant(0.5)),
        ("index", lambda: module.Falloff.index(easing=module.Easing.SMOOTH, reverse=True)),
        ("linear", lambda: module.Falloff.linear((-3, 0), cursor, falloff="round")),
        ("noise", lambda: module.Falloff.noise(frequency=0.4, scale=0.3, octaves=3, seed=2)),
        ("remap", lambda: near.remap(1.0, 1.8)),
        ("invert", lambda: near.invert()),
        ("maximum", lambda: near.maximum(0.3)),
        ("minimum", lambda: near.minimum(near)),
        ("add", lambda: near + 1),
        ("radd", lambda: 1 + near),
        ("sub", lambda: near - near),
        ("rsub", lambda: 1 - near),
        ("mul", lambda: near * 2),
        ("rmul", lambda: 2 * near),
    ):
        try:
            if not isinstance(build(), module.Falloff):
                failures.append(f"Falloff.{name} did not return a Falloff")
        except Exception as error:
            failures.append(f"Falloff.{name} failed: {error}")
    if not isinstance(near.gradient("#2563eb", "#f59e0b"), module.FalloffColor):
        failures.append("Falloff.gradient did not return a FalloffColor")
    for description, operation, expected in (
        ("a zero radius", lambda: module.Falloff.distance((0, 0), radius=0), ValueError),
        ("a negative radius", lambda: module.Falloff.distance((0, 0), radius=-1), ValueError),
        ("a NaN radius", lambda: module.Falloff.distance((0, 0), radius=float("nan")), ValueError),
        ("an unknown shape", lambda: module.Falloff.distance((0, 0), falloff="cubic"), ValueError),
        ("a target of another type", lambda: module.Falloff.distance("centro"), TypeError),
        ("zero octaves", lambda: module.Falloff.noise(octaves=0), ValueError),
        ("nine octaves", lambda: module.Falloff.noise(octaves=9), ValueError),
        ("a non-finite constant", lambda: module.Falloff.constant(float("inf")), ValueError),
        ("a non-finite remap", lambda: near.remap(0, float("nan")), ValueError),
        ("a single gradient color", lambda: near.gradient("#ffffff"), ValueError),
        ("a text operand", lambda: near + "a", TypeError),
        ("an unknown channel", lambda: grid.drive("width", near), ValueError),
        ("a color on a scalar channel", lambda: grid.drive("scale", near.gradient("red", "blue")), TypeError),
        ("a scalar on the fill", lambda: grid.drive("fill", near), TypeError),
        ("a number as a value", lambda: grid.drive("scale", 2.0), TypeError),
        ("a look_at target of another type", lambda: grid.look_at("centro"), TypeError),
        ("a non-finite offset", lambda: grid.look_at((0, 0), offset=float("inf")), ValueError),
    ):
        if not raises_error(expected, operation):
            failures.append(f"{description} did not raise {expected.__name__}")
    other_scene = module.Scene(frame=(16, 9))
    stranger = other_scene.geometry.circle(0.1)
    if not raises_error(ValueError, lambda: grid.drive("scale", module.Falloff.distance(stranger))):
        failures.append("a target of another scene was accepted")
    if not raises_error(ValueError, lambda: grid.look_at(stranger)):
        failures.append("a look_at target of another scene was accepted")
    try:
        grid.drive("scale", near.remap(1.0, 1.8))
        grid.drive("rotation", module.Falloff.noise(seed=2).remap(-0.3, 0.3))
        grid.drive("opacity", module.Falloff.index().remap(0.2, 1.0))
        grid.drive("x", (near * 0.1))
        grid.drive("y", near.invert() * 0.1)
        grid.drive("fill", near.gradient("#2563eb", "#f59e0b"))
        grid.look_at(cursor)
        grid.look_at((2, 1), offset=0.5)
        cursor.drive("scale", module.Falloff.constant(1.0))
        scene.play(cursor.animate.move_to(3, 0).duration(1.0))
        grid.clear_drive()
    except Exception as error:
        failures.append(f"Drawable.drive, look_at or clear_drive failed: {error}")
    return failures


def validate_emphasis_contract(module):
    """Extra emphasis effects build their helpers and check their arguments."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    pin = scene.geometry.circle(0.3).fill("#3b82f6").move_to(-2, 0)
    label = scene.text("hello mundo", role="body").move_to(2, 1)
    for name, build in (
        ("blink", lambda: pin.animate.blink(3)),
        ("blink default", lambda: pin.animate.blink()),
        ("broadcast", lambda: pin.animate.broadcast(count=4, max_scale=3.0, lag=0.2)),
        ("broadcast default", lambda: pin.animate.broadcast()),
        ("flash_around", lambda: pin.animate.flash_around(color="#f59e0b", width=0.06, padding=(0.1, 0.2))),
        ("flash_under", lambda: pin.animate.flash_under(color="#f59e0b")),
        ("flash_around on text", lambda: label.animate.flash_around()),
        ("flash_under on a selection", lambda: label["mundo"].animate.flash_under()),
        ("flash_around on a selection", lambda: label["hello"].animate.flash_around(time_width=0.6)),
        ("flash", lambda: pin.animate.flash()),
        ("flash styled", lambda: pin.animate.flash(color="#f59e0b", width=0.04, lines=6, length=0.5, gap=0.2)),
        ("circumscribe", lambda: label.animate.circumscribe()),
        ("circumscribe styled", lambda: pin.animate.circumscribe(color="#f59e0b", padding=0.2, corner_radius=0.1)),
        ("indicate colored", lambda: pin.animate.indicate(color="#f59e0b", scale_factor=1.5)),
        ("wiggle sized", lambda: pin.animate.wiggle(amplitude=0.3, count=2)),
        ("spotlight", lambda: scene.fx.spotlight(pin, dim=0.7)),
        ("spotlight selection", lambda: scene.fx.spotlight(label["mundo"], padding=0.3, corner_radius=0.2)),
        ("spotlight two targets", lambda: scene.fx.spotlight([pin, label], dim=1.0)),
    ):
        try:
            if not isinstance(build(), module.Anim):
                failures.append(f"{name} did not return an Anim")
        except Exception as error:
            failures.append(f"{name} failed: {error}")
    for description, operation, expected in (
        ("blink(0)", lambda: pin.animate.blink(0), ValueError),
        ("broadcast(0)", lambda: pin.animate.broadcast(count=0), ValueError),
        ("broadcast(65)", lambda: pin.animate.broadcast(count=65), ValueError),
        ("a shrinking broadcast", lambda: pin.animate.broadcast(max_scale=0.5), ValueError),
        ("a negative lag", lambda: pin.animate.broadcast(lag=-0.1), ValueError),
        ("a NaN scale", lambda: pin.animate.broadcast(max_scale=float("nan")), ValueError),
        ("flash after another effect", lambda: pin.animate.fade_in().flash_around(), ValueError),
        ("broadcast after a property", lambda: pin.animate.move_to(1, 1).broadcast(), ValueError),
        ("flash_around negative padding", lambda: pin.animate.flash_around(padding=-1), ValueError),
        ("flash_around width without color", lambda: pin.animate.flash_around(width=0.1), ValueError),
        ("flash_around zero time_width", lambda: pin.animate.flash_around(time_width=0.0), ValueError),
        ("flash_under time_width above 1", lambda: pin.animate.flash_under(time_width=1.5), ValueError),
        ("flash_under negative gap", lambda: pin.animate.flash_under(gap=-1), ValueError),
        ("flash_around a bad padding", lambda: pin.animate.flash_around(padding="x"), TypeError),
        ("flash without lines", lambda: pin.animate.flash(lines=0), (OverflowError, ValueError)),
        ("flash with 65 lines", lambda: pin.animate.flash(lines=65), ValueError),
        ("flash zero length", lambda: pin.animate.flash(length=0), ValueError),
        ("flash negative gap", lambda: pin.animate.flash(gap=-0.1), ValueError),
        ("flash width without color", lambda: pin.animate.flash(width=0.1), ValueError),
        ("circumscribe negative padding", lambda: pin.animate.circumscribe(padding=-1), ValueError),
        ("indicate zero scale", lambda: pin.animate.indicate(scale_factor=0), ValueError),
        ("wiggle negative amplitude", lambda: pin.animate.wiggle(amplitude=-0.1), ValueError),
        ("wiggle zero count", lambda: pin.animate.wiggle(count=0), ValueError),
        ("spotlight zero dim", lambda: scene.fx.spotlight(pin, dim=0), ValueError),
        ("spotlight dim above 1", lambda: scene.fx.spotlight(pin, dim=1.5), ValueError),
        ("spotlight of another type", lambda: scene.fx.spotlight("pin"), TypeError),
        ("spotlight of nothing", lambda: scene.fx.spotlight([]), (TypeError, ValueError)),
        ("spotlight a stranger", lambda: scene.fx.spotlight(module.Scene(frame=(16, 9)).geometry.circle(1)), ValueError),
        ("boundary of one color", lambda: pin.animated_boundary(["red"]), ValueError),
        ("boundary NaN rate", lambda: pin.animated_boundary(["red", "blue"], cycle_rate=float("nan")), ValueError),
        ("boundary zero width", lambda: pin.animated_boundary(["red", "blue"], width=0), ValueError),
        ("boundary bad color", lambda: pin.animated_boundary(["red", 3.5]), (TypeError, ValueError)),
    ):
        if not raises_error(expected, operation):
            failures.append(f"{description} did not raise")
    try:
        border = pin.animated_boundary(["#3b82f6", "#a855f7", "#06b6d4"], cycle_rate=0.5, padding=0.2)
        if not isinstance(border, module.Drawable):
            failures.append("animated_boundary did not return a Drawable")
        scene.play([
            pin.animate.blink(2).duration(0.6),
            label["mundo"].animate.flash_under().duration(0.5),
        ])
        scene.play([scene.fx.spotlight(label, dim=0.6).duration(0.8)])
        scene.play([pin.animate.broadcast(count=3).duration(1.0)])
        scene.play([pin.animate.flash().duration(0.6), label.animate.circumscribe().duration(0.8)])
        scene.play([border.animate.fade_out()])
    except Exception as error:
        failures.append(f"playing the emphasis effects failed: {error}")
    return failures


def validate_stroke_contract(module):
    """Stroke styles keep their dashes under stroke() and take an alignment."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    try:
        dotted = module.StrokeStyle("#f59e0b", 0.08, dashes=[0, 0.2], align="outside")
        box = scene.geometry.rect(2, 1).stroke_style(dotted).stroke("#ffffff", 0.05)
        if not isinstance(box, module.Drawable):
            failures.append("stroke after stroke_style did not return a Drawable")
        scene.geometry.cross(0.5)
        scene.geometry.right_angle(0.5)
        scene.geometry.fill_level(scene.geometry.rect(2, 0.4), "#f59e0b", 0.5, direction="right")
    except Exception as error:
        failures.append(f"stroke styles failed: {error}")
    if not raises_error(ValueError, lambda: module.StrokeStyle("#ffffff", 0.1, align="middle")):
        failures.append("an unknown StrokeStyle align did not raise ValueError")
    return failures


def validate_text_contract(module):
    """Code text is literal, root styles outline, and shown text changes at the cursor."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    try:
        scene.text("stagger(*grows) and x_1 \\$", role="code")
        outlined = scene.text("Notice", style=module.TextStyle(stroke="#f59e0b", decorations=["underline"]))
        cut = scene.text("one two three four five six", wrap=2, max_lines=1, overflow="ellipsis")
        scene.play([outlined.animate.write(order="random", seed=3), cut.animate.fade_in()])
        outlined.become("Changed")
        cut["two"].fill("#f59e0b")
    except Exception as error:
        failures.append(f"text contract failed: {error}")
    if not raises_error(ValueError, lambda: scene.text("stagger(*grows)")):
        failures.append("unbalanced markup outside the code role did not raise ValueError")
    return failures


def validate_pointer_contract(module):
    """The demonstration pointer keeps track of its tip and checks its targets."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    button = scene.geometry.rect(2, 1).move_to(3, -2)
    cursor = scene.ui.pointer(style="hand", size=1.5, at=(-4, 2))
    if cursor.position != (-4.0, 2.0) or not isinstance(cursor.drawable, module.Drawable):
        failures.append("a pointer did not start at `at` as a drawable")
    scene.play(cursor.animate.to(button).duration(0.4))
    if cursor.position != (3.0, -2.0):
        failures.append(f"animate.to a drawable did not leave the tip on its center: {cursor.position}")
    scene.play(cursor.animate.click(radius=0.4))
    scene.play(cursor.animate.to(button, anchor="top_left", arc=0.3).duration(0.4))
    if cursor.position != (2.0, -1.5):
        failures.append(f"animate.to did not leave the tip on the anchor: {cursor.position}")
    token = scene.geometry.circle(0.2).move_to(0, 0)
    scene.play(cursor.animate.drag((0, 1), token, duration=0.4))
    if any(abs(a - b) > 1e-6 for a, b in zip(token.bounds().center, (-2.0, 2.5))):
        failures.append(f"drag did not carry the object as far as the tip: {token.bounds().center}")
    scene.play(cursor.animate.to(scene.layout.safe.inset("80px")).duration(0.2))
    if cursor.jump((1, 1)) is not cursor or cursor.position != (1.0, 1.0):
        failures.append("jump did not place the tip and return the pointer")
    # A click presses by scaling, so a size given to the drawable stays.
    cursor.drawable.scale_to(2.0)
    before = cursor.drawable.bounds().width
    scene.play(cursor.animate.click())
    if abs(cursor.drawable.bounds().width - before) > 1e-6:
        failures.append("a click changed the size given to the pointer")
    flat = scene.ui.pointer()
    ball = scene.geometry.circle(0.2)
    cursor_3d = scene.ui.pointer(style="text", at=(0, 0, 0))
    marker = scene.geometry.circle(0.1).move_to_3d(0, 0, 0).billboard()
    scene.play(cursor_3d.animate.to((1, 1, 1)).duration(0.2))
    scene.play(cursor_3d.animate.click())
    scene.play(cursor_3d.animate.drag((2, 1, 1), marker, duration=0.2))
    if cursor_3d.position != (2.0, 1.0, 1.0):
        failures.append(f"a 3D pointer did not follow its 3D targets: {cursor_3d.position}")
    for description, operation, expected in (
        ("an unknown style", lambda: scene.ui.pointer(style="cross"), ValueError),
        ("a zero size", lambda: scene.ui.pointer(size=0), ValueError),
        ("a number as target", lambda: flat.animate.to(5), TypeError),
        ("a point of four coordinates", lambda: flat.animate.to((1, 2, 3, 4)), ValueError),
        ("an unknown anchor", lambda: flat.animate.to(ball, anchor="middle"), ValueError),
        ("a 2D target for a 3D pointer", lambda: cursor_3d.animate.to((1, 1)), ValueError),
        ("a 3D target for a 2D pointer", lambda: flat.animate.drag((1, 1, 1), ball), ValueError),
        ("an arc for a 3D pointer", lambda: cursor_3d.animate.to((0, 0, 0), arc=0.2), ValueError),
    ):
        if not raises_error(expected, operation):
            failures.append(f"{description} was accepted")
    if flat.position != (0.0, 0.0) or cursor_3d.position != (2.0, 1.0, 1.0):
        failures.append("a refused move still moved the pointer")
    return failures


def validate_layout_box_contract(module):
    """Boxes, styles, classes, zones and item rules keep their contracts."""
    failures = []
    scene = module.Scene(frame=(16, 9), margin=0.5)
    L = scene.layout
    pill = module.BoxStyle(direction="row", padding=("4px", "12px"), radius="full", background="white")
    if pill.but(background="black").to_dict().get("background") != "black":
        failures.append("BoxStyle.but did not override a property")
    L.classes(card=module.BoxStyle(padding="20px", background="white", border="black"))
    child = scene.geometry.rect(1, 1)
    card = L.box(L.column(child), "texto", class_="card", style=pill, gap="8px")
    if len(card) != 2 or card.background is None:
        failures.append("box children or background are wrong")
    if not isinstance(card[1], module.Text):
        failures.append("a string child did not become Text")
    if card.move_to(-2, 0) is not card or card.shift_by(0.1, 0) is not card:
        failures.append("positioning lost the Box subclass")
    if L.stack().background is not None:
        failures.append("an undecorated box unexpectedly has a background")
    torn = L.box("torn", background="white", edge=True)
    if torn.background is None:
        failures.append("edge=True left the box without a background")
    torn.set(edge={"size": "10px", "frequency": 8})
    torn.set(edge=False)
    for bad, error in (({"seed": 3}, ValueError), ({"angle": 1}, ValueError), ("torn", TypeError)):
        try:
            torn.set(edge=bad)
            failures.append(f"edge={bad!r} did not raise {error.__name__}")
        except error:
            pass
    added = scene.geometry.rect(2, 1)
    card.add(added, at=0)
    card.remove(added)
    # A child unfolds into its slot and folds out of it.
    unfolding = card.add(scene.geometry.rect(2, 1), at=1, duration=0.3, enter="unfold")
    card.remove(unfolding, duration=0.3, exit="fold")
    for description, operation in (
        ("an unknown enter", lambda: card.add(scene.geometry.rect(1, 1), enter="slide")),
        ("an unknown exit", lambda: card.remove(card[0], exit="slide")),
    ):
        if not raises_error(ValueError, operation):
            failures.append(f"Box accepted {description}")
    if child.item(grow=1, margin=(0, "auto")) is not child:
        failures.append("Drawable.item did not return the drawable")
    try:
        child.move_to(1, 1)
    except module.LayoutOwnershipError:
        pass
    else:
        failures.append("a box child accepted a positional operation")
    # Shape setters keep a child in its slot: only positioning is the box's.
    for name, setter in (("scale_to", lambda: child.scale_to(1.0)), ("rotate_to", lambda: child.rotate_to(0.0))):
        try:
            setter()
        except module.LayoutOwnershipError as error:
            failures.append(f"a box child refused {name}: {error}")
    # basis takes the sizes width and height take.
    for basis in ("40%", "hug", "fill", "120px", 1.5):
        try:
            L.row(L.box("x").item(basis=basis), "y", width=6)
        except (TypeError, ValueError) as error:
            failures.append(f"basis={basis!r} was refused: {error}")
    # A row or a column names its direction over a style's.
    first, second = L.box("one"), L.box("two")
    L.column(first, second, style=module.BoxStyle(direction="row"))
    if not second.bounds().center[1] < first.bounds().center[1] - 0.1:
        failures.append("a style's direction turned L.column into a row")
    zones = L.zones(module.Zones.rows(["1fr", "2fr"], names=["top", "body"], gap="10px"))
    body = zones["body"]
    if not (zones["top"].bottom > body.top and body.width > 0):
        failures.append("zones did not divide the safe area in order")
    # A root box takes a zone or an object as its region; Zone.crop moves edges to scene coordinates.
    safe = L.safe
    index = safe.crop(top=0.95, right=-1.5)
    if (index.top, index.right, index.left, index.bottom) != (0.95, -1.5, safe.left, safe.bottom):
        failures.append("Zone.crop did not move only the edges it was given")
    inside = L.column(L.box("uno"), L.box("dos"), within=index, width="fill", height="fill", justify="start")
    region = inside.bounds()
    if not (abs(region.right - index.right) < 1e-6 and abs(region.top - index.top) < 1e-6 and abs(region.left - index.left) < 1e-6):
        failures.append(f"a root box did not fill the zone it was given: {region}")
    frame_box = scene.geometry.rect(4, 2).move_to(3, -1)
    over_object = L.row(L.box("x"), within=frame_box, width="fill", height="fill")
    if abs(over_object.bounds().x - 3) > 1e-6:
        failures.append("a root box did not take the region of an object")
    for description, operation in (
        ("an unknown within name", lambda: L.box(within="page")),
        ("a number as within", lambda: L.box(within=3)),
        ("a non-finite crop edge", lambda: safe.crop(top=float("nan"))),
    ):
        if not raises_error((ValueError, TypeError), operation):
            failures.append(f"{description} was accepted")
    part = zones[1:]
    if not isinstance(part, module.ZoneSet) or len(part) != 1 or part.names != ["body"]:
        failures.append("a ZoneSet slice is not a ZoneSet of those zones")
    try:
        scene.canvas.color("shadow")
    except ValueError:
        failures.append("the theme has no shadow color")
    free = scene.geometry.circle(0.5)
    if free.place(body, anchor="top_left", padding="12px") is not free:
        failures.append("Drawable.place did not return the drawable")
    scene.play(card.animate.fade_in().duration(0.2))
    # text_box chooses the box a text is laid out by.
    for mode in ("line", "cap", "ink"):
        L.box("Título", text_box=mode)
        scene.text("Título", text_box=mode)
        module.TextFlow(text_box=mode)
    try:
        scene.text("x", text_box="baseline")
    except ValueError:
        pass
    else:
        failures.append("text_box accepted an unknown mode")
    # A decorated box that resolves to nothing is reported with its path.
    empty_bar = L.box(background="red")
    holder = L.column(L.box("x"), empty_bar)
    if not any("zero" in message and message.startswith("column[1]") for message in holder.diagnostics()):
        failures.append(f"an empty decorated box was not diagnosed: {holder.diagnostics()}")
    # A box places its children; they still animate freely from there.
    for name, animation in (
        ("fade_in_from", lambda: child.animate.fade_in_from(module.Direction.UP)),
        ("shift_by", lambda: child.animate.shift_by(0.5, 0)),
        ("move_to", lambda: child.animate.move_to(0, 0)),
        ("scale_by", lambda: child.animate.scale_by(1.2)),
        ("rotate_by", lambda: child.animate.rotate_by(0.3)),
        ("grow_from_edge", lambda: card[1].animate.grow_from_edge(module.Direction.LEFT)),
    ):
        try:
            scene.play(animation().duration(0.2))
        except (ValueError, module.LayoutOwnershipError) as error:
            failures.append(f"a box child refused animate.{name}: {error}")
    # reveal: one stagger with the usual policy, and checked arguments.
    slide = L.column(L.box("Título", role="title"), L.box(height="4px", width="fill", background="#4f46e5"), L.box("texto"), background="#f8fafc")
    if not isinstance(slide.reveal(), module.Composition):
        failures.append("Box.reveal did not return a Composition")
    scene.play(slide.reveal(each=0.05, duration=0.3, direction=module.Direction.LEFT, rules="fade"))
    for description, operation in (
        ("an unknown rules mode", lambda: slide.reveal(rules="slide")),
        ("a zero duration", lambda: slide.reveal(duration=0)),
        ("a box with nothing to show", lambda: L.box().reveal()),
    ):
        if not raises_error(ValueError, operation):
            failures.append(f"reveal accepted {description}")
    # walk lists backgrounds and pieces at any depth, in draw order.
    inner_text = scene.text("dentro")
    inner = L.row(inner_text, background="red")
    outer = L.column("fuera", inner, background="white")
    plain = outer.walk()
    if len(plain) != 4 or plain[0] is None or plain[-1] is not inner_text:
        failures.append(f"Box.walk did not list background, children and nested pieces: {plain}")
    if not any(piece is inner for piece in outer.walk(boxes=True)) or len(outer.walk(boxes=True)) != 5:
        failures.append("Box.walk(boxes=True) did not include the nested box")
    if any(piece is outer for piece in outer.walk(boxes=True)):
        failures.append("Box.walk listed the box itself")
    scene.play(outer.stagger(lambda piece: piece.animate.fade_in(), each=0.05))
    scene.play(outer.stagger(lambda piece: piece.animate.fade_out() if piece is inner_text else None, boxes=True))
    for operation, expected in (
        (lambda: outer.stagger(5), TypeError),
        (lambda: outer.stagger(lambda piece: None), ValueError),
    ):
        try:
            operation()
        except expected:
            pass
        else:
            failures.append("Box.stagger accepted invalid arguments")
    # find, cascade and reordering.
    found_text = outer.find(type=module.Text)
    if found_text is None or not isinstance(found_text, module.Text):
        failures.append("Box.find(type=Text) did not return a Text")
    if outer.find(type=module.Text, where=lambda piece: False) is not None:
        failures.append("Box.find matched with a predicate that is always false")
    if len(outer.find_all(type=module.Text)) != 2:
        failures.append("Box.find_all(type=Text) did not list both texts")
    if outer.find(type=module.Box) is not inner:
        failures.append("Box.find did not search nested boxes")
    if outer.find(type=module.Box, boxes=False) is not None:
        failures.append("Box.find(boxes=False) still returned a box")
    if not (raises_error(TypeError, lambda: outer.find(where=3))):
        failures.append("Box.find accepted a non-callable predicate")
    scene.play(outer.cascade(each=0.05).fade_in())
    scene.play(outer.cascade(boxes=True, origin="center").shift_by(0.1, 0))
    if not raises_error(AttributeError, lambda: outer.cascade().no_such_animation()):
        failures.append("BoxCascade accepted an unknown animation")
    if not raises_error(ValueError, lambda: L.box().cascade().fade_in()):
        failures.append("BoxCascade on an empty box did not raise")
    row = L.row(*[L.box(name) for name in "abc"])
    a, b, c = row.children
    row.move_child(c, 0)
    row.swap(a, b, duration=0.2)
    row.reverse()
    if row.children[0] is not a and len(row.children) != 3:
        failures.append("reordering lost children")
    named = L.column("uno", "dos", scene.text("tres"))
    if named.find(text="dos") is None or named.find(text="dos") is not named[1]:
        failures.append("Box.find(text=...) did not find the text by its content")
    if named.find(text="nada") is not None or named[0].content != "uno":
        failures.append("Text.content or a missing text match is wrong")
    seen = []
    if named.each(lambda piece: seen.append(piece), type=module.Text) is not named or len(seen) != 3:
        failures.append("Box.each did not visit the texts and return the box")
    if not raises_error(TypeError, lambda: named.each(5)):
        failures.append("Box.each accepted a non-callable")
    row.move_child(a, -1)
    if row.children[-1] is not a:
        failures.append("move_child with a negative position did not move to the end")
    if not raises_error(IndexError, lambda: row.move_child(a, 3)):
        failures.append("move_child accepted an out-of-range position")
    if not raises_error(ValueError, lambda: row.move_child(scene.geometry.rect(1, 1), 0)):
        failures.append("move_child accepted a non-child")
    for operation in (
        lambda: L.box(radius=-1),
        lambda: L.box(border_width=float("nan")),
        lambda: L.box(direction="diagonal"),
        lambda: L.box(width="3em"),
        lambda: L.box(unknown_property=1),
        lambda: L.box(class_="missing"),
        lambda: zones["missing"],
    ):
        try:
            operation()
        except (ValueError, TypeError, KeyError):
            pass
        else:
            failures.append("box or zone accepted invalid arguments")
    return failures


def validate_fluent_setters_keep_their_class(module):
    """Fluent setters return the receiver itself, so composite handles keep
    their parts when chained (issue #267)."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    readout = scene.viz.readout(3.0, format=".0f", label="x").move_to(0, 0)
    if not isinstance(readout, module.Readout):
        failures.append(f"Readout.move_to returned {type(readout).__name__}")
    else:
        readout.number.fill("red")
        chained = readout.shift_by(0.5, 0).fill("blue").opacity(0.8).scale_by(1.2)
        if chained is not readout:
            failures.append("chained Readout setters did not return the same object")
    variable = scene.viz.variable(1.0, label="t").move_to(-2, 1).fill("red")
    if not isinstance(variable, module.Variable):
        failures.append(f"Variable setters returned {type(variable).__name__}")
    dimension = scene.mechanics.dimension_between((-2, -1), (2, -1), 0.4).stroke("white", 0.02).shift_by(0, 0.1)
    if not isinstance(dimension, module.Dimension):
        failures.append(f"Dimension setters returned {type(dimension).__name__}")
    else:
        dimension.line.stroke("red", 0.02)
    circle = scene.geometry.circle(1)
    if circle.move_to(1, 1) is not circle:
        failures.append("Drawable.move_to did not return the same object")
    text = scene.text("x")
    try:
        chained = (
            text.fill("red")
            .stroke("white", 0.02, align="outside", scale_with_object=False)
            .opacity(0.8)
            .glow("red")
            .scale_by(1.2)
            .next_to(circle, module.Direction.RIGHT)
        )
    except Exception as error:
        failures.append(f"chained Text setters failed: {error}")
    else:
        if chained is not text:
            failures.append(f"chained Text setters returned {type(chained).__name__}")
    return failures


def validate_readout_number_formats(module):
    """Readouts follow Python's format specification and reject the rest."""
    failures = []
    scene = module.Scene(frame=(16, 9))
    for spec in ("05.2f", "+,.1f", "_.0f", ".3e", ".2g", ".1%", "*^9.1f", "z.1f"):
        try:
            scene.viz.readout(0.07, format=spec)
        except Exception as error:
            failures.append(f"readout rejected the valid format {spec!r}: {error}")
    for spec in ("d", ",d", "s", ".f", "2.2.2f", ".2fx"):
        for create in (
            lambda: scene.viz.readout(1.0, format=spec),
            lambda: scene.viz.variable(1.0, label="x", format=spec),
            lambda: scene.mechanics.dimension_between((0, 0), (1, 0), 0.4, show_value=True, format=spec),
        ):
            try:
                create()
            except ValueError:
                pass
            else:
                failures.append(f"a readout accepted the unsupported format {spec!r}")
    try:
        scene.viz.readout(1.0, label="t", unit="s", font="DejaVu Sans", weight=700)
        scene.viz.variable(1.0, label="x", font="DejaVu Sans")
    except Exception as error:
        failures.append(f"readout rejected font and weight: {error}")
    for weight in (0, 1001):
        try:
            scene.viz.readout(1.0, weight=weight)
        except ValueError:
            pass
        else:
            failures.append(f"readout accepted weight={weight}")
    return failures


def validate_narration_contract(module: object) -> list[str]:
    """Voiceover takes set the pace; a live take turns stops into holds."""
    import json
    import tempfile
    import warnings
    import wave

    failures: list[str] = []
    with tempfile.TemporaryDirectory() as directory:
        narration = Path(directory) / "narration"
        narration.mkdir()

        def record(key: str, seconds: float, sidecar: dict) -> None:
            with wave.open(str(narration / f"{key}.wav"), "wb") as take:
                take.setnchannels(1)
                take.setsampwidth(2)
                take.setframerate(8000)
                take.writeframes(b"\0\0" * int(8000 * seconds))
            (narration / f"{key}.json").write_text(json.dumps(sidecar), encoding="utf-8")

        record("intro", 4.0, {"markers": {"recta": 1.5}})
        record("clase", 6.0, {"holds": [2.0]})

        scene = module.Scene(frame=(16, 9))
        scene.assets.assets_dir(directory)
        scene.wait(0.5)
        with scene.voiceover("intro", text="la recta y su pendiente") as vo:
            if not vo.recorded or vo.duration != 4.0 or vo.start != 0.5:
                failures.append("a recorded voiceover must report its take's start and length")
            if vo.until("recta") != 1.5:
                failures.append("Voiceover.until did not use the tapped marker")
            vo.wait_until("recta")
            if abs(scene.cursor - 2.0) > 1e-9:
                failures.append("Voiceover.wait_until did not advance to the marker")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                vo.wait_until("tangente")
            if not any(issubclass(w.category, UserWarning) for w in caught):
                failures.append("a missing marker must emit a UserWarning")
        if abs(scene.cursor - 4.5) > 1e-9:
            failures.append("leaving a voiceover block must wait for the rest of the take")
        try:
            vo.wait_until("recta")
        except ValueError:
            pass
        else:
            failures.append("a finished voiceover accepted another marker")

        estimated = scene.voiceover("resumen", text="uno dos tres cuatro cinco")
        if estimated.recorded or abs(estimated.duration - 2.4) > 1e-9:
            failures.append("an unrecorded voiceover must be estimated from its text")
        estimated.finish()

        (Path(directory) / "guion.md").write_text(
            "# Guion\n\n## desde-guion\nuno dos tres cuatro cinco\n", encoding="utf-8"
        )
        scene.narration_script("guion.md")
        scripted = scene.voiceover("desde-guion")
        if scripted.text != "uno dos tres cuatro cinco" or abs(scripted.duration - 2.4) > 1e-9:
            failures.append("a voiceover without text must read its narration script section")
        scripted.finish()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            scene.voiceover("sin-seccion").finish()
        if not any(issubclass(w.category, UserWarning) for w in caught):
            failures.append("a key missing from the narration script must warn")

        scene.live_take("clase")
        start = scene.cursor
        scene.wait(1.0)
        scene.stop()
        if abs(scene.cursor - (start + 3.0)) > 1e-9 or scene.stops:
            failures.append("a recorded live take must replace stops with its holds")
        for invalid in ("a/b", "intro"):
            try:
                scene.voiceover(invalid)
            except ValueError:
                pass
            else:
                failures.append(f"voiceover accepted the key {invalid!r}")
    return failures


def validate_text_animator_contract(module) -> list[str]:
    """Text range animator, masked reveals, blur-in and tracking (TX-01/02/05)."""
    failures: list[str] = []
    scene = module.Scene(frame=(16, 9))
    title = scene.text("uno dos\ntres")
    wave = title.animator(by="word", shape="round", order="random", seed=3)
    if wave.set(offset=(0, -0.4), opacity=0.0, scale=0.6, rotation=0.2) is not wave:
        failures.append("TextAnimator.set must return the animator")
    if not isinstance(wave.animate, module.TextAnimatorAnimation):
        failures.append("TextAnimator.animate did not return its typed proxy")
    for anim in (
        wave.animate.sweep().duration(1.2),
        wave.animate.sweep(1.0, 0.0, stagger=0.05),
        title.animate.reveal(by="line", style="slide_up", mask=True, stagger=0.06),
        title.animate.reveal(by="word", style="blur", stagger=0.04),
        title.animate.conceal(by="line", style="slide_up"),
        title.animate.blur_in(sigma=0.3, by="grapheme", stagger=0.02),
        title.animate.tracking(0.0),
    ):
        if not isinstance(anim, module.Anim):
            failures.append(f"text animator preset returned {type(anim).__name__}, not Anim")
    if title.tracking(0.4) is not title:
        failures.append("Text.tracking must return the Text")
    if not isinstance(title.words[0].animate.reveal("from_below"), module.Anim):
        failures.append("the text selection reveal(style) form stopped working")
    for style in ("slide_left", "slide_right", "pop", "bounce", "rotate", "flip", "drop", "scatter", "zoom"):
        for build in (title.animate.reveal, title.animate.conceal):
            if not isinstance(build(style, by="word", order="random", seed=4), module.Anim):
                failures.append(f"{style} must build an Anim")
    circle = scene.geometry.circle(1.0)
    for style in ("slide", "fly", "wipe", "zoom", "pop", "bounce", "spin", "blur", "iris", "split", "blinds"):
        args = (module.Direction.LEFT,) if style in ("slide", "fly", "wipe") else ()
        for side in ("in", "out"):
            anim = getattr(circle.animate, f"{style}_{side}")(*args)
            scene.play(anim.duration(0.4))
    for style in (
        "flip", "elastic", "roll", "swing", "glitch", "pixelate", "dissolve", "flicker",
        "shatter", "assemble", "dust", "sparkle",
    ):
        for side in ("in", "out"):
            build = getattr(circle.animate, f"{style}_{side}")
            scene.play(build().duration(0.4))
    caption = scene.text("Open")
    scene.play(caption.animate.flip_in("x", perspective=-0.4, pivot=module.Direction.DOWN))
    scene.play(caption.animate.elastic_out(1.2, 0.4, pivot=module.Direction.RIGHT))
    scene.play(caption.animate.roll_in(module.Direction.LEFT, 1.5, angle=-math.tau))
    scene.play(caption.animate.swing_out(module.Direction.UP_LEFT, angle=0.8))
    scene.play(caption.animate.glitch_in(1, seed=42).duration(0.6))
    scene.play(caption.animate.pixelate_out(250))
    scene.play(caption.animate.dissolve_in(16, seed=2**32 - 1))
    scene.play(caption.animate.flicker_out(2, seed=6))
    scene.play(caption.animate.shatter_in(8, 8, spread=0.8, seed=17).duration(0.7))
    scene.play(caption.animate.dust_out(module.Direction.UP_RIGHT, 1.5, grain=0.05, seed=7))
    scene.play(caption.animate.assemble_in(4, 3, spread=0, seed=5))
    scene.play(caption.animate.sparkle_out(0.25, seed=2**32 - 1))
    scene.play(circle.animate.blinds_in(4, axis="x"))
    scene.play(circle.animate.split_out("y"))
    term = title.words[0]
    for style in ("fade", "wipe", "from_below", "slide_right", "scatter", "pop"):
        options = {} if style in ("wipe", "from_below") else dict(by="grapheme", order="center", seed=3)
        for build in (term.animate.reveal, term.animate.conceal):
            if not isinstance(build(style, **options), module.Anim):
                failures.append(f"selection {style} must build an Anim")
    scene.play(term.animate.reveal("pop", by="grapheme", stagger=0.12))
    scene.play(term.animate.conceal("slide_down", mask=False))
    scene.play(title.animate.blur_out(by="word"))
    rejected = (
        (ValueError, lambda: title.animate.conceal(order="sideways")),
        (ValueError, lambda: title.animate.reveal(order="sideways")),
        (ValueError, lambda: circle.animate.fade_out_to(module.Direction.LEFT, -1)),
        (ValueError, lambda: circle.animate.shrink_to_point(float("nan"), 1)),
        (ValueError, lambda: circle.animate.opacity(0.5).pop_in()),
        (ValueError, lambda: circle.animate.shatter_in(0, 4)),
        (ValueError, lambda: circle.animate.shatter_out(spread=-1)),
        (ValueError, lambda: circle.animate.assemble_in(9, 8)),
        (ValueError, lambda: circle.animate.assemble_out(spread=float("nan"))),
        (ValueError, lambda: circle.animate.dust_in(module.Direction.custom(0, 0))),
        (ValueError, lambda: circle.animate.dust_out(grain=0)),
        (ValueError, lambda: circle.animate.dust_in(distance=-0.1)),
        (ValueError, lambda: circle.animate.sparkle_in(0)),
        (ValueError, lambda: circle.animate.sparkle_out(float("inf"))),
        (OverflowError, lambda: circle.animate.shatter_out(seed=-1)),
        (ValueError, lambda: circle.animate.opacity(0.5).assemble_in()),
        (ValueError, lambda: circle.animate.glitch_in(float("nan"))),
        (ValueError, lambda: circle.animate.glitch_out(1.1)),
        (ValueError, lambda: circle.animate.pixelate_in(0)),
        (ValueError, lambda: circle.animate.pixelate_out(float("inf"))),
        (ValueError, lambda: circle.animate.dissolve_in(1081)),
        (ValueError, lambda: circle.animate.dissolve_out(-1)),
        (ValueError, lambda: circle.animate.flicker_in(0)),
        (ValueError, lambda: circle.animate.flicker_out(33)),
        (OverflowError, lambda: circle.animate.dissolve_out(seed=-1)),
        (OverflowError, lambda: circle.animate.glitch_in(seed=2**32)),
        (ValueError, lambda: circle.animate.opacity(0.5).glitch_out()),
        (ValueError, lambda: circle.animate.flip_in("z")),
        (ValueError, lambda: circle.animate.flip_out(perspective=-1)),
        (ValueError, lambda: circle.animate.flip_in(perspective=float("nan"))),
        (ValueError, lambda: circle.animate.elastic_in(amplitude=0.5)),
        (ValueError, lambda: circle.animate.elastic_out(period=0)),
        (ValueError, lambda: circle.animate.roll_in(distance=-1)),
        (ValueError, lambda: circle.animate.roll_out(angle=float("inf"))),
        (ValueError, lambda: circle.animate.swing_in(angle=float("nan"))),
        (ValueError, lambda: circle.animate.flip_in(pivot=module.Direction.custom(0, 0))),
        (ValueError, lambda: circle.animate.swing_out(module.Direction.custom(0, 0))),
        (ValueError, lambda: circle.animate.opacity(0.5).swing_out()),
        (ValueError, lambda: circle.animate.split_in("z")),
        (ValueError, lambda: circle.animate.blinds_in(1)),
        (ValueError, lambda: circle.animate.blinds_out(129)),
        (ValueError, lambda: term.animate.conceal("unknown")),
        (ValueError, lambda: term.animate.reveal("fade", order="sideways")),
        (ValueError, lambda: term.animate.conceal("pop", stagger=-1)),
        (TypeError, lambda: term.animate.reveal("wipe", order="center")),
        (ValueError, lambda: title.animator(shape="wobble")),
        (ValueError, lambda: title.animator(by="sentence")),
        (ValueError, lambda: wave.set(opacity=2.0)),
        (ValueError, lambda: title.animate.reveal(style="wipe")),
        (ValueError, lambda: title.animate.blur_in(sigma=-1.0)),
        (TypeError, lambda: term.animate.conceal("from_below", by="word")),
        (TypeError, lambda: circle.animate.blur_in(by="word")),
        (ValueError, lambda: title.animate.opacity(0.5).tracking(0.2)),
    )
    for error, build in rejected:
        try:
            build()
        except error:
            pass
        else:
            failures.append(f"a text animator call did not raise {error.__name__}")
    scene.play(title.animate.reveal(by="line"))
    scene.play(wave.animate.sweep())
    return failures


def validate_transition_contract(module: object) -> list[str]:
    """Vector reveals, easing on every transition and overlays on the cut."""
    failures: list[str] = []
    T, O = module.Transition, module.Overlay
    spring = module.Easing.spring(bounce=0.2)
    flash = O.flash(module.WHITE, 0.15)
    leak = O.light_leak(seed=2, hue=0.1)
    built = [
        T.cut(overlay=flash),
        T.cross_fade(0.4, easing=module.Easing.SMOOTH, overlay=leak),
        T.slide(0.5, "left", easing=spring),
        T.wipe(0.6, direction="left", feather=0.1),
        T.wipe(0.6, "up_right", 0.0),
        T.clock_wipe(0.8, start_angle=90),
        T.iris(0.7, center=(2, 1), shape="star"),
        T.blinds(0.6, count=8, angle=0),
        T.push(0.5, direction="up", overlay=flash),
    ]
    if not all(isinstance(value, T) for value in built):
        failures.append("Transition factories must return Transition")
    if "overlay=Overlay.flash" not in repr(built[0]):
        failures.append("Transition.cut(overlay=...) lost its overlay")
    for label, factory in [
        ("wipe direction", lambda: T.wipe(0.5, direction="sideways")),
        ("wipe feather", lambda: T.wipe(0.5, feather=1.5)),
        ("iris shape", lambda: T.iris(0.5, shape="blob")),
        ("blinds count", lambda: T.blinds(0.5, count=0)),
        ("push duration", lambda: T.push(0.0)),
        ("flash duration", lambda: O.flash(module.WHITE, -1.0)),
        ("light_leak intensity", lambda: O.light_leak(intensity=9.0)),
    ]:
        try:
            factory()
        except (ValueError, OverflowError):
            pass
        else:
            failures.append(f"Transition accepted an invalid {label}")
    scene = module.Scene(frame=(16, 9))
    scene.segment("first")
    stencil = scene.geometry.circle(1.0)
    scene.wait(0.5)
    scene.segment("second", T.iris(0.5, shape=stencil, overlay=flash))
    scene.wait(0.5)
    if abs(scene.cursor - 1.0) > 1e-9:
        failures.append("transition overlays must not change segment durations")

    # Drawables can stay out of the post-process, and segments blur on their own.
    scene = module.Scene(frame=(16, 9))
    scene.canvas.post = module.PostProcess.pixelate(12)
    label = scene.text("Live").post_process(False)
    box = scene.geometry.rect(1, 1)
    if box.post_process(False) is not box or not isinstance(label, module.Text):
        failures.append("post_process(False) must keep the drawable and its class")
    segment = scene.segment("wide")
    if segment.motion_blur(360, samples=12) is not segment or segment.motion_blur(None) is not segment:
        failures.append("Segment.motion_blur must return the segment")
    for name, call in [
        ("shutter", lambda: segment.motion_blur(900)),
        ("samples", lambda: segment.motion_blur(180, samples=1)),
    ]:
        if not raises_error(ValueError, call):
            failures.append(f"Segment.motion_blur accepted an invalid {name}")
    scene.wait(0.5)
    return failures


def validate_shader_transition_contract(module: object) -> list[str]:
    """Shader transitions: custom WGSL and the built-in presets."""
    failures: list[str] = []
    T = module.Transition
    mix = "fn transition(uv: vec2<f32>) -> vec4<f32> { return mix(gaanim_from(uv), gaanim_to(uv), progress * gaanim_uniforms.gain); }"
    built = [
        T.shader(mix, 0.6, uniforms={"gain": 1.0}),
        T.preset("cross_zoom", 0.8, strength=0.6),
        T.preset("directional_warp", 0.8, dx=0, dy=1, easing=module.Easing.SMOOTH),
        T.preset("ripple", 0.8),
        T.preset("glitch_displace", 0.5, strength=0.8, seed=3),
    ]
    if not all(isinstance(value, T) and "shader" in repr(value) for value in built):
        failures.append("shader transitions must return Transition")
    for label, factory in [
        ("WGSL without transition()", lambda: T.shader("fn other() {}", 0.5)),
        ("undeclared uniform", lambda: T.shader(mix, 0.5)),
        ("shader duration", lambda: T.shader(mix, 0.0, uniforms={"gain": 1.0})),
        ("preset name", lambda: T.preset("dissolve", 0.5)),
        ("preset setting", lambda: T.preset("ripple", 0.5, strength=1.0)),
        ("luma without image", lambda: T.preset("luma", 0.5)),
        ("image on another preset", lambda: T.preset("ripple", 0.5, image="map.png")),
        ("missing luma image", lambda: T.preset("luma", 0.5, image="missing-map.png")),
    ]:
        try:
            factory()
        except ValueError:
            pass
        else:
            failures.append(f"Transition accepted an invalid {label}")
    scene = module.Scene(frame=(16, 9))
    scene.segment("first")
    scene.wait(0.5)
    scene.segment("second", built[1])
    scene.wait(0.5)
    if abs(scene.cursor - 1.0) > 1e-9:
        failures.append("shader transitions must not change segment durations")
    return failures


def validate_magic_move_contract(module: object) -> list[str]:
    """Keyed magic move as an animation and as a segment transition."""
    failures: list[str] = []
    T = module.Transition
    transition = T.magic_move(0.8, key="name")
    if not isinstance(transition, T) or "magic_move" not in repr(transition):
        failures.append("Transition.magic_move must return a magic-move Transition")
    scene = module.Scene(frame=(16, 9))
    scene.segment("before")

    def board(rows):
        bars = [
            scene.geometry.rect(score, 0.5).move_to(score / 2 - 4, 1 - rank).named(name)
            for rank, (name, score) in enumerate(rows)
        ]
        return scene.geometry.group(bars)

    before = board([("ana", 3), ("bo", 2), ("cy", 1)])
    after = board([("bo", 4), ("ana", 3), ("dee", 1)])
    if before.name is not None or before.named("board").name != "board":
        failures.append("Drawable.named/name must set and read the name")
    for label, factory in [
        ("blank name", lambda: after.named("  ")),
        ("key", lambda: module.magic_move(before, after, key="color")),
        ("unmatched mode", lambda: module.magic_move(before, after, unmatched="scale")),
        ("duration", lambda: module.magic_move(before, after, duration=0.0)),
        ("self move", lambda: module.magic_move(before, before)),
        ("transition key", lambda: T.magic_move(0.8, key="color")),
        ("transition duration", lambda: T.magic_move(0.0)),
    ]:
        try:
            factory()
        except ValueError:
            pass
        else:
            failures.append(f"magic_move accepted an invalid {label}")
    seen = []

    def key(drawable):
        seen.append(drawable)
        return drawable.name

    anim = module.magic_move(before, after, key=key, unmatched="cut")
    if not isinstance(anim, module.Anim) or not seen:
        failures.append("magic_move(key=callable) must call the key and return an Anim")
    try:
        module.magic_move(before, after, key=lambda drawable: 1 / 0)
    except ZeroDivisionError:
        pass
    else:
        failures.append("magic_move must propagate a key callable's exception")
    scene.play([module.magic_move(before, after, key="name").duration(0.8)])
    if abs(scene.cursor - 0.8) > 1e-9:
        failures.append("magic_move must advance the cursor by its duration")
    scene.segment("after", transition=T.magic_move(0.5, key="name"))
    board([("dee", 2), ("bo", 1)])
    scene.wait(0.5)

    # transform_matching takes "shapes", "tex" or "text" and moves the cursor.
    source, target = scene.text("abc"), scene.text("abd")
    start = scene.cursor
    for mode in ("shapes", "tex", "text", "TEX"):
        scene.geometry.transform_matching(source, target, mode=mode, duration=0.5)
    if abs(scene.cursor - start - 2.0) > 1e-9:
        failures.append("transform_matching must advance the cursor in every mode")
    if not raises_error(ValueError, lambda: scene.geometry.transform_matching(source, target, mode="glyphs")):
        failures.append("transform_matching accepted an unknown mode")
    if abs(scene.cursor - start - 2.0) > 1e-9:
        failures.append("a rejected transform_matching must not move the cursor")
    return failures


def validate_text_scene_unit_defaults(module: object) -> list[str]:
    """Text placement and effect defaults are scene units, like Drawable's."""
    failures: list[str] = []
    expected = {
        "next_to": {"spacing": 0.24},
        "to_edge": {"buff": 0.24},
        "to_corner": {"buff": 0.24},
        "glow": {"radius": 0.16},
        "blur": {"sigma": 0.04},
        # PyO3 renders negative literals as ``...``; ``y`` mirrors ``x``.
        "shadow": {"x": 0.08, "blur": 0.06},
    }
    for method, defaults in expected.items():
        for owner in (module.Text, module.Drawable):
            try:
                parameters = inspect.signature(getattr(owner, method)).parameters
            except (TypeError, ValueError):
                failures.append(f"{owner.__name__}.{method} has no runtime signature")
                continue
            for name, value in defaults.items():
                actual = parameters[name].default
                if actual != value:
                    failures.append(
                        f"{owner.__name__}.{method}({name}=...) defaults to {actual!r}, "
                        f"expected {value!r} scene units"
                    )
    return failures


def stub_signature(function: ast.FunctionDef) -> list[str]:
    """A stub function's parameters by name and kind, without ``self``/``cls``."""
    arguments = function.args
    names = [arg.arg for arg in arguments.posonlyargs + arguments.args]
    if arguments.vararg is not None:
        names.append("*" + arguments.vararg.arg)
    names += [f"{arg.arg}=" for arg in arguments.kwonlyargs]
    if arguments.kwarg is not None:
        names.append("**" + arguments.kwarg.arg)
    return [name for name in names if name not in ("self", "cls")]


def runtime_signature(function: object) -> list[str] | None:
    """A callable's parameters in the form of `stub_signature`, or ``None``
    when the callable publishes no signature."""
    try:
        parameters = inspect.signature(function).parameters.values()
    except (TypeError, ValueError):
        return None
    names = []
    for parameter in parameters:
        if parameter.name in ("self", "cls"):
            continue
        prefix, suffix = {
            inspect.Parameter.VAR_POSITIONAL: ("*", ""),
            inspect.Parameter.VAR_KEYWORD: ("**", ""),
            inspect.Parameter.KEYWORD_ONLY: ("", "="),
        }.get(parameter.kind, ("", ""))
        names.append(prefix + parameter.name + suffix)
    return names


def validate_native_method_signatures(module, tree: ast.Module) -> list[str]:
    """The methods of the native classes take what the stub declares.

    Every public method a stub class declares or inherits from a stub base
    class is compared, by parameter name and kind, with the method the
    native class resolves at runtime. Inherited methods matter: a subclass
    that redeclares a base setter in Rust (as ``Text.stroke`` once did) can
    drop a parameter the stub still promises. Overloaded methods and
    properties declare no single signature and are skipped, and a method
    whose code takes ``**options`` may list those options as keyword-only
    parameters in the stub.
    """
    classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}

    def decorator_names(function: ast.FunctionDef) -> set[str]:
        names = set()
        for decorator in function.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            if isinstance(target, ast.Name):
                names.add(target.id)
            elif isinstance(target, ast.Attribute):
                names.add(target.attr)
        return names

    def methods(node: ast.ClassDef) -> dict[str, ast.FunctionDef | None]:
        """Public methods declared in this class body; ``None`` marks a name
        that is overloaded or a property."""
        found: dict[str, ast.FunctionDef | None] = {}
        for child in node.body:
            if isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                found[child.target.id] = None
            if not isinstance(child, ast.FunctionDef) or child.name.startswith("_"):
                continue
            decorators = decorator_names(child)
            if child.name in found or decorators & {"overload", "property", "setter", "deleter"}:
                found[child.name] = None
            else:
                found[child.name] = child
        return found

    def stub_lineage(node: ast.ClassDef) -> list[ast.ClassDef]:
        lineage, pending, seen = [], [node], set()
        while pending:
            current = pending.pop(0)
            if current.name in seen:
                continue
            seen.add(current.name)
            lineage.append(current)
            pending.extend(
                classes[base.id]
                for base in current.bases
                if isinstance(base, ast.Name) and base.id in classes
            )
        return lineage

    failures = []
    for name, node in classes.items():
        native_class = getattr(module, name, None)
        if native_class is None:
            continue
        resolved: dict[str, tuple[str, ast.FunctionDef | None]] = {}
        for owner in stub_lineage(node):
            for method, function in methods(owner).items():
                resolved.setdefault(method, (owner.name, function))
        for method, (owner, function) in sorted(resolved.items()):
            if function is None:
                continue
            runtime = inspect.getattr_static(native_class, method, None)
            if runtime is None:
                continue
            if isinstance(runtime, (staticmethod, classmethod)):
                runtime = getattr(native_class, method)
            actual = runtime_signature(runtime)
            if actual is None:
                continue
            expected = stub_signature(function)
            # `**options` in the code may stand for the keyword-only
            # parameters the stub spells out.
            spelled_out = (
                actual[-1:] != []
                and actual[-1].startswith("**")
                and [name for name in expected if not name.endswith("=")] == actual[:-1]
            )
            if expected != actual and not spelled_out:
                declared = name if owner == name else f"{name} (from {owner})"
                failures.append(
                    f"{declared}.{method} takes {expected} in the stub, the code {actual}"
                )
    return failures


def main() -> int:
    tree = ast.parse(STUB.read_text(encoding="utf-8"), filename=str(STUB))
    module = importlib.import_module("gaanim.gaanim_core")
    missing: list[str] = []

    try:
        module.Scene(1280, 720)
    except TypeError:
        pass
    else:
        missing.append("Scene still accepts the removed positional pixel constructor")

    try:
        module.Scene(frame=(0, 9))
    except ValueError:
        pass
    else:
        missing.append("Scene accepted a non-positive logical frame")

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            native_class = getattr(module, node.name, None)
            if native_class is None:
                missing.append(node.name)
                continue
            for member in declared_members(node):
                # PyO3 serves `__getattr__` from a type slot, not a class attribute.
                if member == "__getattr__":
                    continue
                if not hasattr(native_class, member):
                    missing.append(f"{node.name}.{member}")
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and not node.target.id.startswith("_")
            and not hasattr(module, node.target.id)
        ):
            missing.append(node.target.id)
        elif (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name in {"part", "parts", "parallel", "sequence", "stagger", "magic_move", "quantity"}
        ):
            if not hasattr(module, node.name):
                missing.append(node.name)

    missing.extend(validate_visualization_contract(module))
    missing.extend(validate_layout_detach_contract(module))
    missing.extend(validate_reactive_connector_contract(module))
    missing.extend(validate_camera_rig_contract(module))
    missing.extend(validate_camera_motion_contract(module))
    missing.extend(validate_parallax_layer_contract(module))
    missing.extend(validate_text_on_path_contract(module))
    missing.extend(validate_rough_notation_contract(module))
    missing.extend(validate_extrude_contract(module))
    missing.extend(validate_primitives_3d_contract(module))
    missing.extend(validate_mesh_copies_contract(module))
    missing.extend(validate_gltf_contract(module))
    missing.extend(validate_in_3d_contract(module))
    missing.extend(validate_deform_contract(module))
    missing.extend(validate_transparency_3d_contract(module))
    missing.extend(validate_spot_light_contract(module))
    missing.extend(validate_fields_3d_contract(module))
    missing.extend(validate_camera_framing_contract(module))
    missing.extend(validate_camera_shots_contract(module))
    missing.extend(validate_deg_contract(module))
    missing.extend(validate_matrix_contract(module))
    missing.extend(validate_matrix_logical_units(module))
    missing.extend(validate_matrix_stub_typing())
    missing.extend(validate_python_module_stubs())
    missing.extend(validate_native_method_signatures(module, tree))
    missing.extend(validate_vector_geometry_contract(module))
    missing.extend(validate_camera_view_contract(module))
    missing.extend(validate_composition_contract(module))
    missing.extend(validate_motion_wave_contract(module))
    missing.extend(validate_composable_properties_contract(module))
    missing.extend(validate_easing_contract(module))
    missing.extend(validate_scene_capability_surface(module))
    missing.extend(validate_section_and_arrow_contract(module))
    missing.extend(validate_section_navigation_contract(module))
    missing.extend(validate_reactive_fill_level_contract(module))
    missing.extend(validate_polyline_connector_contract(module))
    missing.extend(validate_audio_signals_contract(module))
    missing.extend(validate_copy_and_offset_contract(module))
    missing.extend(validate_audio_viz_contract(module))
    missing.extend(validate_timeline_contract(module))
    missing.extend(validate_shader_effect_contract(module))
    missing.extend(validate_shader_uniform_mappings(module, tree))
    missing.extend(validate_matte_metaballs_glass_contract(module))
    missing.extend(validate_chalk_quantity_and_arc_contract(module))
    missing.extend(validate_layout_box_contract(module))
    missing.extend(validate_pointer_contract(module))
    missing.extend(validate_falloff_contract(module))
    missing.extend(validate_emphasis_contract(module))
    missing.extend(validate_stroke_contract(module))
    missing.extend(validate_text_contract(module))
    missing.extend(validate_fluent_setters_keep_their_class(module))
    missing.extend(validate_readout_number_formats(module))
    missing.extend(validate_editorial_contract(module))
    missing.extend(validate_slide_builds_contract(module))
    missing.extend(validate_links_contract(module))
    missing.extend(validate_data_structures_contract(module))
    missing.extend(validate_constructions_contract(module))
    missing.extend(validate_theme_typography_contract(module))
    missing.extend(validate_default_theme_contract(module, tree))
    missing.extend(validate_theme_colors_contract(module, tree))
    missing.extend(validate_stub_attribute_writability(module, tree))
    missing.extend(validate_timeline_cursor_contract(module))
    missing.extend(validate_timeline_labels_contract(module))
    missing.extend(validate_narration_contract(module))
    missing.extend(validate_text_animator_contract(module))
    missing.extend(validate_transition_contract(module))
    missing.extend(validate_magic_move_contract(module))
    missing.extend(validate_shader_transition_contract(module))
    missing.extend(validate_text_scene_unit_defaults(module))
    missing.extend(validate_runtime_type_aliases(module))
    missing.extend(validate_stub_type_aliases(module, tree))
    missing.extend(documented_text_api_failures(tree))
    missing.extend(documented_editorial_api_failures(tree))

    if missing:
        print("Stub declarations missing from gaanim.gaanim_core:", file=sys.stderr)
        print("\n".join(f"- {name}" for name in missing), file=sys.stderr)
        return 1

    print("Python stub matches the embedded PyO3 surface.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
