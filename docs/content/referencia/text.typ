#import "../../components/section.typ": docs-chapter
#import "../../components/api.typ": api-entry

#show: docs-chapter.with(
  title: "Texto",
  description: "scene.text: prosa, ecuaciones, partes semánticas, estilo, flujo, selecciones y documentos Typst",
  route: "/referencia/text/",
  nav: "Texto",
)

= Texto

`scene.text(...)` crea prosa, títulos, párrafos, matemáticas y contenido mixto;
`scene.text.equation(...)` es su atajo para ecuaciones en bloque. Ambas
devuelven un `Text`: un `Drawable` vectorial que conserva la estructura
semántica, se mide con el mismo motor que #link("/referencia/layout/")[Layout]
y permite seleccionar y animar partes sueltas.

```python
# show-code: true
from gaanim import GOLD, Scene, TextFlow, part
scene = Scene(frame=(16, 9), background="#0f172a")
formula = part("formula", "$E = ", part("mass", "m", color=GOLD), " c^2$")
copy = scene.text(
    "La energía es ", formula,
    role="body",
    flow=TextFlow(wrap=5, align="center", line_spacing=1.2),
).move_to(0, 0)
scene.play([copy.animate.write(by="part").duration(1.0)])
# output: text_factory.webp
scene.render()
```

Cada pieza tiene una responsabilidad:

- `TextStyle` controla el aspecto de los glifos y las métricas tipográficas.
- `TextFlow` controla cómo se componen las líneas dentro del texto.
- Layout controla la caja exterior: relleno, ajuste, crecimiento y posición.
- `TextSelection` señala glifos dentro de un `Text`; nunca es un hijo
  independiente de Layout.

== Crear texto

Las dos fábricas de texto y los roles tipográficos del tema.

#api-entry(
  name: "Scene.text",
  kind: "factory",
  signature: "scene.text(*content, role=None, style=None, flow=None, font=None, math_font=None, size=None, weight=None, italic=None, color=None, opacity=None, letter_spacing=None, word_spacing=None, baseline=None, wrap=None, text_align=None, line_spacing=None, max_lines=None, overflow=None, direction=None, hyphenate=None, lang=None, markup=None) -> Text",
  params: (
    (name: "content", type: "str | TextPart | TextParts", default: none, desc: [Una o varias cadenas, partes semánticas o grupos de partes. El resultado no puede estar vacío.]),
    (name: "role", type: "str | None", default: "None", desc: [Rol tipográfico. Si todo es matemático se infiere `math`; si no, `body`.]),
    (name: "style / flow", type: "TextStyle | None / TextFlow | None", default: "None", desc: [Estilo y flujo reutilizables.]),
    (name: "font … baseline", type: "argumentos con nombre", default: "None", desc: [Ajustes directos de estilo: fuente, métricas, color, opacidad, espaciado y línea base. Sustituyen a `style`.]),
    (name: "wrap … lang", type: "argumentos con nombre", default: "None", desc: [Ajustes directos de flujo: ajuste de línea, alineación, límite de líneas, desbordamiento, dirección, guiones e idioma. Sustituyen a `flow`.]),
    (name: "markup", type: "bool | None", default: "None", desc: [Interpreta `*negrita*` y `_cursiva_`. `False` deja `*` y `_` literales (la matemática `$…$` sigue activa); `None` usa `text_markup` del tema, que por defecto es `True`.]),
  ),
  desc: [`$…$` activa la matemática y `\$` escribe un dólar literal. `color` acepta un `Color`, una cadena CSS/hex o una tupla RGB(A); `None` hereda el color del estilo o del tema. `lang="es"` con `hyphenate=True` da párrafos justificados con guiones en español. Contenido, delimitadores, roles, métricas o flujos inválidos lanzan `TypeError` o `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("Movimiento circular", role="title")
note = scene.text("Radio $r = 1.5$", size=0.36, color="#94a3b8").move_to(0, -1)
```
]

#api-entry(
  name: "Typography.equation",
  kind: "factory",
  params: (
    (name: "content", type: "str | TextPart | TextParts", default: none, desc: [Ecuación sin los delimitadores `$`.]),
    (name: "opciones", type: "igual que scene.text", default: "None", desc: [Comparte todo el estilo y el flujo de `scene.text` (salvo `lang` y `markup`).]),
  ),
  desc: [Envuelve el contenido como `$ … $`: esos espacios hacen que Typst componga una ecuación en bloque. Cada frontera entre piezas es un espacio normal de Typst, así que Typst decide el espaciado de operadores e identificadores. Sin rol ni tamaño explícitos usa el tamaño matemático de 0.44 unidades. Las filas de una ecuación partida con `\` guardan la separación de Typst entre filas con `line_spacing=1` y cada unidad de más la ensancha un tamaño de letra, como entre líneas de texto. Contenido vacío o matemática inválida lanzan `ValueError` al crear la ecuación.],
)[
```python
# show-code: true
from gaanim import GOLD, Scene, part, parts
scene = Scene(frame=(16, 9), background="#0f172a")
equation = scene.text.equation(
    part("sum_force", "sum F_t"),
    "=",
    parts(mass="m", acceleration="a_t"),
).move_to(0, 0)
equation["acceleration"].fill(GOLD)
scene.play([equation.animate.write(by="part").duration(1.0)])
# output: equation_factory.webp
scene.render()
```
]

#api-entry(
  name: "quantity",
  kind: "function",
  signature: "quantity(value: int | float, unit: str = \"\", *, decimals: int | None = None, decimal_separator: str = \".\") -> str",
  params: (
    (name: "value", type: "int | float", default: none, desc: [El número; un entero conserva sus cifras.]),
    (name: "unit", type: "str", default: "\"\"", desc: [Factores separados por espacios, `*`, `·` o `.`, cada uno con un exponente opcional (`m^3`, `s^-1`); `/` divide por los que siguen: `"kg m/s^2"`.]),
    (name: "decimals", type: "int | None", default: "None", desc: [Decimales fijos; sin él, la forma más corta del número.]),
    (name: "decimal_separator", type: "str", default: "\".\"", desc: [Un carácter, por ejemplo `","`.]),
  ),
  returns: (type: "str", desc: [Matemática Typst para `scene.text.equation`.]),
  desc: [Escribe cantidades con unidades de forma consistente, como `siunitx` en LaTeX: un espacio fino entre número y unidad (salvo en `°`, `′` y `″`), unidades en redonda, exponentes y una barra en lugar de una fracción. Así `1 m³` y `181 L` quedan espaciados igual. Una unidad mal formada lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import Scene, quantity
scene = Scene(frame=(16, 9), background="#0f172a")
volumen = scene.text.equation("V =", quantity(1, "m^3"), "=", quantity(1000, "L")).move_to(0, 0.8)
gravedad = scene.text.equation("g =", quantity(9.81, "m/s^2", decimal_separator=",")).move_to(0, -0.6)
scene.play([volumen.animate.write(), gravedad.animate.write()])
# output: quantity.webp
scene.render()
```
]

=== Roles

