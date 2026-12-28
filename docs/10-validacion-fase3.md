# 10 — Validación de la Fase 3 (niveles vivos)

Entrega sobre la Fase 2 aprobada, siguiendo el alcance exacto de
`04-fases-y-entregables.md`: especiales completos, automapa-pergamino,
flujo de autoría decidido y primer nivel completo E1M1 con secretos.
Sin roster completo ni jefes (Fase 4) y sin campaña completa
(Fase 5). El arte de la Fase 1 se integra tal cual; no hizo falta
arte nuevo: el automapa usa el pergamino ya producido.

## Qué se implementó

### Especiales de linedef/sector (`src/world/`, catálogo del diseño §1)
Semántica exacta de cada uno en `docs/11-autoria-niveles.md`. En
resumen: puertas normales, de sigilo brasa/velo/ceniza con aviso si
falta, que cierran tras cruzar, pared secreta que en el automapa
parece pared normal, ascensores y plataformas que arrastran a quien
pisa, techo trampa que baja al entrar y aplasta a 20/s (también a
enemigos), interruptores remotos por tag (la puerta que abren no
vuelve a cerrar), teletransporte a destino marcado, salida y salida
secreta con estadísticas, suelos que dañan 5/10/20 por segundo,
secretos contados al entrar y luz de sector parpadeante/pulsante
determinista por tick. El compilador valida especiales con destino
real y alcanzabilidad con rangos móviles y teletransportes; las
mallas dinámicas llevan anclas por vértice para seguir suelo/techo
y luz de cada sector.

### Automapa-pergamino (`src/ui/automap_view.gd`, Tab o botón Mapa)
Dibuja solo linedefs con algún sector adyacente visitado; las
secretas sin abrir se ven como pared normal; puertas en dorado,
puertas de sigilo en el color de su sigilo, salida en verde y
salida secreta en amarillo; flecha del jugador con orientación.
La lógica de qué se ve vive en `WorldModel.lineas_automapa` y está
probada en espejo: al empezar no se filtra ni la salida ni el sigilo.

### Flujo de autoría (decisión de fase)
Autoría en texto asistida por validador, sin editor propio todavía:
`tools/nivel_builder.py` (sectores como polígonos CCW),
`tools/plantilla_nivel.py` (nivel mínimo válido),
`tools/validar_nivel.py` (errores con código y detalle legible,
salida 0/1) y guía en `docs/11-autoria-niveles.md`. Ningún nivel
entra sin validar sin avisos.

### E1M1 — La Catedral Hundida (`assets/levels/e1m1.json`)
23 sectores, 109 linedefs, 16 enemigos de los 4 tipos de la Fase 2,
24 recogidas, 2 secretos y todos los especiales del catálogo:
entrada con primer acólito y destino de teletransporte, pasillo con
luz parpadeante, puerta que cierra tras cruzar, nave con 4 pilares
y emboscada de 5 (ballesta y armadura de cuero), ala este tras
puerta con cetro y cámara del sigilo de brasa bajo techo trampa y
luz pulsante, pared secreta al oeste (incensario, armadura de
placas, secreto 1), puerta de sigilo al norte, sala del ascensor,
galería con plataforma sobre foso de ceniza que daña hacia la
cámara con salida secreta (secreto 2), teletransporte de atajo a la
entrada, interruptor que abre la puerta remota y sala de salida
guardada por centinela y acólito. Autoría reproducible en
`tools/autoria_e1m1.py`; compila sin avisos.

### Fin de nivel
Pantalla con tiempo, eliminados %, secretos %, recogidas,
precisión, vida y daño recibido; reintentar nivel, arena de la
Fase 2 o salir, sin botones muertos. Morir muestra la misma
estadística y reintentar reinicia el nivel con inventario inicial
(el guardado y la progresión entre niveles son Fase 5; E1M2 y el
nivel secreto jugable llegan con el episodio 1 en la Fase 4).

## Cómo se juega E1M1
Godot 4.x → Importar `project.godot` → F5 (arranca en E1M1; la
arena sigue en pausa/fin). WASD, ratón, clic disparar, 1–6/rueda
arma, R recargar, **E usar** puertas/sigilos/interruptor/salida,
**Tab automapa**, Espacio saltar, Shift despacio, Esc pausa.
Ruta: nave → ala este por la puerta → sigilo de brasa bajo la
trampa → puerta de sigilo al norte → ascensor → galería →
interruptor → puerta remota → salida. La pared oeste de la nave y
la plataforma sobre el foso esconden los secretos.

## Pruebas reales
- **Suite espejo Python: 73 pruebas OK** (22 Fase 1 + 29 Fase 2 +
  22 Fase 3): cada especial uno a uno sobre E1M1 (sigilo que falta
  avisa y no abre, puerta que cierra tras cruzar, ascensor que sube
  con el jugador a 3 m, plataforma en ciclo con pausa, techo trampa
  que baja/aplasta/sube, daño de suelo 10/s exacto, secreto contado
  una vez, teletransporte a la entrada, interruptor que abre la
  puerta remota, pared secreta que bloquea y se abre, luz dinámica
  determinista, salida y salida secreta con estadísticas),
  automapa sin filtrar lo no explorado, 5 rechazos del compilador
  con código exacto y **jugador guionizado que completa E1M1**:
  70,7 s, 16/16 eliminados, 1/2 secretos, vida 90, armadura 100,
  daño recibido 30, precisión 70,2 %, munición sobrada al salir
  (30 cartuchos, 36 virotes, 6 cristales, 100 aceite).
- **`tools/validate_fase3.py`**: estructura, constantes de
  especiales espejadas, referencias `res://`, E1M1 sin avisos con
  todos los especiales, flujo de autoría ejecutado (plantilla
  generada y validada, nivel roto rechazado con código), parser
  GDScript y suites ejecutadas. Resultado en el reporte de entrega.
- **Parser GDScript externo (gdtoolkit)**: todos los `.gd` sin
  errores de sintaxis. No sustituye a Godot.

## Errores encontrados y corregidos
- El techo trampa se reactivaba al **salir** cruzando su linedef y
  encerraba al jugador en un ciclo: ahora solo se activa al entrar.
- La rejilla de navegación atravesaba los bordes `bloquea_paso` de
  la cámara del sigilo: ahora bloquean como sólidos al navegar.
- La puerta remota se cerraba sola tras el interruptor y dejaba al
  jugador sin camino si tardaba peleando: abierta por interruptor,
  no vuelve a cerrar.
- Al morir el jugador, los especiales se congelaban (el tick vivía
  en el jugador): el mundo sigue tickeando aunque el Vigía caiga.
- La precisión podía pasar del 100 % con la escopeta: los disparos
  cuentan perdigones y el chorro del incensario no cuenta.

## Limitaciones honestas
Sin Godot en esta máquina: importación, render de mallas dinámicas,
layout del automapa y táctil, captura de ratón, sensaciones y
rendimiento se verifican en la primera apertura del usuario. El
balance de E1M1 está medido con bot de puntería perfecta y ruta
conocida (70,7 s es un suelo, no el tiempo humano; el objetivo de
diseño de 6–12 min por nivel se juzga jugando). Enemigos solo
frontales, sin audio todavía (Fase 5), sin cartas/reliquias ni
jefes (Fase 4). La sala de prueba de la Fase 1 valida con un aviso
esperado (repisa inalcanzable caminando: es un banco de pruebas).

## Compuerta
Fase 4 — bestiario completo de 8, jefes de episodio con fases,
cartas y reliquias entre niveles, episodio 1 completo (5 niveles +
secreto) con su jefe. No se avanza sin aprobación del usuario de
esta Fase 3.
