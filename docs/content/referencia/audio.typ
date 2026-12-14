#import "../../components/section.typ": docs-chapter
#import "../../components/api.typ": api-entry

#show: docs-chapter.with(
  title: "Audio",
  description: "Pistas sincronizadas, efectos de sonido anclados, narración grabada en el editor y mezcla en la exportación de video",
  route: "/referencia/audio/",
)

= Audio

Música, efectos y narración sincronizados con la línea de tiempo. Declaras una
pista con `scene.media.audio(...)` y la activas con `scene.play([pista])`. La
vista previa la reproduce siguiendo el reloj de la escena (pausa, seek y
velocidad incluidos) y la exportación a MP4 o WebM la mezcla con el video.

== Pistas de audio

Archivos de sonido que empiezan en el cursor donde los activas.

#api-entry(
  name: "MediaLibrary.audio",
  kind: "factory",
  params: ((name: "path", type: "str", default: none, desc: [Archivo de audio; una ruta relativa usa la carpeta de assets, igual que imágenes y SVG.]), (name: "duration", type: "float | None", default: "None", desc: [Recorta la pista y la hace participar en la duración del lote. Sin ella, la pista suena de fondo sin alargar la línea de tiempo.]), (name: "end", type: "float | None", default: "None", desc: [Corta la pista en ese segundo del archivo *sin* alargar el lote: música de fondo que suena bajo las escenas siguientes y termina donde quieres. No se combina con `duration`.]), (name: "volume", type: "float", default: "1.0", desc: [Ganancia lineal.]), (name: "fade_in / fade_out", type: "float", default: "0.0", desc: [Fundidos de entrada y salida en segundos; `fade_out` necesita `duration` o `end` y termina justo en el corte.])),
  desc: [Declara una pista validada. La declaración no cambia la línea de tiempo: `scene.play([pista])` fija su inicio en el cursor absoluto de esa llamada. Rutas o tiempos inválidos lanzan `ValueError`.],
)[
```python
from gaanim import Scene

scene = Scene()
scene.assets.assets_dir("assets")

music = scene.media.audio("music.ogg", volume=0.35)
pop = scene.media.audio("pop.wav", duration=0.4, volume=0.8, fade_in=0.02)
scene.play([music])
scene.wait(1.5)
scene.play([pop])

scene.render()
```

Una narración grabada con duración fija alarga el lote y termina con un fundido:

```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
narration = scene.media.audio(
    "narration.m4a",
    duration=7.5,
    volume=0.9,
    fade_in=0.15,
    fade_out=0.25,
)
scene.play([narration])
```

Música de fondo que dura 30 s y se funde al final, mientras la escena sigue
programándose desde el mismo cursor:

```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
musica = scene.media.audio("music.ogg", end=30.0, fade_out=1.5, volume=0.5)
scene.play([musica])  # no mueve el cursor: lo que sigue suena sobre la música
```
]

#api-entry(
  name: "Audio",
  kind: "class",
  signature: "scene.media.audio(...) -> Audio",
  desc: [Declaración de audio ligada a la escena que la creó. Solo se usa pasándola a `scene.play`.],
  none,
)

== Efectos de sonido anclados

Sonidos cortos que se colocan en la línea de tiempo sin `scene.play`. Usan el
mismo mezclador que `scene.media.audio`: suenan en la vista previa (con pausa,
seek y velocidad) y MP4/WebM los mezclan con el video. Un seek al segundo `t`
oye lo mismo que la reproducción continua, porque cada efecto tiene un inicio
absoluto fijado al componer la escena. Ninguno alarga la línea de tiempo ni
mueve el cursor. Hay tres formas de anclarlos:

- `scene.media.sfx(...)`: en un segundo absoluto.
- `anim.sound(...)`: al inicio de una animación. Si la animación se mueve (un
  `delay`, su lugar en una `sequence` o un `stagger`), el sonido se mueve con
  ella.
- `Transition.*(..., sound=...)`: al inicio de la transición, que es el inicio
  del segmento al que entra.