Los roles son `title`, `subtitle`, `kicker`, `heading`, `body`, `caption`,
`label`, `code` y `math`. Sus tamaños predeterminados, en unidades de escena,
son: `title` 0.64, `subtitle` 0.48, `kicker` 0.32, `heading` 0.48, `body` 0.40,
`caption` 0.32, `label` 0.36, `code` 0.36 y `math` 0.44. La prosa usa New
Computer Modern, el código JetBrains Mono y la matemática New Computer Modern
Math. Las tres vienen con Gaanim, así que el texto se ve igual en cualquier
equipo y en el navegador.
Con un tema, `kicker` toma el color `accent`, ideal para la línea corta sobre un
título:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
kicker = scene.text("MISMO TERREMOTO. TRES EDIFICIOS.", role="kicker").move_to(0, 3.77)
title = scene.text("¿Cuál sufrirá más?", role="title").move_to(0, 3)
```

El estilo se resuelve en este orden, de menor a mayor prioridad: rol y tema,
`TextStyle`/`TextFlow`, argumentos directos de `scene.text`, estilo local de cada
`part` y, por último, `selection.fill(...)` o `text.fill(...)` posteriores.

== Partes semánticas y matemáticas

Nombra fragmentos del contenido para colorearlos, animarlos o transformarlos
después sin contar caracteres.

#api-entry(
  name: "part",
  kind: "function",
  signature: "part(name, *content, style=None, font=None, math_font=None, size=None, weight=None, italic=None, color=None, opacity=None, letter_spacing=None, word_spacing=None, baseline=None) -> TextPart",
  params: (
    (name: "name", type: "str", default: none, desc: [Nombre no vacío y único entre sus hermanos.]),
    (name: "content", type: "str | TextPart | TextParts", default: none, desc: [Contenido anidado.]),
    (name: "style / estilo directo", type: "TextStyle | argumentos con nombre", default: "None", desc: [Tipografía local que hereda todo el subárbol.]),
  ),
  desc: [Subárbol semántico inmutable. La ruta de nombres anidados es estable y la usan las selecciones y las transiciones de texto. Nombres repetidos o vacíos, métricas inválidas o contenido anidado inválido lanzan `ValueError` o `TypeError`.],
)[
```python
# show-code: true
from gaanim import BLUE, GOLD, Scene, part
scene = Scene(frame=(16, 9), background="#0f172a")
formula = part(
    "formula",
    "$",
    part("variable", "x", color=BLUE),
    " dot 5 = ",
    part("result", "25", color=GOLD),
    "$",
)
text = scene.text("Resultado: ", formula).move_to(0, 0)
scene.play([text.animate.write(by="part", stagger=0.05).duration(1.1)])
# output: text_parts.webp
scene.render()
```
]

#api-entry(
  name: "parts",
  kind: "function",
  signature: "parts(mapping=None, /, **content: str) -> TextParts",
  params: (
    (name: "mapping", type: "Mapping[str, str] | None", default: "None", desc: [Nombres y texto en orden. Admite nombres que no son identificadores de Python, como `"tb:dist"`.]),
    (name: "content", type: "str con nombre", default: none, desc: [Atajo para nombres que son identificadores: `parts(mass="m")` equivale a `parts({"mass": "m"})`.]),
  ),
  desc: [Grupo ordenado de partes simples, equivalente a varias llamadas a `part()`. Dentro de `$…$`, las entradas contiguas son tokens distintos de Typst y conservan su espaciado ajustado. Usa `part()` para estilos locales o anidamiento. Entradas vacías, repetidas o mezclar un mapa con argumentos con nombre lanzan `ValueError`; nombres o valores que no son cadenas, `TypeError`.],
)[
```python
# show-code: true
from gaanim import GOLD, Scene, parts
scene = Scene(frame=(16, 9), background="#0f172a")
equation = scene.text.equation(
    "-",
    parts(mass_left="m", gravity="g sin(theta)"),
    "=",
    parts(mass_right="m", length="L", acceleration="theta''"),
).move_to(0, 0)
scene.play([equation.animate.write(by="part").duration(1.2)])
scene.play([equation["gravity"].animate.indicate().duration(0.6)])
scene.play([equation["acceleration"].animate.fill(GOLD).duration(0.6)])
# output: compact_text_parts.webp
scene.render()
```

Un mapa admite nombres que los argumentos con nombre no pueden expresar:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
label = scene.text(parts({"tb:dist": "d = ", "x-1": "4.2 m"}))
label["tb:dist"].fill(GOLD)
```
]

=== Énfasis en línea

Las cadenas admiten un marcado mínimo inspirado en Typst: `*negrita*`,
`_cursiva_` y ambos anidados, `*_así_*`. Se compila en las mismas pasadas que
`TextStyle`, así que funciona con ajuste de línea, selecciones, animaciones,
partes y `bounds()`.

```python
# show-code: true
from gaanim import GOLD, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
copy = scene.text(
    "Normal, _cursiva_, *negrita* y *_ambas_*.",
    size=0.36,
).move_to(0, 0)
scene.play([copy.animate.write(by="word", stagger=0.05).duration(1.2)])
scene.play([copy.words[2].animate.indicate().duration(0.6)])
# output: text_inline_markup.webp
scene.render()
```

- `\\*` y `\\_` escriben los delimitadores literales.
- El marcado puede cruzar cadenas contiguas y fronteras de `part()` sin añadir
  huecos.
- Dentro de `$…$` los marcadores son sintaxis matemática: `x_1` es un subíndice
  y `*` una multiplicación.
- Los guiones bajos dentro de palabras (`snake_case`), los marcadores repetidos
  (`__init__`) y una expresión con espacios como `5 * 4` quedan literales.
- Un delimitador de apertura sin cierre, o un anidamiento cruzado, lanza
  `ValueError`.
- Para contenido técnico lleno de `_` o `*` (`tb:dist_comp`, `X1_2`) pasa
  `markup=False`: todo queda literal, barras invertidas incluidas, y `$…$`
  sigue siendo matemática. `text.become(...)` conserva el modo salvo que pases
  `markup=`.
- `Theme(text_markup=False)` lo hace predeterminado para `scene.text`,
  `badge` y `chip`.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
