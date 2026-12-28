# QA Fase 6 — Auditoría de código, textos, arte, audio e interfaz

Auditoría estática + métricas de assets + Godot 4.2.2 headless en copia.
No sustituye jugar: sin verificación de render con ventana, captura de
ratón, sensación, rendimiento ni exportaciones. El agente visual
trabaja en paralelo en iluminación/escala de armas/HUD/menús con
capturas Xvfb; los hallazgos de interfaz de aquí deben reverificarse
tras su rediseño (ver §7).

## 1. Método y comandos

- `tools/qa_fase6_auditoria.py` (nuevo, reproducible; salida 1 solo por
  errores duros): parsea los `.gd` (clases, señales, funciones/aridad,
  constantes), expande referencias `res://` dinámicas desde los
  catálogos reales, cruza eventos de la sim con audio/HUD/main/
  renderer, calcula contraste estático, audita PNG con PIL/numpy y
  OGG decodificando con ffmpeg/ffprobe.
  - `python3 tools/qa_fase6_auditoria.py [--json ruta] [--sin-audio]
    [--sin-imagenes]` → **salida 0, 0 errores duros, 44 avisos**
    (ejecución completa con imágenes y audio tras las correcciones).
- Godot `4.2.2.stable.official.15073afe3` en copia del proyecto fuera
  del árbol compartido (sin tocar su `.godot/`):
  `--headless --import` → salida 0, 0 `SCRIPT ERROR`/parseo;
  `--headless --quit-after 180` → salida 0, 0 errores de script;
  17× `mesh_get_surface_count: Parameter "m" is null` del renderer
  dummy headless (artefacto conocido, no error de script) y aviso de
  objetos filtrados al salir por `--quit-after`.
- Sonda headless sobre el HUD instanciado: foco inicial de Créditos =
  «Volver», de Opciones = primer `HSlider`, y escala de paneles
  correcta para el área útil dada (la ventana headless es cuadrada,
  853×853 a `content_scale_factor` 1,5: los tamaños ocupados con
  layout real no son fiables en headless, la fórmula sí).
- Revisión visual de las 2 hojas de contacto y del fondo de menú
  (coherentes, sin texto incrustado) y de una captura de menú del
  agente visual. No se revisó pieza a pieza las 63 PNG en ventana.

## 2. GDScript: números exactos

- 24 archivos `.gd`, 10.286 líneas, 21 clases globales, 371 funciones.
- Referencias `res://`: 181 comprobadas (17 literales + 164 dinámicas
  expandidas desde catálogos/niveles/audio), 165 destinos únicos,
  **0 rotas**.
- Señales: 43 declaradas (15 EventBus + 22 Hud + 6 SaveManager);
  66 emisiones con aridad comprobada; 27 conexiones a señales propias
  + 40 conexiones builtin de UI; 67 handlers comprobados por aridad
  (incl. lambdas y `.bind()`); 0 señales declaradas sin emitir;
  16 emitidas sin oyente (10 EventBus + 6 SaveManager: API de dominio
  sin consumidor actual, no se eliminan sin decisión del coordinador).
- Llamadas contra definiciones reales: 62 `Clase.metodo()`, 182
  accesos `Clase.CONSTANTE`, 157 métodos sobre variable tipada/
  autoload, 1.690 llamadas desnudas; **0 métodos inexistentes o
  aridades erróneas** en estas categorías.
- Botones/controles: 2 sitios `Button.new()` (factoría `_boton()` y
  bucle táctil de 7 botones), 28 llamadas a la factoría, 1 sitio
  `HSlider`/`CheckBox`/`OptionButton`/`ProgressBar` (en bucle),
  6 `TextureRect`, 4 `Label`, 1 `PanelContainer`, 4 `ColorRect`;
  21 `custom_minimum_size`; `FOCUS_ALL` en la factoría de botones de
  menú, `FOCUS_NONE` en táctiles; 20 `MOUSE_FILTER_IGNORE` en
  etiquetas/iconos/mira/velos/automapa; 0 `MOUSE_FILTER_STOP/PASS`
  explícitos (las pantallas de menú consumen clics por defecto de
  `Control`, no probado en ventana).
- `TODO/FIXME/XXX/HACK/print/prints/printerr/breakpoint/assert`: 0.
  `push_warning`: 3 (audio: bus/stream/estado desconocidos, legítimos).
  `push_error`: 0.
