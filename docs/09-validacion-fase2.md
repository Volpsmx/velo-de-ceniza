# 09 — Validación de la Fase 2 (combate)

Entrega sobre la Fase 1 aprobada, siguiendo el alcance exacto de
`04-fases-y-entregables.md`: armas originales por máquina de estados,
enemigos por tabla de estados con alerta por sonido/vista y
navegación, daño/armadura, HUD de combate y arena jugable y
completable. Sin niveles de campaña (Fase 3) y sin roster completo:
araña de Velo, cantor, cuervo y verdugo llegan en la Fase 4. El arte
de la Fase 1 se integra tal cual, sin rehacer.

## Qué se implementó

### Armas (`src/weapons/weapon_catalog.gd`, máquina en `CombatSim`)
Las 6 del diseño §4, por datos y máquina de estados (reposo,
disparando con cadencia en ticks, recargando, bajando/subiendo al
cambiar en 21 ticks = 0,35 s):

| Arma | Daño | Cadencia | Munición | Radio alerta |
|---|---|---|---|---|
| Daga de ceniza | 12–20 cuerpo a cuerpo, alcance 1,9 m | 27 ticks (2,2/s) | — | 0 (silenciosa) |
| Escopeta de trinchera | 7 × 6–12, dispersión 6° | 67 ticks, cargador 6, recarga 96 (1,6 s) | Cartuchos | 25 m |
| Ballesta de repetición | 18–26 hitscan, dispersión 0,4° | 17 ticks, cargador 12, recarga 72 | Virotes | 8 m |
| Cetro de cristal | Proyectil 40 + área r=2 m, vel. 18 m/s | 43 ticks | Cristales | 15 m |
| Incensario de guerra | Chorro 25/s, alcance 6 m, cono 14° | continuo, 5 aceite/s | Aceite | 10 m |
| Cañón de asedio | Proyectil 120 + área r=4 m, vel. 22 m/s | 120 ticks | Núcleos | 40 m |

Hitscan con dispersión y daño por RNG con semilla; proyectiles como
entidades con colisión contra linedefs (aberturas incluidas) y
entidades; daño de área con caída lineal al 50 % en el borde y línea
de vista desde la explosión (una pared protege; el cañón hiere a su
dueño si dispara pegado). Recarga manual (R) y automática al intentar
disparar sin carga. Empiezas con daga y escopeta; el resto se recoge.

### Enemigos (`src/enemies/enemy_catalog.gd`, IA en `CombatSim`)
Subconjunto de la fase, máquina de estados dormido → alerta (0,3 s de
reacción) → persecución → ataque (preparación telegrafiada) → dolor →
muerto, con botín por probabilidad declarada:

| Enemigo | Vida | Vel. | Ataque |
|---|---|---|---|
| Acólito de ceniza | 40 | 3,2 m/s | Proyectil 10 a 12 m/s, mantiene 9 m |
| Brumol corrupto | 90 | 4,5 (carga ×1,45) | Embestida 18 |
| Sombraúlla | 70 | 5,5 (salto ×1,6) | Mordida 14 |
| Centinela de piedra | 220 | 2,2 m/s | Golpe de área 30 telegrafiado 0,8 s |

- **Alerta por vista**: cono de 180°, alcance 40 m y línea de vista
  real contra linedefs y aberturas.
- **Alerta por sonido propagado por sectores** (técnica Doom):
  Dijkstra sobre sectores conectados; el coste acumula distancia por
  los cruces y el tramo final hasta el enemigo. Una puerta cerrada o
  una pared sellada no deja pasar el sonido; la daga no hace ruido.
- **Navegación A\*** sobre la rejilla del compilador (0,5 m), sin
  cortar esquinas, replanificando cada 30 ticks; movimiento con
  colisión y deslizamiento contra linedefs, separación entre
  enemigos y con el jugador. Corrección de esta fase: la rejilla ya
  marca no transitables los sectores sin altura de paso (pilares).
- Ataques solo con línea de vista; el acólito no dispara a través de
  una puerta cerrada y retrocede si te acercas.

### Daño, armadura, recogidas
Vida 100; armadura de cuero absorbe 1/3 y de placas 1/2, gastando
puntos de armadura (diseño §3). Muerte con pantalla de caída y
reintento. Recogidas como cosas del nivel: vida +25, armaduras,
munición por tipo, las 4 armas recogibles con su munición y sigilos
(el HUD ya los muestra; sus puertas llegan en la Fase 3). Vida llena
no consume la recogida.