label = scene.text("Valores: V_e del piso 1 (tb:agriet_xy)", markup=False)
```

=== Delimitadores matemáticos

- `$…$` cambia el compositor Typst a matemáticas; `$$…$$` usa el mismo
  compositor y no crea un objeto distinto.
- `scene.text.equation(...)` añade `$ … $`: no escribas los delimitadores.
- `\$` escribe un dólar literal y un delimitador sin pareja lanza `ValueError`.
- Con `role="code"` el texto es literal: todo `$`, `*`, `_` y barra invertida
  se muestra tal cual, así que `scene.text("$ gaanim init", role="code")` o
  `scene.text("stagger(*grows)", role="code")` no necesitan escapes.
- Si todo el contenido es matemático, el rol inferido es `math`; si mezcla prosa
  y matemáticas, `body`.
- Dentro de la matemática, cada frontera entre piezas es un espacio normal de
  Typst, así que no hace falta escribir `"= "`. Fuera de la matemática las
  fronteras son exactas.
- Los estilos locales de una parte quedan dentro de la misma ecuación Typst:
  cambiar su color, fuente o tamaño nunca añade huecos artificiales.
- La sintaxis puede cruzar fronteras: `part("x", "x"), "_1"` se compila como
  `x _1` y Typst mantiene `_1` como subíndice.

== Estilo y flujo

Aspecto de los glifos y composición de las líneas, como valores reutilizables.

#api-entry(
  name: "TextStyle",
  kind: "class",
  signature: "TextStyle(*, font=None, math_font=None, fallbacks=(), size=None, weight=None, italic=None, color=None, stroke=None, stroke_width=None, opacity=None, letter_spacing=None, word_spacing=None, decorations=(), baseline=None)",
  params: (
    (name: "font / math_font", type: "str | None", default: "None", desc: [Familias de prosa y de matemáticas.]),
    (name: "fallbacks", type: "Sequence[str]", default: "()", desc: [Familias de respaldo en orden.]),
    (name: "size", type: "float | None", default: "None", desc: [Tamaño positivo en unidades de escena.]),
    (name: "weight", type: "int | None", default: "None", desc: [Peso numérico de 1 a 1000.]),
    (name: "color / stroke / stroke_width", type: "Color | None / Color | None / float | None", default: "None", desc: [Relleno de los glifos y contorno opcional, de `stroke_width` de ancho (0,02 si solo se da `stroke`).]),
    (name: "opacity", type: "float | None", default: "None", desc: [Opacidad de todo el texto, de 0 a 1.]),
    (name: "letter_spacing / word_spacing", type: "float | None", default: "None", desc: [Espaciado adicional no negativo, en unidades de escena.]),
    (name: "decorations", type: "Sequence[str]", default: "()", desc: [`underline`, `strike` o `strikethrough`.]),
    (name: "baseline", type: "float | None", default: "None", desc: [Desplazamiento de la línea base; positivo sube los glifos dentro de su línea.]),
  ),
  desc: [Estilo tipográfico inmutable y reutilizable. No tiene ancho, alto, relleno ni ajuste de caja: eso es de Layout. El estilo raíz se aplica a todos los glifos y el de una parte, a los suyos: fuente, tamaño, peso, cursiva, color, contorno, espaciado, decoraciones y línea base. `opacity` se aplica a todo el texto. Valores inválidos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
display = TextStyle(
    font="New Computer Modern",
    math_font="New Computer Modern Math",
    size=0.42,
    weight=650,
    color=GOLD,
    letter_spacing=0.02,
    decorations=("underline",),
)
>>>scene = Scene(frame=(16, 9))
heading = scene.text("Resultados", style=display)
```
]

#api-entry(
  name: "TextFlow",
  kind: "class",
  signature: "TextFlow(*, wrap=\"auto\", align=\"left\", line_spacing=1.0, max_lines=None, overflow=\"clip\", direction=\"auto\", hyphenate=False, lang=None)",
  params: (
    (name: "wrap", type: "\"auto\" | False | float", default: "\"auto\"", desc: [`"auto"` usa el ancho que ofrece Layout (o el área segura); `False` mantiene una línea salvo saltos explícitos; un número limita el ancho tipográfico.]),
    (name: "align", type: "str", default: "\"left\"", desc: [`left`, `center`, `right` o `justify`.]),
    (name: "line_spacing", type: "float", default: "1.0", desc: [Distancia entre líneas base, en múltiplos del tamaño de letra, como `line-height` en CSS: con `1.2` y letra de 0.4, las líneas quedan a 0.48. Con el valor por defecto, `1.0`, las líneas quedan a un tamaño de letra, sin solaparse; súbelo para párrafos largos. Debe ser positivo.]),
    (name: "max_lines / overflow", type: "int | None / str", default: "None / \"clip\"", desc: [Límite de líneas y qué pasa con el resto: `clip` conserva las palabras que caben (una primera palabra que no cabe se corta entre caracteres), `ellipsis` las termina con «…» y `visible` dibuja todas las líneas.]),
    (name: "direction", type: "str", default: "\"auto\"", desc: [`auto`, `ltr` o `rtl`.]),
    (name: "hyphenate / lang", type: "bool / str | None", default: "False / None", desc: [Guiones de Typst y código ISO 639 en minúsculas (`"es"`, `"en"`…) que elige los patrones; `None` usa inglés.]),
  ),
  desc: [Opciones inmutables de composición de líneas. Los argumentos directos de `scene.text` sustituyen a este objeto.],
)[
```python
# show-code: true
from gaanim import GOLD, Scene, TextFlow
scene = Scene(frame=(16, 9), background="#0f172a", margin=0.375)
body = scene.text(
    "El mismo texto se mide con el ancho que ofrece su tarjeta de Layout v2.",
    role="body",
    flow=TextFlow(wrap="auto", align="justify", line_spacing=1.25),
)
page = scene.layout.column(
    [scene.text("Texto responsive", role="heading").fill(GOLD), body],
    within="safe", width="fill", height="fill", padding=0.35, gap=0.225,
)
scene.play([page.animate.fade_in().duration(0.7)])
# output: text_flow.webp
scene.render()
```
]

Sin `flow` ni `text_align`, el anclaje de `move_to` también alinea un texto con
saltos de línea explícitos: `Anchor.*_LEFT` y `TextAnchor.BASELINE_LEFT` alinean
a la izquierda, `*_RIGHT` a la derecha y los anclajes centrados centran. Un
`flow` o `text_align` explícitos siempre ganan; el texto de una sola línea
conserva la alineación izquierda.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
note = scene.text("Fuente: ensayo 3\nEscala 1:50").move_to(7.5, -4, Anchor.BOTTOM_RIGHT)
```

== Posición

Colocación por línea base para que palabras y ecuaciones se alineen.

#api-entry(
  name: "Text.move_to",
  kind: "method",
  signature: "move_to(x, y, anchor: Anchor | TextAnchor | None = None) | move_to(reference) | move_to(point) -> Text",
  params: (
    (name: "x / y", type: "float | fuente reactiva", default: none, desc: [Punto de destino en unidades de escena.]),
    (name: "anchor", type: "Anchor | str | TextAnchor | None", default: "None", desc: [Anclaje geométrico (un `Anchor` o su nombre, como `"top_left"`), o `TextAnchor.BASELINE_LEFT`, `BASELINE_CENTER` o `BASELINE_RIGHT` sobre la línea base.]),
  ),
  desc: [Una sola línea se coloca por defecto con `TextAnchor.BASELINE_CENTER`: el centro horizontal visual en `x` y la línea base en `y`. Así, textos y ecuaciones con distintas ascendentes, fracciones o tamaños comparten línea base. Un bloque de varias líneas sin anclaje usa su centro visual, y un `TextAnchor` explícito usa la primera línea. Los anclajes geométricos (`Anchor.TOP_LEFT`…) se basan en los límites y no garantizan una línea base común. Para un texto de una o varias líneas alineado a la izquierda y centrado en vertical, como un subtítulo en una tarjeta de altura fija, usa `Anchor.LEFT`: el borde izquierdo de su caja queda en `x` y su centro vertical en `y`, sin medirlo con `bounds()`. Un `Drawable` o un `AnchorPoint` centran el texto sobre la referencia sin seguirla. Un texto gestionado por Layout lanza `LayoutOwnershipError`; `text.animate.move_to(...)` sí lo mueve.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
word = scene.text("Tipografía").move_to(0, 1)
equation = scene.text.equation("frac(x_1^2, y_2) = 1").move_to(0, -0.5, TextAnchor.BASELINE_CENTER)
left = scene.text("alineado a la izquierda").move_to(-4, -2, TextAnchor.BASELINE_LEFT)
corner = scene.text("esquina").move_to(-7, 4, Anchor.TOP_LEFT)
caption = scene.text("Nace el atasco\nen el kilómetro 3", text_align="left").move_to(-6, -3, Anchor.LEFT)
```
]