- Eventos de simulación: 72 tipos emitidos; manejados por nombre en
  audio 67/72, HUD 25/72, main 13/72, combat_renderer 9/72. Sin
  sonido (por diseño o baja prioridad): `enemigo_prepara_ataque`,
  `enemigo_falla`, `jefe_en_vuelo`, `salida` (cubierta por
  `nivel_completado`), `veneno_termina`.
- Código sin referencias en GDScript (avisos, no borrado): 14
  funciones —8 de API pública de audio, `exportar_progresion()` y
  `enemigos_dormidos_automapa()` y `_claves_int()` (privada, muerta)
  en combat_sim, `estado_inicial()` en progresión,
  `dificultad_disponible()` y `aplicar_reliquia_campana()` en
  SaveManager— y 4 constantes (`JUMP_HEIGHT`, `TICK_RATE`, `MOTIVOS`,
  `RANURAS_MANUALES`). Varias son espejo/API documentada.

## 3. Arte

- 63 PNG bajo `assets/`: 60 referenciadas en juego, 3 documentales
  sin uso en juego (2 hojas de contacto + composición FPS, ≈9,6 MB).
  63/63 con `.import`; en total 179 `.import` (PNG+OGG+WebP), 0 con
  `source_file` roto, 0 UID duplicados.
- Dimensiones/modos: 20× 512×512 RGBA (cartas/reliquias), 18×
  1024×1024 RGBA (6 armas + 8 enemigos + 4 jefes), 12× 512×512 RGB
  (texturas), 7× 256×256 RGBA (iconos/sigilos/mira), 2× 1920×1080 RGB
  (fondo menú, composición), 1× 1024×1024 RGB (pergamino), 1×
  1024×512 RGBA (marco HUD), 2 hojas de contacto.
- Alfa: ninguna RGBA con alfa ≠ 0 en las 4 esquinas; única caja de
  contenido que toca todos los bordes: `marco_hud.png` (marco
  completo, esperable). **Halo verde en borde junto a transparencia:
  0 px en las 63** (el frasco antiveneno tiene 110 px verdes
  interiores del líquido, no halo de recorte).
- Costura de texturas 512×512 (diferencia media bordes opuestos):
  entre 0,00 (`puerta_piedra`) y 16,26 (`runas_sigilo` vertical);
  coincide con `docs/08-arte.md`. `cristal_morado` y `vitral_luz`
  son las más saturadas del conjunto.
- Peso: PNG ≈43,3 MB; `assets/` ≈67 MB con 44 WebP originales/
  rechazados (≈16 MB) en `originales/`. Con `export_filter=
  "all_resources"` en los 4 presets, originales y hojas de contacto
  entrarían en el paquete si el coordinador no los excluye.
- Sin tipografía propia (`assets/fonts/` solo `.gitkeep`): fuente por
  defecto de Godot. Glifos 🔒 ☠ ⚔ ✓ ✕ ▲ no están en la fuente base
  (`has_char=false` en sonda; el fallback del sistema puede cubrirlos
  en escritorio, no confirmado en Android ni en captura).
- Antorchas: una `OmniLight3D` por antorcha, máximo 15 en E1M2
  (conteo estático; sin sombras por código; rendimiento no afirmado).

## 4. Audio

- 72 OGG: 72/72 en manifiesto, 72/72 referenciados por AudioManager,
  0 sin referencia, todos Vorbis 44.100 Hz; 61 mono (SFX) + 11
  estéreo (6 músicas + 5 ambientes); duración total 422,4 s.
- Pico máximo −1,47 dBFS (`musica_victoria`); **0 muestras en
  clipping** en los 72. Silencio inicial máximo 17,8 ms (`recarga`,
  con 127,3 ms finales en 0,9 s); el resto ≤1,8 ms.
- Loops: 13 según manifiesto (6 músicas, 5 ambientes,
  `ascensor_loop`, `incensario_loop`). Los `.import` traen
  `loop=false` pero AudioManager activa `loop=true` en código para
  `musica_*`/`ambiente_*`/`*_loop`: correcto. Salto última→primera
  muestra frente a diferencia interna p99/máxima (canal 0): en 12/13
  el salto es menor que la diferencia máxima interna (p. ej.
  `musica_menu` 1638 < 3780; `musica_victoria` 1679 < 3987); único
  caso por encima: `ambiente_catedral` salto 446 frente a máxima 419
  (p99 180), candidato a clic tenue no confirmado sin escuchar.
  Nadie escuchó el audio en esta auditoría: solo decodificación.

