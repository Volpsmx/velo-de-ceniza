# 14 — Validación Fase 6 y entrega final (v1.0.0)

Informe final de VELO DE CENIZA. Fuentes con detalle completo:
`docs/qa-fase6-sistemas.md`, `docs/qa-fase6-auditoria.md` y
`docs/qa-fase6-capturas.md`.

## Campaña simulada (jugador guionizado en cadena)

Bot con solo entradas por tick (mover, mirar, disparar, usar,
saltar, cambiar arma), ruta conocida y puntería al centro: suelo de
tiempo/daño, no tiempo humano. Flujo real: salidas secretas, carta
tras nivel, reliquia tras jefe, estado y reliquias entre episodios,
sigilos no, semillas exactas de `main.gd`.

| Dificultad | Resultado | Niveles | Muertes/reintentos | Tiempo bot | Daño bruto | Kills |
|---|---|---|---|---|---|---|
| Novicio | **Completa** | 24/24 (20 + 4 secretos, 4 jefes) | 1 / 4 | 3.168,1 s | 2.104,5 | 370/448 |
| Vigía | Cadenas de suite completas; campaña QA 18/24 | E1 y E2–E4 en cadena con reintentos; atasco QA en E4M1 | 22 / 31 (QA) | 2.508,2 s (QA parcial) | 1.884,2 | 287/347 |
| Verdugo | Parcial del bot | E1 completo 6/6; atasco en E2M1 con entrada débil (vida 53,4/armadura 0) | — | — | — | — |
| Corona | Parcial del bot | 4 niveles; atasco en E1M4 | — | — | — | — |

Honestidad: la campaña QA en Vigía se atasca en E4M1 (18/24) con
entrada débil de munición (cristales 8, aceite 30), aunque las
cadenas de suite en Vigía (E1 completo y E2–E4 completo, con
reintentos tras morir como un jugador real) pasan enteras y una
corrida QA anterior completó Vigía 24/24 (registrada en
`docs/qa-fase6-sistemas.md`). Es varianza del bot y de su estado de
entrada, no evidencia de nivel imposible. E2M1 en Verdugo se
completa con entradas razonables (100/100 y 75/50). Ningún nivel
trivial en Vigía. No se tocó balance de Verdugo/Corona sin
evidencia de imposibilidad.

## Fuzzing y estrés

- 240 partidas (60 por dificultad, 10 por nivel), 432.000 ticks
  aleatorios deterministas, **125.327.012 invariantes, 0
  violaciones**: vida/armadura/munición en rango, enemigos en
  estados válidos dentro de sectores, jefes coherentes, puertas y
  movers en rango, sin NaN/infinito en snapshot recursivo.
- 40 guardados ida/vuelta idénticos (snapshot → codec real →
  restaurar → snapshot canónico idéntico → re-guardado byte a byte
  idéntico → mismos eventos con las mismas órdenes).
- 24 determinismos con hash de snapshot idéntico.
- Análisis estático anti-soft-lock: 435 invariantes, 0 violaciones
  (alcanzabilidad con sigilos progresivos a salidas, secretos,
  sigilos y jefes; destinos de especiales por tag).

## Errores reales encontrados y corregidos

1. Colisión podía tunelar paredes con deltas grandes y dejar
   entidades fuera de sectores → subpasos ≤ radio/2 (máx. 32),
   GDScript + espejo, con regresión.
2. Snapshot omitía el enfriamiento de «secreto cercano» → eventos
   divergían tras cargar; añadido con valor por defecto compatible.
3. Aceite fraccionario se truncaba a entero al restaurar → `float`
   en GDScript y espejo, con regresión.
4. Compilador dibujaba pared sobre toda abertura de dos lados: las
   aberturas libres parecían paredes y tapaban puertas abiertas →
   quad central solo en `bloquea_paso`/`secreta`; cara de puerta
   cerrada con textura de puerta; pared secreta sube con la lógica.
5. Suelo/techo negros por culling de winding; HUD/arma fuera de
   pantalla por anclaje contra área cero bajo `CanvasLayer`;
   automapa 0×0 tapado por su pergamino; halo del menú era el
   acólito 3D tras los paneles. Todo corregido y re-verificado en
   captura real.
6. Campana de vigía prometía enemigos dormidos en el automapa y no
   estaba conectada → conectada (0 marcadores sin reliquia, 16 en
   E1M1 con ella; sin fuga de información).
7. HUD: nombres de evento de veneno corregidos, mensajes de botín/
   resurrección/escudo/furia, nombre de jefe correcto por episodio,
   Esc en subpantallas de pausa, foco inicial, textos sin jerga.

## Balance ajustado (antes/después medido)

