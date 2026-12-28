# QA Fase 6 — Correcciones visuales, pantalla de título y recaptura

Fecha: 2026-12-25. Alcance: defectos visuales detectados en las
capturas reales previas, rediseño de presentación (pantalla de
inicio espectacular y menús con identidad, petición textual del
usuario) y conexión de la Campana de vigía con el automapa
(hallazgo de auditoría). Sin cambios de balance ni de lógica de
juego; los únicos toques fuera de presentación son la compilación
de mallas (qué quads se dibujan y con qué textura) y su espejo de
tests, documentados abajo.

## Método de captura (reproducible)

Godot 4.2.2 (`4.2.2.stable.official.15073afe3`) con Xvfb y Mesa
llvmpipe OpenGL3, siempre sobre una **copia** del proyecto para no
ensuciar el entregable. El arnés `tools/captura_qa.gd` no está
registrado en el `project.godot` del entregable: se añade como
autoload solo en la copia. Recorre título → menú → campaña →
opciones → E1M1 (spawn congelado en PAUSA sin panel, mundo y HUD
visibles, para que el render por software no deje avanzar el
tiempo de juego) → automapa sin/con Campana → las 6 armas → E4M1
→ pausa → elección → fin → ranuras → créditos, guarda PNG reales
del viewport y vuelca por stdout posición/yaw/cámara/vida/arma y
los rects visibles del HUD.

```bash
# 1) Copia limpia + autoload del arnés solo en la copia
rsync -a --exclude=.godot ~/workspace/velo-de-ceniza/ <copia>/
python3 - <<'PY'   # inyecta CapturaQA en <copia>/project.godot
# añade: CapturaQA="*res://tools/captura_qa.gd" bajo [autoload]
PY
# 2) Importación headless previa
godot --headless --path <copia> --import --audio-driver Dummy
# 3) Corrida real con render por software
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s "-screen 0 1280x720x24" \
  godot --path <copia> --resolution 1280x720 \
  --rendering-driver opengl3 --audio-driver Dummy \
  -- --salida=<carpeta-de-salida>
```

Desviación documentada: la copia y las salidas vivieron en
`~/workspace/.qa-velo/` en vez de `/tmp`, porque `/tmp` (tmpfs de
512 M) estaba al 100 % con copias de otros agentes que no debían
borrarse. El scratch se limpia al terminar; el arnés queda en el
repo para repetir el método.

## Defectos: causa raíz y corrección

### 1. Niveles demasiado oscuros (media 5–27/255)

Varias causas sumadas: texturas ya oscuras (media 35–63/255)
multiplicadas por luz de sector ~0,5, ambiente débil, y **suelo y
techo descartados por culling** (winding contrario al material):
negro puro, no falta de luz. Correcciones de presentación:

- `level_renderer.gd`: `cull_mode = CULL_DISABLED` en materiales
  de nivel; remapeo de luz de sector solo visual
  `0,44 + 0,68·l` como color de vértice (datos y lógica intactos);
  emisión suave con la propia textura (0,14); antorchas energía
  2,4, rango 11, atenuación 1,15.
- `main.gd`: ambiente energía 0,80, niebla más clara, ajuste de
  color (brillo 1,06, contraste 1,04, saturación 1,08) y luz
  «brasa del Vigía» pegada a la cámara (energía 0,9, rango 8,5).
- `combat_renderer.gd`: billboards con
  `alpha_scissor_threshold = 0,32` y filtro lineal sin mipmaps
  (fin del enemigo punteado/fantasma a distancia); luz de enemigo
  por sector `0,78 + 0,42·luz/255`.

### 2. Arma «gigantesca» — en realidad invisible