`Text` hereda todos los métodos de #link("/referencia/drawable/")[`Drawable`] y
conserva su tipo al encadenarlos.

#api-entry(
  name: "Text.glow / blur / shadow / no_effects / blend",
  kind: "method",
  signature: "glow(color, radius=0.16, intensity=1.0) · blur(sigma=0.04) · shadow(color, x=0.08, y=-0.08, blur=0.06) · no_effects() · blend(mode=\"normal\") -> Text",
  desc: [Los efectos y el modo de fusión de `Drawable`, redefinidos para devolver el `Text` y conservar el anclaje tipográfico de un `move_to` posterior.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("Gaanim", role="title").glow(BLUE).move_to(0, 1, TextAnchor.BASELINE_CENTER)
```
]

== Selecciones

Señalan grafemas, palabras, líneas o partes de un texto para darles estilo o
animarlas sin separarlas del texto.

#api-entry(
  name: "TextSelection",
  kind: "class",
  signature: "text[name] · text[index] · text[start:end] · selection[name] -> TextSelection",
  params: (
    (name: "name", type: "str", default: none, desc: [Una parte de primer nivel; sigue indexando para bajar por partes anidadas. Una cadena que no es parte selecciona cada aparición literal de ese texto, sin distinguir mayúsculas ni espacios.]),
    (name: "index / slice", type: "int | slice", default: none, desc: [Grafemas renderizados; admite índices negativos y rangos contiguos con paso 1.]),
  ),
  desc: [Selección diferida dentro de su `Text`. Un rango de grafemas, palabras o líneas selecciona el texto desde la primera hasta la última unidad, puntuación incluida. Cadenas que no son parte ni texto lanzan `KeyError`; índices fuera de rango, `IndexError`.],
)[
```python
# show-code: true
from gaanim import BLUE, GOLD, Scene, part
scene = Scene(frame=(16, 9), background="#0f172a")
copy = scene.text(
    "La ", part("concept", "energía"), " depende de ",
    part("formula", "$", part("mass", "m"), " c^2$"),
).move_to(0, 0)
copy["concept"].fill(GOLD)
copy["formula"]["mass"].fill(BLUE)
scene.play([copy.animate.write(by="word").duration(1.0)])
scene.play(copy.words[1].animate.pulse().duration(0.6))
scene.play(copy["formula"]["mass"].animate.focus().duration(0.6))
# output: text_selection.webp
scene.render()
```
]

#api-entry(
  name: "Text.graphemes / words / lines / parts",
  kind: "property",
  signature: "graphemes · words · lines · parts -> TextQuery",
  desc: [Vistas indexables (`TextQuery`) sobre las unidades del texto. `words` sigue los límites de palabra de Unicode, así que la puntuación no es una palabra: `"uno dos, tres"` tiene tres y `words[1:3]` selecciona `dos, tres`. `lines` sigue los saltos `\n` explícitos, no las líneas creadas por el ajuste. `parts` recorre el árbol semántico en profundidad. `len(query)` cuenta las unidades y `"mass" in text.parts` comprueba si existe una parte, también con rutas anidadas como `"formula.mass"`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
copy = scene.text("uno dos, tres")
tail = copy.words[1:3]
if "mass" in copy.parts:
    copy["mass"].fill(GOLD)
```
]

#api-entry(
  name: "TextSelection.fill",
  kind: "method",
  desc: [Colorea los glifos seleccionados de forma persistente: antes de que el texto se muestre es el color declarado de la selección, y después los glifos cambian de color en el cursor, como con cualquier cambio inmediato. En matemáticas, la parte sigue en la misma ecuación Typst: cambiar su color no añade espacios ni mueve los términos vecinos.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
formula = scene.text.equation("E = ", part("mass", "m"), " c^2")
formula["mass"].fill(GOLD)
```
]

#api-entry(
  name: "TextSelection.marker",
  kind: "method",
  desc: [Coloca al instante bandas de rotulador detrás de cada línea seleccionada, con los mismos argumentos que `animate.marker`. Aparecen en el cursor (el inicio de la escena durante la declaración) y no siguen movimientos posteriores del texto.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
quote = scene.text("Lo que no se mide no se puede mejorar")
quote.words[0:2].marker(opacity=0.35)
```
]

#api-entry(
  name: "TextSelection.annotate",
  kind: "property",
  returns: (type: "Annotations", desc: [Constructor de anotaciones alrededor de los glifos seleccionados.]),
  desc: [Las anotaciones a mano alzada de #link("/referencia/drawable/#anotaciones")[`Drawable.annotate`] alrededor de una parte del texto. Siguen los glifos aunque el texto se mueva.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text.equation("E = ", part("rhs", "m c^2"))
scene.play([eq["rhs"].annotate.underline(color=RED, seed=1).animate.create()])
```
]

#api-entry(
  name: "TextSelection.animate / TextSelectionAnimation.fill / opacity",
  kind: "property",
  desc: [Proxy `TextSelectionAnimation` limitado a los glifos seleccionados. Acepta `fill` y `opacity`, combinables (`animate.fill(RED).opacity(0.6)`); los destinos de transformación, escala, rotación, material o trazo lanzan `TypeError`. Cada método devuelve un `Anim` para `scene.play`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text("$E = ", part("mass", "m"), " c^2$")
scene.play([eq.animate.write().duration(0.8), eq["mass"].animate.fill(RED).opacity(0.7).duration(0.8)])
```
]

#api-entry(
  name: "TextSelectionAnimation.indicate / pulse / wiggle / wave / highlight / focus",
  kind: "method",
  signature: "indicate() · pulse() · wiggle() · wave() · highlight() · focus() -> Anim",
  desc: [Énfasis transitorios sobre la selección. `indicate` hace crecer los glifos 1,2 veces y los tiñe del `"accent"` del tema (o de su `"foreground"` si ya tienen el color del acento); `pulse` los hace crecer dos veces seguidas, como un latido, sin teñirlos; `wiggle` los sacude de lado a lado; `wave` levanta cada glifo un tercio de su altura y lo baja, uno tras otro; `highlight` los tiñe del acento y los devuelve a su color sin moverlos; `focus` atenúa el resto del texto. No cambian la medición del texto ni provocan reflow.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text.equation("F = ", part("mass", "m"), " a")
scene.play([eq["mass"].animate.highlight().duration(0.8)])
scene.play([eq["mass"].animate.wave().duration(0.8)])
```
]

#api-entry(
  name: "TextSelectionAnimation.cancel",
  kind: "method",
  desc: [Tacha la selección con una marca diagonal y atenúa sus glifos. La siguiente transición de texto que reemplace el contenido retira ambos.],
  none,
)

#api-entry(
  name: "TextSelectionAnimation.reveal",
  kind: "method",
  signature: "reveal(style=\"fade\", *, by=None, mask=None, stagger=None, order=None, seed=None) -> Anim",
  returns: (type: "Anim", desc: [Hace aparecer solo los glifos seleccionados.]),
  desc: [El fundido predeterminado muestra la selección de una vez. Los 14 estilos de #link("/referencia/animations/")[`Anim.reveal`] admiten `by`, `mask`, `stagger`, `order` y `seed`. Por defecto agrupan por línea, con máscara en los deslizamientos, 0.06 segundos entre unidades, orden de lectura y semilla 0. Solo cuentan las unidades seleccionadas. Los estilos adicionales `"wipe"` (trazo y relleno) y `"from_below"` (subida con fundido) se aplican al fragmento entero y rechazan las opciones de unidad con `TypeError`. Un estilo, unidad u orden desconocido o un desfase negativo o no finito lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text.equation("a^2 + b^2 = ", part("rhs", "c^2"))
scene.play([eq["rhs"].animate.reveal("from_below").duration(0.6)])
```
]

