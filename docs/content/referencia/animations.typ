#import "../../components/section.typ": docs-chapter
#import "../../components/api.typ": api-entry
#import "../../components/tutorial.typ": experimental

#show: docs-chapter.with(
  title: "Animaciones",
  description: "Anim, easing, composición, updaters y transiciones entre segmentos",
  route: "/referencia/animations/",
)

= Animaciones

Los handles usan un solo vocabulario. Una llamada directa aplica un corte en el
cursor actual sin avanzar el tiempo; la misma llamada bajo la propiedad
`animate` describe un `Anim` que solo entra en la línea de tiempo al pasarlo a
`scene.play(...)`.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dot = scene.geometry.dot(0.1)
dot.move_to(1.25, 1).fill(BLUE)
scene.play([dot.animate.move_to(5, 1).fill(RED)])
```

“Inmediato” no significa modificar un objeto ya compilado: registra un corte
reversible en el cursor, y los seeks anteriores conservan el estado anterior.
Construir, configurar o descartar un `Anim` no cambia la visibilidad, el
estado ni el cursor.

Un `Anim` contiene un solo efecto (`fade_in`, `write`, `indicate`…) o una
combinación de destinos de propiedad (`move_to`, `fill`, `opacity`…) que
comparten duración, easing y retraso. Encadenar un efecto después de un
destino de propiedad o de otro efecto, como
`dot.animate.move_to(1, 0).fade_in()`, o un destino después de un efecto, como
`dot.animate.fade_in().move_to(1, 0)`, lanza `ValueError`; combina animaciones
separadas con `parallel()`. Los modificadores de tiempo y de trazo
(`duration`, `easing`, `stroke_width`…) sí se encadenan con cualquier efecto.
Cada `Anim` es de un solo uso. `pulse`, `wave`, `highlight`, `focus`, `cancel`,
`reveal`, `brace` y `annotate` sobre una selección de texto
(`text["parte"].animate.pulse()`) están en #link("/referencia/text/")[Texto].

== Destinos de propiedad

Encadena varios destinos en el mismo `Anim`: se interpolan a la vez desde el
estado que el objeto tenga al empezar el clip.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>circle = scene.geometry.circle(1)
scene.play([
  circle.animate
    .move_to(2, 0.5)
    .scale_by(1.4)
    .fill(BLUE)
    .stroke(WHITE, 0.06)
    .opacity(0.8)
    .duration(1.5)
    .easing(Easing.SMOOTH)
])
```

Los destinos absolutos de posición, rotación, escala y opacidad aceptan un
`ScalarSource`: un número, `Parameter`, `Variable`, `Computed` o `scene.time`.
Bajo `.animate`, una fuente se evalúa al inicio efectivo del clip (incluidos
retrasos y secuencias) y queda congelada durante la interpolación. En el
setter directo, en cambio, la fuente enlaza el canal desde el cursor: otra
fuente lo reemplaza y un número lo termina con un corte reversible. Mientras un
canal está enlazado, anima la fuente o fija antes el canal con un número; las
animaciones que lo escriben lanzan un error.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dot = scene.geometry.dot(0.1)
>>>other = scene.geometry.square(0.5).move_to(-3, 1)
phase = scene.viz.parameter(0.0)
height = computed(lambda x: x * x, inputs=[phase])
dot.move_to(phase, height)                      # enlazado
scene.play(phase.animate.set(2).duration(2))
dot.move_to(2, 4)                               # fija el canal
scene.play(dot.animate.move_to(other).opacity(0.5))
```

#api-entry(
  name: "Anim.move_to",
  kind: "method",
  signature: "move_to(x: ScalarSource, y: ScalarSource, anchor: Anchor | None = None) -> Anim | move_to(reference: Drawable) -> Anim | move_to(point: AnchorPoint) -> Anim",
  params: (
    (name: "x, y", type: "ScalarSource", default: none, desc: [Posición de destino.]),
    (name: "anchor", type: "Anchor | str | None", default: "None", desc: [Punto del objeto que llega a `(x, y)`; `None` usa el centro, salvo en un `Text`, que llega donde lo pondría `Text.move_to(x, y)`: su primera línea base centrada en el punto, o su centro visual si tiene varias líneas. Un `Anchor` o su nombre, como `"top_left"`.]),
    (name: "reference / point", type: "Drawable | AnchorPoint", default: none, desc: [Objeto o punto de anclaje de la misma escena, resuelto al inicio del clip; no lo sigue después.]),
  ),
  returns: (type: "Anim", desc: [Movimiento a una posición absoluta.]),
)[
```python
# show-code: true
from gaanim import Easing, Anchor, BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
rect = scene.geometry.rect(1.25, 0.75).fill(BLUE).stroke(WHITE, 0.025).move_to(-1.5, 0)
scene.play([rect.animate.move_to(1, 0, anchor=Anchor.TOP_RIGHT).duration(0.9).easing(Easing.SMOOTH)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.shift_by",
  kind: "method",
  params: (
    (name: "dx", type: "float", default: none, desc: [Desplazamiento horizontal.]),
    (name: "dy", type: "float", default: none, desc: [Desplazamiento vertical.]),
  ),
  returns: (type: "Anim", desc: [Movimiento relativo.]),
)[
```python
# show-code: true
from gaanim import Easing, BLUE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
circle = scene.geometry.circle(0.5).fill(BLUE).move_to(-1, 0)
scene.play([circle.animate.shift_by(2, 0).duration(1.0).easing(Easing.spring(stiffness=90, damping=12))])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.path_arc",
  kind: "method",
  params: ((name: "angle", type: "float", default: none, desc: [Giro del arco en radianes; positivo es antihorario.]),),
  returns: (type: "Anim", desc: [El mismo movimiento, por un arco.]),
  desc: [Curva el `move_to` o `shift_by` de este `Anim` en un arco circular en lugar de la línea recta. Sin un destino de traslación lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>import math
>>>ball = scene.geometry.dot(0.2).move_to(-4, 0)
scene.play(ball.animate.move_to(4, 0).path_arc(math.pi / 3))
```
]

#api-entry(
  name: "Anim.move_along",
  kind: "method",
  params: (
    (name: "target", type: "Drawable", default: none, desc: [Dibujo que define el recorrido, como un círculo, rectángulo, curva o polilínea. Una `arrow` o `curved_arrow` sólida se recorre por su eje. Una `polyline_3d` de coordenadas fijas se recorre por su línea.]),
    (name: "orient", type: "bool", default: "False", desc: [Gira el objeto con la tangente del camino. Solo se admite con trayectorias 2D.]),
    (name: "rotate_offset", type: "float", default: "0.0", desc: [Radianes que se suman a la tangente al orientar.]),
    (name: "start, end", type: "float", default: "0.0, 1.0", desc: [Tramo recorrido, en fracciones de longitud de arco en `[0, 1]`. `start > end` lo recorre al revés; valores iguales o fuera de rango lanzan `ValueError`.]),
  ),
  returns: (type: "Anim", desc: [Traslación a lo largo del camino.]),
  desc: [Muestrea el contorno por longitud de arco real. Con `.easing(Easing.LINEAR)` la velocidad es uniforme. Con `orient=True` la rotación sigue la tangente, así un avión apunta hacia donde vuela; sin él, rotación y escala no cambian.],
)[
```python
# show-code: true
from gaanim import Easing, BLACK, BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background=BLACK)
circle = scene.geometry.circle(0.75).stroke(BLUE, 0.04).no_fill().move_to(0, 0)
dot = scene.geometry.dot(0.1).fill(WHITE).move_to(0.75, 0)
scene.play([dot.animate.move_along(circle).duration(2.0).easing(Easing.LINEAR)])
# output: preview.webp
scene.render()
```
]

Con `polyline_3d`, el punto que recorre la guía es el origen del objeto.
La animación toma la transformación de la guía respecto al padre del objeto
al programar el movimiento. Agrupa la guía y el objeto para mover ambos a la
vez durante el recorrido.

```python
from math import cos, sin, tau
from gaanim import Easing, Scene

scene = Scene()
scene.camera.perspective(0.7)
scene.camera.look_at(eye=(0, 5, 8), target=(0, 0, 0))
angles = [tau * i / 64 for i in range(65)]
orbit = scene.geometry.polyline_3d([(2 * cos(a), 0, 2 * sin(a)) for a in angles])
moon = scene.geometry.sphere(0.2).move_to_3d(2, 0, 0)
scene.geometry.group(orbit, moon, origin=(0, 0, 0))
scene.play(moon.animate.move_along(orbit, end=0.75).easing(Easing.LINEAR), duration=2)
scene.render()
```

