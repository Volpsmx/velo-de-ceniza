# 07 — Validación de la Fase 1 (núcleo FPS)

## Qué se implementó

Sobre la Fase 0 aprobada, solo Fase 1: sin combate (Fase 2), sin
niveles de campaña (Fase 3 en adelante). Código y arte originales.

- **Formato de nivel JSON v1** (`src/levels/level_loader.gd`): vértices,
  linedefs con banderas/especial/tag, sidedefs, sectores con
  alturas/texturas/luz y cosas. Cargador que valida y rechaza con
  códigos exactos (`formato_invalido`, `version_no_soportada`,
  `campo_faltante`, `sector_alturas_invalidas`, `luz_fuera_de_rango`,
  `textura_desconocida`, `vertice_fuera_de_rango`,
  `bandera_desconocida`, `especial_desconocido`, `sin_inicio_jugador`,
  `inicio_duplicado`, `cosa_tipo_desconocido`, entre otros).
- **Compilador/validador** (`src/levels/level_compiler.gd`): cierre de
  sectores en bucles (con huecos), sidedefs huérfanos/repetidos, cosas
  dentro de sector, alcanzabilidad desde el inicio con sigilos
  progresivos, sigilo tras su propia puerta detectado, salida
  alcanzable, avisos de sectores/secretos no alcanzables, rejilla de
  navegación de 0,5 m, visibilidad entre sectores (adyacencia y
  adyacencia de adyacencia, provisional para la IA de Fase 2) y datos
  de mallas 3D: suelos/techos triangulados (ear clipping con huecos),
  paredes por sidedef (sólida, inferior, superior y media), UV por
  posición mundial y luz de sector como color de vértice. Triángulos de
  sectores puerta marcados dinámicos con su sector.
- **Movimiento y colisión** (`src/player/player_sim.gd`,
  `src/world/world_model.gd`, `src/world/geometry.gd`): tick fijo
  determinista de 60 Hz, aceleración/fricción con peso (7,5 m/s frente,
  5,5 lateral), círculo de radio 0,35 contra linedefs con deslizamiento
  en esquinas, escalón ≤ 0,55 m, techo bajo que bloquea, salto de
  0,9 m, caída con altura registrada, mirada yaw en la entrada y pitch
  solo en presentación.
- **Puerta básica** (`src/world/door_sim.gd`): sector cuyo techo baja
  hasta el suelo; usar (E/clic derecho a ≤ 1,6 m) abre, se cierra sola
  tras 4 s, no cierra sobre el jugador. En presentación es un nodo
  separado escalado en Y según el techo dinámico.
- **Presentación** (`src/main.gd`, `src/render/level_renderer.gd`,
  `src/ui/hud.gd`): escena principal jugable, sectores compilados a
  `MeshInstance3D` agrupados por textura, luz de sector en color de
  vértice + antorchas como luces cálidas puntuales, niebla de ceniza,
  cámara FPS con captura de ratón e interpolación entre ticks, HUD con
  mira, sala, sector/velocidad, vista de la daga de ceniza con balanceo
  procedural, pausa funcional (Continuar/Reiniciar/Salir) y controles
  táctiles básicos (joystick, arrastre para mirar, Saltar/Usar).
- **Sala de prueba** (`assets/levels/prueba_fase1.json`, generada con
  `tools/autoria_nivel_prueba.py`): 18 sectores, 72 linedefs. Sala de
  entrada con dos pilares, pasillo norte con tres escalones hasta la
  sala alta, paso de techo bajo pasable (2,0 m), techo imposible
  (1,7 m), repisa alta no subible caminando (escalón de 1,1 m), foso
  con escalones de salida, puerta básica al sur con sigilo de brasa y
  salida, sector secreto al este de la sala alta.
- **Arte profesional** (instrucción del usuario en esta fase): set
  completo de 40 piezas en `docs/08-arte.md` — 12 texturas tileables
  512×512 con costura medida, 6 armas FPS, 8 enemigos y 4 jefes
  billboard, 10 piezas de UI — revisado pieza a pieza, con hoja de
  contacto y composición FPS de cohesión. La sala de prueba usa las
  texturas, la mira y la daga; enemigos/jefes/armas restantes quedan
  producidos para sus fases sin fingir sistemas que no existen.

## Cómo se juega la sala de prueba

Godot 4.x → Importar `project.godot` → F5. Clic captura el ratón.
WASD mover, ratón mirar, Espacio saltar, E o clic derecho usar la
puerta, Shift caminar despacio, Esc pausa. Android: joystick izquierdo,
arrastre derecho para mirar, botones Saltar/Usar.

## Pruebas reales ejecutadas

- **Suite espejo Python: 22 pruebas OK** (`tests/reference/`): rechazos
  del formato con motivo exacto (12 casos), compilador (alcanzabilidad,
  sector no cerrado, cosa fuera de sector, área de suelo de mallas =
  área de sectores, navegación/visibilidad), geometría (triangulación
  con hueco y en L con área exacta), movimiento (no atravesar pared,
  deslizar, escalones hasta la sala alta, escalón alto rechazado,
  techo bajo bloquea y paso bajo pasa, foso y salida por escalones,
  caída registrada, salto de 0,9 m, velocidad máxima, determinismo de
  900 ticks) y puerta (bloquea cerrada, abre con usar, cruza, cierra
  sola).
- **`tools/validate_fase1.py`**: estructura, constantes espejadas
  GDScript↔Python, referencias `res://`, nivel de prueba compilado por
  el espejo, arte completo presente y suite ejecutada. Resultado en el
  reporte de entrega.
- **Parser GDScript externo (gdtoolkit)**: todos los `.gd` sin errores
  de sintaxis. No sustituye a Godot.
- **Arte verificado por código**: tamaños exactos, alfa real, costura
  de texturas medida (detalle en `docs/08-arte.md`).

## Errores encontrados y corregidos

- Ápice de salto discreto a 60 Hz quedaba en 0,848 m con la velocidad
  teórica; `JUMP_VELOCITY` calibrada a 6,47 para ápice real de 0,9 m.
- La pausa habría congelado su propio menú (`get_tree().paused` con
  nodos en modo heredado): escena principal y HUD en
  `PROCESS_MODE_ALWAYS`, botones con `FOCUS_NONE`.
- Avisos del compilador marcaban los pilares como no alcanzables; los
  sectores sin altura transitable ya no avisan.
- Arte: cañón y escopeta regenerados tras revisión visual; método de
  tileado de la puerta sustituido (detalle en `docs/08-arte.md`).

## Limitaciones honestas

Sin Godot en esta máquina: no se validó importación, ejecución en
motor, render, captura de ratón, layout táctil, rendimiento ni
exportaciones. La lógica está probada en espejo y el GDScript parsea,
pero escala de sprites, pivotes, sensaciones de movimiento y luz real
se verifican en la primera apertura del usuario. Visibilidad entre
sectores provisional; navegación sin coste por altura todavía; armas con
pose única y enemigos solo frontales (sin rotaciones ni frames);
escopeta en pose alzada documentada en el manifiesto de arte.

## Compuerta

Fase 2 — combate: armas por máquina de estados, enemigos con alerta por
sonido/vista y navegación, daño/armadura, HUD de combate. No se avanza
sin aprobación del usuario de esta Fase 1.