#api-entry(
  name: "TextSelectionAnimation.conceal",
  kind: "method",
  signature: "conceal(style=\"fade\", *, by=None, mask=None, stagger=None, order=None, seed=None) -> Anim",
  returns: (type: "Anim", desc: [Oculta el fragmento sin desplazar el texto contiguo.]),
  desc: [Admite los mismos estilos, opciones y errores que `TextSelectionAnimation.reveal`. Los deslizamientos continúan en el mismo sentido. `"wipe"` borra el trazo y `"from_below"` sube mientras se desvanece.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
frase = scene.text("El tiempo vuela")
palabra = frase.words[1]
scene.play(palabra.animate.reveal("pop", by="grapheme", order="center"))
scene.wait(0.6)
scene.play(palabra.animate.conceal("slide_down", by="grapheme", order="reverse"))
```
]

#api-entry(
  name: "TextSelectionAnimation.brace",
  kind: "method",
  desc: [Dibuja una llave bajo la selección (sobre ella con `above=True`) y hace aparecer `label`. La llave y la etiqueta son objetos nuevos, del color de los glifos, que permanecen en pantalla.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text.equation("E = ", part("mass", "m"), " c^2")
scene.play([eq["mass"].animate.brace("masa")])
```
]

#api-entry(
  name: "TextSelectionAnimation.annotate",
  kind: "method",
  desc: [Coloca `label` a `offset` del centro de la selección con una línea guía. La línea y la etiqueta permanecen; un desplazamiento no finito lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
eq = scene.text.equation("E = m ", part("c", "c"), "^2")
scene.play([eq["c"].animate.annotate("velocidad de la luz", offset=(0, 0.8))])
```
]

#api-entry(
  name: "TextSelectionAnimation.marker",
  kind: "method",
  params: (
    (name: "color", type: "Color | None", default: "None", desc: [Color del rotulador; por defecto un amarillo cuyo alfa se multiplica por `opacity`.]),
    (name: "skew", type: "float", default: "0.05", desc: [Inclinación de cada banda en radianes (positivo sube hacia la derecha), limitada para cubrir líneas largas.]),
    (name: "blend", type: "str", default: "\"normal\"", desc: [`"normal"` pinta la banda encima de lo que tiene debajo; `"multiply"` la multiplica con el fondo o la tarjeta, como tinta sobre papel (sobre negro no se ve). En ambos casos va detrás de los glifos.]),
    (name: "opacity", type: "float", default: "0.45", desc: [De 0 a 1.]),
    (name: "padding", type: "float | None", default: "None", desc: [Margen en unidades del mundo; `None` usa el 10 % de la altura de línea.]),
  ),
  desc: [Pasa un rotulador detrás de cada línea que abarca la selección. Cada banda cubre la altura de los glifos de su línea más `padding` y crece desde la izquierda; las líneas se suceden y se reparten la duración según su longitud. En un texto girado, o dentro de un grupo girado, las bandas siguen sus líneas y giran con él. Las bandas quedan detrás de los glifos pero delante de lo creado antes del texto, y permanecen. Un `blend` desconocido, un `skew` no finito, una opacidad fuera de `[0, 1]` o un `padding` negativo lanzan `ValueError`.],
)[
```python
# show-code: true
from gaanim import Scene
scene = Scene(frame=(16, 9), background="#f8f5ee")
quote = scene.text("Lo que no se mide no se puede mejorar", color="#1f2937").move_to(0, 0)
scene.play([quote.words[4:9].animate.marker(skew=0.04).duration(1.2)])
# output: text_marker.webp
scene.render()
```
]

#api-entry(
  name: "TextSelectionAnimation.morph_to / copy_to",
  kind: "method",
  signature: "morph_to(target: TextSelection) · copy_to(target: TextSelection) -> Anim",
  desc: [Transiciones locales entre partes: `morph_to` sustituye la selección por el destino y `copy_to` conserva el origen mientras una copia viaja hasta el destino.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
energy = scene.text("$E = ", part("mass", "m"), " c^2$").move_to(0, 1)
momentum = scene.text("$p = ", part("mass", "m"), " v$").move_to(0, -1)
scene.play([energy["mass"].animate.copy_to(momentum["mass"]).duration(0.8)])
```
]

Las animaciones de selección resuelven el código matemático escrito a los
glifos que emitió Typst. Primero se busca el fragmento literal; si no aparece,
el analizador matemático de Typst convierte nombres de símbolo (`theta`, `sum`,
`arrow.r.long`), atajos (`<=`) y primas (`theta''`) al mismo Unicode que la
ecuación renderizada.

== Animación de texto completo

La escritura por grupos, los revelados con máscara, el desenfoque de entrada, el
tracking, la máquina de escribir y el efecto de decodificación están en
#link("/referencia/animations/")[Animaciones] (`Anim.write`, `Anim.reveal`,
`Anim.conceal`, `Anim.blur_in`, `Anim.tracking`, `Anim.typewriter`,
`Anim.scramble`). Aquí están el animador de rango, que los generaliza, y el
tracking inmediato.

#api-entry(
  name: "Text.animator",
  kind: "method",
  params: (
    (name: "by", type: "str", default: "\"grapheme\"", desc: [Unidad: `grapheme`, `word`, `line` (explícita) o `part`. La puntuación se une a su vecina.]),
    (name: "shape", type: "str", default: "\"smooth\"", desc: [Perfil del selector. `square`, `ramp`, `smooth`, `ease_in` y `ease_out` llevan cada unidad del estado «fuera» al reposo (revelado); `triangle` y `round` suben al estado «fuera» y vuelven (ola).]),
    (name: "order", type: "str", default: "\"forward\"", desc: [Qué unidad alcanza primero el rango: `forward`, `reverse`, `center` o `random`.]),
    (name: "seed", type: "int", default: "0", desc: [Fija la permutación de `order="random"`.]),
  ),
  desc: [Selector de rango por glifo al estilo de los _Text Animators_ de After Effects. Rust evalúa la influencia de cada unidad a partir de su índice y la forma del selector, así que un seek coincide con la reproducción y no se llama a Python por fotograma. `reveal`, `conceal` y `blur_in` son preajustes de este animador. Nombres inválidos lanzan `ValueError`; sobre un objeto que no es `Text`, `TypeError`.],
)[
```python
from gaanim import Scene, parallel

scene = Scene(frame=(16, 9), background="#0f172a")
title = scene.text("Tipografía cinética", role="title").move_to(0, 0)
wave = title.animator(by="grapheme", shape="smooth", order="forward", seed=0)
wave.set(offset=(0, -0.4), opacity=0.0, scale=0.6, rotation=0.2)  # estado "fuera"
scene.play([wave.animate.sweep().duration(1.2)])  # recorre el rango 0 → 1

bob = title.animator(by="word", shape="round").set(offset=(0, 0.3))
scene.play(parallel(bob.animate.sweep().duration(1.0)))  # una ola que pasa
scene.render()
```
]