#api-entry(
  name: "Anim.scale_to",
  kind: "method",
  params: ((name: "factor", type: "ScalarSource", default: none, desc: [Escala uniforme absoluta.]),),
  returns: (type: "Anim", desc: [Cambio de escala.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>badge = scene.geometry.circle(0.5)
scene.play(badge.animate.scale_to(1.5).duration(0.4))
```
]

#api-entry(
  name: "Anim.scale_by",
  kind: "method",
  params: ((name: "factor", type: "float", default: none, desc: [Multiplica la escala actual: mayor que 1 agranda y menor que 1 encoge.]),),
  returns: (type: "Anim", desc: [Cambio de escala relativo.]),
  desc: [Escala alrededor del pivote del objeto; cámbialo con `with_pivot(x, y)`.],
)[
```python
# show-code: true
from gaanim import Easing, BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
icon = scene.geometry.circle(0.45).fill(BLUE).stroke(WHITE, 0.025).move_to(0, 0)
scene.play([icon.animate.scale_by(1.8).duration(0.7).easing(Easing.spring(stiffness=90, damping=12))])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.rotate_to",
  kind: "method",
  params: ((name: "radians", type: "ScalarSource", default: none, desc: [Rotación absoluta alrededor de Z, en radianes.]),),
  returns: (type: "Anim", desc: [Giro hasta un ángulo.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>needle = scene.geometry.rect(2, 0.1).with_pivot(0, 0)
scene.play(needle.animate.rotate_to(1.2))
```
]

#api-entry(
  name: "Anim.skew_to",
  kind: "method",
  params: ((name: "x", type: "float", default: none, desc: [Corte horizontal de destino, sin unidades.]), (name: "y", type: "float", default: none, desc: [Corte vertical de destino, sin unidades.])),
  returns: (type: "Anim", desc: [Sesgo hasta los factores dados.]),
  desc: [Interpola el sesgo alrededor del pivote, como `Drawable.skew_to`; fija el pivote antes con `with_pivot(x, y)`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>frame = scene.geometry.rect(3, 2).with_pivot(0, -1)
scene.play(frame.animate.skew_to(0.15, 0).duration(0.4))
```
]

#api-entry(
  name: "Anim.matrix_to",
  kind: "method",
  params: ((name: "matrix", type: "tuple[tuple[float, float], tuple[float, float]]", default: none, desc: [Filas `((a, b), (c, d))` de la transformación lineal de destino.]),),
  returns: (type: "Anim", desc: [Transformación hasta la matriz dada.]),
  desc: [Anima hasta una transformación lineal 2D alrededor del pivote, como `Drawable.matrix_to`. Se descompone en giro, sesgo y escala, que se interpolan juntos. Lanza `ValueError` con una matriz no finita o no invertible.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>face = scene.geometry.rect(3, 2)
scene.play(face.animate.matrix_to(((0.87, 0), (-0.5, 1))).duration(0.6))
```
]

#api-entry(
  name: "Anim.rotate_by",
  kind: "method",
  params: ((name: "radians", type: "float", default: none, desc: [Ángulo relativo en radianes; positivo es antihorario.]),),
  returns: (type: "Anim", desc: [Giro relativo.]),
  desc: [Gira alrededor del pivote del objeto: el que fija `with_pivot` o, sin él, el centro de su caja en las figuras declaradas con coordenadas de escena, como `line`, `polygon` o `curved_arrow_arc`. Para una bisagra o una órbita, fija el pivote antes con `with_pivot(x, y)`. Un giro de cualquier tamaño, incluidas varias vueltas, sigue un solo easing durante toda la duración y el pivote queda fijo.],
)[
```python
# show-code: true
from gaanim import BLUE, Scene
from math import pi
scene = Scene(frame=(16, 9), background="#0f172a")
arm = scene.geometry.rect(1, 0.175).fill(BLUE).move_to(0.5, 0).with_pivot(0, 0)
scene.play([arm.animate.rotate_by(pi/2).duration(0.9)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.pivot",
  kind: "method",
  params: ((name: "x, y", type: "float", default: none, desc: [Punto de giro en unidades de escena.]),),
  returns: (type: "Anim", desc: [El mismo `Anim`.]),
  desc: [Hace que el `rotate_by(...)` ya encadenado gire alrededor de `(x, y)` en lugar del pivote del objeto, sin cambiar ese pivote para animaciones posteriores. Llámalo después de `rotate_by`; en animaciones sin giro 2D no tiene efecto. Para fijar el pivote de forma duradera usa `Drawable.with_pivot(x, y)`.],
)[
```python
import math
from gaanim import Easing, BLACK, WHITE, Scene
scene = Scene(frame=(16, 9), background=BLACK)
dot = scene.geometry.dot(0.125).fill(WHITE).move_to(0.75, 0)
scene.play([dot.animate.rotate_by(math.tau).pivot(0, 0).duration(1.5).easing(Easing.LINEAR)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.about_point",
  kind: "method",
  params: ((name: "x, y", type: "float", default: none, desc: [Punto de giro en unidades de escena.]),),
  returns: (type: "Anim", desc: [El mismo `Anim`.]),
  desc: [Alias de `Anim.pivot`: `arm.animate.rotate_by(pi / 2).about_point(0, 0)`.],
  none,
)

#api-entry(
  name: "Anim.opacity",
  kind: "method",
  params: ((name: "value", type: "ScalarSource", default: none, desc: [Opacidad de destino, limitada a `[0, 1]`.]),),
  returns: (type: "Anim", desc: [Cambio de opacidad.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>box = scene.geometry.rect(1.5, 0.625).fill(BLUE)
scene.play([box.animate.opacity(0.35).duration(0.6)])
```
]

#api-entry(
  name: "Anim.fill",
  kind: "method",
  params: ((name: "color", type: "Paint", default: none, desc: [Color o `Brush` de destino.]),),
  returns: (type: "Anim", desc: [Cambio de relleno.]),
  desc: [Los gradientes del mismo tipo interpolan su geometría y sus paradas normalizadas; un color sólido puede pasar a un gradiente y al revés. Tipos de gradiente incompatibles (lineal y radial) lanzan `ValueError`. Tras `no_fill()`, el relleno aparece desde transparente. En un `Text`, cada glifo interpola desde su color actual, así que los fragmentos de color propio convergen al destino. En una `Primitive3D` cambia el color base de su `Material3D` y exige un color sólido. Ver #link("/referencia/themes/")[Temas y colores].],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>circle = scene.geometry.circle(1).fill(BLUE)
paint = Brush.linear([BLUE, GOLD], start=(-1, 0), end=(1, 0))
scene.play(circle.animate.fill(paint).duration(1.5))
```
]

#api-entry(
  name: "Anim.stroke",
  kind: "method",
  params: (
    (name: "color", type: "Paint", default: none, desc: [Color o `Brush` del trazo.]),
    (name: "width", type: "float", default: none, desc: [Ancho del trazo en unidades lógicas.]),
  ),
  returns: (type: "Anim", desc: [Cambio de trazo.]),
  desc: [La pintura se interpola como en `fill`. Tras `no_stroke()`, el trazo aparece desde transparente y crece desde ancho cero. En un `Text` cambia el contorno de cada glifo sin tocar sus rellenos. No existe en `Primitive3D`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>square = scene.geometry.square(2).no_stroke()
scene.play(square.animate.stroke(GOLD, 0.08))
```
]

#api-entry(
  name: "Anim.stroke_width",
  kind: "method",
  params: ((name: "value", type: "float", default: none, desc: [Ancho del trazo en unidades lógicas.]),),
  returns: (type: "Anim", desc: [El mismo `Anim`.]),
  desc: [En un `Anim` de propiedades anima el ancho del trazo. En `write`, `create`, `uncreate`, `unwrite` o `draw_border_then_fill` fija el ancho del trazo dibujado.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>ring = scene.geometry.circle(1).no_fill().stroke(WHITE, 0.02)
scene.play(ring.animate.stroke_width(0.12))
scene.play(ring.animate.uncreate().stroke_width(0.05))
```
]

#api-entry(
  name: "Anim.set",
  kind: "method",
  params: ((name: "value", type: "float", default: none, desc: [Valor finito de destino.]),),
  returns: (type: "Anim", desc: [Cambio del valor.]),
  desc: [Anima un `Parameter` o una `Variable`; todo lo que depende de ellos se actualiza en cada fotograma.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
theta = scene.viz.parameter(0.0)
scene.play(theta.animate.set(3.14).duration(2))
```
]

#api-entry(
  name: "Anim.crop",
  kind: "method",
  params: (
    (name: "x, y, width, height", type: "float", default: none, desc: [Rectángulo de la fuente, en píxeles desde la esquina superior izquierda.]),
    (name: "normalized", type: "bool", default: "False", desc: [Interpreta el rectángulo como fracciones del tamaño original.]),
  ),
  returns: (type: "Anim", desc: [Recorte animado.]),
  desc: [Anima qué parte de una `Image` o un `Video` se ve dentro de su marco fijo. Un rectángulo inválido o un objeto que no es un medio lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
photo = scene.media.image("assets/cover.png").frame(6, 3.4, fit="cover")
scene.play(photo.animate.crop(0.25, 0.25, 0.5, 0.5, normalized=True).duration(1.2))
```
]

#api-entry(
  name: "Anim.fill_level",
  kind: "method",
  params: ((name: "level", type: "float", default: none, desc: [Nivel normalizado en `[0, 1]`.]),),
  returns: (type: "Anim", desc: [Cambio de nivel.]),
  desc: [Anima un relleno creado con #link("/referencia/geometria/#api-geometry-fill-level")[`scene.geometry.fill_level`]. Si el nivel está enlazado a una fuente, lanza `ValueError`: anima la fuente o fija antes un número con `set_fill_level`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
drop = scene.geometry.circle(1.2).no_fill().stroke(WHITE, 0.04)
water = scene.geometry.fill_level(drop, "#38bdf8", 0.0)
scene.play([water.animate.fill_level(0.72).duration(1.4)])
```
]

`Anim.custom` sustituye todos los destinos por una función propia; está en
#link(<personalizadas>)[Animaciones personalizadas]. Los efectos animables
`glow`, `blur`, `shadow` y `trim` están en #link(<efectos>)[Efectos].

== Entradas y salidas

Una entrada programada mantiene oculto el objeto antes de empezar, también si
se declaró después de otras animaciones o dentro de un grupo, y durante la
transición que abre su segmento. Son entradas:

- por opacidad: `fade_in` y `fade_in_from`;
- por trazo: `create`, `write` y `draw_border_then_fill`;
- por escala desde cero: `grow_from_center`, `grow_from_point`,
  `grow_from_edge`, `grow_arrow` y `spin_in_from_nothing`;
- por barrido: `wipe`;
- de texto: `typewriter` y `reveal`.

Las demás animaciones (`move_to`, `scale_to`, `indicate`…) parten del estado
visible del objeto: si no debe verse antes, empieza con una entrada o dale
`opacity(0)` y anímala con `animate.opacity(1)`. Las salidas (`fade_out`,
`uncreate`, `unwrite`, `shrink_to_center`) lo dejan oculto al terminar.

#api-entry(
  name: "Anim.fade_in",
  kind: "method",
  returns: (type: "Anim", desc: [Aparición por opacidad.]),
  desc: [Lleva la opacidad de 0 a la que el objeto tenía declarada o fijada, o a la que tenía antes de un `fade_out`: `opacity(0.3).hidden()` termina en 0.3. Un objeto declarado con `opacity(0)` termina en 1.],
)[
```python
# show-code: true
from gaanim import BLUE, GOLD, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
title = scene.text("Fade").fill(WHITE).move_to(0, 0.5)
box = scene.geometry.rect(1.5, 0.625).fill(BLUE).move_to(0, -0.5)
scene.play([title.animate.fade_in().duration(0.5)])
scene.play([box.animate.opacity(0.35).duration(0.6)])
scene.play([title.animate.fade_out().duration(0.4)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.fade_out",
  kind: "method",
  returns: (type: "Anim", desc: [Desaparición por opacidad.]),
  none,
)

#api-entry(
  name: "Anim.fade_in_from",
  kind: "method",
  params: (
    (name: "direction", type: "Direction", default: none, desc: [Lado desde el que entra: `Direction.UP`, `DOWN`, `LEFT`, `RIGHT` o una diagonal.]),
    (name: "distance", type: "float", default: "0.48", desc: [Distancia recorrida hasta su posición.]),
  ),
  returns: (type: "Anim", desc: [Entrada con desplazamiento.]),
  desc: [Empieza invisible y desplazado, y llega a su sitio mientras aparece.],
)[
```python
# show-code: true
from gaanim import Direction, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
caption = scene.text("Enters from below").fill(WHITE).move_to(0, 0)
scene.play([caption.animate.fade_in_from(Direction.DOWN, distance=0.6).duration(0.8)])
# output: preview.webp
scene.render()
```
]

Coloca primero el texto, figura o grupo en su posición de reposo.
Las siguientes entradas lo mantienen oculto hasta el inicio. Tras la salida
queda oculto y conserva su posición de reposo para volver a entrar.
Con `slide_in` indicas el lado de origen y con `slide_out` el destino.
Usa `fly_in` y `fly_out` para cruzar el marco sin calcular la distancia.

```python
from gaanim import Direction, Scene

scene = Scene()
titulo = scene.text("Una vuelta más", role="title")
scene.play(titulo.animate.fly_in(Direction.LEFT).duration(0.7))
scene.wait(0.5)
scene.play(titulo.animate.wipe_out(Direction.RIGHT).duration(0.5))
scene.play(titulo.animate.pop_in().duration(0.6))
scene.wait(0.5)
scene.render()
```

#api-entry(
  name: "Anim.fade_out_to",
  kind: "method",
  signature: "fade_out_to(direction, distance=0.48) -> Anim",
  returns: (type: "Anim", desc: [Se desvanece mientras avanza hacia el lado indicado. Es la salida correspondiente a `fade_in_from`. Admite diagonales. Una dirección nula lanza `ValueError`. La distancia se mide en unidades de escena y debe ser finita y no negativa.]),
  none,
)

#api-entry(
  name: "Anim.slide_in",
  kind: "method",
  signature: "slide_in(direction, distance=0.48) -> Anim",
  returns: (type: "Anim", desc: [Entra desde el lado indicado y llega a su posición con opacidad constante. Admite diagonales. Una dirección nula lanza `ValueError`. La distancia se mide en unidades de escena y debe ser finita y no negativa.]),
  none,
)

#api-entry(
  name: "Anim.slide_out",
  kind: "method",
  signature: "slide_out(direction, distance=0.48) -> Anim",
  returns: (type: "Anim", desc: [Se desplaza hacia el lado indicado con opacidad constante y se oculta al terminar. Admite diagonales. Una dirección nula lanza `ValueError`. La distancia se mide en unidades de escena y debe ser finita y no negativa.]),
  none,
)

#api-entry(
  name: "Anim.fly_in",
  kind: "method",
  signature: "fly_in(direction) -> Anim",
  returns: (type: "Anim", desc: [Entra desde fuera del marco de la escena. Calcula el recorrido a partir de la caja del objeto y el tamaño del marco, sin seguir los movimientos de cámara. Admite diagonales. Una dirección nula lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.fly_out",
  kind: "method",
  signature: "fly_out(direction) -> Anim",
  returns: (type: "Anim", desc: [Sale por el lado indicado hasta que la caja del objeto rebasa el marco de la escena. Admite diagonales. Una dirección nula lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.zoom_in",
  kind: "method",
  signature: "zoom_in() -> Anim",
  returns: (type: "Anim", desc: [Aparece mientras crece del 60 % al 100 % de su tamaño alrededor del centro de su caja.]),
  none,
)

#api-entry(
  name: "Anim.zoom_out",
  kind: "method",
  signature: "zoom_out() -> Anim",
  returns: (type: "Anim", desc: [Reduce su tamaño al 60 % y se desvanece.]),
  none,
)

#api-entry(
  name: "Anim.pop_in",
  kind: "method",
  signature: "pop_in() -> Anim",
  returns: (type: "Anim", desc: [Crece desde cero, sobrepasa brevemente su tamaño final y vuelve a él.]),
  none,
)

#api-entry(
  name: "Anim.pop_out",
  kind: "method",
  signature: "pop_out() -> Anim",
  returns: (type: "Anim", desc: [Se agranda ligeramente antes de contraerse hasta desaparecer.]),
  none,
)

#api-entry(
  name: "Anim.bounce_in",
  kind: "method",
  signature: "bounce_in() -> Anim",
  returns: (type: "Anim", desc: [Crece desde cero con varios rebotes de escala cada vez más pequeños.]),
  none,
)

#api-entry(
  name: "Anim.bounce_out",
  kind: "method",
  signature: "bounce_out() -> Anim",
  returns: (type: "Anim", desc: [Rebota en escala y se contrae hasta quedar oculto.]),
  none,
)

#api-entry(
  name: "Anim.spin_in",
  kind: "method",
  signature: "spin_in() -> Anim",
  returns: (type: "Anim", desc: [Crece desde cero mientras da una vuelta completa en sentido antihorario alrededor de su pivote.]),
  none,
)

#api-entry(
  name: "Anim.spin_out",
  kind: "method",
  signature: "spin_out() -> Anim",
  returns: (type: "Anim", desc: [Gira una vuelta en sentido antihorario alrededor de su pivote mientras se contrae.]),
  none,
)

#api-entry(
  name: "Anim.shrink_to_edge",
  kind: "method",
  signature: "shrink_to_edge(direction) -> Anim",
  returns: (type: "Anim", desc: [Se contrae hasta el punto medio del borde elegido o hasta la esquina si la dirección es diagonal. Admite diagonales. Una dirección nula lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.shrink_to_point",
  kind: "method",
  signature: "shrink_to_point(x, y) -> Anim",
  returns: (type: "Anim", desc: [Se contrae hacia el punto fijo de la escena. Las coordenadas no finitas lanzan `ValueError`.]),
  none,
)

*Giros y escala elástica*

Para girar una palabra como un solo cartel, usa `flip_in`. El eje `"y"` es
vertical, así que primero ves el canto vertical del cartel y luego se abre
a lo ancho. Con `"x"` se abre en altura. Para desplegar las letras por
separado, usa `reveal("flip", by="grapheme")`.

Elige el pivote en la caja del objeto con una dirección. Por ejemplo,
`Direction.UP` fija el punto medio superior y `Direction.UP_LEFT` la
esquina superior izquierda. Los ángulos se expresan en radianes. Un giro
positivo va en sentido antihorario.

```python
from math import pi
from gaanim import Direction, Scene

scene = Scene()
cartel = scene.text("Abierto", size=1.6)
scene.play(cartel.animate.flip_in("y", pivot=Direction.LEFT).duration(0.8))
scene.wait(0.6)
scene.play(cartel.animate.swing_out(Direction.UP_LEFT, angle=-pi / 4))
scene.play(cartel.animate.elastic_in(1.2, 0.4, pivot=Direction.DOWN))
scene.wait(0.6)
scene.play(cartel.animate.roll_out(Direction.RIGHT, 2.0, angle=-pi))
scene.render()
```

#api-entry(
  name: "Anim.flip_in",
  kind: "method",
  signature: "flip_in(axis=\"y\", *, perspective=0.35, pivot=None) -> Anim",
  returns: (type: "Anim", desc: [Muestra los trazos vectoriales con un cuarto de vuelta y un fundido de entrada.]),
  desc: [El giro se aplica a los trazos del texto, figura o grupo en un plano común. El pivote predeterminado es el centro. `perspective=0` da una proyección paralela y un valor negativo intercambia el lado cercano y el lejano. Un eje distinto de `"x"` o `"y"`, una dirección nula o una perspectiva que no cumpla `-1 < perspective < 1` lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.flip_out",
  kind: "method",
  signature: "flip_out(axis=\"y\", *, perspective=0.35, pivot=None) -> Anim",
  returns: (type: "Anim", desc: [Gira los trazos hasta dejarlos de canto mientras se desvanecen.]),
  desc: [Usa el mismo eje, perspectiva y pivote que en `flip_in` para invertir el recorrido. Admite los mismos valores y errores.],
  none,
)

#api-entry(
  name: "Anim.elastic_in",
  kind: "method",
  signature: "elastic_in(amplitude=1.0, period=0.3, *, pivot=None) -> Anim",
  returns: (type: "Anim", desc: [Crece desde cero y oscila hasta recuperar el tamaño original.]),
  desc: [`amplitude` controla la intensidad y `period` mide un ciclo como fracción de la duración. Con `period=0.3` y una duración de dos segundos, un ciclo dura 0.6 segundos. El pivote predeterminado es el centro. `.easing(...)` sustituye la curva elástica. Una amplitud menor que 1, un período no positivo, números no finitos o una dirección nula lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.elastic_out",
  kind: "method",
  signature: "elastic_out(amplitude=1.0, period=0.3, *, pivot=None) -> Anim",
  returns: (type: "Anim", desc: [Oscila y se contrae hacia el pivote hasta desaparecer.]),
  desc: [Invierte la curva de `elastic_in` y conserva sus unidades, valores admitidos y errores.],
  none,
)

#api-entry(
  name: "Anim.roll_in",
  kind: "method",
  signature: "roll_in(direction=None, distance=2.0, *, angle=-3.141592653589793) -> Anim",
  returns: (type: "Anim", desc: [Entra desde el lado indicado mientras gira alrededor del centro y aparece por fundido.]),
  desc: [Por defecto llega desde la izquierda y gira media vuelta en sentido horario. `distance` se mide en unidades de escena y `angle` es el giro total en radianes. Admite diagonales y vueltas completas. Una dirección nula, una distancia negativa o un valor no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.roll_out",
  kind: "method",
  signature: "roll_out(direction=None, distance=2.0, *, angle=-3.141592653589793) -> Anim",
  returns: (type: "Anim", desc: [Avanza hacia el lado indicado, por defecto la derecha, mientras gira y se desvanece.]),
  desc: [`angle` indica el giro durante la salida. Usa el mismo signo que en `roll_in` para seguir girando en el mismo sentido. Admite las mismas unidades y errores.],
  none,
)

#api-entry(
  name: "Anim.swing_in",
  kind: "method",
  signature: "swing_in(pivot=None, *, angle=1.0471975511965976) -> Anim",
  returns: (type: "Anim", desc: [Entra balanceándose desde una inclinación inicial y se asienta tras pasar ligeramente de la posición de reposo.]),
  desc: [El pivote predeterminado es el centro del borde superior. `angle` es la inclinación inicial respecto al reposo, de 60 grados por defecto. Una dirección nula o un ángulo no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.swing_out",
  kind: "method",
  signature: "swing_out(pivot=None, *, angle=1.0471975511965976) -> Anim",
  returns: (type: "Anim", desc: [Se balancea alrededor de un borde o esquina hasta la inclinación final y se desvanece.]),
  desc: [`angle` indica la inclinación final respecto al reposo. Admite el mismo pivote y los mismos errores que `swing_in`.],
  none,
)

*Efectos digitales*

Una palabra puede perder nitidez, descomponerse en celdas o parpadear
sin alterar el fondo. Aplica la animación al grupo si quieres que sus
miembros compartan un solo patrón. Al terminar la entrada, el objeto
recupera su aspecto y opacidad originales.

```python
from gaanim import Scene

scene = Scene()
signal = scene.text("Señal", size=1.8)
scene.play(signal.animate.glitch_in(0.9, seed=4).duration(1.2))
scene.wait(0.5)
scene.play(signal.animate.pixelate_out(240))
scene.play(signal.animate.dissolve_in(36, seed=42))
scene.wait(0.5)
scene.play(signal.animate.flicker_out(2, seed=8).duration(1.5))
scene.render()
```

`glitch`, `pixelate` y `dissolve` usan el procesamiento gráfico del
objeto. Durante el movimiento se aplican después de los efectos que ya
tenía. `size` y `grain` miden el lado de una celda en píxeles para una
textura del objeto de 1080 píxeles de alto. Por ejemplo, con `size=180`
caben seis filas de bloques. Una semilla `seed` fija permite repetir el
resultado al volver al mismo instante. Es un entero de 32 bits sin signo.
Un valor negativo o mayor que `4294967295` lanza `OverflowError`.

#api-entry(
  name: "Anim.glitch_in",
  kind: "method",
  signature: "glitch_in(intensity=0.8, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Aparece mientras se alinean franjas horizontales y canales RGB.]),
  desc: [Las franjas cambian doce veces por segundo. `intensity=0` deja solo el fundido. Una intensidad fuera de `[0, 1]` o no finita lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.glitch_out",
  kind: "method",
  signature: "glitch_out(intensity=0.8, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Se desvanece mientras aumentan el desplazamiento de las franjas y la separación RGB.]),
  desc: [Admite los mismos parámetros, unidades y errores que `glitch_in`.],
  none,
)

#api-entry(
  name: "Anim.pixelate_in",
  kind: "method",
  signature: "pixelate_in(size=180.0) -> Anim",
  returns: (type: "Anim", desc: [Pasa de bloques grandes al detalle original mientras aparece.]),
  desc: [`size` controla el tamaño máximo de los bloques. Un tamaño fuera de `[1, 1080]` o no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.pixelate_out",
  kind: "method",
  signature: "pixelate_out(size=180.0) -> Anim",
  returns: (type: "Anim", desc: [Se desvanece en bloques cada vez mayores.]),
  desc: [Admite los mismos parámetros, unidades y errores que `pixelate_in`.],
  none,
)

#api-entry(
  name: "Anim.dissolve_in",
  kind: "method",
  signature: "dissolve_in(grain=48.0, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Revela celdas en un orden aleatorio fijo.]),
  desc: [El color y la opacidad de las celdas visibles se conservan. `grain` controla su tamaño. Un grano fuera de `[1, 1080]` o no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.dissolve_out",
  kind: "method",
  signature: "dissolve_out(grain=48.0, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Borra las celdas en orden inverso al de la entrada con el mismo grano y semilla.]),
  desc: [Admite los mismos parámetros, unidades y errores que `dissolve_in`.],
  none,
)

#api-entry(
  name: "Anim.flicker_in",
  kind: "method",
  signature: "flicker_in(flashes=3, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Parpadea hasta mantener la opacidad original.]),
  desc: [`flashes` cuenta los destellos en toda la animación. Aumenta `.duration(...)` para espaciarlos. La semilla controla la duración y el brillo de cada destello. Un conteo fuera de `[1, 32]` lanza `ValueError` o `OverflowError` si no cabe en un entero de 8 bits sin signo.],
  none,
)

#api-entry(
  name: "Anim.flicker_out",
  kind: "method",
  signature: "flicker_out(flashes=3, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Parpadea hasta apagarse.]),
  desc: [Admite los mismos parámetros, unidades y errores que `flicker_in`.],
  none,
)

*Fragmentación y partículas*

Para que cada trozo conserve una parte del dibujo, aplica la animación
al texto, figura o grupo completo. `shatter` corta cada celda de una
cuadrícula en dos triángulos que giran por separado. `assemble` conserva
los rectángulos y escalona sus movimientos. Una cuadrícula de cinco
columnas y tres filas produce hasta 30 triángulos o 15 rectángulos.
Las partes transparentes del dibujo quedan vacías.

```python
from gaanim import Direction, Scene

scene = Scene()
word = scene.text("Luz", size=2.6).fill(scene.colors.accent)
scene.play(word.animate.assemble_in(5, 3, spread=2, seed=8).duration(1.4))
scene.wait(0.5)
scene.play(word.animate.shatter_out(5, 3, spread=2, seed=5).duration(1.5))
scene.play(word.animate.dust_in(Direction.LEFT, 2, grain=0.04, seed=6).duration(1.6))
scene.wait(0.5)
scene.play(word.animate.sparkle_out(0.28, seed=7).duration(1.4))
scene.render()
```

`dust` mueve granos del propio dibujo y `sparkle` lo recorre con destellos.
Estos efectos usan la textura del objeto durante la animación. Para emitir
partículas que sigan vivas después de la salida, usa `scene.fx.particles`.

Las distancias, radios y tamaños de grano se expresan en unidades de escena.
La semilla `seed` elige un patrón reproducible. Un entero fuera de
`[0, 4294967295]` lanza `OverflowError`. Para deshacer el recorrido de una
entrada, repite los parámetros en la salida, incluida la dirección en
`dust_out`. La duración predeterminada se puede cambiar con `.duration(...)`.

#api-entry(
  name: "Anim.shatter_in",
  kind: "method",
  signature: "shatter_in(columns=5, rows=3, *, spread=1.5, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Reconstruye el objeto a partir de fragmentos triangulares que giran.]),
  desc: [`spread` controla la dispersión. `columns` y `rows` deben producir de 1 a 64 celdas. Una cuadrícula inválida o una dispersión negativa o no finita lanza `ValueError`. Un recuento fuera de `[0, 255]` lanza `OverflowError`.],
  none,
)

#api-entry(
  name: "Anim.shatter_out",
  kind: "method",
  signature: "shatter_out(columns=5, rows=3, *, spread=1.5, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Dispersa los fragmentos en arcos descendentes.]),
  desc: [Admite los mismos parámetros, unidades y errores que `shatter_in`.],
  none,
)

#api-entry(
  name: "Anim.assemble_in",
  kind: "method",
  signature: "assemble_in(columns=6, rows=3, *, spread=1.2, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Encaja piezas rectangulares en momentos distintos.]),
  desc: [Con `spread=0` cada pieza crece en su sitio. La cuadrícula admite de 1 a 64 celdas. Una cuadrícula inválida o una dispersión negativa o no finita lanza `ValueError`. Un recuento fuera de `[0, 255]` lanza `OverflowError`.],
  none,
)

#api-entry(
  name: "Anim.assemble_out",
  kind: "method",
  signature: "assemble_out(columns=6, rows=3, *, spread=1.2, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Suelta las piezas de forma escalonada y reduce su tamaño al alejarlas.]),
  desc: [Admite los mismos parámetros, unidades y errores que `assemble_in`.],
  none,
)

#api-entry(
  name: "Anim.dust_in",
  kind: "method",
  signature: "dust_in(direction=None, distance=1.5, *, grain=0.035, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Forma el objeto con granos que llegan desde el lado indicado, por defecto la izquierda.]),
  desc: [`distance` marca el alcance del desplazamiento en la dirección elegida y `grain` el tamaño de los granos. Una dirección nula, distancia negativa, grano no positivo o valor no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.dust_out",
  kind: "method",
  signature: "dust_out(direction=None, distance=1.5, *, grain=0.035, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Dispersa los granos hacia el lado indicado, por defecto la derecha.]),
  desc: [Admite los mismos parámetros, unidades y errores que `dust_in`.],
  none,
)

#api-entry(
  name: "Anim.sparkle_in",
  kind: "method",
  signature: "sparkle_in(size=0.18, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Revela el dibujo de izquierda a derecha con destellos de cuatro puntas.]),
  desc: [`size` controla el radio de los destellos y su separación. Sus centros se sitúan sobre la tinta visible. Un tamaño no positivo o no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.sparkle_out",
  kind: "method",
  signature: "sparkle_out(size=0.18, *, seed=0) -> Anim",
  returns: (type: "Anim", desc: [Oculta el dibujo con destellos de derecha a izquierda.]),
  desc: [Admite los mismos parámetros, unidades y errores que `sparkle_in`.],
  none,
)

*Máscaras de entrada y salida*

#api-entry(
  name: "Anim.wipe_in",
  kind: "method",
  signature: "wipe_in(direction=None) -> Anim",
  returns: (type: "Anim", desc: [Un borde recto descubre el objeto. Con `Direction.RIGHT`, la opción predeterminada, se ve primero el lado izquierdo. Sustituye el recorte del objeto. Admite diagonales. Una dirección nula lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.wipe_out",
  kind: "method",
  signature: "wipe_out(direction=None) -> Anim",
  returns: (type: "Anim", desc: [Un borde recto oculta el objeto. Con `Direction.RIGHT`, la opción predeterminada, desaparece primero el lado izquierdo. Sustituye el recorte del objeto. Admite diagonales. Una dirección nula lanza `ValueError`.]),
  none,
)

Las máscaras de iris, división y persiana recortan el objeto sin moverlo.
En un grupo o una palabra, los elementos comparten una sola abertura.
Estos efectos sustituyen el recorte anterior. Al terminar, se retira la
máscara y el objeto conserva su posición para la siguiente entrada.

```python
from gaanim import Scene

scene = Scene()
titulo = scene.text("Horizonte", role="title")
scene.play(titulo.animate.iris_in().duration(0.8))
scene.wait(0.5)
scene.play(titulo.animate.blinds_out(5, axis="x").duration(0.7))
scene.play(titulo.animate.split_in("y").duration(0.6))
scene.wait(0.5)
scene.render()
```

#api-entry(
  name: "Anim.iris_in",
  kind: "method",
  signature: "iris_in() -> Anim",
  returns: (type: "Anim", desc: [Un círculo crece desde el centro de la caja del objeto hasta descubrir sus esquinas.]),
  none,
)

#api-entry(
  name: "Anim.iris_out",
  kind: "method",
  signature: "iris_out() -> Anim",
  returns: (type: "Anim", desc: [El círculo se cierra hacia el centro y deja el objeto oculto.]),
  none,
)

#api-entry(
  name: "Anim.split_in",
  kind: "method",
  signature: "split_in(axis=\"x\") -> Anim",
  returns: (type: "Anim", desc: [Una abertura central crece a izquierda y derecha con `axis="x"` o hacia arriba y abajo con `axis="y"`. Otro eje lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.split_out",
  kind: "method",
  signature: "split_out(axis=\"x\") -> Anim",
  returns: (type: "Anim", desc: [Los dos bordes se cierran hacia el centro siguiendo el eje `"x"` o `"y"`. Otro eje lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.blinds_in",
  kind: "method",
  signature: "blinds_in(bands=6, *, axis=\"y\") -> Anim",
  returns: (type: "Anim", desc: [Abre cada franja desde su centro. Con `axis="y"` las franjas son horizontales y con `axis="x"` son verticales. Un eje distinto o un número de franjas fuera de 2 a 128 lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.blinds_out",
  kind: "method",
  signature: "blinds_out(bands=6, *, axis=\"y\") -> Anim",
  returns: (type: "Anim", desc: [Cierra cada franja hacia su propio centro. Usa el mismo eje y número de franjas que en `blinds_in` para invertir la apertura. Un eje distinto de `"x"` o `"y"` o un número de franjas fuera de 2 a 128 lanza `ValueError`.]),
  none,
)

#api-entry(
  name: "Anim.write",
  kind: "method",
  params: (
    (name: "by", type: "\"grapheme\" | \"word\" | \"line\" | \"part\"", default: "\"grapheme\"", desc: [En un texto, qué unidades empiezan juntas: grafemas, palabras, líneas explícitas o partes semánticas. La puntuación se une a su vecina.]),
    (name: "order", type: "\"forward\" | \"reverse\" | \"center\" | \"random\"", default: "\"forward\"", desc: [Orden de los grupos: hacia delante, al revés, desde el centro hacia fuera o en una permutación aleatoria que fija `seed`.]),
    (name: "stagger", type: "float | None", default: "None", desc: [Retardo relativo entre grupos; `None` lo adapta al número de grupos.]),
    (name: "brush", type: "\"pen\" | \"chalk\"", default: "\"pen\"", desc: [`"chalk"` dibuja el objeto como tiza en una pizarra durante toda la escena, como `Drawable.chalk(seed)`.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla del orden `"random"` y del temblor y el grano de la tiza.]),
  ),
  returns: (type: "Anim", desc: [Escritura trazo a trazo.]),
  desc: [Dibuja los contornos y luego los rellena, pieza a pieza. Cada pieza (un glifo, una forma, un miembro de un grupo) ocupa su parte de la animación, escalonada por `stagger`, y la curva (lineal por defecto) se aplica al avance de cada pieza. En la primera mitad de su parte la pieza traza su contorno, un tramo de Bézier tras otro y sus contornos en orden, centrado y de un 0,25 % del alto del cuadro, en el color de su trazo (el de su relleno si no tiene). En la segunda mitad el contorno pasa a su aspecto propio: aparece el relleno y el trazo toma su ancho, o desaparece. Sin duración, dura 1 s con menos de 15 piezas y 2 s con más; `scene.play(duration=...)` la sigue fijando. Sin `stagger`, el retardo entre piezas es `min(4 / piezas, 0.2)`; agrupada con `by` por palabras, líneas o partes es `min(4 / grupos, 1)`, así que hasta cuatro grupos se escriben uno tras otro. Los descendientes reactivos siguen ocultos hasta la animación y conservan el progreso al regenerarse. La segmentación es la de `text.words`, `text.lines` y `text.parts`. Después de un destino de propiedad o de otro efecto lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import Scene, part
scene = Scene(frame=(16, 9), background="#0f172a")
# Grouping is resolved by the specialized Text API.
eq = scene.text("$", part("energy", "E"), " = ", part("mass", "m"), " ", part("speed", "c^2"), "$").move_to(0, 0)
scene.play([eq.animate.write(by="part", stagger=0.08).duration(1.4)])
# output: preview.webp
scene.render()
```

Con `brush="chalk"` la fórmula se escribe como en una pizarra:

```python
# show-code: true
from gaanim import WHITE, Scene
scene = Scene(frame=(16, 9), background="#1f3a2e")
eq = scene.text.equation("E = m c^2").fill(WHITE).scale_to(2)
scene.play([eq.animate.write(brush="chalk", seed=3).duration(1.5)])
# output: chalk.webp
scene.render()
```
]

#api-entry(
  name: "Anim.unwrite",
  kind: "method",
  returns: (type: "Anim", desc: [La escritura al revés.]),
  desc: [Borra como `write` al revés, desde la última pieza. Cada pieza vuelve primero a su contorno y luego el contorno se recoge hasta su inicio. Dura lo que duraría `write`.],
)[
```python
# show-code: true
from gaanim import GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
formula = scene.text("$E = m c^2$").fill(GOLD).move_to(0, 0)
scene.play([formula.animate.write().duration(1.0)])
scene.play([formula.animate.unwrite().duration(0.7)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.create",
  kind: "method",
  returns: (type: "Anim", desc: [Trazado progresivo seguido del relleno.]),
  desc: [Dibuja el contorno durante el primer 70 % de la duración y funde el relleno de las formas cerradas en el 30 % final. El ancho del trazo no cambia; si el objeto no tiene contorno, usa uno temporal de 0.03 unidades. Los caminos abiertos usan toda la duración para el trazo. El easing predeterminado es `Easing.DOUBLE_SMOOTH`. En una malla 3D, crece desde el centro mientras aparece. A diferencia de `write`, no sigue el orden de los glifos.],
)[
```python
# show-code: true
from gaanim import Easing, BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
circle = scene.geometry.circle(1).fill(BLUE).stroke(WHITE, 0.04).move_to(0, 0)
scene.play([circle.animate.create().duration(1.0).easing(Easing.SMOOTH)])
scene.play([circle.animate.uncreate().duration(0.6)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.uncreate",
  kind: "method",
  returns: (type: "Anim", desc: [El trazado al revés: borra el objeto.]),
  none,
)

#api-entry(
  name: "Anim.draw_border_then_fill",
  kind: "method",
  returns: (type: "Anim", desc: [Primero el contorno, después el relleno.]),
  desc: [Dibuja el borde y luego inunda el interior; queda bien en formas rellenas.],
)[
```python
# show-code: true
from gaanim import BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
rect = scene.geometry.rect(1.75, 1).fill(BLUE).stroke(WHITE, 0.04).move_to(0, 0)
scene.play([rect.animate.draw_border_then_fill().duration(1.3)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.with_pen_tip",
  kind: "method",
  returns: (type: "Anim", desc: [El mismo `Anim`.]),
  desc: [En `write`, `create` y `draw_border_then_fill`, dibuja una punta de pluma en el extremo de cada trazo mientras se traza, como una escritura a mano: un punto del color del trazo (o del relleno, si la forma no tiene trazo) que desaparece cuando el trazo está completo. Un trazo con puntas propias (`tip(...)`) las conserva; las demás animaciones lo ignoran.],
)[
```python
# show-code: true
from gaanim import WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
path = scene.geometry.path([(-1.5, 0), (0, 0.5), (1.5, 0)]).no_fill().stroke(WHITE, 0.04)
scene.play([path.animate.write().with_pen_tip().duration(1.4)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.grow_from_center",
  kind: "method",
  returns: (type: "Anim", desc: [Crecimiento desde escala cero.]),
  desc: [Aparición desde el centro de la caja; útil para gráficas e insignias.],
)[
```python
# show-code: true
# Visualization uses immutable ChartSpec batches.
from gaanim import Easing, Axis, BLUE, ChartSpec, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
spec = ChartSpec({"x": [0, 1, 2], "value": [18, 42, 31]}) \
  .mark("bar").encode(x="x", y="value") \
  .axes(x=Axis.category(["Q1", "Q2", "Q3"]), y=Axis.linear(0, 50))
chart = scene.viz.chart(spec)
scene.play([chart.layer("marks").animate.grow_from_center().duration(0.7).easing(Easing.spring(stiffness=90, damping=12))])
scene.play([chart.layer("marks").animate.shrink_to_center().duration(0.5)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.shrink_to_center",
  kind: "method",
  returns: (type: "Anim", desc: [Reducción hasta escala cero hacia el centro.]),
  none,
)

#api-entry(
  name: "Anim.grow_from_edge",
  kind: "method",
  params: ((name: "direction", type: "Direction", default: none, desc: [Lado de la caja que queda fijo; una diagonal fija una esquina.]),),
  returns: (type: "Anim", desc: [Crecimiento desde un borde.]),
  desc: [Usa la caja en su posición final: `Direction.DOWN` fija el punto medio del borde inferior, así una barra sube desde su base, y `Direction.custom(x, y)` fija el punto correspondiente de la caja. Termina en la posición y el tamaño declarados. Easing predeterminado: `Easing.SMOOTH`.],
)[
```python
# show-code: true
from gaanim import BLUE, CYAN, GOLD, Direction, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
bars = [scene.geometry.rect(1.2, h).fill(c).move_to(x, h / 2 - 2) for x, h, c in [(-3, 2.5, BLUE), (-1.4, 4, CYAN), (0.2, 3, BLUE)]]
badge = scene.geometry.circle(0.9).fill(GOLD).move_to(4, 1.5)
scene.play([bar.animate.grow_from_edge(Direction.DOWN).duration(0.8) for bar in bars])
scene.play([badge.animate.grow_from_point(2.5, 0).duration(0.6)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.wipe",
  kind: "method",
  signature: "wipe(direction=Direction.RIGHT) -> Anim",
  params: ((name: "direction", type: "Direction | None", default: "Direction.RIGHT", desc: [Sentido en que avanza el borde: `RIGHT` descubre primero el lado izquierdo. Una diagonal barre de esquina a esquina.]),),
  returns: (type: "Anim", desc: [El barrido, de oculto a completo.]),
  desc: [Revela el objeto detrás de un borde recto que lo cruza de un lado de su caja al otro. El objeto queda oculto hasta que el barrido se reproduce, y el borde sigue a su caja si después se mueve o cambia de tamaño. Recorta el objeto con una máscara oculta y sustituye el `clip` que tuviera. Para mover el borde con un valor propio, como el avance de una simulación, usa `Drawable.wipe(reveal)`. Una dirección sin longitud lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import ChartSpec, Direction, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
data = {"x": [c + 0.5 for c in range(12) for r in range(5)], "y": [r + 0.5 for c in range(12) for r in range(5)], "v": [(c * r) % 7 for c in range(12) for r in range(5)]}
heat = scene.viz.chart(ChartSpec(data).mark("heatmap").encode(x="x", y="y", color="v"), width=9, height=4)
scene.play([heat.layer("axes").animate.create()], duration=0.6)
scene.play([heat.layer("marks").animate.wipe(Direction.RIGHT)], duration=1.5)
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.grow_from_point",
  kind: "method",
  params: ((name: "x, y", type: "float", default: none, desc: [Punto de la escena que queda fijo.]),),
  returns: (type: "Anim", desc: [Crecimiento desde un punto.]),
  desc: [Como `grow_from_center`, pero con un punto fijo arbitrario, por ejemplo el origen de un globo. Coordenadas no finitas lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Anim.grow_arrow",
  kind: "method",
  returns: (type: "Anim", desc: [Crecimiento de una flecha desde la cola.]),
  desc: [La cola queda fija y la punta recorre el eje de la flecha, recto o curvo en `curved_arrow` y `curved_arrow_arc`. La cabeza aparece con sus proporciones durante la primera longitud de cabeza y luego conserva su tamaño mientras el cuerpo se alarga; el grosor no cambia nunca. Un `scene.geometry.connector` crece por su polilínea viva, pasando por cada punto `via`, mientras sus extremos siguen a sus referencias. Cualquier otro objeto, o una flecha deformada por una transformación, usa `create()`; en un trazo con `tip(...)` la punta viaja con el extremo que crece. Easing predeterminado: `Easing.SMOOTH`. En una selección de texto lanza `TypeError`.],
)[
```python
# show-code: true
from gaanim import Anchor, CYAN, GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
straight = scene.geometry.arrow(-5, 1, 0, 1, head_length=0.4, head_width=0.34, body_width=0.08).fill(CYAN).stroke(CYAN, 0.02)
curved = scene.geometry.curved_arrow(-5, -1.5, 0, -1.5, 1.2, head_length=0.4, head_width=0.34, body_width=0.08).fill(GOLD).stroke(GOLD, 0.02)
box = scene.geometry.rect(1.6, 1.0).no_fill().stroke(CYAN, 0.03).move_to(4.5, 2.2)
link = scene.geometry.connector((1.5, 0.6), box.anchor_point(Anchor.BOTTOM), via=[(4.5, 0.6)]).fill(GOLD)
scene.play([straight.animate.grow_arrow().duration(1.2), curved.animate.grow_arrow().duration(1.2), link.animate.grow_arrow().duration(1.2)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.spin_in_from_nothing",
  kind: "method",
  returns: (type: "Anim", desc: [Entrada girando desde escala cero.]),
  desc: [Una entrada juguetona para estrellas e iconos.],
)[
```python
# show-code: true
from gaanim import Easing, GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
star = scene.geometry.star(5, 0.69, 0.325).fill(GOLD).move_to(0, 0)
scene.play([star.animate.spin_in_from_nothing().duration(0.9).easing(Easing.spring(stiffness=90, damping=12))])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.show_passing_flash",
  kind: "method",
  params: ((name: "time_width", type: "float", default: "0.2", desc: [Longitud de la ventana visible, como fracción del camino, en `(0, 1]`.]),),
  returns: (type: "Anim", desc: [Una ventana que recorre el trazo.]),
  desc: [Como con `create()`, el objeto queda oculto antes del destello (salvo que una animación de trazo anterior lo muestre) y vuelve a ocultarse cuando la ventana sale por el final. Para un pulso sobre una línea visible, dibuja una segunda línea encima.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
pulse = scene.geometry.line(-5, 0, 5, 0).stroke(CYAN, 0.06)
scene.wait(0.5)                                                  # oculta
scene.play(pulse.animate.show_passing_flash(time_width=0.3).duration(1.0))
scene.wait(0.5)                                                  # oculta
```
]

Las animaciones de trazo de un mismo objeto (`create`, `write`, `trim`,
`show_passing_flash`) comparten el canal `effect`, así que no pueden solaparse
dentro de un `play`. El error indica las dos animaciones, sus tramos y el tipo
de objeto; encadénalas con `sequence` o combínalas en una sola. Dos tramos que
solo se tocan no se consideran solapados.

== Énfasis

#api-entry(
  name: "Anim.indicate",
  kind: "method",
  params: (
    (name: "color", type: "ColorLike | None", default: "None", desc: [Tinte de los rellenos y trazos sólidos; sin él, el `"accent"` del tema, o su `"foreground"` si el objeto ya tiene el color del acento.]),
    (name: "scale_factor", type: "float", default: "1.2", desc: [Cuánto crece. Debe ser positivo.]),
  ),
  returns: (type: "Anim", desc: [Un salto con resaltado.]),
  desc: [Crece desde su centro visual la primera mitad y vuelve la segunda, mientras se tiñe de `color` y recupera su color; el objeto termina en su estado.],
)[
```python
# show-code: true
from gaanim import BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
key = scene.geometry.circle(0.4).fill(BLUE).stroke(WHITE, 0.025).move_to(-0.625, 0)
wrong = scene.geometry.cross(0.35).stroke(WHITE, 0.04).move_to(0.75, 0)
scene.play([key.animate.indicate().duration(0.7)])
scene.play([wrong.animate.wiggle().duration(0.5)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.wiggle",
  kind: "method",
  params: (
    (name: "amplitude", type: "float", default: "0.1", desc: [Desplazamiento a cada lado, en unidades de escena. No negativo.]),
    (name: "count", type: "int", default: "3", desc: [Vaivenes a derecha e izquierda. Al menos 1.]),
  ),
  returns: (type: "Anim", desc: [Una sacudida breve.]),
  desc: [Sacude el objeto de lado a lado y lo deja donde estaba. Útil para señalar una respuesta incorrecta.],
  none,
)

#api-entry(
  name: "Anim.circumscribe",
  kind: "method",
  params: (
    (name: "color", type: "ColorLike | None", default: "None", desc: [Color del marco; sin él, el trazo del tema.]),
    (name: "width", type: "float | None", default: "None", desc: [Grosor del marco; necesita `color`.]),
    (name: "padding", type: "float | Padding | None", default: "None", desc: [Separación del marco a los límites; 0,12 por defecto.]),
    (name: "corner_radius", type: "float", default: "0.08", desc: [Radio de las esquinas.]),
  ),
  returns: (type: "Anim", desc: [Un contorno que rodea el objeto.]),
  desc: [Dibuja un marco vivo alrededor del objeto la primera mitad y lo borra desde su inicio la segunda: es `flash_around(time_width=1.0)`. Fuera de la animación el marco es invisible. El `Anim` se reproduce sobre el marco, no sobre el objeto.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>result = scene.text("$x = 4$")
scene.play(result.animate.circumscribe().duration(1.0))
```
]

#api-entry(
  name: "Anim.flash",
  kind: "method",
  params: (
    (name: "color", type: "ColorLike | None", default: "None", desc: [Color de los rayos; sin él, el trazo del tema.]),
    (name: "width", type: "float | None", default: "None", desc: [Grosor de los rayos; necesita `color`.]),
    (name: "lines", type: "int", default: "12", desc: [Número de rayos, de 1 a 64.]),
    (name: "length", type: "float", default: "0.3", desc: [Largo de cada rayo. Positivo.]),
    (name: "gap", type: "float", default: "0.15", desc: [Distancia entre el círculo que contiene los límites del objeto y el inicio de los rayos. No negativa.]),
  ),
  returns: (type: "Anim", desc: [Un destello de líneas alrededor del objeto.]),
  desc: [Los rayos son un objeto vivo nuevo, repartidos desde la derecha y que siguen al objeto si se mueve. Cada uno se dibuja hacia fuera y luego se va desde su extremo interior; fuera de la animación son invisibles. El `Anim` se reproduce sobre los rayos, no sobre el objeto.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>star = scene.geometry.star(5, 0.8, 0.4).fill(GOLD)
scene.play(star.animate.flash().duration(0.6))
```
]

#api-entry(
  name: "Anim.blink",
  kind: "method",
  signature: "blink(count=3) -> Anim",
  params: ((name: "count", type: "int", default: "3", desc: [Cuántas veces parpadea; menos de 1 lanza `ValueError`.]),),
  returns: (type: "Anim", desc: [Apaga y enciende el objeto `count` veces.]),
  desc: [Cada parpadeo es un fundido rápido a nada y de vuelta, y dura medio segundo: la duración por defecto es `0.5 * count`, y `duration` fija el ciclo completo. Al final el objeto vuelve a verse.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>caret = scene.geometry.rect(0.1, 0.7).fill(WHITE)
scene.play(caret.animate.blink(3))
```
]

#api-entry(
  name: "Anim.broadcast",
  kind: "method",
  signature: "broadcast(count=4, max_scale=3.0, lag=0.2) -> Anim",
  params: (
    (name: "count", type: "int", default: "4", desc: [Ondas, de 1 a 64.]),
    (name: "max_scale", type: "float", default: "3.0", desc: [Tamaño final de cada onda respecto al objeto; al menos 1.]),
    (name: "lag", type: "float", default: "0.2", desc: [Cuánto tarda cada onda en salir tras la anterior, como fracción de una onda.]),
  ),
  returns: (type: "Anim", desc: [Ondas concéntricas que salen del objeto.]),
  desc: [Cada onda es una copia del objeto, colocada donde está cuando empieza la animación, que crece hasta `max_scale` mientras se desvanece. `duration` cubre todas las ondas. El objeto no cambia y las copias son invisibles fuera de su onda. Valores fuera de rango lanzan `ValueError`.],
)[
```python
# output: preview.webp
# show-code: true
from gaanim import PINK, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
pin = scene.geometry.dot(0.2).fill(PINK)
scene.play([pin.animate.broadcast(count=4, max_scale=4.0, lag=0.25).duration(2.0)])
scene.render()
```
]

#api-entry(
  name: "Anim.flash_around",
  kind: "method",
  signature: "flash_around(*, color=None, width=None, padding=None, corner_radius=0.08, time_width=0.4) -> Anim",
  params: (
    (name: "color, width", type: "ColorLike | None, float | None", default: "None", desc: [Reestilizan el marco; un ancho necesita un color. Sin ellos usa el trazo del tema.]),
    (name: "padding", type: "Padding | None", default: "0.12", desc: [Separación entre el objeto y el marco.]),
    (name: "corner_radius", type: "float", default: "0.08", desc: [Radio de las esquinas.]),
    (name: "time_width", type: "float", default: "0.4", desc: [Longitud de la ventana brillante, como fracción del contorno, en `(0, 1]`.]),
  ),
  returns: (type: "Anim", desc: [Una ventana brillante que recorre un marco alrededor del objeto.]),
  desc: [El marco es un contorno vivo nuevo (como `Geometry.surrounding_rect`) que sigue los límites del objeto y es invisible fuera del destello. La animación devuelta se reproduce sobre el marco. Sirve también sobre un `TextSelection`: `texto["palabra"].animate.flash_around()`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>line = scene.text("Gaanim resalta lo importante")
scene.play(line["importante"].animate.flash_around(color=PINK, width=0.04).duration(1.2))
```
]

#api-entry(
  name: "Anim.flash_under",
  kind: "method",
  signature: "flash_under(*, color=None, width=None, gap=0.06, overhang=0.04, time_width=0.5) -> Anim",
  params: (
    (name: "color, width", type: "ColorLike | None, float | None", default: "None", desc: [Como en `flash_around`.]),
    (name: "gap", type: "float", default: "0.06", desc: [Distancia de la línea bajo el objeto.]),
    (name: "overhang", type: "float", default: "0.04", desc: [Cuánto sobresale la línea a cada lado.]),
    (name: "time_width", type: "float", default: "0.5", desc: [Longitud de la ventana brillante, en `(0, 1]`.]),
  ),
  returns: (type: "Anim", desc: [Una ventana brillante que recorre una línea bajo el objeto.]),
  desc: [La línea es un subrayado vivo nuevo, tan ancho como el objeto, invisible fuera del destello. Valores fuera de rango lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>line = scene.text("Gaanim resalta lo importante")
scene.play(line["resalta"].animate.flash_under(color=GOLD, width=0.05).duration(1.0))
```
]

#api-entry(
  name: "Fx.spotlight",
  kind: "method",
  signature: "scene.fx.spotlight(target, *, dim=0.7, padding=None, corner_radius=0.1) -> Anim",
  params: (
    (name: "target", type: "Drawable | TextSelection | Sequence", default: none, desc: [Lo que queda iluminado. Con una secuencia, cada objetivo tiene su hueco.]),
    (name: "dim", type: "float", default: "0.7", desc: [Opacidad máxima del velo negro, en `(0, 1]`.]),
    (name: "padding", type: "Padding | None", default: "0.2", desc: [Separación entre el objetivo y el borde del hueco.]),
    (name: "corner_radius", type: "float", default: "0.1", desc: [Radio de las esquinas del hueco.]),
  ),
  returns: (type: "Anim", desc: [Un velo con un hueco que se oscurece y vuelve.]),
  desc: [Un velo negro con un hueco vivo alrededor del objetivo (sigue al objetivo si se mueve) llega a `dim` a mitad de la animación y vuelve a nada. Una selección de texto tiene un hueco por cada línea que abarca, solo alrededor de sus glifos, que gira con un texto girado, como las bandas de `marker`; `duration` fija el ciclo entero y una curva como `Easing.SMOOTH` lo deja oscurecido al final. Con varios objetivos hay un hueco alrededor de cada uno, y los que se solapan se unen; para iluminar la caja conjunta, agrúpalos. La animación devuelta se reproduce sobre el velo. Una secuencia vacía, un `dim` fuera de rango o un objetivo de otra escena lanzan `ValueError`.],
)[
```python
# output: preview.webp
# show-code: true
from gaanim import BLUE, WHITE, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
title = scene.text("Un título", role="title").fill(WHITE).move_to(0, 2.4)
card = scene.geometry.rounded_rect(4, 2.2, 0.25).fill("#1e293b").stroke(BLUE, 0.03).move_to(0, -0.6)
scene.play([scene.fx.spotlight(card, dim=0.8).duration(2.0)])
scene.render()
```
]

#api-entry(
  name: "Drawable.animated_boundary",
  kind: "method",
  signature: "animated_boundary(colors, *, cycle_rate=0.5, width=0.04, padding=None, corner_radius=0.08) -> Drawable",
  params: (
    (name: "colors", type: "Sequence[ColorLike]", default: none, desc: [Al menos dos colores; el último se mezcla de nuevo con el primero.]),
    (name: "cycle_rate", type: "float", default: "0.5", desc: [Vueltas a la lista de colores por segundo, desde el cursor de la línea de tiempo.]),
    (name: "width", type: "float", default: "0.04", desc: [Ancho del trazo, en unidades de escena.]),
    (name: "padding", type: "Padding | None", default: "0.12", desc: [Separación entre el objeto y el marco.]),
    (name: "corner_radius", type: "float", default: "0.08", desc: [Radio de las esquinas.]),
  ),
  returns: (type: "Drawable", desc: [Un marco vivo con el trazo que cambia de color.]),
  desc: [El marco es un objeto nuevo, visible desde el principio, que sigue los límites del objeto; anímalo como cualquier otro (`fade_in`, `fade_out`) para que aparezca o desaparezca. El color es función pura del tiempo, así que los seeks y la exportación coinciden con la reproducción. Menos de dos colores, un `width` no positivo o un `cycle_rate` no finito lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>card = scene.geometry.rounded_rect(3, 1.6, 0.2).fill("#1e293b")
border = card.animated_boundary([BLUE, PURPLE, CYAN], cycle_rate=0.5)
scene.wait(2)
```
]

== Texto

Estas animaciones solo existen sobre un `Text` completo; en otro objeto lanzan
`TypeError`. Se evalúan de forma nativa a partir del tiempo del clip, así que
los seeks, las capturas y la exportación coinciden. El `Text` que escriben
queda oculto hasta que empiezan, así las filas de un `stagger` esperan sin
verse. Las selecciones, anotaciones y transiciones de fórmulas están en
#link("/referencia/text/")[Texto].

#api-entry(
  name: "Anim.typewriter",
  kind: "method",
  params: (
    (name: "cps", type: "float", default: "18.0", desc: [Pulsaciones por segundo; positivo.]),
    (name: "cursor", type: "str | None", default: "\"▍\"", desc: [Cadena dibujada tras el último grafema; `None` o `""` para ninguno. Los caracteres de bloque (de `▏` a `█`) son rectángulos exactos, independientes de la fuente.]),
    (name: "blink", type: "float", default: "2.0", desc: [Parpadeos por segundo del cursor en reposo; `0` lo deja fijo. Mientras escribe está fijo.]),
    (name: "jitter", type: "float", default: "0.2", desc: [Cada intervalo se multiplica por un factor en `[1 - jitter, 1 + jitter]`; debe estar en `[0, 1)`.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla del ritmo de pulsaciones.]),
    (name: "keep_cursor", type: "bool", default: "True", desc: [Mantiene el cursor al terminar; `False` lo quita.]),
  ),
  returns: (type: "Anim", desc: [Escritura tecla a tecla, con tiempo lineal.]),
  desc: [Vacía el `Text` y lo vuelve a escribir un grafema por pulsación, con el diseño final: los glifos aparecen en su sitio y nada se reacomoda. El cursor sigue al último grafema, también entre líneas. Sin duración explícita dura hasta la última pulsación (unos `grafemas / cps` segundos); `.duration(...)` reescala el ritmo. Valores inválidos lanzan `ValueError`.],
)[
```python
# show-code: true
from gaanim import CYAN, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
prompt = scene.text("gaanim render", role="code").fill(CYAN).move_to(-3, 0)
scene.play([prompt.animate.typewriter(cps=18, cursor="▍")])
scene.wait(0.4)
scene.play([prompt.animate.backspace(6)])
scene.play([prompt.animate.retype("gaanim export --from clímax")])
scene.wait(0.6)
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.backspace",
  kind: "method",
  params: (
    (name: "count", type: "int | None", default: "None", desc: [Grafemas que se borran desde el final, como máximo los visibles; `None` borra todos.]),
    (name: "cps", type: "float", default: "24.0", desc: [Borrados por segundo; positivo.]),
  ),
  returns: (type: "Anim", desc: [Borrado tecla a tecla.]),
  desc: [El cursor retrocede con cada borrado; un `Text` sin cursor recibe el parpadeante predeterminado. Dura `count / cps` por defecto.],
  none,
)

#api-entry(
  name: "Anim.retype",
  kind: "method",
  params: (
    (name: "text", type: "str", default: none, desc: [Texto plano nuevo, no vacío.]),
    (name: "cps, jitter, seed", type: "float, float, int", default: "18.0, 0.2, 0", desc: [Como en `typewriter`.]),
  ),
  returns: (type: "Anim", desc: [Borrado hasta el prefijo común y escritura del resto.]),
  desc: [Conserva el prefijo que comparte con el texto visible, borra lo demás y escribe el resto con el estilo y el origen del `Text`. Después el `Text` muestra `text`, pero su contenido declarado (tamaño de layout, selecciones `text[...]`) no cambia.],
  none,
)

#api-entry(
  name: "Anim.scramble",
  kind: "method",
  params: (
    (name: "charset", type: "str", default: "\"upper\"", desc: [`"upper"`, `"lower"`, `"digits"`, `"hex"`, `"symbols"` o una cadena literal como `"01"`.]),
    (name: "reveal_delay", type: "float", default: "0.3", desc: [Segundos que todas las posiciones cambian antes de que se asiente la primera.]),
    (name: "speed", type: "float", default: "20.0", desc: [Cambios de glifo por segundo; positivo.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla de la elección de glifos.]),
  ),
  returns: (type: "Anim", desc: [Revelado por decodificación, con tiempo lineal.]),
  desc: [Cada grafema muestra glifos aleatorios del juego de caracteres, centrados en su celda final, y después se asienta de izquierda a derecha. El ancho del texto final queda reservado, así que no salta. Dura `reveal_delay` más 0.05 s por grafema (al menos 0.6 s).],
)[
```python
# show-code: true
from gaanim import GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
label = scene.text("LAUNCH SEQUENCE", role="title").fill(GOLD).move_to(0, 0)
scene.play([label.animate.scramble(charset="upper", reveal_delay=0.3, speed=20)])
scene.wait(0.4)
scene.play([label.animate.scramble_to("LANZAMIENTO", charset="01")])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.scramble_to",
  kind: "method",
  params: (
    (name: "text", type: "str", default: none, desc: [Texto plano nuevo, no vacío.]),
    (name: "charset, reveal_delay, speed, seed", type: "", default: "", desc: [Como en `scramble`.]),
  ),
  returns: (type: "Anim", desc: [Decodificación hacia un texto nuevo.]),
  desc: [Los glifos actuales desaparecen al empezar y cada posición de `text` se decodifica en el diseño de `text`.],
  none,
)

#api-entry(
  name: "Anim.reveal",
  kind: "method",
  params: (
    (name: "style", type: "str | None", default: "None", desc: [`"slide_up"` por defecto. También `"slide_down"`, `"slide_left"`, `"slide_right"`, `"fade"`, `"scale"`, `"blur"`, `"pop"`, `"bounce"`, `"rotate"`, `"flip"`, `"drop"`, `"scatter"` y `"zoom"`.]),
    (name: "by", type: "\"grapheme\" | \"word\" | \"line\" | \"part\"", default: "\"line\"", desc: [Unidad que entra de una vez.]),
    (name: "mask", type: "bool", default: "True", desc: [Los estilos de deslizamiento salen de detrás de una máscara vectorial recortada a su fila.]),
    (name: "stagger", type: "float", default: "0.06", desc: [Segundos entre unidades.]),
    (name: "order", type: "str", default: "\"forward\"", desc: [`"forward"` sigue la lectura, `"reverse"` la invierte, `"center"` parte del centro y `"random"` mezcla las unidades.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla no negativa para el orden aleatorio y las direcciones de `"scatter"`.]),
  ),
  returns: (type: "Anim", desc: [Revelado unidad a unidad.]),
  desc: [Con `"slide_up"` cada unidad sube una altura de fila desde detrás de su máscara, así que también funciona en la exportación SVG. Sin máscara, los deslizamientos recorren menos y aparecen por opacidad. Los deslizamientos horizontales recorren el ancho de cada unidad. `.easing(...)` sustituye la curva de cada unidad y la duración cubre toda la cascada. Un estilo, unidad u orden desconocido o un desfase negativo o no finito lanza `ValueError`. Ver #link("/referencia/text/")[Texto] para la versión sobre selecciones.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("Una idea\npor línea", role="title")
scene.play(title.animate.reveal(by="line", style="slide_up", stagger=0.06))
scene.play(title.animate.conceal(by="line", style="slide_up"))
```
]

#api-entry(
  name: "Anim.conceal",
  kind: "method",
  signature: "conceal(style=\"slide_up\", *, by=\"line\", mask=True, stagger=0.06, order=\"forward\", seed=0) -> Anim",
  returns: (type: "Anim", desc: [Salida unidad a unidad.]),
  desc: [Admite los estilos, el orden y la semilla de `reveal`. Los deslizamientos mantienen la dirección del movimiento. Las unidades salen en orden de lectura salvo que elijas otro y quedan ocultas.],
  none,
)

#api-entry(
  name: "Anim.blur_in",
  kind: "method",
  signature: "blur_in(sigma=0.3, *, by=None, stagger=None) -> Anim",
  returns: (type: "Anim", desc: [Aparece y pasa del desenfoque gaussiano a la nitidez.]),
  desc: [`sigma` mide el desenfoque en unidades de escena. Un texto entra por grafema con 0.02 s de desfase por defecto. Admite las unidades de `reveal`. Una figura o grupo entra entero y pasarle `by` o `stagger` lanza `TypeError`. Un `sigma` o `stagger` negativo o no finito lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("Enfoque", role="title")
scene.play(title.animate.blur_in(sigma=0.3, by="grapheme", stagger=0.02))
scene.wait(0.5)
scene.play(title.animate.blur_out(by="word"))
```
]

#api-entry(
  name: "Anim.blur_out",
  kind: "method",
  signature: "blur_out(sigma=0.3, *, by=None, stagger=None) -> Anim",
  returns: (type: "Anim", desc: [Desenfoca el objeto mientras se desvanece.]),
  desc: [Acepta los mismos argumentos y aplica la misma validación que `blur_in`. La figura o cada unidad de texto termina invisible.],
  none,
)

#api-entry(
  name: "Anim.tracking",
  kind: "method",
  params: ((name: "value", type: "float", default: none, desc: [Espacio extra entre glifos vecinos, en unidades de escena; `0` restaura el original.]),),
  returns: (type: "Anim", desc: [Cambio animado del espaciado.]),
  desc: [Los glifos se desplazan por la línea base sin rehacer el diseño, anclados según la alineación del texto. Easing predeterminado: suave. Se combina con animaciones que no mueven glifos, como `blur_in`; `scene.play` rechaza dos animaciones simultáneas que escriben el mismo canal de glifos.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
title = scene.text("ESPACIO", role="title")
title.tracking(0.4)
scene.play(title.animate.tracking(0.0).duration(1.2))
```
]

#api-entry(
  name: "Anim.path_offset",
  kind: "method",
  params: ((name: "value", type: "float", default: none, desc: [Desplazamiento a lo largo de la trayectoria, como fracción de su longitud.]),),
  returns: (type: "Anim", desc: [Recorrido animado del texto por su trayectoria.]),
  desc: [Mueve un texto creado con #link("/referencia/text/#texto-trayectoria")[`scene.text.on_path`] por su trayectoria. En una trayectoria cerrada `1.0` es una vuelta completa. Cada fotograma se calcula a partir del desplazamiento, así que un seek muestra lo mismo que la reproducción. Easing predeterminado: suave; usa `Easing.LINEAR` para un giro constante. Un texto que no sea de `on_path` o un valor no finito lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
ring = scene.text.on_path("GAANIM · MOTION · ", scene.geometry.circle(2.0), reverse=True)
scene.play([ring.animate.path_offset(1.0).duration(4).easing(Easing.LINEAR)])
```
]

== Transformaciones

#api-entry(
  name: "Anim.transform_to",
  kind: "method",
  params: ((name: "target", type: "Drawable", default: none, desc: [Objeto de la misma escena cuya forma se adopta.]),),
  returns: (type: "Anim", desc: [Transformación en el sitio.]),
  desc: [Transforma la geometría del objeto hasta la del destino. Respeta los tiempos compuestos y un relleno ausente no se inventa. Cada contorno se empareja con el sentido de recorrido y el punto de inicio que menos mueven sus puntos, así que una forma y su espejo no colapsan a mitad del morph. Un relleno o trazo con degradado se interpola hacia el del destino (posición y paradas); dos degradados de tipos distintos pasan por un color liso a mitad. De un `Text` a otro `Text` es una transición estructural: las partes con el mismo nombre viajan a su sitio, cada glifo conserva su color (también los de `part()`) y al terminar se muestra el destino; entre textos de Layouts distintos es un morph de forma única (ver #link("/referencia/text/")[Texto]). Entre grupos o SVG importados (también una parte `<g>` de un SVG) el morph es pieza a pieza y en el sitio: las partes con el mismo nombre o `id` de SVG se emparejan, a cualquier profundidad, y las demás hojas se emparejan por forma dentro de su pareja; las hojas sobrantes del objeto se desvanecen y las del destino aparecen donde está el destino. El objeto conserva su identidad, así que sus `part()` siguen valiendo después. También conserva su propia opacidad: el destino es solo una plantilla, oculta durante y después del morph, así que un destino declarado con `.opacity(0)` no lo deja invisible. Para cambiarla mientras se transforma, reproduce un `animate.opacity` del mismo objeto en el mismo `play`. Entre dos mallas 3D (primitivas de `scene.geometry`, `mesh`, `extrude` y `revolve`) la malla del objeto se transforma en la del destino mientras el objeto se desplaza, gira y crece hasta donde está el destino, y su material y sus colores pasan a los del destino. Las dos mallas se muestrean en una misma rejilla de 129 × 97 puntos: por sus coordenadas de textura cuando cubren la malla una sola vez (esfera, toro, plano, perfil de `revolve`) y, si no, con rayos desde el centro de su caja (cubo, cilindro con tapas, texto extruido). Los puntos se emparejan como menos se mueven, así que los polos de una esfera se abren en el agujero de un toro. Antes y después del morph cada malla se dibuja tal cual; una malla abierta con material, como un plano, oculta las caras que dan la espalda a la cámara mientras se curva, igual que quieta. Una malla 3D solo se transforma en otra malla 3D con la misma iluminación (las dos con material o ninguna); lo demás lanza `ValueError`. Ver #link("/guias/camara-y-3d/#transformar-una-malla-en-otra")[Cámara y 3D].],
)[
```python
# show-code: true
from gaanim import Easing, BLUE, GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
circle = scene.geometry.circle(0.525).fill(BLUE).move_to(-1.125, 0)
target = scene.geometry.rect(1.125, 0.75).fill(GOLD).move_to(1, 0)
scene.play([circle.animate.create().duration(0.6)])
scene.play([circle.animate.transform_to(target).duration(1.0).easing(Easing.spring(stiffness=90, damping=12))])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.fade_transform_to",
  kind: "method",
  params: ((name: "target", type: "Drawable", default: none, desc: [Objeto de la misma escena.]),),
  returns: (type: "Anim", desc: [Fundido cruzado hacia el destino.]),
  none,
)

#api-entry(
  name: "Anim.replacement_transform_to",
  kind: "method",
  params: ((name: "target", type: "Drawable", default: none, desc: [Objeto de la misma escena.]),),
  returns: (type: "Anim", desc: [Transformación que termina sustituyendo el origen por el destino.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>square = scene.geometry.square(1.5).fill(BLUE)
>>>circle = scene.geometry.circle(0.8).fill(GOLD).move_to(3, 0)
scene.play(square.animate.replacement_transform_to(circle))
```
]

#api-entry(
  name: "Geometry.transform_matching_shapes",
  kind: "method",
  params: (
    (name: "source", type: "Drawable", default: none, desc: [Objeto o grupo de origen.]),
    (name: "target", type: "Drawable", default: none, desc: [Objeto o grupo de destino.]),
    (name: "duration", type: "float", default: "1.0", desc: [Segundos; finito y positivo.]),
  ),
  returns: (type: "None", desc: [Reproduce la transformación en el cursor y lo avanza `duration` segundos.]),
  desc: [Empareja las piezas de origen y destino por forma, posición y color, transforma las parejas y funde el resto. Se reproduce como un `scene.play`: lo siguiente empieza cuando termina. El destino está oculto hasta entonces; al final se muestra y el origen se oculta, así que las animaciones siguientes del destino mueven lo que se ve.],
)[
```python
from gaanim import GOLD, WHITE, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
e1 = scene.text("$E = m c$").fill(WHITE).scale_to(1.3)
e2 = scene.text("$p = m v$").fill(GOLD).scale_to(1.3)
scene.play(e1.animate.write())
scene.geometry.transform_matching_shapes(e1, e2, duration=1.2)
scene.render()
```
]

#api-entry(
  name: "Geometry.transform_matching",
  kind: "method",
  params: (
    (name: "source, target", type: "Drawable", default: none, desc: [Objetos de origen y destino.]),
    (name: "mode", type: "str", default: "\"shapes\"", desc: [`"shapes"` empareja por geometría; `"tex"` (o `"text"`) empareja los glifos de dos textos o ecuaciones por carácter, en orden de lectura, y vuelve a la geometría si alguno no tiene glifos.]),
    (name: "duration", type: "float", default: "1.0", desc: [Segundos; finito y positivo.]),
  ),
  returns: (type: "None", desc: [Reproduce la transformación en el cursor y lo avanza `duration` segundos.]),
  desc: [Versión general de `transform_matching_shapes`: al final se muestra el destino y se oculta el origen. Otro `mode` lanza `ValueError`. Para textos estructurados es preferible `animate.transform_to`, que es un `Anim` normal.],
  none,
)

#api-entry(
  name: "magic_move",
  kind: "function",
  signature: "magic_move(before: Drawable, after: Drawable, *, key: str | Callable[[Drawable], object] = \"name\", unmatched: str = \"fade\", duration: float | None = None) -> Anim",
  params: (
    (name: "before, after", type: "Drawable", default: none, desc: [Estados de origen y destino, normalmente grupos de la misma escena.]),
    (name: "key", type: "str | Callable[[Drawable], object]", default: "\"name\"", desc: [`"name"` usa los nombres de `Drawable.named` (una parte SVG sin nombre responde a su `id`); `"id"` usa solo los `id` SVG; una función recibe cada candidato y devuelve su clave, o `None` para buscar dentro de él.]),
    (name: "unmatched", type: "str", default: "\"fade\"", desc: [`"fade"` funde a la vez los miembros sin pareja; `"cut"` los quita al empezar y muestra los nuevos al terminar.]),
    (name: "duration", type: "float", default: "1.0", desc: [Segundos; finito y positivo.]),
  ),
  returns: (type: "Anim", desc: [Magic move listo para `scene.play`.]),
  desc: [Los miembros de `before` y `after` con la misma clave interpolan posición, tamaño, color y forma; una pareja de grupos transforma también sus piezas, como `transform_matching`. Los candidatos se buscan en profundidad y un miembro con clave se mueve entero. Las claves se leen al llamar a `magic_move` y las repetidas se emparejan en orden de declaración. `after` queda oculto hasta el movimiento y lo sustituye al final, así que las animaciones siguientes continúan desde él. Sin `duration` dura un segundo, o la `duration` que reciba `scene.play`. Objetos de escenas distintas, el mismo objeto dos veces, una duración no positiva o un `key`/`unmatched` desconocido lanzan `ValueError`; una excepción de la función clave se propaga.],
)[
```python
# show-code: true
from gaanim import BLUE, GOLD, GREEN, RED, Scene, magic_move
scene = Scene(frame=(16, 9), background="#0f172a")
def board(rows):
    bars = [
        scene.geometry.rect(score, 0.6).fill(color).move_to(score / 2 - 4, 1.5 - rank).named(name)
        for rank, (name, score, color) in enumerate(rows)
    ]
    return scene.geometry.group(bars)
before = board([("ana", 5, BLUE), ("bo", 4, GOLD), ("cy", 3, RED)])
after = board([("bo", 6, GOLD), ("ana", 4.5, BLUE), ("dee", 2, GREEN)])
scene.wait(0.3)
scene.play([magic_move(before, after, key="name", unmatched="fade").duration(0.8)])
scene.wait(0.3)
# output: preview.webp
scene.render()
```
]

== Animaciones personalizadas <personalizadas>

#api-entry(
  name: "Anim.custom",
  kind: "method",
  params: (
    (name: "callback", type: "Callable[[float], CustomAnimationValues]", default: none, desc: [Recibe el progreso ya con easing y devuelve un diccionario con exactamente los canales declarados.]),
    (name: "channels", type: "Sequence[AnimationChannel]", default: none, desc: [Canales que escribe: `"position"`, `"rotation"`, `"scale"`, `"opacity"`, `"fill"`, `"stroke"`, `"stroke_width"`.]),
  ),
  returns: (type: "Anim", desc: [Una animación normal: admite duración, retraso, easing y composición.]),
  desc: [Los valores son absolutos: `position` es una pareja o terna local en unidades de escena, `rotation` un ángulo Z en radianes, `scale` un factor o una terna, `opacity` un número entre 0 y 1, `fill` y `stroke` pinturas y `stroke_width` un ancho no negativo. La función se evalúa en el instante exacto al reproducir, buscar o exportar; debe ser síncrona y pura, sin modificar la escena. El progreso puede salir de `[0, 1]` con algunos easings. No mezcles `custom` y setters en un mismo `Anim`: usa `parallel`. Si falla durante la reproducción, los canales vuelven a su valor inicial y aparece un diagnóstico; la exportación falla. Los tipos `AnimationChannel` y `CustomAnimationValues` se importan desde `gaanim`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dot = scene.geometry.dot(0.1)
motion = dot.animate.custom(
    lambda alpha: {
        "position": (3 * alpha, alpha * alpha),
        "opacity": 1 - 0.5 * alpha,
    },
    channels=("position", "opacity"),
).duration(2).easing(Easing.SMOOTH)
scene.play(parallel(motion, dot.animate.fill(BLUE).duration(2)))
```
]

== Keyframes y física ligera <keyframes>

#api-entry(
  name: "Anim.keyframes",
  kind: "method",
  params: (
    (name: "times", type: "Sequence[float]", default: none, desc: [Instantes de las paradas como fracciones de la animación: empiezan en `0`, terminan en `1` y crecen.]),
    (name: "position / rotation / scale / opacity / fill / stroke", type: "Sequence", default: "None", desc: [Un valor por instante. `None` conserva el valor que tiene el objeto al empezar. `position` es `(x, y)` o `(x, y, z)` y fija el origen del objeto, no su centro visual como `move_to`: coinciden en una forma creada en el origen, pero no en un SVG o un texto dibujado en otro sitio. `rotation` es un ángulo absoluto en radianes, `scale` un factor o `(sx, sy[, sz])`, `opacity` entre 0 y 1, `fill` y `stroke` pinturas.]),
    (name: "offset", type: "Sequence[tuple | None]", default: "None", desc: [Desplazamientos desde donde está el objeto al empezar, en lugar de posiciones: `offset=[None, (3, 0), None]` va 3 unidades a la derecha y vuelve, esté donde esté su dibujo. `None` equivale a `(0, 0)`. No se combina con `position`.]),
    (name: "values", type: "Sequence[float | None]", default: "None", desc: [En `Parameter.animate`, los valores del parámetro en lugar de canales.]),
    (name: "easing", type: "Easing | Sequence[Easing]", default: "None", desc: [Un easing para todos los tramos o uno por tramo; lineal si se omite.]),
    (name: "spatial", type: "\"linear\" | \"catmull_rom\"", default: "\"linear\"", desc: [Con `"catmull_rom"` la posición recorre una curva suave que pasa por las paradas, como los keyframes espaciales de After Effects.]),
  ),
  returns: (type: "Anim", desc: [Un solo clip con todas las paradas.]),
  desc: [Describe un movimiento de varios tiempos sin encadenar `sequence` del mismo objeto, como los `keyframes` de GSAP o `interpolate` de Remotion. El easing propio del clip queda lineal para que cada parada caiga en su instante: `Scene.play(easing=)` no lo cambia y `.easing()` remapea el clip entero. Dura 1 s o lo que indique `.duration()`, y admite `repeat` y `loop`. Longitudes distintas, instantes que no van de 0 a 1 o valores inválidos lanzan `ValueError`; no se combina con otros destinos en el mismo `Anim` ni con `settle`.],
)[
```python
# show-code: true
from gaanim import CORAL, GOLD, Easing, EasingCurve, Scene
scene = Scene(frame=(16, 9))
ball = scene.geometry.circle(0.45).fill(GOLD).move_to(-5.5, -1.5)
level = scene.viz.parameter(0.4)
dot = scene.geometry.circle(0.5).fill(CORAL).move_to(4.5, 2.0)
dot.scale_to(level)
scene.play([
    ball.animate.keyframes(
        times=[0.0, 0.35, 0.7, 1.0],
        position=[None, (-2.0, 1.5), (1.0, -1.5), (5.0, -1.5)],
        scale=[1.0, 1.0, (1.35, 0.7), 1.0],
        easing=[Easing.ease_out(EasingCurve.QUADRATIC), Easing.ease_in(EasingCurve.QUADRATIC), Easing.SMOOTH],
        spatial="catmull_rom",
    ).duration(1.6),
    level.animate.keyframes(times=[0, 0.3, 1], values=[None, 1.6, 0.8], easing=Easing.SMOOTH).duration(1.6),
])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.throw",
  kind: "method",
  params: (
    (name: "velocity", type: "float | tuple[float, float]", default: none, desc: [`(vx, vy)` en unidades por segundo; un número lanza en horizontal.]),
    (name: "gravity", type: "float", default: "9.8", desc: [Aceleración hacia abajo en unidades por segundo al cuadrado; positiva.]),
    (name: "floor", type: "float | None", default: "None", desc: [Altura en la que rebota el punto más bajo del objeto, medido al llamar a `throw`. Sin suelo vuela hasta volver a su altura inicial, lo que pide una velocidad hacia arriba.]),
    (name: "restitution", type: "float", default: "0.55", desc: [Fracción de la velocidad que conserva cada rebote, en `[0, 1)`.]),
  ),
  returns: (type: "Anim", desc: [El lanzamiento desde donde esté el objeto.]),
  desc: [Balística por tramos analíticos, como `Physics2D` de GSAP: un arco, rebotes cada vez más bajos y reposo cuando un rebote subiría menos de una milésima de unidad. Es una función pura del tiempo, así que cualquier seek es exacto. Si no se indica, la duración es la del lanzamiento y `Scene.play(duration=)` no la cambia; `.duration()` reproduce el mismo arco más rápido o más lento. Un segundo `throw` sigue desde donde reposó el primero. La física de cuerpos rígidos con colisiones queda fuera: hornéala con `add_updater_fn(fixed_dt=...)`. Valores inválidos, empezar bajo el suelo o lanzar hacia abajo sin suelo lanzan `ValueError`.],
)[
```python
# show-code: true
from gaanim import GOLD, TEAL, WHITE, Scene
scene = Scene(frame=(16, 9))
scene.geometry.line(-7.5, -3.0, 7.5, -3.0).stroke(WHITE, 0.03)
ball = scene.geometry.circle(0.35).fill(GOLD).move_to(-6.5, -1.0)
coin = scene.geometry.circle(0.3).fill(TEAL).move_to(0.0, 1.0)
scene.play([
    ball.animate.throw(velocity=(3.0, 4.0), floor=-3.0, restitution=0.6),
    coin.animate.inertia(velocity=7.0, friction=2.5, snap=[0.0, 2.0, 4.0, 6.0]),
])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.inertia",
  kind: "method",
  params: (
    (name: "velocity", type: "float | tuple[float, float]", default: none, desc: [`(vx, vy)` en unidades por segundo; un número desliza en horizontal.]),
    (name: "friction", type: "float", default: "3.0", desc: [Frenado por segundo, positivo: la velocidad cae a `1/e` cada `1 / friction` segundos.]),
    (name: "snap", type: "Sequence[float | tuple[float, float]] | None", default: "None", desc: [Puntos de reposo: un número fija solo `x` y `(x, y)` un punto entero.]),
  ),
  returns: (type: "Anim", desc: [El deslizamiento desde donde esté el objeto.]),
  desc: [Deceleración exponencial, como `Inertia` de GSAP: el objeto reposaría a `velocity / friction` de donde empieza y termina, en cambio, en el punto de `snap` más cercano a ese reposo, aunque quede detrás. Si no se indica, dura `ln(1000) / friction` segundos, lo que tarda en recorrer el 99,9 %. Valores inválidos lanzan `ValueError`.],
  none,
)

== Efectos y trazos <efectos>

Estos destinos interpolan los efectos estáticos del mismo nombre de
#link("/referencia/drawable/")[Drawable] y se combinan con otros destinos de
propiedad.

#api-entry(
  name: "Anim.glow",
  kind: "method",
  params: (
    (name: "color", type: "Color | None", default: "None", desc: [Color del resplandor; `None` lo desvanece.]),
    (name: "radius", type: "float", default: "0.16", desc: [Radio en unidades de escena.]),
    (name: "intensity", type: "float", default: "1.0", desc: [Intensidad.]),
  ),
  returns: (type: "Anim", desc: [Resplandor animado.]),
  desc: [Un objeto sin resplandor lo hace crecer desde intensidad cero. Valores inválidos lanzan `ValueError`; en una selección de texto, `TypeError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>orb = scene.geometry.circle(0.5).fill(CYAN)
scene.play(orb.animate.glow(CYAN, radius=0.5, intensity=2.0).repeat(3, yoyo=True))
```
]

#api-entry(
  name: "Anim.blur",
  kind: "method",
  params: ((name: "sigma", type: "float", default: "0.04", desc: [Desenfoque final; `0` termina nítido.]),),
  returns: (type: "Anim", desc: [Desenfoque animado.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>hero = scene.text("Hola", role="title")
hero.blur(0.3)
scene.play(hero.animate.blur(0.0).duration(0.6))   # entrada desde el desenfoque
```
]

#api-entry(
  name: "Anim.shadow",
  kind: "method",
  params: (
    (name: "color", type: "Color | None", default: "None", desc: [Color de la sombra; `None` la desvanece. Su alfa escala la opacidad de forma continua.]),
    (name: "x, y", type: "float", default: "0.08, -0.08", desc: [Desplazamiento de la sombra.]),
    (name: "blur", type: "float", default: "0.06", desc: [Desenfoque de la sombra.]),
  ),
  returns: (type: "Anim", desc: [Sombra animada.]),
  desc: [Una sombra nueva crece desde debajo del objeto.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>card = scene.geometry.rounded_rect(3, 2, 0.2).fill(WHITE)
card.shadow(BLACK, 0, -0.05, 0.05)
scene.play(card.animate.shadow(BLACK, 0, -0.25, 0.4).scale_to(1.04))   # levantar
```
]

#api-entry(
  name: "Anim.trim",
  kind: "method",
  params: (
    (name: "start, end", type: "float | None", default: "None", desc: [Ventana visible del trazo, en fracciones de longitud de arco en `[0, 1]`; en una línea 3D, fracciones de sus segmentos.]),
    (name: "offset", type: "float | None", default: "None", desc: [Desplaza la ventana y da la vuelta al final del camino.]),
  ),
  returns: (type: "Anim", desc: [Recorte animado del trazo.]),
  desc: [Los valores omitidos conservan el actual. Animar `offset` hace viajar un segmento. El recorte también se mantiene en trazos que se regeneran en cada fotograma, como conectores, líneas entre extremos y curvas reactivas. Una línea 3D (`polyline_3d`) se recorta por segmentos: con muestras a intervalos iguales de tiempo y `Easing.LINEAR`, su extremo avanza al ritmo de las muestras. Ver #link("/referencia/drawable/#api-drawable-trim")[`Drawable.trim`].],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>logo = scene.geometry.star(5, 1, 0.5).no_fill().stroke(WHITE, 0.04).move_to(-4, 0)
>>>ring = scene.geometry.circle(1).no_fill().stroke(WHITE, 0.04)
>>>orbit = scene.geometry.circle(1.5).no_fill().stroke(CYAN, 0.04).move_to(4, 0)
logo.trim(end=0.0)
scene.play(logo.animate.trim(end=1.0).duration(1.2))             # dibujar
ring.trim(start=0.5, end=0.5)
scene.play(ring.animate.trim(start=0.0, end=1.0))                # desde el centro
orbit.trim(start=0.0, end=0.15)
scene.play(orbit.animate.trim(offset=1.0).duration(2))           # segmento viajero
```
]

#api-entry(
  name: "Anim.dash_offset",
  kind: "method",
  params: (
    (name: "offset", type: "float", default: none, desc: [Desplazamiento del patrón de guiones, en unidades de escena.]),
  ),
  returns: (type: "Anim", desc: [Desplazamiento animado de los guiones.]),
  desc: [Anima el `dash_offset` de todos los trazos del objeto, incluidos los de un grupo o un texto. El trazo necesita guiones (`StrokeStyle(dashes=...)`). Un valor mayor lleva el patrón hacia el inicio del camino, así que animarlo hace marchar los guiones. La siguiente animación parte del valor final. Para un flujo sin fin usa `Updater.dash_flow`. Un valor no finito lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import CYAN, Scene, StrokeStyle
scene = Scene(frame=(16, 9), background="#0f172a")
border = scene.geometry.rounded_rect(8, 4, 0.3).no_fill().stroke_style(StrokeStyle(CYAN, 0.06, dashes=[0.3, 0.2]))
scene.play([border.animate.dash_offset(2.0).duration(2)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.count",
  kind: "method",
  params: (
    (name: "count", type: "float", default: none, desc: [Copias visibles al terminar, de 0 al número de copias del grupo.]),
  ),
  returns: (type: "Anim", desc: [Recuento animado de las copias.]),
  desc: [Anima cuántas copias de un grupo creado con `Geometry.repeat` o `Geometry.duplicate` se ven. Las copias aparecen en orden desde la primera: la copia `i` se ve cuando el recuento supera `i` y la parte fraccionaria funde la siguiente, así que `count(24)` desde 0 construye el patrón copia a copia. La opacidad de cada copia se conserva. El máximo es el número de copias con que se creó el grupo; para hacer crecer un patrón, créalo con todas y baja antes su recuento con `Drawable.count`. Un valor fuera de rango, o un objeto que no sea uno de esos grupos, lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import GOLD, Easing, Scene
scene = Scene(frame=(16, 9), background="#0d1322")
leaf = scene.geometry.ellipse(0.12, 0.34).fill(GOLD).move_to(0, 2.4)
spiral = scene.geometry.repeat(leaf, 36, rotate=0.5, scale=0.95, about=(0, 0)).count(0)
scene.play([spiral.animate.count(36).duration(2.0).easing(Easing.LINEAR)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.points",
  kind: "method",
  params: (
    (name: "points", type: "Sequence[tuple[float, float]]", default: none, desc: [Posición final de cada vértice, en las coordenadas en que se declaró la figura.]),
    (name: "path", type: "Literal[\"linear\", \"rigid\"]", default: "\"linear\"", desc: [Camino de los vértices: cada uno en línea recta, o la figura entera girando, escalando por igual y desplazándose.]),
    (name: "about", type: "Optional[tuple[float, float]]", default: "None", desc: [Con `path="rigid"`, el punto que viaja en línea recta mientras la figura gira a su alrededor, como `about_point`. Por defecto, el centro de los vértices.]),
  ),
  returns: (type: "Anim", desc: [Morph vértice a vértice.]),
  desc: [Para fijar los vértices sin animar, usa `Drawable.points`. Lleva cada vértice de un polígono o una polilínea a su nueva posición: el vértice `i` va a `points[i]`. A diferencia de `transform_to` no remuestrea el contorno, así que las figuras de píxel o técnicas conservan sus esquinas. Un `move_to` o `shift` posterior se sigue aplicando encima. Con `path="linear"` cada vértice va en línea recta y cada fotograma es la mezcla exacta de los dos contornos. Con `path="rigid"` el contorno gira, escala por igual y se desplaza de una pieza, con el giro, la escala y el desplazamiento que mejor llevan los vértices viejos sobre los nuevos; lo que sobra va en línea recta. Así un destino que es la misma figura girada (hasta media vuelta, que va en sentido antihorario), escalada y trasladada conserva su forma todo el camino en vez de encogerse a mitad. Con otro número de puntos, la figura con menos vértices repite algunos, repartidos por igual (el vértice `i` de la lista más larga se empareja con el `i * corta // larga` de la otra): un triángulo se abre en un cuadrado desde sus esquinas y termina con cuatro vértices. Una lista vacía o con valores no finitos, una figura que no sea polígono o polilínea (o que lo sea con coordenadas reactivas), un `path` desconocido o `about` sin `path="rigid"` lanzan `ValueError`. Se combina con `fill`, `move_to` y los demás destinos de propiedades en un mismo `Anim`, y `echo` repite el morph en sus copias.],
)[
```python
# show-code: true
from gaanim import Easing, Scene
# El símbolo de Gaanim: un fotograma de píxeles que avanza y deja los anteriores con echo.
FRAMES = ((8,) * 8, (6,) + (8,) * 6 + (6,), (4, 6, 8, 8, 8, 8, 6, 4))
COLORS = ("#3F37A8", "#7C6CFF", "#FFC933")

def outline(widths, cx, pixel=0.5):
    top, right, left = len(widths) * pixel / 2, [], []
    for row, width in enumerate(widths):
        y0, y1, half = top - row * pixel, top - (row + 1) * pixel, width * pixel / 2
        right += [(cx + half, y0), (cx + half, y1)]
        left += [(cx - half, y0), (cx - half, y1)]
    return right + left[::-1]

scene = Scene(frame=(16, 9), background="#1A1A1A")
symbol = scene.geometry.polygon(outline(FRAMES[0], -1)).fill(COLORS[0]).echo(2, delay=0.6, decay=1.0)
for index in (1, 2):
    scene.play([symbol.animate.points(outline(FRAMES[index], index - 1)).fill(COLORS[index]).duration(0.6).easing(Easing.LINEAR)])
scene.wait(1.0)
# output: preview.webp
scene.render()
```
]

== Tiempo

#api-entry(
  name: "Anim.duration",
  kind: "method",
  params: ((name: "seconds", type: "float", default: none, desc: [Duración finita y no negativa.]),),
  returns: (type: "Anim", desc: [El `Anim` configurado.]),
  desc: [`duration(0)` es un corte: el destino se aplica de golpe en ese punto de la composición. Sirve para cambiar un valor a mitad de un `sequence` o de un `play` con `delay`, sin partir el bloque: `sequence(a.animate.shift_by(2, 0), a.animate.opacity(0.3).duration(0), a.animate.shift_by(-2, 0))`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>circle = scene.geometry.circle(0.5).move_to(-4, 0)
scene.play(circle.animate.shift_by(3, 0).duration(1.0).delay(0.3).easing(Easing.LINEAR))
```
]

#api-entry(
  name: "Anim.delay",
  kind: "method",
  params: ((name: "seconds", type: "float", default: none, desc: [Espera antes de empezar; finita y no negativa.]),),
  returns: (type: "Anim", desc: [El `Anim` configurado.]),
  none,
)

#api-entry(
  name: "Anim.easing",
  kind: "method",
  params: ((name: "easing", type: "Easing", default: none, desc: [Preset o resultado de una fábrica de `Easing`.]),),
  returns: (type: "Anim", desc: [El `Anim` configurado.]),
  desc: [No se aceptan nombres en texto: usa siempre un `Easing`. Ver #link(<easing>)[Easing].],
)[
```python
# show-code: true
from gaanim import Easing, BLUE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
dot = scene.geometry.dot(0.125).fill(BLUE).move_to(-1.375, 0)
scene.play([dot.animate.shift_by(2.75, 0).duration(0.9).easing(Easing.spring(stiffness=90, damping=12))])
scene.play([dot.animate.shift_by(-2.75, 0).duration(0.9).easing(Easing.SMOOTH)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.lag_ratio",
  kind: "method",
  params: ((name: "value", type: "float", default: none, desc: [Solapamiento entre subtrazos, en `[0, 1]`: `0` los anima a la vez y `1` uno detrás de otro.]),),
  returns: (type: "Anim", desc: [El `Anim` configurado.]),
  desc: [Escalona los subcaminos o miembros dentro de un mismo objeto, por ejemplo los de un grupo.],
)[
```python
# show-code: true
from gaanim import BLUE, WHITE, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
g = scene.geometry.group([scene.geometry.circle(0.225).fill(BLUE).move_to(-0.625,0), scene.geometry.circle(0.225).fill(BLUE).move_to(0,0), scene.geometry.circle(0.225).fill(BLUE).move_to(0.625,0)])
scene.play([g.animate.create().duration(1.0).lag_ratio(0.25)])
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Anim.repeat",
  kind: "method",
  params: (
    (name: "count", type: "int", default: none, desc: [Número de ciclos, entre 1 y 10000.]),
    (name: "yoyo", type: "bool", default: "False", desc: [Alterna el sentido de cada ciclo.]),
    (name: "delay", type: "float", default: "0.0", desc: [Segundos entre ciclos; no negativo.]),
  ),
  returns: (type: "Anim", desc: [El `Anim` repetido.]),
  desc: [`duration` y `easing` describen un ciclo. Con `yoyo=True` un número par de ciclos termina donde empezó y las animaciones siguientes continúan desde ahí. La duración total es `count * duration + (count - 1) * delay`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>import math
>>>spinner = scene.geometry.square(0.8).move_to(-4, 0)
>>>badge = scene.geometry.circle(0.4).move_to(-1.5, 0)
scene.play(spinner.animate.rotate_by(math.tau).duration(1.2).repeat(3))
scene.play(badge.animate.scale_to(1.08).duration(0.4).repeat(4, yoyo=True, delay=0.1))
```
]

#api-entry(
  name: "Anim.loop",
  kind: "method",
  params: (
    (name: "mode", type: "\"cycle\" | \"pingpong\" | \"offset\"", default: "\"cycle\"", desc: [`"cycle"` reinicia cada ciclo, `"pingpong"` alterna el sentido y `"offset"` continúa desde donde terminó el anterior, así `rotate_by` o `shift_by` se acumulan.]),
    (name: "until", type: "float", default: none, desc: [Segundos disponibles; caben tantos ciclos completos como sea posible, al menos uno.]),
    (name: "delay", type: "float", default: "0.0", desc: [Segundos entre ciclos.]),
  ),
  returns: (type: "Anim", desc: [El `Anim` repetido.]),
  desc: [El bucle es finito, así que los seeks y la exportación son exactos.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>arrow = scene.geometry.arrow(0.5, 0, 2, 0)
scene.play(arrow.animate.shift_by(0.3, 0).duration(0.5).loop("pingpong", until=4.0))
```
]

#api-entry(
  name: "Anim.settle",
  kind: "method",
  params: (
    (name: "overshoot", type: "float", default: "0.12", desc: [Segundos de rebote por unidad de velocidad final (el `amp` de After Effects); `0` desactiva el rebote.]),
    (name: "frequency", type: "float", default: "3.0", desc: [Oscilaciones por segundo; positiva.]),
    (name: "decay", type: "float", default: "6.0", desc: [Amortiguación exponencial en 1/s; positiva.]),
  ),
  returns: (type: "Anim", desc: [El `Anim` con rebote inercial.]),
  desc: [_Follow-through_: al terminar el movimiento, cada propiedad animada rebasa su destino y vuelve oscilando como `v * overshoot * sin(2π * frequency * t) / e^(decay * t)`, donde `t` son los segundos tras el movimiento y `v` su velocidad final en unidades por segundo. Si el easing termina en reposo (como `smooth`) se usa la velocidad media, así que un movimiento suavizado también rebota. El clip se alarga hasta que el rebote cae bajo el 0,1 % de la distancia recorrida (como mucho 10 s más) y termina exactamente en el destino; `play` lo espera. Va después del último ciclo de `repeat` o `loop`. Es una función pura del tiempo, así que cualquier seek es exacto. Valores negativos o no finitos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>card = scene.geometry.rounded_rect(2.4, 1.4, 0.2).fill(BLUE).move_to(-5, 0)
scene.play(card.animate.move_to(0, 0).duration(0.5).settle(overshoot=0.12, frequency=3.0, decay=6.0))
```
]

== Easing <easing>

Un `Easing` es una función de tiempo inmutable: convierte el progreso lineal
del clip en el progreso que se ve. Hay presets con nombre y fábricas que
validan sus argumentos; no se aceptan nombres en texto ni hay un valor de
reserva silencioso. Todas rechazan números no finitos y dominios inválidos con
`ValueError`.

#api-entry(
  name: "Easing.LINEAR / SMOOTH / DOUBLE_SMOOTH / THERE_AND_BACK / LINGERING / RUNNING_START / EXPONENTIAL_DECAY / NOT_QUITE_THERE",
  kind: "constant",
  signature: "Easing.LINEAR · Easing.SMOOTH · …: Easing",
  desc: [Curvas clásicas.],
)[
#table(
  columns: (auto, 1fr),
  inset: 7pt,
  [*Preset*], [*Forma*],
  [`LINEAR`], [Velocidad constante.],
  [`SMOOTH`], [Arranca y frena suave (`3t² - 2t³`). Es el easing predeterminado de muchas animaciones.],
  [`DOUBLE_SMOOTH`], [`SMOOTH` aplicado dos veces: arranque y frenado más marcados. Predeterminado de `create`.],
  [`THERE_AND_BACK`], [Llega al destino a mitad del clip y vuelve al inicio.],
  [`LINGERING`], [Curva suave de quinto grado (`6t⁵ - 15t⁴ + 10t³`), con extremos todavía más lentos que `SMOOTH`.],
  [`RUNNING_START`], [Retrocede un poco antes de arrancar hacia el destino.],
  [`EXPONENTIAL_DECAY`], [Sale rápido y se acerca al destino cada vez más despacio.],
  [`NOT_QUITE_THERE`], [Como `EXPONENTIAL_DECAY`, pero se queda en el 95 % del recorrido.],
)

```python
# show-code: true
from gaanim import Anchor, Easing, GOLD, Scene
scene = Scene(frame=(16, 9), background="#0f172a")
presets = [("LINEAR", Easing.LINEAR), ("SMOOTH", Easing.SMOOTH), ("DOUBLE_SMOOTH", Easing.DOUBLE_SMOOTH), ("RUNNING_START", Easing.RUNNING_START), ("EXPONENTIAL_DECAY", Easing.EXPONENTIAL_DECAY)]
moves = []
for row, (name, easing) in enumerate(presets):
    y = 2.4 - 1.2 * row
    scene.text(name, size=0.32).move_to(-3.4, y, Anchor.RIGHT)
    dot = scene.geometry.dot(0.16).fill(GOLD).move_to(-1.6, y)
    moves.append(dot.animate.move_to(6, y).duration(1.5).easing(easing))
scene.play(moves)
scene.wait(0.3)
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Easing.SMOOTH_SPRING / GENTLE / QUICK / SNAPPY / BOUNCY",
  kind: "constant",
  signature: "Easing.SMOOTH_SPRING · Easing.GENTLE · …: Easing",
  desc: [Resortes perceptuales con nombre: se asientan dentro de la duración de la animación y terminan exactamente en el destino.],
)[
#table(
  columns: (auto, 1fr),
  inset: 7pt,
  [*Preset*], [*Carácter*],
  [`SMOOTH_SPRING`], [Amortiguamiento crítico: el asentamiento más rápido sin pasarse.],
  [`GENTLE`], [Suave y sin prisa, con un sobrepaso apenas visible.],
  [`QUICK`], [Enérgico, con un sobrepaso pequeño que se asienta pronto.],
  [`SNAPPY`], [Rápido, con un sobrepaso nítido del 20 %.],
  [`BOUNCY`], [Juguetón, con un sobrepaso del 45 % y rebotes visibles.],
)

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>card = scene.geometry.rounded_rect(3, 2, 0.2).scale_to(0.2)
scene.play(card.animate.scale_to(1.0).duration(0.6).easing(Easing.SNAPPY))
```
]

#api-entry(
  name: "EasingCurve.QUADRATIC / CUBIC / QUARTIC / QUINTIC / EXPONENTIAL / SINE / CIRCULAR / BACK / ELASTIC / BOUNCE",
  kind: "constant",
  signature: "EasingCurve.QUADRATIC · EasingCurve.CUBIC · …: EasingCurve",
  desc: [Familias de curvas para `Easing.ease_in`, `ease_out` y `ease_in_out`. `QUADRATIC` a `QUINTIC` son potencias de grado 2 a 5; `EXPONENTIAL`, `SINE` y `CIRCULAR`, las curvas clásicas de CSS; `BACK` se pasa un poco del destino, `ELASTIC` oscila y `BOUNCE` rebota.],
  none,
)

#api-entry(
  name: "Easing.ease_in",
  kind: "factory",
  params: ((name: "curve", type: "EasingCurve", default: none, desc: [Familia de la curva.]),),
  returns: (type: "Easing", desc: [Arranque lento y final rápido.]),
  none,
)

#api-entry(
  name: "Easing.ease_out",
  kind: "factory",
  params: ((name: "curve", type: "EasingCurve", default: none, desc: [Familia de la curva.]),),
  returns: (type: "Easing", desc: [Arranque rápido y final lento.]),
  none,
)

#api-entry(
  name: "Easing.ease_in_out",
  kind: "factory",
  params: ((name: "curve", type: "EasingCurve", default: none, desc: [Familia de la curva.]),),
  returns: (type: "Easing", desc: [Arranque y final lentos.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>circle = scene.geometry.circle(0.5).move_to(-4, 0)
scene.play(circle.animate.shift_by(8, 0).easing(Easing.ease_in_out(EasingCurve.CUBIC)))
scene.play(circle.animate.shift_by(-8, 0).easing(Easing.ease_out(EasingCurve.BOUNCE)))
```
]

#api-entry(
  name: "Easing.spring",
  kind: "factory",
  params: (
    (name: "stiffness", type: "float | None", default: "90", desc: [Rigidez física; positiva.]),
    (name: "damping", type: "float | None", default: "12", desc: [Amortiguamiento físico; no negativo.]),
    (name: "mass", type: "float", default: "1.0", desc: [Masa física; positiva.]),
    (name: "velocity", type: "float", default: "0.0", desc: [Velocidad inicial, en distancias por duración del clip.]),
    (name: "bounce", type: "float | None", default: "None", desc: [Resorte perceptual: sobrepaso máximo en `[0, 1)`; `0` es amortiguamiento crítico.]),
  ),
  returns: (type: "Easing", desc: [Un resorte que termina exactamente en el destino.]),
  desc: [Con `bounce`, el resorte se describe por cómo se ve: se asienta dentro de la duración de la animación, así que `duration` marca el ritmo. Sin él es físico (`stiffness`, `damping`, `mass`) y el clip abarca cinco segundos físicos. Combinar `bounce` con parámetros físicos lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>logo = scene.geometry.star(5, 1, 0.5).scale_to(0.3)
scene.play(logo.animate.scale_to(1.0).duration(0.6).easing(Easing.spring(bounce=0.35)))
scene.play(logo.animate.rotate_by(1.0).easing(Easing.spring(stiffness=90, damping=12)))
```
]

#api-entry(
  name: "Easing.back",
  kind: "factory",
  params: (
    (name: "overshoot", type: "float", default: "1.70158", desc: [Cuánto retrocede o se pasa; no negativo.]),
    (name: "mode", type: "\"in\" | \"out\" | \"in_out\"", default: "\"out\"", desc: [`"in"` retrocede al empezar, `"out"` se pasa al llegar y `"in_out"` hace las dos cosas.]),
  ),
  returns: (type: "Easing", desc: [Retroceso o sobrepaso.]),
  none,
)

#api-entry(
  name: "Easing.elastic",
  kind: "factory",
  params: (
    (name: "amplitude", type: "float", default: "1.0", desc: [Amplitud de la oscilación; al menos 1.]),
    (name: "period", type: "float", default: "0.3", desc: [Periodo en fracciones del clip; positivo.]),
    (name: "mode", type: "\"in\" | \"out\" | \"in_out\"", default: "\"out\"", desc: [Extremo en el que oscila.]),
  ),
  returns: (type: "Easing", desc: [Oscilación como una banda elástica.]),
  none,
)

#api-entry(
  name: "Easing.bounce",
  kind: "factory",
  params: (
    (name: "strength", type: "float", default: "1.0", desc: [Mezcla de una curva cúbica (`0`) al rebote clásico (`1`).]),
    (name: "mode", type: "\"in\" | \"out\" | \"in_out\"", default: "\"out\"", desc: [Extremo en el que rebota.]),
  ),
  returns: (type: "Easing", desc: [Rebotes al llegar. Con `strength=1` y `mode="out"` el objeto toca el destino por primera vez al 4/11 (≈ 0,364) de la duración y vuelve a tocarlo a 8/11, 10/11 y al final; para que el golpe caiga en un instante `t`, empieza la animación en `t - 0.364 * duración`. Con `strength < 1` solo llega exactamente al final: el primer rebote se queda en `1 - 0,258 · (1 - strength)` del recorrido, también a 4/11. Para un contacto en otro instante, escribe la curva con `Easing.custom`.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>ball = scene.geometry.circle(0.3).move_to(0, 3)
scene.play(ball.animate.move_to(0, -3).duration(1.2).easing(Easing.bounce()))
scene.play(ball.animate.move_to(0, 0).easing(Easing.elastic(amplitude=1.2, period=0.4)))
scene.play(ball.animate.shift_by(3, 0).easing(Easing.back(mode="in_out")))
```
]

#api-entry(
  name: "Easing.slow_mo",
  kind: "factory",
  params: (
    (name: "linear_ratio", type: "float", default: "0.7", desc: [Fracción central que avanza lenta y lineal, en `[0, 1]`.]),
    (name: "power", type: "float", default: "0.7", desc: [Fuerza de la aceleración en los extremos, en `[0, 1]`.]),
  ),
  returns: (type: "Easing", desc: [Rápido, cámara lenta, rápido.]),
  none,
)

#api-entry(
  name: "Easing.rough",
  kind: "factory",
  params: (
    (name: "strength", type: "float", default: "1.0", desc: [Intensidad del temblor.]),
    (name: "points", type: "int", default: "20", desc: [Número de nudos aleatorios.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla de los nudos.]),
  ),
  returns: (type: "Easing", desc: [Rampa temblorosa determinista, para parpadeos y glitches.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>sign = scene.text("ABIERTO", role="title")
scene.play(sign.animate.opacity(0.2).duration(1.0).easing(Easing.rough(strength=1, points=20, seed=4)))
scene.play(sign.animate.shift_by(4, 0).duration(1.5).easing(Easing.slow_mo(0.7, 0.7)))
```
]

#api-entry(
  name: "Easing.squish",
  kind: "factory",
  params: (
    (name: "easing", type: "Easing", default: none, desc: [Easing que se comprime.]),
    (name: "start, end", type: "float", default: none, desc: [Tramo del clip en el que actúa, con `0 <= start < end <= 1`.]),
  ),
  returns: (type: "Easing", desc: [El easing solo dentro del tramo; fuera mantiene sus extremos.]),
  desc: [Útil para que una animación de una lista paralela empiece más tarde o termine antes que las demás sin cambiar su duración.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>a = scene.geometry.dot(0.2).move_to(-4, 1)
>>>b = scene.geometry.dot(0.2).move_to(-4, -1)
scene.play([
    a.animate.shift_by(8, 0).duration(2),
    b.animate.shift_by(8, 0).duration(2).easing(Easing.squish(Easing.SMOOTH, 0.5, 1.0)),
])
```
]

#api-entry(
  name: "Easing.steps",
  kind: "factory",
  params: (
    (name: "count", type: "int", default: none, desc: [Número de escalones.]),
    (name: "jump", type: "\"start\" | \"end\" | \"none\" | \"both\"", default: "\"end\"", desc: [Dónde ocurren los saltos, como en `steps()` de CSS.]),
  ),
  returns: (type: "Easing", desc: [Interpolación discreta.]),
  none,
)

#api-entry(
  name: "Easing.mirror",
  kind: "factory",
  params: ((name: "easing", type: "Easing", default: none, desc: [Easing de la primera mitad.]),),
  returns: (type: "Easing", desc: [El easing comprimido en la primera mitad y reflejado en la segunda.]),
  desc: [Convierte un `ease_in` en una curva simétrica de entrada y salida.],
  none,
)

#api-entry(
  name: "Easing.there_and_back",
  kind: "factory",
  params: ((name: "pause", type: "float", default: "0.0", desc: [Fracción del clip que se detiene en el destino, en `[0, 1]`.]),),
  returns: (type: "Easing", desc: [Ida y vuelta.]),
  desc: [Llega al destino y regresa al inicio dentro del mismo clip.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>clock = scene.geometry.rect(0.1, 1.5).with_pivot(0, 0)
>>>badge = scene.geometry.circle(0.5).move_to(3, 0)
scene.play(clock.animate.rotate_by(-6.283).duration(2).easing(Easing.steps(12)))
scene.play(badge.animate.scale_to(1.3).duration(0.8).easing(Easing.there_and_back(pause=0.2)))
scene.play(badge.animate.shift_by(-6, 0).easing(Easing.mirror(Easing.ease_in(EasingCurve.QUINTIC))))
```
]

#api-entry(
  name: "Easing.cubic_bezier",
  kind: "factory",
  params: ((name: "x1, y1, x2, y2", type: "float", default: none, desc: [Puntos de control, como en `cubic-bezier()` de CSS; `x1` y `x2` en `[0, 1]`.]),),
  returns: (type: "Easing", desc: [Una curva de Bézier cúbica.]),
  none,
)

#api-entry(
  name: "Easing.from_svg",
  kind: "factory",
  params: (
    (name: "path", type: "str", default: none, desc: [Camino SVG dibujado en el cuadrado unidad (x = tiempo, y = progreso).]),
    (name: "samples", type: "int", default: "256", desc: [Muestras de la tabla interpolada.]),
  ),
  returns: (type: "Easing", desc: [La curva dibujada.]),
  desc: [El camino debe ir de x = 0 a x = 1 sin retroceder en x y quedarse con y en `[-1, 2]`; si no, lanza `ValueError`. Sirve para una curva copiada de cualquier editor.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>panel = scene.geometry.rect(4, 2).move_to(-4, 0)
scene.play(panel.animate.shift_by(8, 0).easing(Easing.cubic_bezier(0.2, 0.8, 0.2, 1.0)))
scene.play(panel.animate.shift_by(-8, 0).easing(Easing.from_svg("M0,0 C0.3,0 0.2,1.2 1,1")))
```
]

#api-entry(
  name: "Easing.custom",
  kind: "factory",
  params: (
    (name: "function", type: "Callable[[float], float]", default: none, desc: [Función de `t` en `[0, 1]` que devuelve el progreso.]),
    (name: "samples", type: "int", default: "256", desc: [Muestras, en `[2, 65536]`.]),
  ),
  returns: (type: "Easing", desc: [Una tabla interpolada linealmente.]),
  desc: [Llama a la función `samples` veces, en tiempos equiespaciados, al crear el easing. El render nunca vuelve a Python, así que la previsualización, los seeks y la exportación coinciden. Los valores deben ser finitos y estar en `[-1, 2]` (se permite pasarse del destino); si no, lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>import math
>>>ball = scene.geometry.circle(0.3).move_to(0, 2)
salto = Easing.custom(lambda t: 1 - abs(math.cos(3 * math.pi * t)) * (1 - t) ** 2)
scene.play(ball.animate.move_to(0, -2).duration(1.2).easing(salto))
```
]

== Composición

`scene.play([...])` ya reproduce una lista en paralelo. Para estructuras más
ricas, estas funciones construyen un árbol inmutable, `Composition`, que
`scene.play` resuelve de forma atómica: valores por defecto, tramos, solapes,
conflictos de canales y destinos relativos.

#api-entry(
  name: "parallel",
  kind: "function",
  signature: "parallel(*items: Playable) -> Composition",
  params: ((name: "items", type: "Playable", default: none, desc: [Uno o más `Anim`, medios o composiciones.]),),
  returns: (type: "Composition", desc: [Todos empiezan en el mismo origen.]),
  none,
)

#api-entry(
  name: "sequence",
  kind: "function",
  signature: "sequence(*items: Playable, gap: float = 0.0) -> Composition",
  params: (
    (name: "items", type: "Playable", default: none, desc: [Uno o más elementos.]),
    (name: "gap", type: "float", default: "0.0", desc: [Segundos entre pasos; un valor negativo acotado los solapa.]),
  ),
  returns: (type: "Composition", desc: [Uno detrás de otro.]),
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>title = scene.text("Título").move_to(0, 2)
>>>box = scene.geometry.rect(2, 1)
>>>label = scene.text("Etiqueta").move_to(-3, -2)
>>>badge = scene.geometry.circle(0.3).move_to(3, -2)
scene.play(
    sequence(
        title.animate.write().duration(0.8),
        parallel(
            box.animate.create(),
            stagger(label.animate.fade_in(), badge.animate.fade_in(), each=0.15),
        ),
        gap=-0.1,
    )
)
```
]

#api-entry(
  name: "stagger",
  kind: "function",
  signature: "stagger(*items: Playable, each: float = 0.1, total: float | None = None, origin: StaggerOrigin | None = None, grid: Literal[\"auto\"] | tuple[int, int] | None = None, easing: Easing | None = None, seed: int = 0) -> Composition",
  params: (
    (name: "items", type: "Playable", default: none, desc: [Elementos escalonados.]),
    (name: "each", type: "float", default: "0.1", desc: [Retardo por índice, o por paso de separación con `origin`; no negativo.]),
    (name: "total", type: "float | None", default: "None", desc: [Fija la duración de toda la onda en lugar de `each`.]),
    (name: "origin", type: "StaggerOrigin | None", default: "None", desc: [`"start"`, `"end"`, `"center"`, `"edges"` (de los bordes hacia dentro), `"random"` o un punto `(x, y)`.]),
    (name: "grid", type: "\"auto\" | tuple[int, int] | None", default: "None", desc: [Distancias según las posiciones declaradas (`"auto"`) o las celdas de `(filas, columnas)`.]),
    (name: "easing", type: "Easing | None", default: "None", desc: [Da forma al reparto de retardos.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla de `origin="random"`.]),
  ),
  returns: (type: "Composition", desc: [Elementos desplazados en el tiempo.]),
  desc: [Sin `origin` ni `grid`, escalona por índice: `total` fija la duración de toda la onda y `easing` la acelera o frena, pero el orden sigue siendo el de la lista. Con `origin` o `grid`, el retardo crece con la distancia al origen, que es el primer elemento (`"start"`) si solo se pasa `grid`. Los elementos cuya posición depende de un layout usan su índice.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dots = [scene.geometry.dot(0.12).move_to(x, y) for x in range(-3, 4) for y in (-1, 0, 1)]
scene.play(stagger(*[d.animate.grow_from_center() for d in dots], each=0.03, origin="center"))
scene.play(stagger(*[d.animate.indicate() for d in dots], total=1.2, origin="random", seed=7))
scene.play(stagger(*[d.animate.fill(GOLD) for d in dots], each=0.05, origin=(0.0, -3.0)))
scene.play(stagger(*[d.animate.fade_out() for d in dots], total=1.0, easing=Easing.ease_out(EasingCurve.QUADRATIC)))
```
]

#api-entry(
  name: "distribute",
  kind: "function",
  signature: "distribute(items: Sequence[Drawable], low: float, high: float, *, origin: StaggerOrigin | None = None, grid: Literal[\"auto\"] | tuple[int, int] | None = None, easing: Easing | None = None, seed: int = 0) -> list[float]",
  params: (
    (name: "items", type: "Sequence[Drawable]", default: none, desc: [Objetos que reciben un valor cada uno.]),
    (name: "low, high", type: "float", default: none, desc: [Rango de valores.]),
    (name: "origin, grid, easing, seed", type: "", default: "None, None, None, 0", desc: [Como en `stagger`.]),
  ),
  returns: (type: "list[float]", desc: [Un valor por objeto.]),
  desc: [Usa el mismo orden que `stagger` para repartir tamaños, colores u opacidades en lugar de tiempos; sin `origin` ni `grid`, el de la lista.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dots = [scene.geometry.dot(0.12).move_to(x, 0) for x in range(-3, 4)]
for dot, size in zip(dots, distribute(dots, 0.4, 1.4, origin="edges")):
    dot.scale_by(size)
```
]

`Playable` es la unión de todo lo que acepta `scene.play` (`Anim`, `Audio`,
`Video`, `VideoSegment`, `Lottie` y `Composition`). Impórtala desde `gaanim`
para anotar tus funciones; también funciona con `isinstance`.

```python
from gaanim import Playable, parallel

def entrada(*items: Playable) -> Playable:
    return parallel(*items).delay(0.2)
```

#api-entry(
  name: "label",
  kind: "function",
  signature: "label(name: str) -> Composition",
  params: ((name: "name", type: "str", default: none, desc: [Nombre único en el árbol; se recortan los espacios.]),),
  returns: (type: "Composition", desc: [Un instante con nombre y sin duración.]),
  desc: [En un `sequence` no ocupa un paso ni suma `gap`: marca dónde empieza el siguiente paso, o dónde termina el anterior si es el último. Se referencia desde `Composition.insert` y sus tiempos aparecen en `Schedule.labels`. Un nombre vacío, numérico o que empieza por `<`, `>`, `+`, `-` o `=` lanza `ValueError`. Para instantes de la línea de tiempo global, usa #link("/referencia/scene/#api-scene-marker")[`scene.marker`].],
  none,
)

#api-entry(
  name: "Composition.insert",
  kind: "method",
  params: (
    (name: "item", type: "Playable", default: none, desc: [Elemento que se añade; puede ser otro `label`.]),
    (name: "at", type: "str | float", default: none, desc: [Posición local, con la sintaxis de la tabla.]),
  ),
  returns: (type: "Composition", desc: [Una copia; el original no cambia.]),
  desc: [Las inserciones se colocan después de los hijos y antes de `stretch`, `repeat` y `delay`, que también las afectan. Una posición mal escrita lanza `ValueError` enseguida; una etiqueta desconocida (el error lista las definidas) o una posición antes de 0 lo lanzan en `schedule()` o `scene.play`. Un nombre exacto de etiqueta siempre gana, así que `"parte-2"` encuentra la etiqueta `"parte-2"`.],
)[
#table(
  columns: (auto, 1fr),
  inset: 7pt,
  [*`at`*], [*Posición*],
  [`"nombre"`, `"nombre+0.15"`, `"nombre-0.2"`, `"nombre+=0.15"`], [Una etiqueta más un desplazamiento.],
  [`"<"`, `">"`, `"<+0.1"`, `">-0.2"`], [Inicio o final del elemento anterior: la última inserción que no es etiqueta o, si no hay, el último hijo.],
  [`"+=0.3"`, `"-=0.3"`], [Relativo al final actual de la composición.],
  [`2.5`], [Segundos locales absolutos.],
)

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>title = scene.text("Título").move_to(0, 2)
>>>subtitle = scene.text("Subtítulo").move_to(0, 1)
>>>logo = scene.geometry.circle(0.6)
>>>glow = scene.geometry.circle(0.8).no_fill().stroke(GOLD, 0.04)
>>>footer = scene.text("Pie").move_to(0, -3)
intro = (
    sequence(
        title.animate.write().duration(0.8),
        label("golpe"),
        subtitle.animate.fade_in().duration(0.4),
    )
    .insert(logo.animate.grow_from_center(), at="golpe+0.15")
    .insert(glow.animate.flash(), at="<")          # empieza con el logo
    .insert(footer.animate.fade_in(), at="-=0.2")  # se solapa con el final
)
print(intro.schedule().labels)  # {'golpe': 0.8}
scene.play(intro)
```
]

#api-entry(
  name: "Composition.defaults",
  kind: "method",
  params: (
    (name: "duration", type: "float | None", default: "None", desc: [Duración para las animaciones descendientes que no fijan la suya.]),
    (name: "easing", type: "Easing | None", default: "None", desc: [Easing para las que no fijan el suyo.]),
  ),
  returns: (type: "Composition", desc: [Una copia configurada.]),
  none,
)

#api-entry(
  name: "Composition.delay",
  kind: "method",
  params: ((name: "seconds", type: "float", default: none, desc: [Espera antes de todo el subárbol.]),),
  returns: (type: "Composition", desc: [Una copia retrasada.]),
  none,
)

#api-entry(
  name: "Composition.stretch",
  kind: "method",
  params: ((name: "seconds", type: "float", default: none, desc: [Duración exacta del subárbol.]),),
  returns: (type: "Composition", desc: [Una copia reescalada.]),
  desc: [Solo para árboles de animaciones: con medios lanza un error, porque cambiaría su velocidad de reproducción.],
  none,
)

#api-entry(
  name: "Composition.speed_ramp",
  kind: "method",
  params: ((name: "speeds", type: "float | Mapping[float, float]", default: none, desc: [Velocidades en fracciones de la composición, de `0` a `1`, unidas linealmente: `1` es la velocidad normal, `0.15` una cámara lenta y `2` el doble. Un número es una velocidad constante.]),),
  returns: (type: "Composition", desc: [Una copia con la rampa de velocidad.]),
  desc: [Los _speed ramps_ de los cortes modernos, como `timeScale` de GSAP. Antes de la primera clave y después de la última la velocidad se mantiene. La duración pasa a ser la que tarda la rampa; los hijos conservan su orden y sus solapes, y el movimiento de cada clip sigue la rampa dentro de él, así que un seek coincide con la reproducción. Se anida y se combina con `stretch`, que se aplica después. Los updaters, la física de partículas y el temblor de cámara siguen en tiempo real. Claves fuera de `[0, 1]` o repetidas, velocidades no positivas o medios lanzan `ValueError`.],
)[
```python
# show-code: true
from gaanim import CORAL, GOLD, TEAL, Scene, sequence
scene = Scene(frame=(16, 9))
dots = [scene.geometry.circle(0.3).fill(color).move_to(-6.0, 1.5 - 1.5 * i) for i, color in enumerate((GOLD, CORAL, TEAL))]
steps = [dot.animate.shift_by(10, 0).duration(0.8) for dot in dots]
scene.play(sequence(*steps).speed_ramp({0.0: 1.0, 0.4: 0.15, 0.6: 0.15, 1.0: 1.0}))
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Composition.time_remap",
  kind: "method",
  params: ((name: "easing", type: "Easing", default: none, desc: [Va de 0 a 1 sin retroceder.]),),
  returns: (type: "Composition", desc: [Una copia con el tiempo remapeado.]),
  desc: [En la fracción `p` de su duración, la composición muestra lo que se escribió en `easing(p)`, como el _time remap_ de After Effects o `playbackEase` de anime.js: `Easing.ease_in_out(...)` empieza y termina despacio, y `Easing.steps(4)` avanza a saltos. La duración no cambia. Los easings que retroceden (Back, Elastic, muelles) y los medios lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Composition.repeat",
  kind: "method",
  params: (
    (name: "count", type: "int", default: none, desc: [Repeticiones; al menos 1.]),
    (name: "delay", type: "float", default: "0.0", desc: [Segundos entre repeticiones.]),
  ),
  returns: (type: "Composition", desc: [El árbol repetido.]),
  desc: [Cada repetición parte del estado en que la dejó la anterior, así que las animaciones relativas se acumulan. Con medios, `count < 1` o un `delay` negativo lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>import math
>>>a = scene.geometry.square(0.5).move_to(3, 1)
>>>b = scene.geometry.dot(0.1).move_to(3, -1)
scene.play(parallel(a.animate.rotate_by(math.tau), b.animate.shift_by(1, 0)).repeat(2))
```
]

#api-entry(
  name: "Composition.schedule",
  kind: "method",
  params: ((name: "duration", type: "float | None", default: "None", desc: [Duración por defecto exterior con la que se resuelve.]),),
  returns: (type: "Schedule", desc: [Los tiempos locales resueltos.]),
  desc: [Inspecciona el árbol sin programarlo ni consumir sus hojas y sin mover el cursor.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>a = scene.geometry.dot(0.1)
>>>b = scene.geometry.dot(0.1).move_to(1, 0)
plan = sequence(a.animate.fade_in().duration(0.5), b.animate.fade_in().duration(0.5), gap=0.2)
schedule = plan.schedule()
print(schedule.span, [(e.kind, e.start, e.end) for e in schedule.entries])
```
]

#api-entry(
  name: "Schedule.span",
  kind: "property",
  returns: (type: "float", desc: [Duración total de la composición.]),
  none,
)

#api-entry(
  name: "Schedule.entries",
  kind: "property",
  returns: (type: "tuple[ScheduleEntry, ...]", desc: [Una entrada por hoja.]),
  desc: [Cada `ScheduleEntry` tiene `path` (índices en el árbol), `kind` (`"animation"`, `"audio"`, `"video"` o `"lottie"`), `start`, `duration` y `end`, en segundos locales; `duration` y `end` son `None` para un medio sin final.],
  none,
)

#api-entry(
  name: "Schedule.labels",
  kind: "property",
  returns: (type: "dict[str, float]", desc: [Tiempos de las etiquetas, en segundos locales y en orden temporal.]),
  desc: [Incluye etiquetas anidadas e insertadas. Una composición reescalada las escala; una repetida informa de la primera repetición.],
  none,
)

Los medios también son hojas de composición: `VideoSegment` admite
`parallel`, `sequence` y `stagger`, pero no `stretch`, y su velocidad se fija
al crearlo (ver #link("/referencia/medios/")[Medios]).

== Updaters

Un updater mueve un objeto en cada fotograma sin programar un `Anim`. Los
presets de `Updater` se evalúan en Rust; se asocian con
#link("/referencia/drawable/#api-drawable-add-updater")[`Drawable.add_updater`]
y se quitan con `Drawable.remove_updater`. Los objetos generados por updaters
siguen ocultos hasta que su propia animación de entrada entra en
`scene.play`.

#api-entry(
  name: "Updater.orbit",
  kind: "factory",
  params: (
    (name: "cx, cy", type: "float", default: none, desc: [Centro de la órbita.]),
    (name: "radius", type: "float", default: none, desc: [Radio.]),
    (name: "speed", type: "float", default: none, desc: [Velocidad angular en radianes por segundo.]),
  ),
  returns: (type: "Updater", desc: [Órbita circular.]),
  desc: [Coloca el objeto en el círculo según el tiempo transcurrido desde que se asocia.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
planet = scene.geometry.dot(0.12).fill(BLUE)
planet.add_updater(Updater.orbit(0, 0, 2, 1.0))
scene.wait(2)
```
]

#api-entry(
  name: "Updater.advance_x",
  kind: "factory",
  params: ((name: "speed", type: "float", default: none, desc: [Unidades por segundo hacia la derecha; negativo va hacia la izquierda.]),),
  returns: (type: "Updater", desc: [Avance horizontal constante.]),
  none,
)

#api-entry(
  name: "Updater.bob",
  kind: "factory",
  params: (
    (name: "amplitude", type: "float", default: none, desc: [Desplazamiento vertical máximo.]),
    (name: "frequency", type: "float", default: none, desc: [Oscilaciones por segundo.]),
  ),
  returns: (type: "Updater", desc: [Oscilación vertical senoidal sumada a la posición del objeto.]),
  desc: [Como `Updater.pulse` y `Updater.rotate` con un número, es una capa sobre la animación del objeto: función del tiempo desde que se añade, igual en un seek que en la reproducción, que sigue a `animate.move_to` en lugar de volver a la posición inicial. Las tres se combinan en un mismo objeto. `remove_updater()` la quita y el objeto vuelve a su posición.],
  none,
)

#api-entry(
  name: "Updater.rotate",
  kind: "factory",
  params: ((name: "speed", type: "float | Parameter | Computed", default: none, desc: [Radianes por segundo. Con un `Parameter`, animarlo acelera o frena el giro sin saltos. Con un `Computed` del tiempo, como una señal de audio, gira a su valor.]),),
  returns: (type: "Updater", desc: [Giro continuo alrededor de Z.]),
  desc: [Con un número, el ángulo es la velocidad por el tiempo desde que se añade el updater. Con un `Parameter`, el ángulo es la integral de su valor desde que se añade el updater, así que un seek o una exportación desde la mitad caen en el mismo ángulo que la reproducción, y `remove_updater()` lo deja en el ángulo alcanzado. Para un `Parameter` movido por `drive_from_samples` o `add_updater_fn` se usa su valor de cada fotograma. Un `Computed` que depende solo del tiempo (`musica.level()`, `scene.noise`) se integra desde el segundo 0 con paso fijo, igual en reproducción y en seek; uno que lee un `Parameter` lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>circle = scene.geometry.regular_polygon(6, 1.5).no_fill().stroke(GOLD, 0.03)
speed = scene.viz.parameter(0.5)
circle.add_updater(Updater.rotate(speed))
scene.play([speed.animate.set(6.0).duration(2)])  # el clímax: gira cada vez más rápido
scene.play([speed.animate.set(0.5).duration(1)])
```
]

#api-entry(
  name: "Updater.pulse",
  kind: "factory",
  params: (
    (name: "min_scale, max_scale", type: "float", default: none, desc: [Factores de escala mínimo y máximo respecto de la escala del objeto.]),
    (name: "frequency", type: "float", default: none, desc: [Pulsos por segundo.]),
  ),
  returns: (type: "Updater", desc: [Escala que late entre dos factores.]),
  desc: [Una capa sobre la animación del objeto, como `Updater.bob`: se combina con `Updater.rotate` en el mismo objeto.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>boat = scene.geometry.rect(1.2, 0.4).move_to(-6, 0)
>>>fan = scene.geometry.star(4, 0.6, 0.2).move_to(4, 1)
>>>heart = scene.geometry.circle(0.4).fill(RED).move_to(4, -2)
boat.add_updater(Updater.advance_x(1.5))
fan.add_updater(Updater.rotate(3.0))
heart.add_updater(Updater.pulse(0.9, 1.1, 1.2))
scene.wait(2)
```
]

#api-entry(
  name: "Updater.wiggle",
  kind: "factory",
  params: (
    (name: "position", type: "float | Parameter | Computed", default: "0.08", desc: [Amplitud del ruido de posición, en unidades de escena.]),
    (name: "rotation", type: "float | Parameter | Computed", default: "0.0", desc: [Amplitud de giro, en radianes.]),
    (name: "scale", type: "float | Parameter | Computed", default: "0.0", desc: [Amplitud de escala, como fracción.]),
    (name: "frequency", type: "float | Parameter | Computed", default: "2.0", desc: [Rapidez del temblor.]),
    (name: "octaves", type: "int", default: "2", desc: [Capas de detalle, de 1 a 8.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla del ruido.]),
    (name: "hold", type: "bool", default: "False", desc: [Mantiene cada desplazamiento y salta a otro `frequency` veces por segundo.]),
  ),
  returns: (type: "Updater", desc: [Temblor orgánico con semilla.]),
  desc: [Es una capa sobre la animación del objeto: empieza en cero, es función pura del tiempo de la línea de tiempo y se suma a `animate.move_to` y a otros clips en lugar de sustituirlos. Un seek cae en el mismo fotograma que la reproducción. Las amplitudes y la frecuencia aceptan un `Parameter`: animar la amplitud a 0 apaga el temblor poco a poco en lugar de cortarlo con `remove_updater()`, y cambiar la frecuencia cambia el ritmo sin saltos. También aceptan un `Computed` del tiempo, como `musica.pulse()`, para temblar con el sonido. Con `hold=True` el temblor no deriva: conserva cada desplazamiento y salta a otro sin relación con el anterior `frequency` veces por segundo, como tiembla un recorte en stop-motion; durante el primer periodo el objeto sigue en su sitio. Valores inválidos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>logo = scene.media.image("assets/logo.webp").scale_to(0.25)
logo.add_updater(Updater.wiggle(position=0.08, rotation=0.03, seed=1))
scene.play([logo.animate.move_to(3, 0).duration(2)])  # sigue temblando mientras se mueve
```

Para atenuarlo, pasa la amplitud como `Parameter`:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>logo = scene.geometry.star(5, 1.0, 0.45).fill(GOLD)
shake = scene.viz.parameter(0.15)
logo.add_updater(Updater.wiggle(position=shake, frequency=3.0, seed=2))
scene.wait(1)
scene.play([shake.animate.set(0).duration(1.5)])  # el temblor se calma
```
]

#api-entry(
  name: "Updater.oscillate",
  kind: "factory",
  params: (
    (name: "channel", type: "\"x\" | \"y\" | \"rotation\" | \"scale\" | \"opacity\"", default: none, desc: [Canal que oscila.]),
    (name: "waveform", type: "\"sine\" | \"square\" | \"triangle\" | \"saw\"", default: "\"sine\"", desc: [Forma de la onda.]),
    (name: "frequency", type: "float", default: "1.0", desc: [Ciclos por segundo.]),
    (name: "low, high", type: "float", default: "0.0, 1.0", desc: [Valores entre los que oscila; toda onda empieza en `low`.]),
    (name: "phase", type: "float", default: "0.0", desc: [Desfase en ciclos.]),
  ),
  returns: (type: "Updater", desc: [Una capa periódica.]),
  desc: [En `x`, `y` y `rotation` el valor se suma al animado; en `scale` y `opacity` lo multiplica (los factores de opacidad deben estar en `[0, 1]`). Como `wiggle`, es función pura del tiempo y se combina con animaciones.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
light = scene.geometry.circle(0.3).fill(GOLD)
light.add_updater(Updater.oscillate("opacity", waveform="triangle", frequency=0.5, low=0.4, high=1.0))
scene.wait(2)
```
]

#api-entry(
  name: "Updater.dash_flow",
  kind: "factory",
  params: (
    (name: "speed", type: "float", default: "0.5", desc: [Unidades de escena por segundo en el sentido del camino; un valor negativo lo invierte.]),
  ),
  returns: (type: "Updater", desc: [Un flujo de guiones.]),
  desc: [Hace fluir los guiones de todos los trazos del objeto a lo largo de su camino, como hormigas en marcha o el flujo de una tubería. Se suma al `dash_offset` autorado y es función pura del tiempo, así que los seeks y la exportación coinciden con la reproducción. `remove_updater()` lo detiene donde está. El trazo necesita guiones (`StrokeStyle(dashes=...)`). Una velocidad no finita lanza `ValueError`.],
)[
```python
# show-code: true
from gaanim import CYAN, Scene, StrokeStyle, Updater
scene = Scene(frame=(16, 9), background="#0f172a")
pipe = scene.geometry.polyline([(-5, -1), (-2, 1.5), (2, -1.5), (5, 1)])
pipe.no_fill().stroke_style(StrokeStyle(CYAN, 0.08, cap="round", dashes=[0.2, 0.18]))
pipe.add_updater(Updater.dash_flow(speed=0.8))
scene.wait(2)
# output: preview.webp
scene.render()
```
]

#api-entry(
  name: "Drawable.add_updater_fn",
  kind: "method",
  signature: "add_updater_fn(callback, *, reset=None, fixed_dt=None) -> Drawable",
  params: (
    (name: "callback", type: "Callable", default: none, desc: [`callback((x, y, z), dt, elapsed)` devuelve la nueva posición local.]),
    (name: "reset", type: "Callable | None", default: "None", desc: [Restaura todo el estado de Python que guarda una simulación.]),
    (name: "fixed_dt", type: "float | None", default: "None", desc: [Paso de simulación positivo, en segundos.]),
  ),
  returns: (type: "Drawable", desc: [El mismo objeto.]),
  desc: [Pasa `reset` y `fixed_dt` juntos para física o cualquier estado incremental: tras un seek y durante la exportación, Gaanim restaura la posición inicial, llama a `reset()` y repite los subpasos constantes, así el resultado es determinista. El updater empieza en el cursor donde se declara, no en segmentos anteriores. Sin esa pareja, la función está pensada para comportamientos ligeros por fotograma o de tiempo absoluto. Coordenadas inválidas o una excepción detienen el updater.],
)[
```python
# show-code: true
from gaanim import BLACK, GOLD, Scene

scene = Scene(frame=(16, 9), background=BLACK)
ball = scene.geometry.dot(0.15).fill(GOLD).move_to(0, 1.125)
state = {"velocity": 0.0}

def reset():
    state["velocity"] = 0.0

def step(pos, dt, elapsed):
    x, y, z = pos
    state["velocity"] -= 3.0 * dt
    y += state["velocity"] * dt
    if y < -1.125:
        y = -1.125
        state["velocity"] *= -0.8
    return (x, y, z)

ball.add_updater_fn(step, reset=reset, fixed_dt=1 / 240)
scene.wait(3.0)
# output: simulation.webp
scene.render()
```
]

#api-entry(
  name: "Drawable.drive_from_samples",
  kind: "method",
  signature: "drive_from_samples(times, values, property=\"x\", *, interpolation=\"linear\", scale=1.0, offset=0.0, colors=None, domain=None, absolute=False) -> Drawable",
  params: (
    (name: "times, values", type: "Sequence[float] | Sequence[tuple[float, float]]", default: none, desc: [Series de igual longitud; los tiempos deben ser finitos y no decrecientes. Con `"xy"`, los valores son parejas `(x, y)`; con `"orientation"`, cuaterniones `(w, x, y, z)`.]),
    (name: "property", type: "\"x\" | \"y\" | \"xy\" | \"z\" | \"rotation\" | \"orientation\" | \"scale\" | \"opacity\" | \"signal\" | \"fill\"", default: "\"x\"", desc: [Canal que se mueve. `"xy"` mueve los dos ejes de traslación como canales `"x"` e `"y"`. `"orientation"` gira el objeto en 3D: cada cuaternión es su orientación en el marco del padre, y entre muestras gira por el camino más corto. `"fill"` colorea el relleno del objeto y de los miembros de un grupo que lo tengan.]),
    (name: "interpolation", type: "\"linear\" | \"step\"", default: "\"linear\"", desc: [Interpolación entre muestras.]),
    (name: "scale, offset", type: "float", default: "1.0, 0.0", desc: [Transformación aplicada a cada muestra.]),
    (name: "colors", type: "Sequence[ColorLike] | None", default: "None", desc: [Solo con `"fill"`, y obligatorio: al menos dos colores, repartidos por igual sobre `domain`.]),
    (name: "domain", type: "tuple[float, float] | None", default: "None", desc: [Solo con `"fill"`: valores que corresponden al primer y al último color, tras `scale` y `offset`. Por defecto, el rango de la serie. Fuera de él se usa el color del extremo.]),
    (name: "absolute", type: "bool", default: "False", desc: [Las muestras de traslación y de `rotation` son posiciones y ángulos propios (`offset + scale * muestra`), en coordenadas del padre (de la escena para un objeto de primer nivel), en lugar de sumarse a la pose declarada. Útil cuando ya calculaste la trayectoria. Los demás canales ya son absolutos.]),
  ),
  returns: (type: "Drawable", desc: [El mismo objeto.]),
  desc: [Mueve el canal como función pura del tiempo, evaluada en Rust, sin llamar a Python en cada fotograma. Los ejes de traslación y `rotation` son relativos a la pose declarada (`base + offset + scale * muestra`), salvo con `absolute=True`; `scale`, `opacity` y `signal` son absolutos. Los tiempos cuentan desde el cursor donde se llama: una serie declarada después de `scene.wait(2.0)` reproduce su muestra `t = 0` a los dos segundos. Antes de ese cursor la serie no toca el canal, que sigue con lo que lo animara antes: un `fade_in` seguido de una serie de `"opacity"` se ve entero. Después de su última muestra mantiene la última. Cada canal es independiente; volver a mover el mismo canal toma el relevo desde el nuevo cursor, o reemplaza la serie declarada en el mismo cursor. `remove_updater()` lo quita. Las traslaciones van en las unidades del padre: en un nodo de un modelo glTF (`part`), en las del archivo, así que el `scale_to` del modelo escala también el movimiento. Con `"orientation"` las muestras son orientaciones absolutas, sin `scale` ni `offset`: sirve para un sólido rígido simulado, sea cual sea la convención de ángulos que lo calculó, sin Python en cada fotograma. `Parameter.drive_from_samples(times, values, *, ...)` hace lo mismo con la señal de un parámetro.],
)[
```python
>>>import math
>>>accel = [0.05 * math.sin(0.3 * i) for i in range(200)]
from gaanim import CYAN, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
times = [i * 0.02 for i in range(len(accel))]
building = scene.geometry.rounded_rect(2, 4.5, 0.125).fill(CYAN).move_to(-2.5, -1.5)
# El edificio oscila con el registro medido; el seek es determinista.
building.drive_from_samples(times, accel, "x", scale=6.5)
scene.play([building.animate.grow_from_center()])
scene.wait(4.0)
```
]

#api-entry(
  name: "Scene.drive_from_samples",
  kind: "method",
  signature: "drive_from_samples(times, values, property=\"x\", *, targets, interpolation=\"linear\", offset=0.0, absolute=False) -> None",
  params: (
    (name: "targets", type: "Sequence[tuple[Drawable, float]]", default: none, desc: [Pares `(objeto, escala)`: cada objeto sigue la serie con su propia escala.]),
    (name: "times, values, property, interpolation, offset, absolute", type: "—", default: "—", desc: [Como en `Drawable.drive_from_samples`, para `"x"`, `"y"`, `"z"`, `"rotation"`, `"scale"` y `"opacity"`.]),
  ),
  desc: [Conduce varios objetos con una misma serie, cada uno con su escala, como si a cada uno se le llamara `drive_from_samples(times, values, property, scale=escala, offset=offset, absolute=absolute)`; pero la serie se valida y se guarda una vez y la comparten todos. Sirve, por ejemplo, para mover los pisos de un edificio con la forma de un modo: un piso por nodo de un modelo glTF, cada uno con su factor. `targets` vacío, la propiedad `"signal"` (usa `Parameter.drive_from_samples`), una escala no finita o una serie inválida lanzan `ValueError`.],
)[
```python
>>>import math
>>>drift = [0.3 * math.sin(0.2 * i) for i in range(200)]
from gaanim import Scene

scene = Scene(frame=(16, 9))
times = [i * 0.02 for i in range(len(drift))]
floors = [scene.geometry.rect(3, 0.3).move_to(0, -3 + 0.6 * i) for i in range(8)]
# Cada piso se desplaza con su factor de la forma modal.
scene.drive_from_samples(times, drift, "x", targets=[(floor, (i + 1) / 8) for i, floor in enumerate(floors)])
scene.wait(4.0)
```
]

Para un ejemplo con varilla, cota y estela, consulta
`examples/mechanics/simulations.py` en el repositorio de Gaanim.

== Partículas <particulas>

`scene.fx.particles` crea un emisor de partículas determinista: chispas, polvo,
humo, nieve o estallidos. Cada partícula tiene forma cerrada: la partícula `i`
del flujo continuo nace en `inicio + i / rate`, las de una ráfaga nacen juntas
en su instante, y su vida, velocidad, dirección, tamaño, color y giro salen de
un generador con semilla indexado por `(seed, i)`. Con gravedad y arrastre
lineal `k`, la posición es `p0 + v0·(1 − e^(−k·t))/k` más el término exacto de
la gravedad. Así un seek muestra exactamente lo mismo que la reproducción, la
exportación coincide con la vista previa y cada fotograma solo evalúa las
partículas vivas en ese instante.

El emisor es un `Drawable`: su opacidad, sus fundidos y sus transformaciones
se aplican a todas sus partículas. Las partículas se dibujan en coordenadas de
escena, así que mover el emisor se hace con `Emitter.at(...)`, no con
`move_to`.

#api-entry(
  name: "Fx.particles",
  kind: "method",
  signature: "scene.fx.particles(emitter=None, *, rate=30.0, duration=None, lifetime=(0.6, 1.2), speed=(1.0, 2.0), direction=pi/2, spread=tau, gravity=(0, 0), drag=0.0, size=(0.03, 0.06), size_end=1.0, fade=0.3, spin=0.0, flutter=0.0, shape=\"circle\", color=WHITE, seed=0) -> Drawable",
  params: (
    (name: "emitter", type: "Emitter | (x, y) | Drawable | None", default: "(0, 0)", desc: [De dónde salen las partículas. Un punto o un objeto equivalen a `Emitter.point().at(...)`.]),
    (name: "rate", type: "float", default: "30.0", desc: [Partículas por segundo desde el cursor de la declaración; `0` solo emite ráfagas.]),
    (name: "duration", type: "float | None", default: "None", desc: [Segundos de emisión continua; `None` no se detiene.]),
    (name: "lifetime", type: "float | (low, high)", default: "(0.6, 1.2)", desc: [Vida de cada partícula en segundos; positiva.]),
    (name: "speed", type: "float | (low, high)", default: "(1.0, 2.0)", desc: [Velocidad inicial en unidades por segundo.]),
    (name: "direction", type: "float", default: "pi/2", desc: [Dirección media en radianes (hacia arriba).]),
    (name: "spread", type: "float", default: "tau", desc: [Ángulo completo del cono de direcciones.]),
    (name: "gravity", type: "(x, y)", default: "(0, 0)", desc: [Aceleración constante, en unidades por segundo al cuadrado.]),
    (name: "drag", type: "float", default: "0.0", desc: [Arrastre lineal por segundo; frena cada partícula hacia su velocidad terminal.]),
    (name: "size", type: "float | (low, high)", default: "(0.03, 0.06)", desc: [Diámetro o lado, en unidades de escena.]),
    (name: "size_end", type: "float", default: "1.0", desc: [Factor de tamaño al final de cada vida; `0` encoge hasta desaparecer.]),
    (name: "fade", type: "float", default: "0.3", desc: [Fracción final de cada vida en la que la partícula se desvanece, entre 0 y 1.]),
    (name: "spin", type: "float | (low, high)", default: "0.0", desc: [Velocidad de giro en radianes por segundo; un número gira en ambos sentidos hasta ese valor.]),
    (name: "flutter", type: "float", default: "0.0", desc: [Amplitud del vaivén lateral, en unidades.]),
    (name: "shape", type: "str", default: "\"circle\"", desc: [`"circle"`, `"square"`, `"rect"` (tira 2:1), `"triangle"` o `"streak"` (chispa estirada según su velocidad).]),
    (name: "color", type: "ColorLike | Sequence[ColorLike] | Brush", default: "WHITE", desc: [Un color, una lista de la que cada partícula elige uno, o un degradado `Brush` a lo largo del cual cada partícula toma un color.]),
    (name: "seed", type: "int", default: "0", desc: [La misma semilla da las mismas partículas.]),
  ),
  returns: (type: "Drawable", desc: [El emisor.]),
  desc: [Los rangos aceptan un número o un par `(low, high)` y cada partícula elige dentro de ellos. Las ráfagas se añaden con `Drawable.burst` y `animate.burst`. Valores no finitos o fuera de rango, más de 16 colores, `rate * lifetime` por encima de 100 000, una forma desconocida o un objeto de otra escena lanzan `ValueError`.],
)[
```python
# output: preview.webp
# show-code: true
import math
from gaanim import GOLD, ORANGE, RED, Brush, Emitter, Scene

scene = Scene(frame=(16, 9), background="#0b1020")
logo = scene.geometry.star(5, 0.6, 0.25).fill(GOLD)
sparks = scene.fx.particles(
    emitter=Emitter.circle(radius=0.2).at(logo),
    rate=60, lifetime=(0.6, 1.2), speed=(2.0, 4.0), spread=math.tau,
    gravity=(0, -3), drag=0.8, size=(0.03, 0.08), shape="streak",
    color=Brush.linear([GOLD, ORANGE, RED], start=(0, 0), end=(1, 0)), seed=9,
)
scene.play([logo.animate.move_to(3, 0).duration(1.5)])
scene.play([sparks.animate.burst(80)])
scene.render()
```
]

#api-entry(
  name: "Fx.confetti",
  kind: "method",
  signature: "scene.fx.confetti(origin=None, count=120, *, seed=0, colors=None, speed=(6, 10), direction=pi/2, spread=0.9, gravity=(0, -6), lifetime=(2.6, 3.6), size=(0.12, 0.2)) -> Drawable",
  desc: [Un _preset_ de `Fx.particles`: lanza `count` tiras de papel desde `origin` en el cursor, hacia `direction` dentro de un cono de `spread` radianes. Giran, se balancean y caen con `gravity` y arrastre, en una paleta festiva salvo que pases `colors`. Con `count=0` no lanza nada hasta `burst` o `animate.burst`, que lanzan más del mismo confeti. La misma `seed` lanza el mismo confeti. Un `count` por encima de 100 000 o valores no válidos lanzan `ValueError`.],
)[
```python
# output: preview.webp
# show-code: true
from gaanim import Scene

scene = Scene(frame=(16, 9), background="#101828")
confetti = scene.fx.confetti(origin=(0, -4), count=120, seed=2)
scene.wait(3)
scene.render()
```
]

#api-entry(
  name: "Emitter",
  kind: "class",
  signature: "Emitter.point() · circle(radius, *, edge=False) · rect(width, height) · line(length, angle=0.0) · at(target, *, offset=(0, 0))",
  desc: [De dónde salen las partículas de `Fx.particles`. `point`: todas del mismo punto. `circle`: puntos uniformes dentro de un disco, o sobre su borde con `edge`. `rect`: puntos uniformes dentro de un rectángulo. `line`: puntos uniformes sobre un segmento girado `angle` radianes. `at` devuelve el mismo emisor centrado en un punto `(x, y)` o siguiendo un objeto, desplazado `offset`: cada partícula sale de donde estaba el objeto al nacer ella, así que un objeto que se mueve deja una estela. Dimensiones negativas o no finitas lanzan `ValueError`; un destino que no sea un punto ni un objeto lanza `TypeError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
snow = scene.fx.particles(Emitter.rect(16, 0.1).at((0, 4.6)), direction=-1.57, spread=0.3, speed=(0.5, 1.0), lifetime=(8, 10), rate=20, fade=0.1)
print(Emitter.circle(0.2, edge=True).at((1, 2)))
```
]

#api-entry(
  name: "Drawable.burst",
  kind: "method",
  signature: "burst(count) -> Drawable",
  desc: [Emite `count` partículas a la vez desde un emisor de `scene.fx` en el cursor, sin moverlo; antes del primer `scene.play` la ráfaga ocurre en el instante de la declaración. Un `count` menor que 1 o mayor que 100 000, o un objeto que no sea un emisor, lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
dust = scene.fx.particles((0, -2), rate=0, speed=(0.5, 1.5), lifetime=(1, 2))
dust.burst(40)
scene.wait(2)
```
]

#api-entry(
  name: "Anim.burst",
  kind: "method",
  signature: "animate.burst(count) -> Anim",
  desc: [Emite `count` partículas a la vez cuando empieza la animación. Si no fijas `duration`, la animación dura la vida más larga de las partículas, así que el cursor espera a que se apaguen. No se combina con destinos de propiedad ni con otro efecto en el mismo `Anim`. Los mismos errores que `Drawable.burst`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
sparks = scene.fx.particles((0, 0), rate=0, speed=(2, 4), color=[GOLD, RED], seed=9)
scene.play([sparks.animate.burst(80)])
```
]

== Falloffs: influencia por instancia <falloffs>

Un `Falloff` es un valor por instancia calculado a partir de su posición en el
grupo, su distancia a un objetivo o un ruido con semilla. `Drawable.drive` lo
conecta a un canal de todos los miembros de un grupo, así que un solo
movimiento del cursor escala, tiñe o gira cientos de elementos. Se evalúa en
Rust por miembro y fotograma, sin llamar a Python, y es función pura del
tiempo de la línea de tiempo: un seek cae en el mismo fotograma que la
reproducción. Los valores autorados no se tocan: el efecto se suma o multiplica
por encima, como `Updater.wiggle`.

Los falloffs se combinan con `+`, `-` y `*` (con números u otros falloffs),
`maximum` y `minimum`, como los modos de combinación de Cavalry.

#api-entry(
  name: "Falloff.distance",
  kind: "factory",
  params: (
    (name: "target", type: "Drawable | tuple[float, float]", default: none, desc: [Objetivo: un objeto, que se sigue allí donde lo lleven sus animaciones, o un punto `(x, y)`.]),
    (name: "radius", type: "float", default: "2.0", desc: [Distancia, en unidades de escena, a la que la influencia llega a 0.]),
    (name: "falloff", type: "\"linear\" | \"smooth\" | \"sharp\" | \"round\"", default: "\"smooth\"", desc: [Forma de la caída: lineal, suave (smoothstep), concentrada junto al objetivo o que llega lejos.]),
  ),
  returns: (type: "Falloff", desc: [1 en el objetivo y 0 a `radius` y más allá.]),
  desc: [Un `radius` no positivo o no finito, o una forma desconocida, lanza `ValueError`; un objetivo de otro tipo lanza `TypeError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>cursor = scene.geometry.dot(0.1).move_to(-3, 0)
near = Falloff.distance(cursor, radius=2.0, falloff="smooth")
```
]

#api-entry(
  name: "Falloff.index",
  kind: "factory",
  params: (
    (name: "easing", type: "Easing | None", default: "None", desc: [Curva que da forma a la rampa.]),
    (name: "reverse", type: "bool", default: "False", desc: [Cuenta desde el último miembro.]),
  ),
  returns: (type: "Falloff", desc: [0 para el primer miembro y 1 para el último.]),
  desc: [Un grupo de un solo miembro da 0.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
fade_in_order = Falloff.index(easing=Easing.SMOOTH).remap(0.2, 1.0)
```
]

#api-entry(
  name: "Falloff.linear",
  kind: "factory",
  params: (
    (name: "start, end", type: "Drawable | tuple[float, float]", default: none, desc: [Extremos de la línea, objetos o puntos.]),
    (name: "falloff", type: "str", default: "\"linear\"", desc: [Forma de la rampa, como en `Falloff.distance`.]),
  ),
  returns: (type: "Falloff", desc: [0 en `start`, 1 en `end` y proporcional entre ambos.]),
  desc: [Los miembros antes de `start` reciben 0 y los que pasan de `end` reciben 1: al mover un extremo, una ola cruza el grupo.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
wave = Falloff.linear((-6, 0), (6, 0), falloff="smooth")
```
]

#api-entry(
  name: "Falloff.noise",
  kind: "factory",
  params: (
    (name: "frequency", type: "float", default: "0.5", desc: [Rapidez con que el campo se desplaza en el tiempo.]),
    (name: "scale", type: "float", default: "0.5", desc: [Ciclos de ruido por unidad de escena: los vecinos reciben valores parecidos.]),
    (name: "octaves", type: "int", default: "1", desc: [Capas de detalle, de 1 a 8.]),
    (name: "seed", type: "int", default: "0", desc: [Semilla: la misma da el mismo campo.]),
  ),
  returns: (type: "Falloff", desc: [Ruido simplex en `[0, 1]` sobre la posición de cada miembro y el tiempo.]),
  desc: [Valores fuera de rango lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
sway = Falloff.noise(frequency=0.4, seed=2).remap(-0.3, 0.3)
```
]

#api-entry(
  name: "Falloff.constant",
  kind: "factory",
  params: ((name: "value", type: "float", default: none, desc: [Valor finito.]),),
  returns: (type: "Falloff", desc: [El mismo valor para todos los miembros.]),
  desc: [Sirve para combinar: `near.maximum(Falloff.constant(0.3))`. Un valor no finito lanza `ValueError`.],
)[
```python
>>>from gaanim import *
half = Falloff.constant(0.5)
```
]

#api-entry(
  name: "Falloff.source",
  kind: "factory",
  params: ((name: "value", type: "Computed", default: none, desc: [Un `Computed` que depende solo del tiempo: una señal de audio, `scene.noise` o `scene.time`.]),),
  returns: (type: "Falloff", desc: [Su valor, el mismo para todos los miembros.]),
  desc: [Lleva al `drive` una señal del tiempo, por ejemplo para que el color siga al audio. Un `Computed` que lee un `Parameter` lanza `ValueError`. Ver #link("/referencia/audio/")[Audio].],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dots = scene.geometry.group([scene.geometry.circle(0.2).move_to(x, 0) for x in range(-3, 4)])
bajo = scene.media.audio("assets/ritmo.ogg").band(20, 150, smoothing=0.5)
dots.drive("fill", Falloff.source(bajo).gradient(BLUE, GOLD))
```
]

#api-entry(
  name: "Falloff.remap",
  kind: "method",
  signature: "remap(low, high) -> Falloff",
  params: ((name: "low, high", type: "float", default: none, desc: [Valores finitos: 0 se convierte en `low` y 1 en `high`.]),),
  returns: (type: "Falloff", desc: [Un falloff nuevo.]),
  desc: [`near.remap(1.0, 1.8)` escala de 1 a 1.8 conforme el miembro se acerca al objetivo. `Falloff.invert()` devuelve `1 - valor`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>near = Falloff.distance((0, 0), radius=2)
grow = near.remap(1.0, 1.8)
far = near.invert()
```
]

#api-entry(
  name: "Falloff.gradient",
  kind: "method",
  signature: "gradient(*colors) -> FalloffColor",
  params: ((name: "colors", type: "ColorLike", default: none, desc: [Al menos dos colores, repartidos a partes iguales: 0 es el primero y 1 el último.]),),
  returns: (type: "FalloffColor", desc: [El falloff convertido en color, para `drive(\"fill\", ...)`.]),
  desc: [Menos de dos colores lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>near = Falloff.distance((0, 0), radius=2)
heat = near.gradient(BLUE, GOLD)
```
]

#api-entry(
  name: "Falloff.maximum / minimum",
  kind: "method",
  signature: "maximum(other) -> Falloff · minimum(other) -> Falloff",
  params: ((name: "other", type: "Falloff | float", default: none, desc: [Con quien se combina.]),),
  returns: (type: "Falloff", desc: [El mayor o el menor de los dos valores, miembro a miembro.]),
  desc: [Un operando de otro tipo lanza `TypeError`. `a + b`, `a - b` y `a * b` combinan igual.],
)[
```python
>>>from gaanim import *
>>>a = Falloff.distance((-2, 0), radius=2)
>>>b = Falloff.distance((2, 0), radius=2)
both = a.maximum(b)
sum_of = a + b
```
]

#api-entry(
  name: "Drawable.drive",
  kind: "method",
  signature: "drive(channel, value) -> None",
  params: (
    (name: "channel", type: "\"scale\" | \"rotation\" | \"opacity\" | \"x\" | \"y\" | \"fill\"", default: none, desc: [Canal: `scale` y `opacity` multiplican el valor autorado, `rotation` suma radianes, `x` e `y` suman unidades de escena y `fill` sustituye el color de relleno.]),
    (name: "value", type: "Falloff | FalloffColor", default: none, desc: [Un `Falloff` para los canales numéricos; el `FalloffColor` de `Falloff.gradient` para `fill`.]),
  ),
  returns: (type: "None", desc: [Se aplica desde el cursor de la línea de tiempo.]),
  desc: [Sobre un grupo (por ejemplo el de `scene.geometry.duplicate`) actúa sobre cada miembro; sobre un objeto suelto, sobre él mismo. Varios `drive` sobre un canal se combinan. `clear_drive()` los termina en el cursor. Un canal desconocido lanza `ValueError`, un valor del tipo equivocado lanza `TypeError` y un objetivo de otra escena lanza `ValueError`.],
)[
```python
# output: preview.webp
# show-code: true
import math
from gaanim import BLUE, GOLD, WHITE, Distribution, Easing, Falloff, Scene

scene = Scene(frame=(16, 9), background="#0f172a")
tip = scene.geometry.regular_polygon(3, 0.17).fill(BLUE).no_stroke()
grid = scene.geometry.duplicate(tip, Distribution.grid(20, 12, 0.7))
cursor = scene.geometry.dot(0.12).fill(WHITE).move_to(-6.5, 0)

near = Falloff.distance(cursor, radius=2.5, falloff="smooth")
grid.drive("scale", near.remap(1.0, 1.9))
grid.drive("fill", near.gradient(BLUE, GOLD))
grid.drive("opacity", Falloff.index(easing=Easing.SMOOTH).remap(0.35, 1.0))
grid.look_at(cursor, offset=-math.pi / 2)  # la punta mira al cursor

scene.play([cursor.animate.move_to(6.5, 0).duration(2.5).easing(Easing.SMOOTH)])
scene.render()
```
]

#api-entry(
  name: "Drawable.look_at",
  kind: "method",
  signature: "look_at(target, *, offset=0.0) -> None",
  params: (
    (name: "target", type: "Drawable | tuple[float, float]", default: none, desc: [Hacia dónde mira: un objeto, que se sigue allí donde vaya, o un punto.]),
    (name: "offset", type: "float", default: "0.0", desc: [Radianes que se suman, para formas que apuntan hacia otro lado (un triángulo apunta hacia arriba: usa `-math.pi / 2`).]),
  ),
  returns: (type: "None", desc: [Se aplica desde el cursor de la línea de tiempo.]),
  desc: [Gira el objeto, o cada miembro de un grupo, para que su eje x apunte al objetivo. Se suma al giro autorado y a los `drive("rotation", ...)`. Un objetivo de otro tipo lanza `TypeError` y uno de otra escena `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>cursor = scene.geometry.dot(0.1).move_to(2, 1)
>>>needles = scene.geometry.duplicate(scene.geometry.line(length=0.4), Distribution.grid(6, 4, 0.8))
needles.look_at(cursor)
scene.render()
```
]

#api-entry(
  name: "Drawable.clear_drive",
  kind: "method",
  signature: "clear_drive() -> None",
  returns: (type: "None", desc: [Termina en el cursor todos los `drive` y `look_at` del objeto o de los miembros del grupo.]),
  desc: [Los `drive` dejan de sumar su desplazamiento, así que los valores autorados vuelven a verse desde ese instante. Un `look_at` deja el objeto girado como estaba en el cursor: ese giro, medido sobre las posiciones autoradas, pasa a su rotación (si el objetivo solo lo mueve un updater, puede quedar un poco desviado). Lo anterior no cambia.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>dots = scene.geometry.duplicate(scene.geometry.dot(0.1), Distribution.grid(4, 3, 0.5))
>>>dots.drive("scale", Falloff.index().remap(1.0, 2.0))
scene.wait(1)
dots.clear_drive()
scene.render()
```
]

== Transformaciones 3D

#experimental()

Los mismos destinos en tres ejes, para objetos en el espacio de una cámara en
perspectiva. Las rotaciones de Euler usan orden XYZ y radianes.

#api-entry(
  name: "Anim.move_to_3d",
  kind: "method",
  params: ((name: "x, y, z", type: "ScalarSource", default: none, desc: [Posición de destino.]),),
  returns: (type: "Anim", desc: [Movimiento a una posición 3D.]),
  none,
)

