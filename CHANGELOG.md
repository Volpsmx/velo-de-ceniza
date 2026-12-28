# CHANGELOG — VELO DE CENIZA

## [Sin publicar] — balance

- Escopeta: enemigos comunes caen de un tiro a corta y media
  distancia (16–20 por perdigón, dispersión 3.5°, alerta 14 m).
- Daga: 50–60 (uno o dos golpes a los comunes). Ballesta 32–40,
  cetro 80. Los jefes también reciben este daño.
- Más munición: 50 cartuchos al empezar, tope 100 y recogidas mayores.
- Menos enemigos comunes por dificultad: Novicio 40 %, Vigía 55 %,
  Verdugo 75 %, Corona 100 % (mínimo uno de cada tipo por nivel).
- Todas las dificultades pegan y reaccionan más suave.
- Arena: ya no sale repetido el botón «Menú principal».

## 1.0.0 — Fase 6: QA y entrega final (2026-12-25)
- Campaña completa simulada en cadena (24 niveles, 4 jefes, 4
  salidas secretas) en Novicio y Vigía; Verdugo/Corona parciales
  del bot documentados sin afirmar imposibilidad.
- Fuzzing: 240 partidas, 432.000 ticks, 125.327.012 invariantes,
  40 guardados ida/vuelta y 24 determinismos, 0 violaciones.
- 3 errores reales corregidos: túnel de colisión con deltas
  grandes, snapshot sin enfriamiento de secreto cercano y aceite
  fraccionario truncado al cargar.
- Balance: veneno de araña 240→150 ticks y Madre de Arañas
  240/240/300→180/180/210, con antes/después medido en E2M5;
  hacha del Verdugo 35→30 y techo trampa menos letal
  (aplastamiento 20→10/s, subida 0,8→1,4 m/s).
- Auditoría completa GDScript/arte/audio/interfaz: 0 referencias
  rotas, 0 llamadas inexistentes, eventos de jefe con sonido,
  nombre de jefe correcto, foco y paneles corregidos, textos sin
  jerga interna.
- Correcciones visuales desde captura real: iluminación legible
  sin perder el dark, aberturas que ya no se ven como paredes,
  suelo/techo visibles, HUD y arma en pantalla a tamaño correcto,
  automapa funcional y Campana de vigía conectada.
- Pantalla de título espectacular y sistema visual de menús propio
  (piedra/hierro/latón/brasa, emblema, ceniza y brasas), verificado
  con capturas reales Xvfb + llvmpipe.
- Versión 1.0.0 en proyecto y presets; README de jugador y técnico,
  lista de primera apertura y paquete final verificado.

## 0.6.0-fase5 — Campaña completa
- Episodios 2–4: 15 niveles + 3 secretos (20 + 4 en total).
- Jefes Madre de Arañas, Cantor Mayor y Vharok menor jugables con
  3 fases, destructibles y telegrafiados.
- Guardado versionado v2 con checksum, migración, 3 ranuras +
  autoguardado y prueba reina de snapshot.
- Perfil con desbloqueos y Corona tras completar en Verdugo.
- Menús completos y audio original sintetizado adaptativo (72 OGG).
- Validación en Godot 4.2.2 headless real desde el zip.

## 0.5.0-fase4 — Bestiario, jefes y progresión
- Roster completo de 8 enemigos (araña, cantor, cuervo, verdugo).
- Portero de la Vigilia con 3 fases y llamadas de acólitos.
- 12 cartas y 8 reliquias con iconos propios; 4 dificultades reales.
- Episodio 1 completo: E1M1–E1M5 + La Bóveda Prohibida.

## Fase 3 — Niveles vivos
- Especiales completos: puertas de sigilo, ascensores, plataformas,
  techo trampa, interruptores, teletransporte, secretos, salida y
  salida secreta, luces dinámicas por sector.
- Automapa-pergamino sin filtrar lo no explorado.
- Flujo de autoría con validador y E1M1 La Catedral Hundida.

## Fase 2 — Combate
- 6 armas por máquina de estados con radio de alerta exacto.
- 4 enemigos con IA por estados, alerta por vista y por sonido
  propagado por sectores, navegación A*.
- Daño/armadura, recogidas, HUD de combate y arena completable.

## Fase 1 — Núcleo FPS y arte
- Formato de nivel JSON v1, compilador/validador con alcanzabilidad
  y sectores compilados a mallas 3D.
- Movimiento determinista con colisiones, escalones, salto y puerta.
- Set de arte profesional: 12 texturas tileables, 6 armas, 8
  enemigos, 4 jefes y UI, revisado pieza a pieza.

## Fase 0 — Diseño y arquitectura
- Visión, diseño exacto, arquitectura de 13 módulos, plan de
  pruebas, fases con compuertas y dirección artística dark.
- Campaña fijada por el usuario: 4 episodios × 5 niveles + 4
  secretos, jefe por episodio.