Aclaración honesta: la captura previa con cristales magenta
gigantes **no era el cetro**, era el billboard del brumol corrupto
pegado a cámara. El viewmodel real estaba **fuera de pantalla**:
bajo `CanvasLayer`, asignar `position` tras `set_anchors_preset()`
resolvía contra un área padre de tamaño 0 (rect medido
`(-500,-460)`, 460×460). Mismo bug dejaba invisibles los números
del HUD y recortaba el título de nivel. Corrección en `hud.gd`:
helper `_anclar()` con offsets explícitos aplicado a todo el HUD
de combate, jefe, mensaje, arma y controles táctiles; tamaño por
arma (daga 320, cetro/incensario 340, escopeta 360, cañón 380,
ballesta 400 px sobre 720 de alto, ≈47 %), anclada abajo-derecha
con el antebrazo recortado. Las 6 armas verificadas en captura.

### 3. HUD con debug y título solapado

El texto de modificadores ya venía filtrado por auditoría
(magnitudes activas con nombre legible); se completó: en juego la
progresión solo aparece si hay cartas/reliquias/efectos (nada de
«Sin cartas ni reliquias todavía.» en el HUD; la pausa conserva el
texto completo), título de nivel centrado sin solape y sin código
duplicado («E1M1 — E1M1 …» → «E1M1 La Catedral Hundida»), HUD de
combate solo en estado JUGANDO.

### 4. Spawn E1M1 «mirando a una pared»

La orientación en datos era correcta (pos `[5,2]`, ángulo 90°,
norte). La pared era un defecto del compilador: en líneas de dos
lados se dibujaba siempre un quad con `tex_media` entre suelo y
techo de la abertura, y el builder pone `tex_media` = textura de
pared en todos los sidedefs: **cada abertura libre se veía como
pared continua** (cruzable) y en puertas el quad crecía al abrirse
tapando la puerta abierta. Corrección en `level_compiler.gd` y
espejo `tests/reference/velo_reference.py`: el quad medio solo se
dibuja con bandera `bloquea_paso` o `secreta`. Además:

- La cara visible de una puerta cerrada usa ahora la textura de
  puerta del sector puerta (`puerta_piedra`/`runas…`), no la del
  muro: la puerta se confundía con la pared (visible en E4M1).
- La pared secreta se levanta visualmente con su apertura de
  lógica (`media_secreta` + firma de reconstrucción en el
  renderer); antes nunca se abría a la vista.
- Saltos de ratón con `relative` > 240 se descartan: un warp de
  captura no gira al jugador al nacer.

### 5. Halo de puntos tras el menú

Era el acólito del mundo 3D renderizándose tras las pantallas,
deshecho en puntos por alfa+mipmaps. Corrección doble: el mundo
(`_render`/`_combate`) solo es visible en JUGANDO, y los
billboards ya no se deshacen (punto 1).

### 6. Pantalla de título y sistema visual de menús

- Arte nuevo (ver `docs/08-arte.md`): `fondo_titulo.png`
  (catedral-fortaleza bajo ceniza, generado con `fondo_menu.png`
  como referencia de coherencia, revisado visualmente),
  `emblema_velo.png` (croma verde procesado con PIL: esquinas
  alfa 0, 0 píxeles de halo verde) y tipografía Noto Serif
  Display ExtraBold (OFL 1.1) para títulos y botones.
- Título: arte a pantalla completa, emblema, «VELO DE CENIZA»
  grande en serif dorada con contorno/sombra, separador de latón,
  subtítulo, ceniza cayendo y brasas subiendo (partículas 2D),
  «Pulsa una tecla o haz clic…» con pulso; entrada por
  clic/toque/tecla (señal `titulo_aceptado`). Volver al menú desde
  pausa/fin va al menú principal, no al título.
- Menú principal sin panel plano: columna de mando sobre el arte
  con emblema, título, descripción, info de perfil y botones de
  piedra oscura con filo de latón e icono, hover/foco en brasa
  con leve crecimiento (ratón, teclado y mando).
- Resto del flujo (campaña, guardar/cargar, opciones, créditos,
  pausa, fin, elección carta/reliquia) comparte sistema: marco
  forjado `marco_hud.png` como 9-slice, fondo oscurecido con
  velo y viñeta, partículas, entrada con fundido, sliders con
  pista de brasa fina, checkboxes y selector con el mismo estilo,
  cartas con borde por rareza. Sin botones grises de motor.
- Funcionalidad intacta: mismas señales y botones, foco inicial
  en cada pantalla, opciones aplicadas como antes.

