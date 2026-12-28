# VELO DE CENIZA — README técnico (v1.0.0)

## Arquitectura

Godot 4.2.2 o posterior (probado en 4.2.2 y 4.6), GDScript tipado, GL Compatibility, tick determinista de
60 Hz desacoplado del render. Separación lógica / presentación /
datos: la simulación no sabe dibujar; niveles, armas, enemigos,
cartas y reliquias son tablas de datos.

| Módulo (`src/`) | Responsabilidad |
|---|---|
| `core` | Autoloads, bus de eventos, RNG con semilla, constantes |
| `world` | Sectores/linedefs/sidedefs/cosas, especiales, colisión 2D |
| `render` | Sectores a mallas 3D, materiales, luz, niebla, partículas |
| `player` | Movimiento, vida/armadura, sigilos y munición |
| `weapons` | Catálogo y máquina de estados de armas |
| `enemies` | Catálogo, IA por estados, alerta por sonido/vista |
| `bosses` | Jefes de episodio por fases |
| `combat` | Daño, armadura, hitscan, proyectiles, botín, snapshot |
| `levels` | Formato JSON, cargador, compilador/validador, campaña |
| `progression` | Cartas, reliquias, perfil, dificultades |
| `ui` | Título, menús, HUD, automapa-pergamino, pantallas de fin |
| `audio` | Música adaptativa, SFX, ambiente posicional |
| `save_system` | Guardado versionado con checksum, ranuras, autosave |

Cada módulo lleva `README.md` de contrato. La lógica pura tiene
espejo Python en `tests/reference/` con constantes idénticas; el
validador de cada fase comprueba el espejo campo a campo donde
aplica. Formato de nivel y autoría: `docs/11-autoria-niveles.md`.

## Pruebas

### Sobre el juego real (Godot)

```bash
# Abre main.tscn, carga los niveles, recorre menús y catálogo
godot --headless --path . res://tests/godot/prueba_niveles.tscn
# Huella del comportamiento de la simulación (tarda varios minutos).
# Corre antes y después de refactorizar: el TOTAL no debe cambiar.
godot --headless --path . --script res://tests/godot/huella.gd
```

Las suites de abajo prueban el **espejo Python**, no el GDScript.
`tools/validate_fase1.py` a `validate_fase5.py` son compuertas
históricas de cada fase y hoy fallan por la versión esperada.

```bash
# Validación final completa (auditoría, suites, fuzzing, campaña
# Novicio simulada y Godot headless desde el zip v1.0 extraído):
python3 tools/validate_fase6.py
# Versión corta para iterar (sin campaña ni fuzzing completo):
python3 tools/validate_fase6.py --rapido

# Piezas sueltas:
python3 tools/qa_fase6_auditoria.py
python3 tools/qa_fase6_sistemas.py campana --dificultades novicio,vigia
python3 tools/qa_fase6_sistemas.py fuzz --partidas 240 --ticks 1800
cd tests/reference && python3 -m unittest discover -p 'test_*.py'
python3 tools/validar_nivel.py assets/levels/e1m1.json
```

Nota honesta: la campaña simulada en Vigía se completó en cadena
(24/24) en una corrida y una repetición posterior del bot se atascó
en E4M1 por varianza de su estado de entrada; Verdugo y Corona no
los cierra el bot actual. Detalle y tablas en
`docs/qa-fase6-sistemas.md`. Por eso el validador exige la campaña
Novicio completa y trata Vigía/Verdugo/Corona como evidencia
documentada, no como puerta automática.

Capturas reales por software (título, menús, E1M1, E4M1, automapa,
arma): método reproducible en `docs/qa-fase6-capturas.md` con el
arnés `tools/captura_qa.gd` (autoload solo en la copia de captura,
no en el entregable).

## Exportación por plataforma

**Ninguna exportación se ha ejecutado todavía.** Los presets de
`export_presets.cfg` están versionados en 1.0.0 y excluyen
`originales/` y hojas de contacto. Requisitos exactos:

### Común
- Godot **4.2.2** y sus **plantillas de exportación 4.2.2**
  (Editor → Gestionar plantillas de exportación → descargar la
  versión que coincide con el editor). Plantillas de otra versión
  producen errores o binarios rotos.
- Proyecto importado una vez en el editor para generar `.godot/`.

### Windows Desktop (x86_64)
- Plantillas 4.2.2. Salida: `build/windows/VeloDeCeniza.exe`.
- Sin firma, Windows SmartScreen avisará al ejecutar; para
  distribuir sin aviso hace falta certificado de firma de código.
- Probar el `.exe` en una máquina sin Godot antes de publicar.

### Linux (x86_64)
- Plantillas 4.2.2. Salida: `build/linux/VeloDeCeniza.x86_64`
  (marcar ejecutable: `chmod +x`).
- Probar en la distro objetivo; dependencias gráficas del sistema.

### macOS (universal)
- Plantillas 4.2.2. Salida: `build/macos/VeloDeCeniza.zip`.
- Para distribuir fuera de tu máquina: cuenta Apple Developer,
  certificado **Developer ID Application**, firma y
  **notarización** con tu Apple ID/team ID en el preset
  (`codesign/*`, `notarization/*`, hoy vacíos a propósito).
- Sin firma/notarización, Gatekeeper bloqueará la app en otros Mac.

### Android (arm64-v8a)
- Plantillas 4.2.2 + **Android SDK** (platform-tools, build-tools,
  platform) y **JDK 17** configurados en
  Editor → Ajustes → Exportación → Android.
- **Keystore propio** para firmar (`package/signed=true`,
  `version/code=10000`, `version/name="1.0.0"`,
  `com.moontauk.velodeceniza`). Perder el keystore impide publicar
  actualizaciones con la misma identidad en tiendas: respáldalo.
- Para Google Play hoy se exige AAB: activa Gradle build en el
  preset si vas a tienda; el APK sirve para prueba directa.
- Probar en un Android real: táctil, rendimiento y audio.

## Estructura del paquete v1.0

El zip `velo-de-ceniza_v1.0.zip` contiene el proyecto completo
jugable con `.import` incluidos, sin `__pycache__`, sin `.godot/`
(caché regenerable) y sin `assets/*/originales/` ni hojas de
contacto/composición documentales, que quedan en la base de trabajo.