#api-entry(
  name: "Anim.shift_by_3d",
  kind: "method",
  params: ((name: "dx, dy, dz", type: "float", default: none, desc: [Desplazamiento en unidades de escena.]),),
  returns: (type: "Anim", desc: [Movimiento relativo en 3D.]),
  none,
)

#api-entry(
  name: "Anim.rotate_to_3d",
  kind: "method",
  params: ((name: "x, y, z", type: "ScalarSource", default: none, desc: [Orientación de Euler XYZ absoluta, en radianes, compuesta como en `Drawable.rotate_to_3d`.]),),
  returns: (type: "Anim", desc: [Giro a una orientación.]),
  none,
)

#api-entry(
  name: "Anim.orient_3d",
  kind: "method",
  params: ((name: "x_axis, y_axis", type: "tuple[float, float, float]", default: none, desc: [Direcciones del mundo de los ejes x e y locales, como en `Drawable.orient_3d`.]),),
  returns: (type: "Anim", desc: [Giro por el camino más corto hasta esa orientación.]),
  desc: [Ejes nulos, no finitos o paralelos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
card = scene.geometry.rect(3, 2).in_3d()
scene.play(card.animate.orient_3d((0, 0, -1), (-1, 0, 0)), duration=1.5)
```
]

#api-entry(
  name: "Anim.rotate_by_3d",
  kind: "method",
  params: (
    (name: "axis", type: "\"x\" | \"y\" | \"z\"", default: none, desc: [Eje de giro; otro valor lanza `ValueError`.]),
    (name: "radians", type: "float", default: none, desc: [Ángulo relativo.]),
  ),
  returns: (type: "Anim", desc: [Giro relativo alrededor de un eje.]),
  none,
)

#api-entry(
  name: "Anim.scale_to_3d",
  kind: "method",
  params: ((name: "x, y, z", type: "ScalarSource", default: none, desc: [Escala absoluta por eje.]),),
  returns: (type: "Anim", desc: [Cambio de escala por eje.]),
  none,
)

#api-entry(
  name: "Anim.scale_by_3d",
  kind: "method",
  params: ((name: "x, y, z", type: "float", default: none, desc: [Factores que multiplican la escala de cada eje.]),),
  returns: (type: "Anim", desc: [Cambio de escala relativo por eje.]),
  none,
)

#api-entry(
  name: "Anim.material",
  kind: "method",
  params: ((name: "material", type: "Material3D", default: none, desc: [Material de destino.]),),
  returns: (type: "Anim", desc: [Interpolación del material.]),
  desc: [Solo en una `Primitive3D`. Color, color emisivo, rugosidad, metalicidad e intensidad de emisión se interpolan de forma determinista y los extremos exactos se restauran al buscar. En una malla, `write()` lanza `TypeError`: usa `create()`, que crece desde el centro mientras aparece.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.camera.look_at(eye=(4, 3, 5), target=(0, 0, 0))
cube = scene.geometry.cube(1.5).material(Material3D.matte(BLUE))
scene.play(cube.animate.material(Material3D.metal(GOLD)).rotate_by_3d("y", 1.2).duration(1.2))
```
]