### 7. Campana de vigía → automapa (auditoría)

`enemigos_dormidos_automapa()` existía pero nadie lo consumía.
Conectado de verdad: `main.gd` pasa los dormidos a
`hud.mostrar_automapa(...)` y `automap_view.gd` los dibuja
(anillo brasa + rombo violeta + punto claro, leyenda inferior).
El gate vive en la sim: sin la reliquia devuelve `[]` y no se
filtra ningún enemigo. De paso se corrigieron dos defectos del
automapa: tamaño 0×0 bajo `CanvasLayer` (no se dibujaba) y el
pergamino hijo tapando las líneas del `_draw` padre
(`show_behind_parent`). Evidencia en captura: sin Campana 0
dormidos y sin marcadores; con Campana 16 marcadores en E1M1 y
leyenda visible.

## Mediciones antes/después (luminancia PIL, 1280×720)

| Captura | Antes media/p50 | Después media/p10/p50/p90 |
|---|---|---|
| Menú | 13,2 / 12 | 23,8 / 11 / 18 / 34 (principal, sobre arte) |
| E1M1 spawn | 10,4 / 5 | 48,8 / 39 / 47 / 58 |
| E4M1 spawn | 14,7 / 5 | 42,5 / 38 / 42 / 47 |
| Título | — (no existía) | 25,6 / 10 / 20 / 36 |

Identidad dark conservada: medias de nivel ~43–49/255 con
arquitectura, suelo, techo, abertura, puerta y enemigo legibles;
nada lavado (una iteración intermedia a media 63,8 se rebajó).

## Capturas finales (reales, Xvfb + llvmpipe)

En `~/workspace/your_files/`:

- `velo-de-ceniza_v1.0_captura-titulo.png`
- `velo-de-ceniza_v1.0_captura-menu-principal.png`
- `velo-de-ceniza_v1.0_captura-campana.png`
- `velo-de-ceniza_v1.0_captura-opciones.png`
- `velo-de-ceniza_v1.0_captura-e1m1.png`
- `velo-de-ceniza_v1.0_captura-nivel-tardio.png` (E4M1)
- `velo-de-ceniza_v1.0_captura-automapa-campana.png` (evidencia
  Campana: 16 marcadores)
- `velo-de-ceniza_v1.0_captura-arma-cetro.png` (evidencia viewmodel)

Inspeccionadas visualmente todas, más pausa, elección, fin,
ranuras y créditos de la misma corrida: sin halo, sin debug, sin
solapes, arma a tamaño razonable, spawn mirando a
pasillo/enemigo (E1M1) y a puerta/enemigo (E4M1).

## Pruebas ejecutadas

- Corrida completa de captura sobre copia (importación headless +
  render real): exit 0, sin `SCRIPT ERROR` en la corrida final;
  dormidos sin Campana = 0, con Campana = 16 (stdout del arnés).
- Espejo Python tras el cambio de compilador:
  `test_fase1_reference` 22 tests OK;
  `test_fase2_reference + test_fase3_reference +
  test_fase4_reference` 92 tests OK (desde
  `tests/reference/`, `python3 -m unittest …`).

## Limitaciones honestas

- llvmpipe es render por software: valida composición, layout,
  iluminación relativa y que el juego arranca y dibuja; **no**
  equivale a GPU/dispositivo en rendimiento, precisión de color
  ni feel (captura de ratón, escala de sprites en ventana real).
- El spawn se captura congelado (PAUSA sin panel) para que el
  tiempo de render no mueva enemigos: es el encuadre real de
  nacimiento, no una partida en curso.
- La Campana se fuerza en el arnés activando el modificador en la
  sim; el camino reliquia→modificador ya existía y no se tocó.
- El título de pantalla (CAMPAÑA/OPCIONES) se apoya sobre el
  pináculo del marco: legible y con intención gótica, pero es el
  punto más justo del sistema; el pie de la elección queda sobre
  el marco inferior con contraste bajo.
- MINES & KINGDOMS tiene defectos de menú conocidos pero quedó
  fuera de alcance y no se tocó.