#api-entry(
  name: "MediaLibrary.sfx",
  kind: "method",
  params: ((name: "path", type: "str", default: none, desc: [Archivo de audio; una ruta relativa usa la carpeta de assets.]), (name: "at", type: "float | None", default: "None", desc: [Segundo absoluto de inicio; sin él, el cursor actual (`scene.cursor`).]), (name: "volume", type: "float", default: "1.0", desc: [Ganancia lineal.])),
  returns: (type: "None", desc: [El efecto queda programado de inmediato.]),
  desc: [Coloca un efecto que suena una vez, entero. Un archivo inexistente o un `at` o `volume` negativos o no finitos lanzan `ValueError`. Para que el sonido siga a una animación que puede moverse, usa `Anim.sound`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
>>>title = scene.text("Hola", role="title")
scene.play(title.animate.fade_in())
scene.media.sfx("whoosh.wav", at=scene.cursor)
scene.media.sfx("pop.wav", at=0.25, volume=0.6)
scene.wait(1)
```
]

#api-entry(
  name: "Anim.sound",
  kind: "method",
  params: ((name: "path", type: "str", default: none, desc: [Archivo de audio; una ruta relativa usa la carpeta de assets.]), (name: "volume", type: "float", default: "1.0", desc: [Ganancia lineal.]), (name: "offset", type: "float", default: "0.0", desc: [Segundos desde el inicio de la animación hasta el sonido; negativo lo adelanta.])),
  returns: (type: "Anim", desc: [Una copia con el efecto anclado; una segunda llamada lo reemplaza.]),
  desc: [El sonido empieza cuando empieza la animación resuelta, incluidos su `delay` y su posición en composiciones, y suena una vez, entero, aunque la animación use `repeat`. Una ruta vacía, un `volume` negativo o no finito o un `offset` no finito lanzan `ValueError` al llamarlo; un archivo inexistente o un sonido que empezaría antes de 0 s lanzan `ValueError` desde `scene.play`, que entonces no programa nada.],
)[
```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
title = scene.text("Efectos anclados", role="title")
dot = scene.geometry.circle(0.5).move_to(0, -2)
scene.play(title.animate.write().sound("typing.wav", volume=0.6))
# El pop suena 0.3 s después, con el círculo.
scene.play(dot.animate.grow_from_center().delay(0.3).sound("pop.wav"))
```
]

Una transición con sonido:

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>scene.assets.assets_dir("assets")
>>>scene.segment("intro")
>>>scene.wait(1)
scene.segment("detalle", Transition.slide(0.5, "left", sound="whoosh.wav"))
scene.wait(1)
```

La vista previa reproduce varias pistas a la vez y aplica `volume`, `fade_in` y
`fade_out`. MP4 usa AAC y WebM usa Opus. Las secuencias de imágenes, GIF y WebP
animado rechazan las pistas porque esos formatos no transportan audio.

== Audio de los videos

El audio embebido de un video sigue las mismas reglas que una pista.

`clip = scene.media.video(...)` solo declara el video y `scene.play([clip])`
activa juntos sus fotogramas y su audio; ambos se pausan, recorren y repiten con
la línea de tiempo. `audio=False` silencia el video y `volume` fija su ganancia.
Con `video.segment(start=..., end=...)`, cada fragmento genera una pista finita:
las pausas entre fragmentos son silenciosas aunque el último fotograma siga
visible, y `speed` conserva el tono. Consulta #link("/referencia/medios/")[Medios].

== Audio que anima la escena

Los datos de una pista animan cualquier cosa. `level`, `band` y `pulse`
devuelven un `Computed` del tiempo, entre 0 y 1, que se usa donde se acepta
un número reactivo:
- `scale_to`, `opacity`, `move_to` y `rotate_to`;
- la cámara (`bind_2d`) y los uniforms de los shaders;
- `computed`, `scene.viz.readout` y `fill_level`;
- `Updater.rotate` y `Updater.wiggle`;
- los colores, con `Falloff.source` y `drive("fill", ...)`.

El archivo se analiza una sola vez: los WAV directamente y los demás formatos
con FFmpeg. Cada señal consulta ese análisis donde suena la pista, según su
inicio, así que un salto en la línea de tiempo o una exportación leen lo
mismo que la reproducción. Antes de que la pista suene y después de que
termine, las señales valen 0.

```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
musica = scene.media.audio("assets/ritmo.ogg")
bajo = musica.band(20, 150, smoothing=0.5)
golpe = musica.pulse(decay=0.12)

logo = scene.geometry.star(5, 1, 0.45).fill(GOLD)
logo.scale_to(computed(lambda b: 0.8 + 0.5 * b, inputs=[bajo]))
logo.add_updater(Updater.wiggle(position=computed(lambda p: 0.15 * p, inputs=[golpe])))
puntos = scene.geometry.group([scene.geometry.circle(0.2).move_to(x, -2) for x in range(-3, 4)])
puntos.drive("fill", Falloff.source(bajo).gradient(BLUE, GOLD))

scene.play(musica)
scene.wait(musica.duration)
scene.render()
```

`scene.play(musica)` sin `duration` no alarga el lote: `scene.wait(musica.duration)`
mantiene la escena mientras suena. El ejemplo completo,
#link("https://github.com/PaoloLupo/gaanim/blob/main/examples/audio/signals.py")[`examples/audio/signals.py`],
está en el repositorio de Gaanim; no viene con el paquete instalado.

#api-entry(
  name: "Audio.level",
  kind: "method",
  params: ((name: "smoothing", type: "float", default: "0.0", desc: [En `[0, 1)`: cada cuadro conserva esa parte del anterior, así que cerca de 1 cambia despacio.]), (name: "range_db", type: "float | None", default: "None", desc: [Mide en decibelios, como el oído: 0 a `range_db` dB por debajo de la parte fuerte y 1 en ella. Con `24`, un drop se distingue de un verso más suave.])),
  returns: (type: "Computed", desc: [El volumen donde suena la pista: 0 en silencio, 1 en su parte fuerte.]),
  desc: [Envolvente de volumen (RMS), normalizada al percentil 99 del archivo para que unos pocos picos no aplasten el resto. En una pista masterizada las partes fuertes quedan todas cerca de 1; `range_db` las separa. Un `smoothing` fuera de rango o un `range_db` fuera de `(0, 120]` lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Audio.band",
  kind: "method",
  params: ((name: "low / high", type: "float", default: none, desc: [Banda de frecuencias en Hz: `band(20, 150)` sigue el bajo y `band(2000, 8000)`, los platillos y las sibilantes.]), (name: "smoothing", type: "float", default: "0.0", desc: [Como en `level`.])),
  returns: (type: "Computed", desc: [La amplitud de la banda, de 0 a 1, cada banda respecto a su propia parte fuerte.]),
  desc: [El análisis llega hasta 11 kHz. Una banda con `low >= high`, negativa o por encima de ese rango lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Audio.pulse",
  kind: "method",
  params: (
    (name: "decay", type: "float", default: "0.15", desc: [Segundos en que el pulso cae al 37 % de su valor.]),
    (name: "low / high", type: "float | None", default: "None", desc: [Solo cuentan los golpes de esa banda, en Hz. Indica los dos límites o ninguno.]),
    (name: "threshold / min_gap", type: "float | None / float", default: "None / 0.08", desc: [Los mismos filtros y errores de `beats`.]),
  ),
  returns: (type: "Computed", desc: [1 en cada golpe y bajando hasta 0.]),
  desc: [Un golpe o *onset* es el inicio de un sonido, como un bombo, una nota o una sílaba. Con `pulse(low=40, high=120)` reaccionas a los graves del bombo. También puede dispararlo un bajo en esa banda. Un `decay` no positivo o no finito lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Audio.beats",
  kind: "method",
  params: (
    (name: "low / high", type: "float | None", default: "None", desc: [Solo los golpes de esa banda, en Hz, como en `pulse`.]),
    (name: "threshold", type: "float | None", default: "None", desc: [Fracción mínima del aumento más fuerte del archivo. Por defecto, 0.3 para la amplitud de una banda y 0.1 para el flujo espectral de toda la pista. El pico también debe destacar sobre su entorno.]),
    (name: "min_gap", type: "float", default: "0.08", desc: [Segundos del archivo que deben pasar desde el último golpe aceptado. Súbelo para evitar disparos dobles.]),
  ),
  returns: (type: "list[float]", desc: [Segundos desde el inicio de la pista en que empieza un sonido, en orden.]),
  desc: [Suma `musica.start` después de `scene.play(musica)` para colocar marcas o animaciones en los golpes detectados. Para repartirlos a intervalos regulares usa `grid`. Una banda incompleta o inválida, un `threshold` fuera de `[0, 1]`, un `min_gap` negativo o un valor no finito lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>musica = scene.media.audio("assets/ritmo.ogg")
scene.play(musica)
golpes = [musica.start + t for t in musica.beats()]
bombos = [musica.start + t for t in musica.beats(low=40, high=120, threshold=0.4, min_gap=0.2)]
```
]

#api-entry(
  name: "Audio.tempo",
  kind: "method",
  params: ((name: "min_bpm / max_bpm", type: "float", default: "60 / 200", desc: [Rango en que se busca el tempo.]),),
  returns: (type: "AudioTempo", desc: [`bpm`, `offset` (segundos desde el inicio de la pista hasta su primer pulso, menos de un pulso) y `confidence`, de 0 a 1.]),
  desc: [Estima un tempo estable: el periodo en que más se repiten los golpes, dando peso a los graves (bombo y bajo, 40–150 Hz), y la fase que pone los pulsos sobre esos golpes. `confidence` mide cuánto se repiten los golpes en la rejilla de ese tempo, a uno, dos o cuatro pulsos: un bombo a medio tiempo, cada dos pulsos, también da un pulso claro. Si el rango no contiene el tempo de la música, se devuelve el mejor pico dentro del rango con una confianza baja, nunca uno de sus extremos. El tempo y el pulso que se siente pueden estar en proporción 4:3 o 2:1, así que conviene comparar con el tempo publicado del tema. Así `scene.tempo(t.bpm, offset=musica.start + t.offset)` alinea `wait_until(bar=...)` con la música. Sigue la `speed` y el `offset` de la pista. Sirve para música con pulso estable; con `confidence` por debajo de 0.3 no hay un pulso claro. No detecta secciones (drops, estribillos): el volumen confunde la entrada del bombo con un drop, así que esas marcas se colocan a mano con `analysis`. Un rango fuera de `0 < min_bpm < max_bpm <= 400` lanza `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>musica = scene.media.audio("assets/ritmo.ogg")
scene.play(musica)
pulso = musica.tempo()
scene.tempo(pulso.bpm, offset=musica.start + pulso.offset)
scene.wait_until(bar=2)
```
]

#api-entry(
  name: "Audio.analysis",
  kind: "method",
  returns: (type: "AudioData", desc: [El análisis del archivo como números.]),
  desc: [Para colocar cortes a mano con datos reales. `frame_rate` cuadros por segundo (unos 43) y `times`, el segundo del archivo de cada cuadro. `level` da el volumen de 0 a 1 y `level_db` lo mide en decibelios por debajo de la parte fuerte (0 en ella, -120 en silencio). `spectrum` tiene una fila por cuadro con la amplitud de 96 bandas logarítmicas (`frequencies`, en Hz), de 0 a 1 contra la parte fuerte de todo el archivo. `band(low, high)` da la amplitud de una banda por cuadro y `onsets(low=, high=, threshold=, min_gap=)` acepta los mismos filtros que `beats`. Los tiempos son del archivo, antes del `offset` y la `speed` de la pista. Son listas de Python, listas para numpy si lo usas.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9))
>>>musica = scene.media.audio("assets/ritmo.ogg")
datos = musica.analysis()
bombo = datos.band(40, 120)
fuertes = [t for t, v in zip(datos.times, bombo) if v > 0.9]
```
]

#api-entry(
  name: "Audio.start / duration",
  kind: "property",
  desc: [`start` es el segundo de la línea de tiempo en que la pista empezó a sonar por última vez, o `None` antes de reproducirla. `duration` son los segundos que suena: su `duration`, o el archivo entero.],
  none,
)

#api-entry(
  name: "Falloff.source",
  kind: "factory",
  params: ((name: "value", type: "Computed", default: none, desc: [Un `Computed` que depende solo del tiempo: una señal de audio, `scene.noise` o `scene.time`.]),),
  returns: (type: "Falloff", desc: [Su valor, el mismo para todos los miembros.]),
  desc: [Lleva las señales de audio a `drive`, que es como cambian los colores: `drive("fill", Falloff.source(bajo).gradient(BLUE, GOLD))`. Un `Computed` que lee un `Parameter` lanza `ValueError`. Ver #link("/referencia/animations/")[Animaciones].],
  none,
)

== Animar al compás

En un tutorial de producción puedes comparar lo que toca el músico con la
rejilla del secuenciador. En este ejemplo el círculo de la izquierda responde
a los graves y el de la derecha marca las corcheas a contratiempo, incluso
durante la introducción sin batería. La barra recorre un compás de 4/4.

```python
from gaanim import Scene

scene = Scene()
musica = scene.media.audio("assets/ritmo.ogg")
rejilla = musica.grid(bpm=120)
bombo = musica.pulse(low=40, high=120, threshold=0.3, min_gap=0.2)
contra = rejilla.pulse(2, steps=[1, 3, 5, 7], decay=0.08)
scene.geometry.circle(0.8).move_to(-2, 0).opacity(bombo)
scene.geometry.circle(0.8).move_to(2, 0).opacity(contra)
barra = scene.geometry.rect(8, 0.2).move_to(0, -2).no_fill()
scene.geometry.fill_level(barra, scene.colors.accent, rejilla.phase(), direction="right")
scene.play(musica)
scene.wait(musica.duration)
scene.render()
```

#api-entry(
  name: "Audio.grid",
  kind: "method",
  params: (
    (name: "bpm", type: "float | None", default: "None", desc: [Pulsos por minuto en `(0, 400]`. Si se omite, usa `tempo()`.]),
    (name: "offset", type: "float | None", default: "None", desc: [Segundo de la pista donde arranca el primer compás. Por defecto es 0 con BPM manual y el primer pulso con tempo estimado.]),
    (name: "beats_per_bar", type: "int", default: "4", desc: [Pulsos por compás, de 1 a 64.]),
  ),
  returns: (type: "AudioGrid", desc: [La rejilla con `bpm`, `offset`, `beats_per_bar` y `confidence` (de 0 a 1 para el tempo estimado, `None` con BPM manual).]),
  desc: [La detección estima un pulso estable. Elige `offset` a oído si el primer tiempo fuerte cae después de una anacrusa. La rejilla vuelve a empezar en cada reproducción de la pista y deja intacto el tempo de la escena. Un valor fuera de rango, no finito o un `offset` negativo lanza `ValueError`.],
  none,
)

#api-entry(
  name: "AudioGrid.times",
  kind: "method",
  params: (
    (name: "subdivision", type: "int", default: "1", desc: [Partes iguales por pulso, de 1 a 64. Si el pulso es una negra, 2 da corcheas, 3 tresillos y 4 semicorcheas.]),
    (name: "steps", type: "Sequence[int] | None", default: "None", desc: [Posiciones dentro de cada compás, desde 0 hasta `beats_per_bar * subdivision - 1`. Por defecto se usan todas. `[]` deja el patrón vacío.]),
  ),
  returns: (type: "list[float]", desc: [Segundos de la pista desde el primer compás hasta antes del final del clip, en orden y sin duplicados.]),
  desc: [A 120 BPM en 4/4, `times(steps=[0])` marca cada dos segundos y `times(4, steps=[0, 6, 10])` marca los segundos 0, 0.75 y 1.25 de cada compás. Suma `musica.start` a cada tiempo para usarlo con `scene.wait_until(seconds=...)`. Subdivisiones o posiciones fuera de rango lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "AudioGrid.pulse",
  kind: "method",
  params: (
    (name: "subdivision / steps", type: "int / Sequence[int] | None", default: "1 / None", desc: [El patrón y las restricciones de `times`.]),
    (name: "decay", type: "float", default: "0.15", desc: [Segundos de caída exponencial, como en `Audio.pulse`. Debe ser positivo y finito o lanza `ValueError`.]),
  ),
  returns: (type: "Computed", desc: [Salta a 1 en cada paso elegido y decae hacia 0. Vale 0 antes del primer paso y fuera de la reproducción.]),
  desc: [Para marcar el segundo y cuarto tiempo de cada compás de 4/4 usa `rejilla.pulse(steps=[1, 3])`.],
  none,
)

#api-entry(
  name: "AudioGrid.phase",
  kind: "method",
  returns: (type: "Computed", desc: [Fracción transcurrida del compás en `[0, 1)`, con valor 0 antes del primero y fuera de la reproducción.]),
  desc: [Para mover el cursor de un secuenciador. Vuelve a 0 al inicio de cada compás. Si se superponen reproducciones de la misma pista, tanto `phase` como `pulse` devuelven el mayor valor activo.],
  none,
)

== Visualizar el audio

Para dibujar el sonido, una pista da una señal por banda de frecuencia
(`spectrum`) o por instante de su pasado reciente (`waveform`), y
`scene.viz.equalizer` las dibuja. Cada parte se elige o se reemplaza: la forma
de los elementos, su disposición y sus colores. Como son señales normales,
también sirven para dibujar a mano o en un shader.

#api-entry(
  name: "Audio.spectrum",
  kind: "method",
  params: (
    (name: "bands", type: "int", default: "32", desc: [Bandas, de 1 a 256.]),
    (name: "low / high", type: "float", default: "40 / None", desc: [Rango en Hz; `high` es por defecto la frecuencia más alta del análisis, unos 11 kHz.]),
    (name: "smoothing", type: "float", default: "0.0", desc: [Suavizado de cada banda, en `[0, 1)`.]),
    (name: "normalize", type: "str", default: "\"band\"", desc: [`"band"` mide cada banda contra su propio máximo; `"global"`, todas contra la más fuerte.]),
  ),
  returns: (type: "list[Computed]", desc: [Una señal de 0 a 1 por banda, de la más grave a la más aguda.]),
  desc: [Reparte el rango en escala logarítmica, como el oído percibe el tono. Con `"band"`, igual que `band`, los agudos también se mueven aunque suenen menos; con `"global"` las barras conservan la forma real del espectro (graves altos, agudos bajos). Un rango inválido u otro `normalize` lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Audio.waveform",
  kind: "method",
  params: (
    (name: "points", type: "int", default: "64", desc: [Instantes, de 2 a 512.]),
    (name: "span", type: "float", default: "2.0", desc: [Segundos que abarca, hacia atrás desde el presente.]),
    (name: "low / high", type: "float | None", default: "None", desc: [Sigue esa banda en lugar del volumen; los dos o ninguno.]),
    (name: "smoothing", type: "float", default: "0.0", desc: [Suavizado, en `[0, 1)`.]),
  ),
  returns: (type: "list[Computed]", desc: [El volumen en `points` instantes de los últimos `span` segundos, el más antiguo primero.]),
  desc: [El punto `i` lee la pista `span * (1 - i / (points - 1))` segundos atrás, así que los valores avanzan hacia el primer punto mientras suena, como el trazo de una grabadora. Valores fuera de rango lanzan `ValueError`.],
  none,
)

#api-entry(
  name: "Audio.samples",
  kind: "method",
  params: (
    (name: "points", type: "int", default: "256", desc: [Instantes, de 2 a 1024.]),
    (name: "span", type: "float", default: "0.05", desc: [Segundos que abarca, hacia atrás desde el presente.]),
  ),
  returns: (type: "list[Computed]", desc: [La onda del sonido en esos instantes, de -1 a 1, la más antigua primero.]),
  desc: [La onda misma, con signo, contra el pico del archivo: un osciloscopio. `waveform` sigue el volumen, de 0 a 1; `samples` dibuja la forma de las notas con un `span` de unas centésimas de segundo. Valores fuera de rango lanzan `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene(frame=(16, 9), background="#0b1020")
>>>musica = scene.media.audio("assets/ritmo.ogg")
onda = musica.samples(200, span=0.03)
osciloscopio = scene.geometry.polyline(
    [(-6 + 12 * i / 199, computed(lambda v: 1.5 * v, inputs=[s])) for i, s in enumerate(onda)]
).stroke(GOLD, 0.03)
scene.play(musica)
scene.wait(3)
scene.render()
```
]

#api-entry(
  name: "Visualization.equalizer",
  kind: "factory",
  params: (
    (name: "values", type: "Sequence[ScalarSource]", default: none, desc: [Señales de 0 a 1: `spectrum()`, `waveform()`, `Parameter`, `Computed` o números. Lo que sale de ese rango se recorta.]),
    (name: "shape", type: "str | Callable", default: "\"bar\"", desc: [`"bar"`, `"capsule"` (extremos redondos), `"dot"` (en la punta), `"line"` (una curva por las puntas) o `"area"` (esa curva rellena hasta la base). O una función `shape(scene, index, count)` que devuelve cualquier objeto, que se centra en su lugar, se gira a lo largo y se estira a su longitud.]),
    (name: "layout", type: "str | Callable", default: "\"row\"", desc: [`"row"` (crece hacia arriba desde la base de una caja de `width` × `height`), `"mirror"` (crece hacia los dos lados de una línea media) o `"radial"` (alrededor de un círculo de `radius`, desde `start_angle` en sentido horario, hacia fuera). O una función `layout(index, count)` que devuelve `(x, y, ángulo)`: dónde empieza cada elemento y en qué dirección crece, en radianes.]),
    (name: "fill", type: "Paint | list | FalloffColor | Callable", default: "None", desc: [Una pintura, una lista que se repite, una rampa `Falloff` sobre el grupo (`Falloff.index().gradient(...)`) o `fill(index, count)`.]),
    (name: "value_colors", type: "Sequence[ColorLike] | None", default: "None", desc: [Colorea cada elemento según su propio valor a lo largo de estos colores. Requiere señales que solo dependen del tiempo, como las de audio.]),
    (name: "center / width / height / radius", type: "—", default: "(0, 0) / 8 / 2 / 1.5", desc: [Dónde y de qué tamaño. Cada elemento mide de `min_length` (0.04) a `height`.]),
    (name: "gap / thickness", type: "float", default: "0.25 / None", desc: [Fracción de cada hueco que queda vacía, o un grosor fijo.]),
    (name: "stretch", type: "bool", default: "True", desc: [Con una forma propia, `False` la escala entera en lugar de estirarla, para iconos que deben conservar su proporción.]),
  ),
  returns: (type: "Drawable", desc: [Un grupo con un miembro por valor, en orden: objetos normales que aceptan cualquier estilo, efecto o animación.]),
  desc: [Una lista vacía, una forma o disposición desconocida o tamaños inválidos lanzan `ValueError`; una función que no devuelve lo esperado, `TypeError`.],
)[
```python
# show-code: true
import math
from gaanim import BLUE, CORAL, GOLD, Falloff, Scene
scene = Scene(frame=(16, 9), background="#0b1020")
music = scene.media.audio("assets/ritmo.ogg")
bars = scene.viz.equalizer(music.spectrum(32, smoothing=0.3), center=(-4, 1.5), width=6.5,
                           fill=Falloff.index().gradient(BLUE, GOLD))
ring = scene.viz.equalizer(music.spectrum(40), shape="dot", layout="radial", center=(4, 1.5),
                           radius=1.2, height=0.8, fill=[CORAL, GOLD])
trace = scene.viz.equalizer(music.waveform(96, span=2), shape="line", layout="mirror",
                            center=(0, -2.2), width=12, height=1.6)
scene.play(music)
scene.wait(music.duration)
scene.render()
```
]