== Transiciones entre segmentos

`Transition` describe el paso de un segmento al siguiente en
`scene.segment(...)` o `scene.link(...)`. Todas salvo `cut` aceptan `easing=`,
con cualquier `Easing`, incluidos los resortes que se pasan del destino, y
todas aceptan `overlay=`, un `Overlay` dibujado encima del corte. Ninguna de
las dos opciones cambia la duración de los segmentos. Sin `easing`,
`cross_fade`, `fade_through` y `zoom_through` avanzan de forma lineal,
`morph` y `magic_move` se mueven con `Easing.SMOOTH` y funden de forma lineal,
y los revelados vectoriales (`wipe`, `clock_wipe`, `iris`, `blinds`, `push` y
`slide`) usan `Easing.SMOOTH`. Con un resorte o una curva de retroceso, el
movimiento se pasa del destino y vuelve, pero los fundidos siguen la curva
sin retroceder: una vez pasado el destino, el fundido ha terminado.

Todas aceptan también `sound=`, la ruta de un efecto de sonido (relativa a la
carpeta de assets) que suena una vez, con volumen 1, cuando empieza la
transición, es decir, al inicio del segmento al que entra. Se mezcla como
`scene.media.audio` en la vista previa y en MP4/WebM y no cambia ninguna
duración; consulta #link("/referencia/audio/")[Audio].

