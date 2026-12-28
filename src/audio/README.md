# src/audio — Audio

**Estado:** Fase 5: implementado. Audio original sintetizado + gestor
listo para autoload; falta la integración del coordinador (registrar el
autoload, importar los .ogg y llamar a la API desde main/HUD).

## Responsabilidad
Música adaptativa por estado, efectos originales y ambiente posicional,
volúmenes independientes (diseño §11). Reacciona a eventos; no decide
reglas de juego.

## Piezas
- `audio_manager.gd` — gestor `extends Node` **sin class_name** (se
  registra como autoload `AudioManager`). Crea los buses
  Musica/Efectos/Ambiente/Interfaz por código si no existen.
- `tools/generar_audio.py` — sintetiza todo el audio localmente
  (numpy/scipy + ffmpeg/libvorbis), sin samples ni material con
  copyright. Determinista por nombre. Regenerar todo tarda ~3 min;
  `--solo nombre1,nombre2` regenera piezas sueltas.
- `assets/audio/*.ogg` — 72 archivos, 4,95 MiB (ver manifiesto).
- `assets/audio/manifest_audio.json` — inventario medido post-códec
  (duración, pico, RMS, loop, canales, bytes).
- `tests/reference/test_fase5_audio.py` — verificación por código:
  ffprobe, pico ≤ −1 dBFS, RMS, silencio inicial, salto de loop medido,
  y coherencia gestor↔catálogo. 755 comprobaciones.

## Inventario (72)
- **Música** (estéreo, loop): `musica_menu` 48 s, `musica_exploracion`
  48 s, `musica_combate` 32 s, `musica_jefe` 27,4 s, `musica_victoria`
  24 s, `musica_derrota` 24 s. Identidad: catedral bajo ceniza — drone
  en Re, órgano y coro aditivos con formantes, campanas inarmónicas,
  percusión ritual en combate/jefe.
- **Ambientes** (estéreo, loop 30 s): `ambiente_viento_ceniza`,
  `ambiente_catedral` (ep. 1), `ambiente_galerias` (ep. 2),
  `ambiente_coro_ahogado` (ep. 3), `ambiente_corona` (ep. 4).
- **SFX** (mono, para posicional 3D): disparo de las 6 armas
  (`incensario_loop` es el chorro continuo en loop), recarga, cambio de
  arma, sin munición, impactos pared/enemigo/aire, explosión; enemigos
  por familia (humanoide/bestia/araña/cuervo/piedra ×
  despertar/dolor/muerte) + disparo enemigo, canto del cantor y
  resurrección; jefe (aparece, telegrafiado, golpe, fase, muerte);
  mundo (puerta de piedra, `ascensor_loop` + llegada, interruptor,
  teletransporte, trampa, sigilo recogido/falta, secreto/cercano,
  recogidas vida/munición/armadura, carta, reliquia, nivel completado);
  jugador (dañado, muerte, escudo, segundo aliento, veneno); interfaz
  (`ui_clic`, `ui_confirmar`, `ui_error`, `ui_guardar`).

Los loops son periódicos por construcción (frecuencias cuantizadas a
ciclos enteros del loop, ruido FFT periódico, colas con wrap-around,
reverberación circular); el salto medido tras Vorbis queda por debajo
del paso normal de la onda.

## Contrato / API
```gdscript
AudioManager.reproducir_musica("menu"|"exploracion"|"combate"|"jefe"
                               |"victoria"|"derrota", fundido := 2.0)
AudioManager.detener_musica(fundido := 1.5)
AudioManager.reproducir_ambiente("viento"|"catedral"|"galerias"
                                 |"coro_ahogado"|"corona", fundido := 2.5)
AudioManager.ambiente_para_episodio(episodio, fundido := 2.5)  # 1..4
AudioManager.sfx(nombre, posicion_global := null, volumen_db := 0.0)
AudioManager.ui(nombre, volumen_db := 0.0)
AudioManager.iniciar_bucle(nombre, posicion := null)   # incensario/ascensor
AudioManager.detener_bucle(nombre, fundido := 0.3)
AudioManager.procesar_eventos(eventos)  # dicts de la sim, con "tipo"
AudioManager.set_volumen(bus, 0..1) / get_volumen(bus)
AudioManager.set_mute(bus, bool) / esta_muteado(bus)
AudioManager.volumenes() -> Dictionary  # para guardar configuración
AudioManager.aplicar_volumenes(d: Dictionary)
AudioManager.duck_musica(db := -5.0, ...)
```
- `procesar_eventos` traduce los eventos de `combat_sim.gd` /
  `world_model.gd` a SFX (tabla `SFX_POR_EVENTO` + casos con datos:
  arma, familia del enemigo, tipo de recogida). Posición: `pos`
  Vector2 de la sim → Vector3 `(x, z, -y)`, misma convención que el
  renderer. No cambia la música de estado: eso lo decide el
  coordinador. El incensario se enciende con su evento `disparo` y se
  apaga solo si el evento deja de llegar 300 ms.
- EventBus: el gestor escucha solo señales que no duplican eventos de
  la sim (`level_started` → ambiente del episodio, `card_chosen`,
  `relic_acquired`, `game_saved`, `game_loaded`). Desactivable con
  `set_escuchar_event_bus(false)`.
- Pool SFX 2D (24) y 3D (16) con cooldown por nombre y variación de
  pitch ±5 % (la interfaz no varía). Ducking de música vía
  `AudioEffectAmplify` en el bus Musica; automático al recibir
  `jugador_danado` y `jefe_prepara_golpe`.

## Integración (Fase 5, hecha)
Autoload `AudioManager` registrado en `project.godot`; los 72 .ogg
tienen su `.import`; `src/main.gd` llama `reproducir_musica` en los
cambios de estado, `procesar_eventos(eventos)` junto al
renderer/HUD y `ui(...)` en botones y subpantallas.

## Qué NO debe hacer
Decidir reglas de juego; reacciona a señales y eventos.