## 5. Interfaz y textos

- Contraste estático (colores declarados, no fondo real): botón
  11,86:1, botón hover 13,68:1, título/panel 12,60:1, texto/panel
  11,92:1, ayuda/oscuro 5,58:1 (mínimo), estado/oscuro 7,73:1,
  automapa/pergamino claro 6,21:1.
- Paneles centrados fijos: 8, máximo 1080×680. A `escala_ui` 1,5 el
  área útil es ≈853×480: sin reajuste, botones inferiores quedaban
  fuera de pantalla (corregido, §6.4; el rediseño de menús puede
  superarlo, reverificar).
- Táctil: 7 botones de 104×72 (≥48 px de diseño), joystick 160×160
  con botón 64×64, solo visibles jugando con pantalla táctil;
  emulación ratón↔táctil desactivada en `project.godot` (correcto).
- Foco: botones de menú enfocables con foco inicial por pantalla;
  main libera el foco al entrar en juego; táctiles `FOCUS_NONE`.
  La elección 1 de 3 anuncia flechas + Enter y teclas 1-3 (1-3 y foco
  inicial en código; flechas no verificadas en ventana).
- Nombres de los 24 niveles + arena + prueba coherentes en JSON, sin
  faltas claras. Tipos de cosa: antorcha 238, vida 231, sigilos
  brasa/velo/ceniza 10/8/8, 1 jefe de cada tipo.

## 6. Errores corregidos (mínimos, sin tocar balance)

1. **Veneno mudo en HUD**: la sim emite `veneno_aplicado`/
   `veneno_termina` y el HUD esperaba `jugador_envenenado`/
   `veneno_fin`; el mensaje «¡Veneno en la sangre!» nunca salía.
   Añadidos los nombres reales (+ `botin`, `enemigo_resucita`,
   mensajes de escudo de cristales y furia de Vharok) en
   `src/ui/hud.gd`.
2. **Telegrafiados de jefe sin sonido**: `jefe_prepara_aliento/
   veneno/resurreccion`, `aliento`, `veneno_area`, `jefe_furia`,
   escudo de cristales, huevos de la Madre, destructibles y
   `cantor_resurreccion_falla` no tenían SFX. Mapeados a archivos
   existentes en `src/audio/audio_manager.gd` (audio 51→67/72).
   Regresión en el auditor: todo `jefe_prepara_*` debe sonar.
3. **Jefe equivocado**: main anunciaba siempre «El Portero ha
   caído» también en E2M5/E3M5/E4M5; ahora usa
   `NOMBRES_JEFE[_episodio]` (`src/main.gd`).
4. **Esc en subpantalla desde pausa reanudaba con el overlay
   visible** (opciones/ranuras/campaña/créditos): flag
   `_subpantalla_abierta` en main; Esc vuelve atrás. Y **paneles a
   `escala_ui` 1,5 desbordaban**: reajuste central en HUD
   (`reajustar_paneles()`, conectado a `size_changed` y reaplicado
   tras cambiar `content_scale_factor`).
5. **Foco**: Créditos no enfocaba «Volver» (callejón de teclado con
   Esc); Opciones enfocaba el primer CheckBox saltándose los
   deslizadores; Campaña empieza ahora en dificultad. Verificado por
   sonda headless (Créditos→Volver, Opciones→HSlider).
6. **Textos de jugador**: «Snapshot incompatible» → «Guardado
   incompatible»; ayuda en juego ahora incluye ratón/Espacio/Shift;
   recogidas con nombre legible («cartuchos», «sigilo de brasa»…)
   en vez de IDs crudos; pausa muestra solo efectos activos con
   nombre legible en vez de claves internas con valores por defecto;
   descripciones de cartas/reliquias sin jerga interna (`(evento …)`,
   `sim.enemigos_dormidos_automapa`, `hitscan`, `ticks`, `x1,5625` →
   `×1,5625`, `-50 %` → `−50 %`) en
   `src/progression/progression_catalog.gd` **y** espejo
   `tests/reference/velo_progresion.py` (20/20 descripciones
   idénticas comprobadas); descripciones de respaldo de main
   corregidas donde prometían otro efecto (Sangre del Vigía, Corazón
   de brasa, Frasco, Escudo, Ojo explorador, Pasos silenciosos);
   créditos sin jerga de proceso; título de automapa «Tab o Mapa».