Las mismas señales llegan a un shader como uniforms de `PostProcess.shader`.
Un shader no indexa campos, así que el ejemplo genera una función que elige
la banda:

```python
# show-code: true
from gaanim import PostProcess, Scene
scene = Scene(frame=(16, 9), background="#0b1020")
music = scene.media.audio("assets/ritmo.ogg")
bands = music.spectrum(16, smoothing=0.3)
pick = "\n".join(f"    if (i == {i}u) {{ return gaanim_uniforms.b{i}; }}" for i in range(16))
scene.canvas.post = PostProcess.shader(f"""
fn band(i: u32) -> f32 {{
{pick}
    return 0.0;
}}
fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {{
    let column = min(u32(uv.x * 16.0), 15u);
    if (1.0 - uv.y < 0.3 * band(column)) {{
        return vec4<f32>(0.2, 0.8, 0.95, 1.0);
    }}
    return gaanim_scene(uv);
}}
""", uniforms={f"b{i}": band for i, band in enumerate(bands)})
scene.play(music)
scene.wait(music.duration)
scene.render()
```

Para más detalle, `audio=` le da al shader el espectrograma entero de la
pista sin gastar uniforms (usa uno, `gaanim_audio_time`, reservado). El
shader llama a:

- `gaanim_audio_spectrum(x, ago)`: el espectro en `x`, de 0 (20 Hz) a 1
  (unos 11 kHz) en escala logarítmica, cada frecuencia de 0 a 1 contra su
  propio máximo, tal como sonaba hace `ago` segundos;