Los revelados vectoriales recortan ambos segmentos con caminos animados dentro
del marco visible de la cámara: el entrante se ve dentro de la región revelada
y el saliente en el resto; si los fondos son distintos, el entrante se revela
con la misma forma. Son geometría vectorial, sin texturas intermedias, así que
la transición es nítida a cualquier resolución y un seek reproduce exactamente
el mismo fotograma. Los objetos persistentes (`scene.persist`) no se recortan
ni se desplazan.

#api-entry(
  name: "Transition.cut",
  kind: "factory",
  params: ((name: "overlay", type: "Overlay | None", default: "None", desc: [Capa dibujada sobre el corte.]),),
  returns: (type: "Transition", desc: [Cambio instantáneo.]),
  none,
)

#api-entry(
  name: "Transition.cross_fade",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "easing, overlay", type: "Easing | None, Overlay | None", default: "None", desc: [Comunes a todas las transiciones.]),
  ),
  returns: (type: "Transition", desc: [Fundido cruzado.]),
  desc: [El segmento saliente se desvanece mientras aparece el entrante.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("detalle", Transition.cross_fade(0.4))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.fade_through",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "color", type: "Color", default: none, desc: [Color intermedio.]),
  ),
  returns: (type: "Transition", desc: [Fundido a través de un color.]),
  desc: [Funde a `color` durante la primera mitad y desde él al segmento entrante en la segunda.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("capítulo 2", Transition.fade_through(1.0, BLACK))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.slide",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "direction", type: "str", default: none, desc: [Movimiento del marco entrante: `"left"`, `"right"`, `"up"` o `"down"`.]),
  ),
  returns: (type: "Transition", desc: [El entrante se desliza sobre el saliente.]),
  desc: [El segmento saliente queda quieto y el entrante lo cubre al recorrer un ancho o un alto de marco. Usa `push` para mover los dos. Otra dirección lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.assets.assets_dir("assets")
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("detalle", Transition.slide(0.5, "left", sound="whoosh.wav"))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.push",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "direction", type: "str", default: "\"up\"", desc: [Movimiento de ambos marcos: `"left"`, `"right"`, `"up"` o `"down"`.]),
  ),
  returns: (type: "Transition", desc: [Empuje.]),
  desc: [El segmento entrante empuja al saliente fuera del marco: ambos se desplazan un ancho o un alto de marco y cada uno queda recortado a su propio marco.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("siguiente", Transition.push(0.5, direction="up"))
scene.wait(1)
scene.segment("final", Transition.slide(0.5, "left", easing=Easing.spring(bounce=0.2)))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.shader",
  kind: "factory",
  params: (
    (name: "source", type: "str | os.PathLike", default: none, desc: [WGSL en línea o un archivo `.wgsl` (una ruta relativa se busca en el directorio de trabajo, luego en la carpeta `assets` del script y luego junto a él) que define `fn transition(uv: vec2<f32>) -> vec4<f32>`.]),
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "uniforms", type: "Mapping[str, float | Parameter | Computed] | None", default: "None", desc: [Campos de `gaanim_uniforms`: los números son fijos; un `Parameter`, `Variable`, `Computed`, `scene.time` o una señal de audio de la misma escena se evalúa en cada fotograma de la transición, así que puede latir con el bombo. Los paquetes `.gaanim` guardan los valores.]),
  ),
  returns: (type: "Transition", desc: [Transición por shader.]),
  desc: [Dibuja cada segmento por separado, con su fondo, y los mezcla en la GPU, como gl-transitions. La función lee `gaanim_from(uv)` (saliente), `gaanim_to(uv)` (entrante), `progress` (de 0 a 1, lineal salvo `easing=`), `gaanim_resolution()` y `gaanim_time()`; `uv` vale (0, 0) arriba a la izquierda del cuadro. Los objetos persistentes y el `overlay` quedan nítidos encima. WGSL o nombres de uniform inválidos lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("antes")
>>>scene.wait(1)
mezcla = Transition.shader(
    "fn transition(uv: vec2<f32>) -> vec4<f32> { return mix(gaanim_from(uv), gaanim_to(uv), progress); }",
    0.6,
)
scene.segment("despues", mezcla)
scene.wait(1)
```
]

#api-entry(
  name: "Transition.preset",
  kind: "factory",
  params: (
    (name: "name", type: "str", default: none, desc: [`"cross_zoom"`, `"directional_warp"`, `"ripple"`, `"glitch_displace"` o `"luma"`.]),
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "image / invert", type: "str | os.PathLike | None / bool", default: "None / False", desc: [Solo `luma`: mapa en escala de grises (reducido a 256 px como mucho; una ruta relativa se busca como en `source`); el segmento entrante aparece primero donde es más oscuro, o más claro con `invert=True`.]),
    (name: "**settings", type: "float | int", default: none, desc: [`bands` y `seed` son enteros; los demás, números reales. `cross_zoom`: `strength=0.4`. `directional_warp`: `dx=1`, `dy=0` (y hacia arriba), `smoothness=0.5`. `ripple`: `amplitude=100`, `speed=50`. `glitch_displace`: `strength=0.5`, `bands=24`, `seed=0`. `luma`: `softness=0.1`.]),
  ),
  returns: (type: "Transition", desc: [Transición por shader incorporada.]),
  desc: [Un nombre o un ajuste desconocidos, `image` en otro preset o `luma` sin imagen lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("antes")
>>>scene.wait(1)
scene.segment("despues", Transition.preset("directional_warp", 0.8, dx=0, dy=1))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.zoom_through",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "center", type: "tuple[float, float]", default: "(0.0, 0.0)", desc: [Punto de la escena hacia el que se acerca.]),
    (name: "max_zoom", type: "float", default: "4.0", desc: [Zoom máximo, en el corte.]),
  ),
  returns: (type: "Transition", desc: [Zoom a través del corte.]),
  desc: [Acerca la cámara a un punto del segmento saliente y la aleja en el entrante; útil cuando un detalle presenta la sección siguiente.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("detalle", Transition.zoom_through(1.0, center=(2, 1), max_zoom=4))
scene.wait(1)
```
]