### Presentación y HUD
Enemigos billboard con el arte de la Fase 1 y animación procedural:
balanceo al perseguir, flash rojo al recibir daño, pulso naranja al
telegrafiar el ataque, dormidos oscurecidos y muerte con aplastado y
desvanecido. Recogidas flotantes con iconos, proyectiles luminosos
con luz en los de área, impactos y explosiones sobrios. HUD completo:
vida (roja bajo 30), armadura y tipo, arma y munición
(cargador/reserva), sigilos, enemigos restantes, mira con hitmarker,
flash rojo y flecha de daño direccional, mensajes de recogida/muerte,
vista de arma por arma con balanceo, retroceso, fogonazo procedural y
bajada al cambiar. Pausa y pantallas de arena limpia/caída con
botones reales. Táctil: joystick, mirar arrastrando y botones
Disparar/Usar/Saltar/Arma/Recargar ≥ 72 px.

### Arena de combate (`assets/levels/arena_fase2.json`)
10 sectores, 9 enemigos de los 4 tipos: entrada con ballesta,
pasillo, sala central con 4 pilares y emboscada de 5 (2 brumol,
sombraúlla, 2 acólitos), cetro e incensario en la arena, sala vecina
tras puerta cerrada con 2 dormidos, sigilo de brasa y núcleos, y sala
norte con centinela, sombraúlla, cañón y armadura de placas. Salida
al norte (su especial completo es Fase 3; la arena se completa
eliminando a los 9). Autoría reproducible en
`tools/autoria_arena_fase2.py`.

## Cómo se prueba el combate
Godot 4.x → Importar `project.godot` → F5. Clic captura el ratón.
WASD mover, ratón mirar, **clic disparar**, **1–6 y rueda** cambiar de
arma, **R** recargar, **E** usar la puerta del este, Espacio saltar,
Shift caminar despacio, Esc pausa. Prueba clave de la fase: dispara
la escopeta en la entrada y la sala vecina sigue dormida tras la
puerta cerrada; abre la puerta, dispara, y despiertan.

## Pruebas reales
- **Suite espejo Python: 51 pruebas OK** (22 de la Fase 1 + 29 de
  combate): catálogo y cadencias exactas (escopeta cada 67 ticks),
  recarga automática/manual, cambio de arma en 21 ticks, daga
  silenciosa, escopeta despierta en sala vecina, puerta cerrada sella
  el sonido, ballesta de radio 8 m no alcanza a 11 m, hitscan mata,
  cetro explota contra la puerta sin dañar, cañón con daño propio,
  incensario 25/s y consumo de aceite, despertar por vista y no de
  espaldas, persecución con ruta hasta morder, acólito no dispara sin
  vista y su proyectil daña, golpe de área del centinela (100→70),
  separación sin solapes, ruta que evita pilares, armadura cuero/
  placas exacta, muerte, recogidas, botín del centinela, arena sin
  avisos del compilador, **jugador guionizado que completa la arena:
  9/9 eliminados en 20,4 s sin morir** y determinismo de combate
  (misma semilla y entradas = mismo estado).
- **`tools/validate_fase2.py`**: estructura, versión, acciones de
  entrada, constantes y **catálogos de armas/enemigos espejados
  campo a campo** GDScript↔Python, arte presente, referencias
  `res://`, arena compilada, parser GDScript y suites ejecutadas.
  Resultado en el reporte de entrega.
- **Parser GDScript externo (gdtoolkit)**: todos los `.gd` sin
  errores de sintaxis. No sustituye a Godot.

## Errores encontrados y corregidos
- El coste de sonido no incluía el tramo dentro del sector hasta el
  enemigo: la ballesta (8 m) despertaba a 11 m. Corregido y probado.
- Una explosión pegada a la pared se bloqueaba a sí misma al
  comprobar línea de vista (el rayo nacía sobre la linedef): el rayo
  ignora cruces a menos de 0,1 mm del origen.
- IDs de enemigo con contador global rompían el determinismo entre
  simulaciones: ahora son por partida.
- La rejilla de navegación marcaba transitables los pilares (sector
  sin altura de paso): corregido en compilador GDScript y espejo.
- Bug latente de la Fase 1 en el espejo: la caché de cajas de
  sectores usaba `id()` sin retener la referencia y Python reutilizaba
  el id de niveles liberados, devolviendo cajas de otro nivel de
  forma intermitente. La caché ahora retiene la referencia.

## Limitaciones honestas
Sin Godot en esta máquina: importación, ejecución en motor, render,
captura de ratón, layout táctil, escala/pivotes de billboards,
sensaciones de disparo y rendimiento se verifican en la primera
apertura del usuario. El balance está medido con jugador guionizado
de puntería perfecta (completa en 20,4 s sin recibir daño usando el
pasillo como cuello de botella); contra una persona será otra cosa y
se afina jugando en la compuerta. Enemigos solo frontales, sin
rotaciones ni frames; armas con pose única y animación procedural.
Sin audio todavía (Fase 5) ni especiales completos de nivel (Fase 3).

## Compuerta
Fase 3 — niveles vivos: especiales completos (puertas de sigilo,
ascensores, trampas, secretos, salida y salida secreta),
automapa-pergamino, flujo de autoría y primer nivel completo E1M1.
No se avanza sin aprobación del usuario de esta Fase 2.