- `gaanim_audio_level(ago)`: el volumen;
- `gaanim_audio_band(low, high, ago)`: la media entre dos frecuencias en Hz;
- `gaanim_audio_x(hz)`: dónde cae una frecuencia en la escala de `x`.

Leer varios `ago` dibuja la historia del espectro: un espectrograma que
avanza mientras suena. Todas valen 0 mientras la pista no suena. Los paquetes
`.gaanim` guardan los datos una sola vez. También sirve en `shader_effect`.

```python
# show-code: true
from gaanim import PostProcess, Scene
scene = Scene(frame=(16, 9), background="#0b1020")
music = scene.media.audio("assets/ritmo.ogg")
scene.canvas.post = PostProcess.shader("""
fn gaanim_post(uv: vec2<f32>, resolution: vec2<f32>, time: f32) -> vec4<f32> {
    // Izquierda: hace 3 s; derecha: ahora. Abajo los graves.
    let energy = gaanim_audio_spectrum(1.0 - uv.y, 3.0 * (1.0 - uv.x));
    let heat = vec3<f32>(energy, energy * energy, 0.3 + 0.7 * energy * energy * energy);
    return vec4<f32>(mix(gaanim_scene(uv).rgb, heat, energy), 1.0);
}
""", audio=music)
scene.play(music)
scene.wait(music.duration)
scene.render()
```

