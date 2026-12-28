# 06 — Validación de la Fase 0

## Qué se entregó

Diseño y arquitectura completos de VELO DE CENIZA en Godot 4, con la
campaña fijada por decisión del usuario: **4 episodios × 5 niveles = 20
niveles**, cada episodio cierra con jefe, **más 1 nivel secreto escondido
por episodio** (4 en total, aparte de los 20).

- `docs/00-vision-y-alcance.md` — fantasía, pilares, qué es y qué no es,
  relación con MINES & KINGDOMS sin dependencia.
- `docs/01-diseno-juego.md` — modelo de mundo por sectores, jugador, 6
  armas con números, bestiario de 8 con IA por estados y alerta por
  sonido, 4 jefes de episodio, sigilos, secretos, campaña 4×5 + 4
  secretos, cartas/reliquias, dificultades, controles PC/Android, audio
  y guardado.
- `docs/02-arquitectura.md` — 13 módulos con contratos, tick determinista
  de 60 Hz, formato de nivel JSON versionado, compilador/validador,
  compilación de sectores a mallas 3D, rendimiento y riesgos.
- `docs/03-plan-de-pruebas.md`, `docs/04-fases-y-entregables.md` — plan de
  7 fases (0–6) con entregables, criterios de salida y compuertas.
- `docs/05-direccion-artistica.md` — identidad dark/grimdark, paleta,
  siluetas, UI y estándar de revisión de arte.
- Estructura Godot 4: `project.godot` (acciones de entrada FPS, autoload
  `EventBus`, GL Compatibility), `export_presets.cfg` con 4 presets
  documentados sin afirmar exportaciones, `src/` con 13 módulos y su
  contrato, `assets/`, `tests/`, `tools/`, `.gitignore`, README raíz y
  esqueleto `src/core/event_bus.gd` con señales de dominio.

## Validación ejecutada

`python3 tools/validate_fase0.py` → **78 comprobaciones, 0 fallos, salida
0**: módulos y contratos, assets, docs 00–05, campaña 4 episodios/20
niveles + secretos fijada en visión/diseño/fases, claves y 14 acciones de
entrada en `project.godot`, 4 presets, referencias `res://` existentes,
README y `.gitignore`.

## Errores encontrados y corregidos

- La propuesta original era de 3 episodios; al fijar el usuario 4×5 se
  actualizó visión, diseño (cuarto jefe: Cantor Mayor del Velo pasa a
  episodio 3 y el Heraldo de la Corona cierra el 4), arquitectura,
  pruebas, fases y README, y el validador lo comprueba.

## Limitaciones honestas

Sin Godot en esta máquina: no se validó importación del proyecto,
parseo/ejecución GDScript en motor, render, captura de ratón, rendimiento
ni exportaciones. No hay escena jugable todavía por diseño de la Fase 0.
Los números de balance marcados *provisional* en el diseño se afinan con
simulación y jugando en cada compuerta.

## Compuerta

Fase 1 — núcleo FPS: formato de nivel, compilador/validador, sectores a
mallas 3D, movimiento y colisiones, sala de prueba jugable. No se avanza
sin aprobación del usuario de esta Fase 0.