#api-entry(
  name: "Transition.morph",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "pairs", type: "Sequence[tuple[Drawable, Drawable]]", default: "()", desc: [Parejas `(origen, destino)`: el origen en el segmento saliente y el destino en el entrante.]),
  ),
  returns: (type: "Transition", desc: [Continuidad de objetos a través del corte.]),
  desc: [Cada pareja comparte una caja que viaja de la caja del origen a la del destino, mientras el destino aparece en la primera mitad y el origen desaparece en la segunda: se lee como un solo objeto que cambia de lugar, tamaño, color y forma. El resto del contenido hace un fundido cruzado. Las parejas se resuelven al compilar, así que se pasan a #link("/referencia/scene/#api-scene-link")[`scene.link`] cuando existen los dos segmentos. Una duración no positiva, un objeto emparejado consigo mismo o repetido en un lado lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
overview = scene.segment("Resumen")
card = scene.geometry.rect(3, 2).fill(BLUE).move_to(-4, 0)
scene.wait(1)
detail = scene.segment("Detalle")
panel = scene.geometry.rect(12, 6).fill(BLUE)
scene.wait(1)
scene.link(overview, detail, Transition.morph(0.8, pairs=[(card, panel)]))
```
]

#api-entry(
  name: "Transition.magic_move",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "key", type: "str", default: "\"name\"", desc: [`"name"` empareja los nombres de `Drawable.named` (o el `id` de una parte SVG sin nombre); `"id"`, solo los `id` SVG.]),
    (name: "easing, overlay", type: "Easing | None, Overlay | None", default: "None", desc: [Comunes a todas las transiciones.]),
  ),
  returns: (type: "Transition", desc: [`Transition.morph` con parejas por clave.]),
  desc: [Como `Transition.morph`, pero las parejas se buscan al compilar entre los objetos de los dos segmentos que comparten clave: los de primer nivel y los miembros de sus grupos, donde un grupo con clave se mueve entero. Las claves repetidas se emparejan en orden de declaración y se ignoran los objetos ocultos al final del segmento saliente, como el origen de un `magic_move` terminado. El resto hace un fundido cruzado. Para claves calculadas con una función, usa `magic_move`. Una duración no positiva o una clave desconocida lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
scene.segment("v1")
scene.geometry.rect(3, 2).fill(BLUE).move_to(-4, 0).named("card")
scene.wait(1)
scene.segment("v2", transition=Transition.magic_move(0.8, key="name"))
scene.geometry.rect(8, 5).fill(GOLD).named("card")
scene.wait(1)
```
]