7. **Clic de interfaz** en todos los botones de menú (factoría
   `_boton()` → `ui_clic` si el autoload existe) y el arrastre táctil
   de mirada ya no rota al arrastrar sobre botones táctiles.
8. **Código muerto retirado** en HUD: `_fila_dificultad()`,
   `mostrar_fin_episodio()`, `hay_pantalla_visible()`,
   `_botones_dificultad_menu`. Cabeceras obsoletas de HUD/progresión.
9. **READMEs de módulo** con estado falso actualizados: bosses
   (4 jefes jugables), levels (campaña completa), progression,
   combat y audio («integración pendiente» ya hecha en Fase 5).
   No se tocaron `src/ui/README.md` ni `src/render/README.md`
   (área del agente visual; siguen diciendo «Fase 4»).

Archivos compartidos modificados por esta auditoría (11):
`src/ui/hud.gd`, `src/ui/automap_view.gd`, `src/main.gd`,
`src/audio/audio_manager.gd`, `src/progression/progression_catalog.gd`,
`tests/reference/velo_progresion.py`, `src/bosses/README.md`,
`src/levels/README.md`, `src/progression/README.md`,
`src/combat/README.md`, `src/audio/README.md`. Nuevos:
`tools/qa_fase6_auditoria.py` y este documento. No se tocó lógica de
balance ni simulación; no se empaquetó ni se editaron README/CHANGELOG
finales. Comparación de hashes contra el snapshot inicial: ningún
otro agente había editado archivos compartidos hasta ese momento
(solo archivos nuevos suyos).

## 7. Hallazgos no corregidos y por qué

- **Campana de vigía no conecta con el automapa** (texto que promete
  sistema no conectado): la reliquia dice «Los enemigos dormidos se
  ven en el automapa» y `CombatSim.enemigos_dormidos_automapa()`
  existe, pero main nunca pasa los dormidos a
  `hud.mostrar_automapa()` ni `automap_view` los dibuja. Es
  presentación (main/HUD/automapa): lo dejo al agente visual/
  coordinador con la corrección exacta sugerida.
- **Interfaz que el rediseño de menús puede superar** (reverificar
  tras recapturas): reajuste de paneles a escala alta, foco de
  Créditos/Opciones/Campaña, ayuda de controles, clic UI, contraste
  estático y el texto «Arena de combate (Fase 2)» del menú
  (numeración interna visible al jugador, visto en captura; no lo
  edité por el rediseño en curso). No quedan superados por el
  rediseño: Esc en subpantallas, mensajes de veneno/escudo/furia,
  nombre del jefe caído y la Campana de vigía.
- Ramas HUD para eventos que la sim no emite (7):
  `jefe_danado`, `jugador_envenenado`, `veneno_fin`,
  `jugador_desvenenado`, `cantor_resucita`, `carta_aplicada`,
  `reliquia_aplicada` (contrato defensivo inofensivo; el auditor los
  lista como aviso). Renderer maneja también `cantor_resucita` y
  `jugador_envenenado` inexistentes.
- Señales sin oyente (16), funciones/constantes sin referencias
  (14+4) y catálogos de respaldo de main para un
  `ProgressionCatalog` que existe: no se borra API/espejo sin
  decisión del coordinador. `_claves_int()` muerta en combat_sim:
  territorio del agente de simulación.
- `export_presets.cfg`: comentario obsoleto («no hay Godot… se
  revisan en Fase 6») y presets sin opciones de plataforma
  (Android sin SDK/keystore definidos): empaquetado del coordinador.
  Excluir `originales/` y hojas de contacto del paquete (§3).
- Glifos 🔒☠⚔✓✕▲ sin fuente propia: riesgo de tofu según sistema;
  verificar en recapturas/Android antes de sustituirlos.
- Descripciones de dificultad en minúscula inicial y «equipo de
  vigilia» frente a «Vigía»: consistencia menor, en HUD (rediseño).
- Error de carga de nivel ya no dice «puede estar aún en
  producción», pero sigue siendo texto técnico si un nivel faltara.

## 8. Limitaciones

Auditoría estática + métricas; contraste sobre colores declarados, no
sobre fondo/luz reales; layout calculado y sondado headless, no
medido en ventana ni Android; audio decodificado y medido, no
escuchado; arte medido por código y hojas de contacto, no revisado
pieza a pieza en ventana. Nada de esto afirma render con ventana,
captura de ratón, sensación, rendimiento ni exportaciones.