#api-entry(
  name: "TextAnimator.set / animate",
  kind: "method",
  params: (
    (name: "offset", type: "(float, float) | None", default: "None", desc: [Desplazamiento en unidades de escena.]),
    (name: "opacity", type: "float | None", default: "None", desc: [Opacidad absoluta de 0 a 1.]),
    (name: "scale / rotation", type: "float | None", default: "None", desc: [Alrededor del centro de cada unidad; la rotación en radianes, menos de media vuelta.]),
    (name: "blur / tracking", type: "float | None", default: "None", desc: [Sigma gaussiana y espacio extra entre glifos, en unidades de escena.]),
    (name: "color", type: "Color | None", default: "None", desc: [Relleno sólido.])),
  desc: [Define el estado «fuera» (influencia 1) y devuelve el animador. Los valores omitidos conservan lo definido antes; los canales nunca definidos quedan en reposo. Cada barrido captura el estado al llamar a `sweep()`. Valores inválidos lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "TextAnimatorAnimation.sweep",
  kind: "method",
  desc: [Accesible como `animator.animate.sweep(...)`. Devuelve un `Anim` que mueve el rango de `start` a `end`: `0` está antes de la primera unidad y `1` después de la última, así que `sweep(1, 0)` lo recorre hacia atrás. `stagger` es el retraso en segundos entre unidades (`None` lo adapta) y `easing` suaviza cada unidad. Funciona en `scene.play`, `parallel`, `sequence` y `stagger`; los barridos de entrada mantienen su primer fotograma hasta empezar.],
  none,
)

#api-entry(
  name: "Text.tracking",
  kind: "method",
  desc: [Fija al instante `value` unidades de escena extra entre glifos vecinos, sin recomponer el párrafo: cada fila crece desde su borde izquierdo, su centro o su borde derecho según la alineación. `0` restaura el espaciado. Anímalo con `animate.tracking(value)`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("Tipografía", role="title").tracking(0.4)
scene.play([title.animate.tracking(0.0).duration(1.2)])
```
]

=== Texto sobre una trayectoria <texto-trayectoria>

#api-entry(
  name: "Typography.on_path",
  kind: "factory",
  params: (
    (name: "content", type: "TextContent", desc: [Una línea de texto; nunca se parte.]),
    (name: "path", type: "Drawable", desc: [Drawable cuya trayectoria siguen los glifos.]),
    (name: "align", type: "str", default: "\"start\"", desc: [`"start"`, `"center"` o `"end"`: el texto empieza, se centra o termina en la trayectoria.]),
    (name: "orient", type: "bool", default: "True", desc: [Gira cada glifo con la dirección de la trayectoria; con `False` quedan derechos.]),
    (name: "reverse", type: "bool", default: "False", desc: [Recorre la trayectoria del final al principio.]),
    (name: "offset", type: "float", default: "0.0", desc: [Desplazamiento inicial, como fracción de la longitud de la trayectoria.]),
  ),
  returns: (type: "Text", desc: [Texto cuyos glifos siguen la trayectoria.]),
  desc: [Cada glifo conserva su forma y su espaciado: su centro sobre la línea base se coloca en la trayectoria a la misma longitud de arco que tenía en la línea. Los glifos quedan a la izquierda del sentido de avance; un círculo avanza en sentido antihorario, así que el texto se lee por dentro, y `reverse=True` lo pone por fuera. En una trayectoria cerrada el texto da la vuelta; en una abierta, los glifos que pasan un extremo siguen en línea recta. La trayectoria se lee en coordenadas de escena donde está `path` en ese momento y pasa a ser del texto: moverlo la arrastra, y cambiar `path` después no mueve los glifos. `path` sigue siendo un drawable normal. Acepta los argumentos de estilo de `scene.text`. Un `align` desconocido, un `offset` no finito, un `path` de otra escena o un grupo (que no tiene trayectoria propia) y un contenido sin caracteres visibles lanzan `ValueError`.],
)[
```python
# output: text_on_path.webp
# show-code: true
from gaanim import *

scene = Scene(frame=(16, 9))
circle = scene.geometry.circle(2.4).no_fill().stroke(GRAY, 0.03)
ring = scene.text.on_path("GAANIM · MOTION · DESIGN · ", circle, reverse=True, size=0.5)
scene.play([ring.animate.path_offset(1.0).duration(4).easing(Easing.LINEAR)])
scene.render()
```
]

#api-entry(
  name: "Text.path_offset",
  kind: "method",
  desc: [Desplaza al instante un texto creado con `on_path` por su trayectoria, como fracción de su longitud. Declarado antes del primer `play` es el desplazamiento inicial; después corta en el cursor. Anímalo con `animate.path_offset(value)`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
wave = scene.geometry.path([("move", [(-6, 0)]), ("cubic", [(-2, 3), (2, -3), (6, 0)])])
label = scene.text.on_path("una ola de texto", wave, align="center").path_offset(-0.2)
scene.play([label.animate.path_offset(0.2).duration(2)])
```
]

=== Transiciones estructurales