Veneno de araña: 240→150 ticks (24→15 de daño total). Madre de
Arañas: fases 240/240/300→180/180/210 ticks (24/32/50→18/24/35).
E2M5 en Vigía con misma entrada/semilla, variantes 0–7: antes 0/8
completadas; después 1/8 y la cadena Vigía lo completó al segundo
intento. Vida mínima de E2M5 en Novicio: 0,79→49,9. El nivel sigue
duro, no trivial.

Además, medido en las cadenas de suite en Vigía: hacha del Verdugo
35→30 (era la fuente dominante en E4M1/E4M4) y techo trampa menos
letal (aplastamiento 20→10/s, subida 0,8→1,4 m/s; en E4M3 el bot
pasó de 146 a 28 de daño por aplastamiento y de morir siempre a
completar al primer intento en cadena). Con ello las cadenas E1 y
E2–E4 en Vigía pasan completas con reintentos.

## Auditoría GDScript / arte / audio / interfaz

- 0 referencias `res://` rotas (181 comprobadas), 0 llamadas
  inexistentes o con aridad errónea, 0 TODO/FIXME/prints, botones
  con función y foco revisados.
- Audio: 72 OGG en manifiesto y referenciados, 44,1 kHz, pico
  máximo −1,47 dBFS, 0 clipping; 12/13 loops sin salto; posible
  clic tenue en `ambiente_catedral` sin confirmar de oído.
- Eventos de simulación con sonido: 67/72 tras mapear telegrafiados
  de jefe a SFX existentes.
- Contraste de interfaz 5,58:1–13,68:1; táctil 104×72 y joystick
  160/64; glifos 🔒☠⚔✓✕▲ dependen del fallback del sistema
  (confirmar en ventana real, ver `docs/15`).

## Presentación: título y menús espectaculares

Pantalla de título nueva: arte dark de catedral-fortaleza bajo
ceniza (`fondo_titulo.png` 1920×1080), emblema propio, «VELO DE
CENIZA» en Noto Serif Display ExtraBold dorada (OFL 1.1), ceniza
cayendo y brasas subiendo, entrada con pulso. Menús con sistema
visual propio (piedra/hierro/latón/brasa, marcos forjados 9-slice,
hover/foco con brasa) en principal, campaña, guardar/cargar,
opciones, créditos, pausa, fin y elección de carta/reliquia. Sin
botones grises de motor y sin halo tras botones.

Brillo medio antes/después (luminancia 1280×720): menú 13,2→23,8;
E1M1 10,4→48,8; E4M1 14,7→42,5; título 25,5. Dark legible, no lavado.

## Capturas reales por software

Godot 4.2.2 + Xvfb + Mesa llvmpipe OpenGL3 sobre copia del
proyecto, arnés `tools/captura_qa.gd` (autoload solo en la copia).
Capturas finales en `workspace/your_files/`:
`velo-de-ceniza_v1.0_captura-titulo.png`, `-menu-principal`,
`-campana`, `-opciones`, `-e1m1`, `-nivel-tardio` (E4M1),
`-automapa-campana` y `-arma-cetro`. Método y límites en
`docs/qa-fase6-capturas.md`. llvmpipe valida composición, layout y
luz relativa; no GPU, color exacto, ratón ni rendimiento.

## Validación y paquete final

`tools/validate_fase6.py` corre auditoría, suites espejo completas,
fuzzing, campaña Novicio y Godot headless desde extracción limpia
del zip, con verificación archivo por archivo por hash.

Corrida final de `tools/validate_fase6.py` (completa, sin
`--rapido`): auditoría 0 errores duros, suite espejo 164 tests,
campaña Novicio completa, fuzzing 240 partidas / 432.000 ticks /
125.327.012 invariantes / 40 guardados ida/vuelta / 24
determinismos con 0 violaciones, zip verificado archivo por
archivo por SHA-256 contra el proyecto y Godot 4.2.2 headless
desde extracción limpia del zip (importación + 180 frames, 0
errores de script; solo el artefacto conocido
`mesh_get_surface_count` del renderer dummy y avisos de cursor/
Blend). Paquete: `velo-de-ceniza_v1.0.zip`, 401 archivos,
43,06 MiB, con `.import` incluidos y sin `__pycache__`,
`.godot/`, `originales/` ni hojas de contacto.

## Lo que solo verifica la ventana real / dispositivo

Lista exacta y criterio de «terminado» en
`docs/15-primera-apertura-godot.md`: captura de ratón y sensación,
escala/pivote de sprites en tu resolución, layout a tus tamaños de
ventana y escala UI, mezcla de audio de oído, FPS en tu GPU y en
Android, glifos con fallback, confirmación del artefacto
`mesh_get_surface_count` fuera del renderer dummy, y exportaciones
con plantillas/firma (ninguna ejecutada todavía; requisitos en
`README-TECNICO.md`).