#api-entry(
  name: "Transition.wipe",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "direction", type: "str", default: "\"left\"", desc: [Sentido en que viaja el borde: `left`, `right`, `up`, `down` o una diagonal como `up_left`. Con `"left"` el revelado empieza en el lado derecho.]),
    (name: "feather", type: "float", default: "0.1", desc: [Ancho del borde suave como fracción del recorrido, en `[0, 1]`; `0` da un borde duro.]),
  ),
  returns: (type: "Transition", desc: [Barrido lineal.]),
  desc: [Un borde recto cruza el marco y descubre el segmento entrante. El borde suave es una rampa de alfa vectorial. Una duración no positiva, una dirección desconocida o un `feather` fuera de `[0, 1]` lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("detalle", Transition.wipe(0.6, direction="left", feather=0.1))
```
]

#api-entry(
  name: "Transition.clock_wipe",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "start_angle", type: "float", default: "90.0", desc: [Grados en sentido antihorario desde +x; `90` empieza a las doce.]),
  ),
  returns: (type: "Transition", desc: [Barrido radial.]),
  desc: [Una aguja gira en sentido horario alrededor del centro del marco y deja ver el segmento entrante en el sector recorrido.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("resumen", Transition.clock_wipe(0.8, start_angle=90))
```
]

#api-entry(
  name: "Transition.iris",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "center", type: "tuple[float, float]", default: "(0.0, 0.0)", desc: [Centro del iris en unidades de escena.]),
    (name: "shape", type: "str | Drawable", default: "\"circle\"", desc: [`circle`, `diamond`, `square`, `star` o un `Drawable` cuyo contorno vectorial se usa como plantilla.]),
  ),
  returns: (type: "Transition", desc: [Iris que crece hasta cubrir el marco.]),
  desc: [La forma crece desde `center` hasta que el segmento entrante ocupa todo el marco. Un `Drawable` se centra en su caja; se sigue dibujando en su propio segmento, así que conviene ocultarlo si solo sirve de plantilla. Uno sin camino vuelve al círculo. Un nombre desconocido lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("zoom", Transition.iris(0.7, center=(2, 1), shape="star"))
```
]

#api-entry(
  name: "Transition.blinds",
  kind: "factory",
  params: (
    (name: "duration", type: "float", default: none, desc: [Segundos, positivo.]),
    (name: "count", type: "int", default: "8", desc: [Número de lamas, entre 1 y 512.]),
    (name: "angle", type: "float", default: "0.0", desc: [Inclinación de las lamas en grados; `0` son lamas horizontales que se abren hacia abajo.]),
  ),
  returns: (type: "Transition", desc: [Persiana veneciana.]),
  desc: [Todas las lamas se abren a la vez y en la misma fracción.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("datos", Transition.blinds(0.6, count=8, angle=0))
```
]