`text.animate.transform_to(target)` (ver `Anim.transform_to` en
#link("/referencia/animations/")[Animaciones]) empareja las partes semánticas de
dos textos: los términos compartidos viajan a su nuevo sitio y el resto aparece
o desaparece. Cada glifo conserva su color, también los de `part()`, y al
terminar queda visible el destino. La transición usa la misma duración para el
texto y para el reflow de su Layout. Un destino de otra escena lanza
`ValueError`. Entre textos gestionados por Layouts distintos (por ejemplo,
celdas de dos matrices) la transformación es un morph de forma única: el origen
conserva su identidad y adopta el contorno, el color y la línea base del
destino.

```python
# show-code: true
from gaanim import GOLD, Scene, part
scene = Scene(frame=(16, 9), background="#0f172a")
before = scene.text("$x + ", part("obsolete", "3"), " = 7$").move_to(0, 0)
after = scene.text("$x = ", part("result", "4", color=GOLD), "$").move_to(0, 0)
scene.play([before.animate.write().duration(0.8)])
scene.play([before["obsolete"].animate.cancel().duration(0.5)])
scene.play([before.animate.transform_to(after).duration(0.8)])
# output: text_transition.webp
scene.render()
```

== Cambiar el contenido

Sustituye el contenido de un texto sin crear otro objeto.

#api-entry(
  name: "Text.become",
  kind: "method",
  desc: [Reemplaza el contenido conservando la identidad del `Text`, incrementa su versión estructural y pide reflow a su Layout. Si el texto es libre y ya se mostró, el nuevo contenido lo reemplaza en el cursor, colocado como se declaró el texto (`move_to`, `place`), y las animaciones posteriores del `Text` actúan sobre él. Es una llamada inmediata de autoría, no un `Anim`: no la pongas en `scene.play`. `markup=None` conserva el modo de marcado actual. Contenido o delimitadores inválidos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
copy = scene.text("Calculando…")
scene.wait(0.5)
copy.become("Resultado: ", part("value", "$42$", color=GOLD))
```
]

== Documentos Typst y código

Para lo que no cabe en un `Text`: documentos Typst completos y bloques de
código. Para medir cualquier objeto, texto incluido, usa `bounds()` (ver
#link("/referencia/drawable/")[Drawable]).

#api-entry(
  name: "Typography.typst",
  kind: "factory",
  params: (
    (name: "source", type: "str | os.PathLike", default: none, desc: [Marcado Typst en línea o la ruta de un archivo `.typ` (relativa a la carpeta de assets).]),
    (name: "width", type: "str | float | int | None", default: "None", desc: [Ancho de página Typst antes de escalar: `"16cm"`, `"800pt"` o un número en puntos. Sin él, la página se ajusta al contenido: `#align(center)` centra dentro del contenido y los párrafos solo cortan línea donde la fuente lo indica. Pásalo para que un párrafo se ajuste o para columnas `1fr`.]),
  ),
  desc: [Compila un documento Typst arbitrario (tablas con celdas combinadas, estructuras matemáticas propias, paquetes `@preview/…`) como un `Drawable`. Conserva sus proporciones y se escala para que su texto de 11 pt mida lo mismo que el rol `body`. No ofrece las selecciones de `Text`. Su texto toma el color del rol `body` del tema, como `scene.text`, y también los trazos que Typst dibuja en negro por defecto (tablas, `rect`, `line`, formas de CeTZ). El documento empieza con `theme`, un diccionario con los colores del tema por nombre (`theme.accent`, `theme.foreground`, `theme.panel`, `theme.rule`…): los paquetes pensados para papel blanco eligen ellos mismos el negro y el blanco, así que pásales estos colores por sus opciones (ver #link("/referencia/text/#colores-del-tema-en-typst")[Colores del tema en Typst]). Los trazos que continúan uno a otro, como una curva que un paquete de gráficas dibuja muestra a muestra, son una sola pieza para `write`. Un documento puede leer archivos del proyecto: `#import` e `#include` de otros `.typ`, y datos con `read`, `json`, `csv`, `yaml`, `toml`, `xml` o `cbor`. Una ruta (`"partes.typ"`, `"/paleta.typ"`) se busca, por orden, en la carpeta del `.typ` si el documento es un archivo; después, en la carpeta de recursos de la escena (sin ella, en `assets/` junto al script y en la carpeta del script); y por último en las carpetas de recursos compartidas del #link("/referencia/gaanim-toml/#workspace")[workspace]. No puede salir de esas carpetas, ni con `..` ni por un enlace. Esos archivos se leen al crear el documento, y guardar uno recarga la vista previa. Las imágenes de `image(...)` todavía no se dibujan. Una fuente vacía lanza `ValueError` y un archivo ilegible, `RuntimeError`.],
)[
```python
# show-code: true
from gaanim import Scene
scene = Scene(frame=(16, 9), background="#0f172a")
tbl = scene.text.typst('#table(columns: 2, [*Método*], [*Error*], [Base], [0.18], [GPU], [0.04])')
scene.play([tbl.animate.fade_in().duration(0.6)])
# output: preview.webp
scene.render()
```

También carga archivos:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
from pathlib import Path
title = scene.text.typst(Path("assets/title.typ"))
```
]

=== Colores del tema en Typst

Cada documento empieza con `theme`, los colores del tema por nombre, los mismos
que `scene.colors`. El texto ya toma el color del tema; úsalos para
lo que el documento pinta por su cuenta:

```python
# show-code: true
from gaanim import Scene
scene = Scene()
table = scene.text.typst("""
#table(
  columns: 3,
  stroke: 0.6pt + theme.rule,
  fill: (x, y) => if y == 0 { theme.panel },
  [*x*], [*y*], [*x + y*],
  [1], [2], [#text(fill: theme.accent)[3]],
)
""")
scene.play([table.animate.write()])
# output: preview.webp
scene.render()
```

Los paquetes de Typst Universe están pensados para papel blanco y eligen ellos
mismos el negro y el blanco de ejes, marcas y fondos de etiqueta. Dales los
colores del tema por sus opciones de estilo, como en
`examples/text/typst_packages.py`:

```typst
#import "@preview/simple-plot:1.0.0": plot
#plot(
  style: (
    axis: (stroke: theme.rule + 0.8pt, arrow: (symbol: "stealth", fill: theme.rule)),
    ticks: (stroke: theme.rule + 0.6pt, label-fill: theme.muted, label-bg: none),
    labels: (fill: theme.foreground, bg: none),
  ),
  (fn: x => x * x, stroke: theme.accent + 1.2pt),
)
```

#api-entry(
  name: "Typography.code",
  kind: "factory",
  params: (
    (name: "source", type: "str", default: none, desc: [El código. Los tabuladores y los saltos de línea se conservan.]),
    (name: "language", type: "str", default: "\"text\"", desc: [Nombre o extensión del lenguaje: `"python"`, `"rust"`, `"js"`, `"typst"`, `"json"`… Uno desconocido, como `"text"`, queda sin resaltar.]),
    (name: "width", type: "float", default: "7.6", desc: [Ancho del panel.]),
    (name: "height", type: "float", default: "3.0", desc: [Alto del panel.]),
    (name: "font_size", type: "float", default: "0.2", desc: [Tamaño base del texto; el código se dibuja al 80 %.]),
    (name: "background", type: "ColorLike | None", default: "None", desc: [Fondo del panel; por defecto, el `panel` del tema (o el de `theme`).]),
    (name: "color", type: "ColorLike | None", default: "None", desc: [Color del texto que no se resalta: nombres, operadores y puntuación; por defecto, el `foreground` del tema (o el de `theme`), o su `background` si el `foreground` no se lee sobre el fondo del bloque.]),
    (name: "accent", type: "ColorLike | None", default: "None", desc: [Color del borde, la regla y el nombre del lenguaje; por defecto, el `accent` del tema, aclarado u oscurecido si no se lee sobre un `background` propio.]),
    (name: "theme", type: "str | os.PathLike | None", default: "None", desc: [Archivo `.tmTheme` (el formato de TextMate, Sublime Text y bat) con los colores de los tokens, resuelto como los demás assets.]),
    (name: "highlight", type: "bool", default: "True", desc: [Con `False`, todo el código va en `color`.]),
    (name: "font", type: "str | None", default: "None", desc: [Familia monoespaciada. Sin ella, o si no está instalada, JetBrains Mono, incluida en Gaanim, para que el bloque se vea igual en cualquier equipo.]),
  ),
  desc: [Panel de código: el nombre del lenguaje sobre una regla y el código debajo, alineado a la izquierda, con sus tokens resaltados. Las palabras clave, las cadenas, los números, los comentarios, las funciones y los tipos toman los colores de código del tema: los temas de editores (`dracula`, `nord`, `solarized-*`, `gruvbox-dark`, `tokyo-night`, `catppuccin-*`) usan su esquema original, y `technical`, `presentation`, `paper` y los temas propios los derivan de la paleta (palabras clave en `accent`, comentarios en `muted`). Los tokens `code`, `code_keyword`, `code_string`, `code_number`, `code_comment`, `code_function` y `code_type` de `Theme(colors=...)` los sustituyen. Sobre un `background` en el que los colores del tema no se leen (un panel oscuro en un tema claro, o al revés), el texto y cada token se ajustan hasta leerse; los que ya se leen no cambian. Cada carácter sigue siendo un glifo propio, coloreado o no. Una fuente vacía, un lenguaje con caracteres distintos de letras y dígitos ASCII, `-` o `_`, una `font` vacía o un tamaño no positivo lanzan `ValueError`; un `theme` inexistente lanza `FileNotFoundError`, y uno que no es un tmTheme, `ValueError`.],
)[
```python
# show-code: true
from gaanim import Scene
scene = Scene(frame=(16, 9))
snippet = scene.text.code(
    "def area(radius):\n"
    "    # circle area\n"
    "    return 3.14159 * radius ** 2",
    language="python",
    width=8,
    height=2.4,
    font_size=0.3,
)
scene.play([snippet.animate.fade_in().duration(0.5)])
# output: preview.webp
scene.render()
```

Con otro esquema, sin resaltar o con otra fuente:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
papel = scene.text.code("let x = 42; // respuesta", language="rust", theme="assets/codigo.tmTheme")
plain = scene.text.code("x = 42", language="python", highlight=False)
fira = scene.text.code("x = 42", language="python", font="Fira Code")
```
]

=== Editar y señalar el código

`scene.text.code` devuelve un `Code`: un `Drawable` cuyo código puede cambiar.
El panel queda como se creó y el código de dentro se dibuja a partir de su
fuente actual. Un token es una palabra (letras, dígitos y guiones bajos) o
cualquier otro carácter visible; los espacios separan tokens sin serlo. Las
líneas se cuentan desde 1, y en `text` una palabra solo coincide con palabras
completas: `"dt"` está en `dt * 2`, pero no en `dtype`.

#api-entry(
  name: "CodeAnimation.edit",
  kind: "method",
  params: (
    (name: "source", type: "str", default: none, desc: [El código nuevo.]),
  ),
  desc: [Convierte el código del bloque en `source` token a token. Las líneas que siguen iguales salvo la sangría conservan todos sus tokens y se deslizan a su nuevo sitio; entre ellas, las líneas que cambian conservan, en orden, los tokens que comparten las dos versiones. Esos tokens se mueven, los demás se desvanecen y los nuevos aparecen. Las ediciones y selecciones siguientes parten de `source`, aunque esta animación aún no se haya reproducido. Devuelve un `Anim` para `scene.play`, que no se combina con propiedades en el mismo `Anim`. Una fuente vacía o en blanco lanza `ValueError`.],
)[
```python
# show-code: true
# player
from gaanim import Scene
scene = Scene(frame=(16, 9))
snippet = scene.text.code(
    "def area(r):\n"
    "    return 3.14 * r * r",
    language="python",
    width=8,
    height=2.4,
    font_size=0.3,
)
scene.play([snippet.animate.fade_in().duration(0.5)])
scene.wait(0.4)
scene.play([snippet.animate.edit(
    "import math\n"
    "\n"
    "def area(r):\n"
    "    return math.pi * r ** 2"
).duration(1.0)])
scene.wait(0.6)
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Code.edit",
  kind: "method",
  params: (
    (name: "source", type: "str", default: none, desc: [El código nuevo.]),
  ),
  desc: [Muestra `source` desde el cursor, de golpe, y devuelve el `Code`. Antes de que el bloque se muestre por primera vez sustituye el código con el que se declaró; después, el código nuevo reemplaza al anterior en el cursor, dentro del panel aunque el bloque se haya movido. Una fuente vacía o en blanco lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
snippet = scene.text.code("x = 1", language="python")
scene.wait(0.5)
snippet.edit("x = 2")
```
]