== Narración <narracion>

Gaanim graba tu voz sin salir del editor y la sincroniza con la escena, sin
editor de video externo. Hay dos formas de trabajar:

- *Voz en off*: la voz marca el ritmo. Cada bloque `scene.voiceover(...)` tiene
  su propia toma y el script espera a marcas con nombre en lugar de llevar
  duraciones fijas. Puedes regrabar un bloque sin tocar los demás.
- *Toma en vivo*: presentas la escena hablando. Cada `scene.stop()` posterior a
  `scene.live_take(...)` se convierte en una pausa tan larga como la que hiciste
  al grabar.

Las tomas viven en `narration/` dentro de la carpeta de assets: la de
`scene.assets.load_project(...)` o, sin esa llamada, la del proyecto al que
pertenece el script (el `gaanim.toml` más cercano hacia arriba). Fuera de un
proyecto, o si un proyecto anterior ya tiene `narration/` junto al script y
no en sus assets, van junto al script: `narration/<clave>.wav` y, al lado,
`narration/<clave>.json` con las marcas. Al grabar o editar esos archivos, el
editor recarga la escena con los tiempos nuevos. `render()` y la exportación
alargan el timeline para que ninguna toma quede cortada, y MP4/WebM mezclan las
tomas como cualquier otra pista.