#api-entry(
  name: "Overlay.flash",
  kind: "factory",
  params: (
    (name: "color", type: "Color | None", default: "None", desc: [Color del destello; blanco si se omite.]),
    (name: "duration", type: "float", default: "0.2", desc: [Segundos, positivo.]),
  ),
  returns: (type: "Overlay", desc: [Capa para `overlay=` de cualquier `Transition`.]),
  desc: [Cubre el marco con un color que sube durante la primera mitad y se apaga en la segunda, centrado en el punto medio de la transición (en `cut`, en el propio corte).],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("impacto", Transition.cut(overlay=Overlay.flash(WHITE, 0.15)))
```
]

#api-entry(
  name: "Overlay.light_leak",
  kind: "factory",
  params: (
    (name: "seed", type: "int", default: "0", desc: [Semilla de la disposición de las manchas de luz.]),
    (name: "hue", type: "float", default: "0.1", desc: [Tono base en vueltas: `0.1` naranja cálido, `0.6` azul.]),
    (name: "duration", type: "float", default: "0.8", desc: [Segundos, positivo.]),
    (name: "intensity", type: "float", default: "0.8", desc: [Brillo máximo, en `[0, 4]`.]),
  ),
  returns: (type: "Overlay", desc: [Capa para `overlay=`.]),
  desc: [Manchas de luz suaves en modo pantalla (`screen`) que derivan por el marco alrededor del corte. Es función pura del tiempo y de la semilla, así que la previsualización, los seeks y la exportación coinciden. Valores fuera de rango lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("cálido", Transition.cross_fade(0.4, overlay=Overlay.light_leak(seed=2, hue=0.1)))
```
]