#api-entry(
  name: "CodeAnimation.select",
  kind: "method",
  params: (
    (name: "lines", type: "int | tuple[int, int] | None", default: "None", desc: [Una línea o un par `(primera, última)`, ambas incluidas.]),
    (name: "text", type: "str | None", default: "None", desc: [Selecciona cada aparición del texto; se combina con `lines`.]),
    (name: "dim", type: "float", default: "0.3", desc: [Opacidad del código no seleccionado, entre 0 y 1.]),
  ),
  desc: [Atenúa el código fuera de la selección hasta `dim` y devuelve a opacidad plena el seleccionado. `select()`, sin `lines` ni `text`, vuelve a mostrar todas las líneas, como también lo hace una edición. Líneas fuera del bloque, un `text` que no aparece en él o un `dim` fuera de `[0, 1]` lanzan `ValueError`. `Code.select` hace lo mismo de golpe, en el cursor, y devuelve el `Code`.],
)[
```python
# show-code: true
# player
from gaanim import Scene
scene = Scene(frame=(16, 9))
snippet = scene.text.code(
    "x = load()\n"
    "y = clean(x)\n"
    "plot(y)",
    language="python",
    width=6,
    height=2.4,
    font_size=0.3,
)
scene.play([snippet.animate.fade_in().duration(0.5)])
scene.play([snippet.animate.select(lines=2, dim=0.25).duration(0.6)])
scene.play([snippet.animate.highlight("y").duration(0.8)])
scene.play([snippet.animate.select().duration(0.6)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "CodeAnimation.highlight",
  kind: "method",
  params: (
    (name: "text", type: "str | None", default: "None", desc: [Texto que se tiñe en cada aparición.]),
    (name: "lines", type: "int | tuple[int, int] | None", default: "None", desc: [Líneas que se tiñen, como en `select`.]),
  ),
  desc: [Tiñe la selección con el `accent` del tema (los glifos que ya lo usan toman su `foreground`) y la devuelve a su color, sin moverla. Hace falta `text` o `lines`; sin ninguno lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Code.source",
  kind: "property",
  desc: [El código que muestra el bloque tras su última edición. `Code.language` da su lenguaje y `Code.line_count` su número de líneas; un salto de línea final no empieza otra.],
  none,
)

== Integración con Layout

Un `Text` libre y el mismo `Text` dentro de una fila, columna, grid o stack usan
el mismo medidor. `wrap="auto"` lo hace sensible al ancho ofrecido; un ajuste
numérico queda además limitado por ese ancho. Un texto que cabe conserva sus
líneas naturales, y uno que se ajusta mantiene las líneas con las que se midió:
un contenedor que abraza su contenido (`"hug"`) nunca lo reparte en más líneas. Los cambios de métrica, `become` y
`animate.transform_to` invalidan la medición y piden reflow; los énfasis
transitorios (`indicate`, `pulse`, `wiggle`, `wave`, `highlight`, `focus`) no.

Una caja decide dónde descansa un `Text` hijo: colocarlo de forma inmediata
con `move_to`, `shift_by` o `next_to` lanza `LayoutOwnershipError`; ajusta su
`text.item(...)` o las propiedades de la caja. Todas las animaciones de
`.animate`, de posición incluidas, siguen disponibles y parten de ese sitio.
Consulta
#link("/referencia/layout/")[Layout].

== Errores y casos límite

- `TypeError`: contenido que no es `str` ni `TextPart`, o claves de consulta del
  tipo equivocado.
- `ValueError`: contenido vacío, matemáticas desequilibradas, partes hermanas
  repetidas, rol, estilo o flujo inválidos, agrupación u orden inválidos, rangos
  con paso distinto de 1.
- `KeyError`: una cadena que no es parte semántica ni texto del `Text`.
- `IndexError`: índice fuera de rango o rango vacío.
- `LayoutOwnershipError`: posicionar a mano un texto gestionado, o una
  transición entre escenas o propietarios incompatibles.