=== El guion

El texto que lees no tiene que vivir en el código. Escríbelo en
`narration/script.md` con cualquier editor: cada encabezado `## clave` contiene
el texto de `scene.voiceover("clave")`, y un encabezado con el nombre de una
diapositiva, sus notas del orador (ver
#link("/guias/presentaciones/#guion")[El guion de la charla]). Gaanim lo carga
automáticamente; para usar otro archivo, llama antes a
`scene.narration_script("guion.md")`. Al guardar el guion, el editor recarga la
escena con las duraciones estimadas nuevas.

```markdown
# Mi video sobre derivadas

## intro
Hoy vemos qué es una derivada: la pendiente de una curva en un punto.

### nota para mí: sonreír, sin prisa

## tangente
Movemos el punto por la recta y leemos su pendiente, que no cambia.
<!-- aquí respiro antes del cierre -->
```

Un `# título` cierra el bloque anterior; los encabezados `###` son notas para ti
que no se leen, los comentarios HTML se ignoran y una línea `[stop]` o
`[stop nombre]` marca dónde avanzas, y la voz no la lee. Las líneas seguidas se
unen y una línea en blanco separa párrafos. Un `##` vacío o repetido (sin
distinguir mayúsculas) produce `ValueError`. El texto de un bloque se busca en
este orden: el argumento `text`, su sección del guion y las notas del segmento;
con un guion cargado, una clave sin sección emite un `UserWarning`. El icono
del guion en la cabecera del panel crea el archivo o le añade las
secciones de los bloques y las diapositivas que faltan, y las marcas de sus
stops, y lo abre en el editor de `GAANIM_EDITOR` en lo primero que añadió. En una toma en vivo, el subtítulo del editor
muestra el tramo del guion que toca decir, con `▶` y el nombre del stop donde
toca avanzar (ver
#link("/guias/presentaciones/#prompter")[El prompter]).

=== Grabar desde el editor

Abre el panel con el botón de micrófono de la barra de reproducción (o
*More controls → Script & narration*). El panel se acopla a la derecha (ver
#link("/guias/presentaciones/#panel-narracion")[El panel Script & narration]);
al final lista la toma en vivo y cada bloque de voz en off con su estado:
*Not recorded* (duración estimada del texto) o *Recorded*, su nivel y de
dónde sale su texto. Mientras grabas, un subtítulo abajo de la vista previa
muestra el texto que toca decir y, debajo, el reloj, el medidor de nivel y las
teclas.

- *Record* posiciona la escena al inicio del bloque y abre el micrófono
  predeterminado durante una cuenta atrás de tres segundos que sirve de prueba
  de nivel (no se guarda). Después graba mientras la escena avanza, con el
  texto del bloque en el subtítulo y la siguiente marca resaltada. Pulsa
  *Espacio* al decir cada marca, *Enter* para guardar y *Esc* para descartar.
- *Record live take* recarga la escena con sus paradas originales y graba
  mientras presentas. La reproducción se detiene en cada parada; *→* o
  *Espacio* continúa, *Enter* termina y *Esc* descarta. Con *Also dictate the script with Scribe*, Scribe de Zoom transcribe a la vez lo que dices y lo
  escribe en el guion (ver
  #link("/guias/presentaciones/#dictar")[Dictar el guion con Scribe]).
- *Listen* reproduce el bloque desde su inicio.
- *Level* lleva una toma ya grabada al nivel configurado.

Durante la grabación el audio del preview se silencia para que la toma anterior
no se cuele en el micrófono.

=== Nivel de la voz

Al grabar, el medidor del subtítulo muestra los picos del micrófono en dBFS.
La zona verde, entre -18 y -6 dBFS, es la ideal. Entre -6 y -3 dBFS el medidor
pasa a ámbar, y por encima de -3 dBFS el borde del subtítulo se pone rojo con
el aviso "Too loud!": una palabra más fuerte podría saturar, y la saturación
no se corrige después. Si algún tramo satura, el aviso lo cuenta hasta el final
de la toma; si durante cuatro segundos nada llega a -30 dBFS, avisa de que la
voz está muy baja.

Cada toma nueva se nivela al guardarla a -16 LUFS integrados, el nivel
recomendado para voz en video online (YouTube reproduce a -14 y la televisión
usa -23). FFmpeg mide la toma y le aplica una ganancia constante, con un pico
real máximo de -1.5 dBTP y un filtro paso alto a 80 Hz. La grabación original
se conserva en `narration/.originals/`. En *Settings → Recording* (`Ctrl+,`)
puedes cambiar el nivel final, y avisa si eliges más de -14 LUFS o menos de
-20, o desactivar la nivelación. Las tomas sin nivelar aparecen marcadas en el panel.

=== Whisper (opcional)

En lugar de pulsar Espacio, whisper.cpp puede detectar cuándo dices cada
palabra. Instala `whisper-cli` y un modelo `ggml-*.bin`, e indícalos en
*Settings → Transcription* (vacío busca `whisper-cli` en el `PATH`).
*Transcribe* guarda en el JSON de la toma el tiempo de cada palabra; también
puede hacerse automáticamente al guardar cada toma. Requiere FFmpeg. Para que
una marca se resuelva por transcripción, su nombre debe ser la palabra o frase
que dices; se ignoran mayúsculas, tildes y puntuación.

=== Cómo se resuelven las marcas

Cada marca se busca, en este orden: la marca pulsada al grabar (o escrita a
mano en el JSON), la transcripción de Whisper y, por último, su posición
proporcional dentro del texto del bloque. Las marcas se buscan después de la
anterior, así que una palabra repetida corresponde a su siguiente aparición;
pedir otra vez el mismo nombre devuelve el mismo tiempo. Una marca que no se
encuentra emite un `UserWarning` y no espera.

Sin toma grabada, la duración se estima del texto a unas 150 palabras por
minuto, de modo que puedes componer y revisar la escena antes de grabar.

El JSON es editable: mover un número retima la escena sin tocar el código.

```json
{
  "version": 1,
  "markers": { "derivada": 2.4, "pendiente": 5.1 },
  "words": [{ "text": "Hoy", "start": 0.12, "end": 0.3 }],
  "holds": [],
  "loudness": -16.0
}
```

`markers` guarda segundos desde el inicio de la toma, `words` la transcripción,
`holds` los segundos de cada pausa de una toma en vivo y `loudness` el nivel en
LUFS al que se niveló.

=== API de narración

Los bloques de voz en off, sus marcas y la toma en vivo.

#api-entry(
  name: "Scene.voiceover",
  kind: "method",
  params: ((name: "key", type: "str", default: none, desc: [Nombre de la toma: letras, dígitos, `-`, `_` o `.`. Es el nombre de archivo dentro de `narration/`.]), (name: "text", type: "str | None", default: "None", desc: [Texto del bloque: teleprompter y estimación de tiempos. Sin él se usa la sección `## key` del guion y, si no existe, las `notes` del segmento activo.]), (name: "volume", type: "float", default: "1.0", desc: [Ganancia lineal de la toma.]),),
  desc: [Empieza un bloque en el cursor y devuelve un `Voiceover`, usable con `with`. Una toma grabada (`.wav`, `.flac`, `.mp3`, `.m4a`, `.aac`, `.ogg` u `.opus`) suena desde aquí y fija la duración del bloque; si no existe, la duración se estima del texto. Al salir del `with` se espera el resto de la toma. Claves inválidas o repetidas, volumen negativo o tomas ilegibles lanzan `ValueError`.],
)[
```python
# show-code: true
from gaanim import Scene

scene = Scene()
scene.segment("derivada", notes="Hoy vemos la derivada y su pendiente")
titulo = scene.text("La derivada", role="title").move_to(0, 2.5)
curva = scene.geometry.circle(1.5)
with scene.voiceover("intro") as vo:
    scene.play([titulo.animate.write()])
    vo.wait_until("derivada")
    scene.play([curva.animate.create()], duration=vo.until("pendiente"))
print(f"grabada: {vo.recorded} · {vo.duration:.1f} s · termina en {vo.end:.1f} s")
scene.render()
```
]

#api-entry(
  name: "Voiceover.wait_until",
  kind: "method",
  params: ((name: "marker", type: "str", default: none, desc: [Nombre de la marca: palabra o frase del guion, o el nombre pulsado al grabar.]),),
  desc: [Avanza el cursor hasta la marca. Si la marca ya quedó atrás o no existe, no espera. Usarlo en un bloque cerrado lanza `ValueError`.],
  none,
)

#api-entry(
  name: "Voiceover.until",
  kind: "method",
  desc: [Segundos desde el cursor hasta la marca, nunca negativos. Úsalo como `duration` para que una animación termine justo en la marca.],
)[
```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
>>>logo = scene.media.svg("logo.svg").scale_to(2.5)
vo = scene.voiceover("cierre", text="Y eso es todo por hoy")
scene.play([logo.animate.fade_in()], duration=vo.until("todo"))
vo.finish()
```
]

#api-entry(
  name: "Voiceover.finish",
  kind: "method",
  desc: [Espera el resto de la toma y cierra el bloque; repetirlo no hace nada. Es lo que hace el `with` al salir.],
  none,
)

#api-entry(
  name: "Voiceover.key / text / start / duration / end / remaining / recorded",
  kind: "property",
  signature: "key: str · text: str | None · start: float · duration: float · end: float · remaining: float · recorded: bool",
  desc: [Nombre de la toma, texto del bloque, segundos absolutos de inicio y fin, duración (medida o estimada), segundos que faltan desde el cursor y si hay un archivo grabado (`False` mientras la duración sea estimada).],
  none,
)

#api-entry(
  name: "Scene.narration_script",
  kind: "method",
  signature: "narration_script(path) -> None",
  params: ((name: "path", type: "str", default: none, desc: [Archivo Markdown; una ruta relativa se busca en la carpeta de assets, o junto al script si la escena no tiene assets.]),),
  returns: (type: "None", desc: [Los bloques que empiezan después y todas las diapositivas leen su texto de este guion.]),
  desc: [Sin esta llamada se carga `narration/script.md` si existe. Las secciones con el nombre de una diapositiva son sus notas del orador y sustituyen a `notes=`. Llámala antes de los bloques que la usan; las diapositivas la leen la llames donde la llames. Un archivo ilegible o un `##` vacío o repetido producen `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
scene.narration_script("guion.md")
with scene.voiceover("intro") as vo:
    vo.wait_until("derivada")
```
]

#api-entry(
  name: "Scene.live_take",
  kind: "method",
  signature: "live_take(key=\"live\", *, volume=1.0) -> None",
  params: ((name: "key", type: "str", default: "\"live\"", desc: [Nombre de la toma dentro de `narration/`.]), (name: "volume", type: "float", default: "1.0", desc: [Ganancia lineal de la toma.]),),
  returns: (type: "None", desc: [Declara la única toma en vivo de la escena.]),
  desc: [Empieza la toma en el cursor. Con la toma grabada, suena desde aquí y cada `stop()` posterior espera lo que duró tu pausa, así que el timeline se reproduce de corrido en sincronía con tu voz. Sin toma, las paradas siguen siendo interactivas. Una segunda toma en vivo, una clave inválida o usada por una voz en off, o una toma ilegible producen `ValueError`.],
)[
```python
>>>from gaanim import *
>>>scene = Scene()
>>>scene.assets.assets_dir("assets")
scene.live_take("clase")
scene.segment("intro", notes="Presentamos el problema")
>>>titulo = scene.text("El problema", role="title")
scene.play([titulo.animate.write()])
scene.stop()
scene.segment("idea", notes="La idea clave es…")
>>>diagrama = scene.media.svg("architecture.svg").scale_to(2)
scene.play([diagrama.animate.fade_in()])
scene.stop()
scene.render()
```
]
