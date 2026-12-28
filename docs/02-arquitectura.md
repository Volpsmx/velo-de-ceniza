# 02 — Arquitectura

## Principios

1. **Separación lógica / presentación / datos.** La simulación no sabe
   dibujar; el render lee estado y no lo modifica; niveles, armas,
   enemigos, cartas y reliquias son datos (tablas), no código de bucle.
2. **Tick determinista de 60 Hz** desacoplado del render con interpolación
   visual. Misma semilla + mismas entradas = misma partida.
3. **Lógica pura probable fuera del motor.** Simulación, colisiones, IA,
   armas, especiales de sector y compilador de niveles en GDScript tipado
   sin nodos, con espejo Python y suite ejecutada (sin Godot en la máquina
   de desarrollo, como en MINES & KINGDOMS).
4. **Nada de código ni assets de Doom.** Técnicas sí; código, nombres y
   arte, originales.

## Módulos (`src/`)

| Módulo | Responsabilidad |
|---|---|
| `core` | Autoloads, bus de eventos, RNG con semilla, constantes |
| `world` | Modelo de sectores/linedefs/sidedefs/cosas, especiales, colisión 2D |
| `render` | Compilación de sectores a mallas 3D, materiales, luz, niebla, partículas |
| `player` | Movimiento, vida/armadura, inventario de sigilos y munición |
| `weapons` | Catálogo y máquina de estados de armas, proyectiles del jugador |
| `enemies` | Catálogo, máquina de estados, alerta por sonido/vista, navegación |
| `bosses` | Jefes de episodio por fases |
| `combat` | Daño, armadura, hitscan, proyectiles, botín |
| `levels` | Formato de nivel, cargador, compilador/validador, campaña 4×5 + secretos |
| `progression` | Cartas, reliquias, perfil de campaña, dificultades |
| `ui` | HUD, automapa-pergamino, menús, pantallas de fin de nivel |
| `audio` | Música adaptativa, efectos, ambiente posicional |
| `save_system` | Guardado versionado con checksum, ranuras, autosave |

Cada módulo lleva `README.md` de contrato: responsabilidad, qué expone,
qué emite/escucha y qué no debe hacer. Ningún módulo de dominio depende de
escenas de UI; la comunicación entre dominios va por señales del bus o por
contratos explícitos, sin dependencias circulares.

## Formato de nivel propio

Texto JSON versionado y versionable en git, un archivo por nivel en
`assets/levels/`:

```json
{
  "formato": "velo-de-ceniza-nivel",
  "version": 1,
  "nombre": "E1M1 La Catedral Hundida",
  "episodio": 1, "nivel": 1, "secreto": false,
  "vertices": [[x, y], ...],
  "linedefs": [{"v1": 0, "v2": 1, "banderas": ["solida"],
                "especial": "puerta", "tag": 3,
                "lado_derecho": 0, "lado_izquierdo": -1}],
  "sidedefs": [{"sector": 0, "tex_superior": "...", "tex_media": "...",
                "tex_inferior": "...", "offset": [0, 0]}],
  "sectores": [{"suelo": 0.0, "techo": 4.0, "tex_suelo": "...",
                "tex_techo": "...", "luz": 160, "especial": "", "tag": 0}],
  "cosas": [{"tipo": "inicio_jugador", "pos": [x, y], "angulo": 90,
             "dificultades": ["novicio", "vigia", "verdugo", "corona"]}]
}
```

Campaña fijada: **4 episodios × 5 niveles = 20 niveles**, quinto de cada
episodio arena de jefe, **más 1 nivel secreto por episodio** (`"secreto":
true`, fuera de la cuenta, acceso por salida secreta). Nombres de archivo:
`e{episodio}m{nivel}.json` y `e{episodio}secreto.json`.

## Compilador de niveles

Herramienta en `tools/` (y espejo en la lógica) que, antes de jugar:

- Valida cierre de sectores, linedefs huérfanas, sidedefs sin sector,
  texturas existentes y cosas dentro de un sector.
- Valida **alcanzabilidad**: desde el inicio se alcanza la salida, cada
  sigilo antes de su puerta, cada secreto y cada arena; sin fugas al vacío.
- Calcula rejilla de navegación para enemigos y tabla de visibilidad
  entre sectores (para que la IA no busque línea de vista imposible).
- Genera las mallas 3D por sector (paredes por sidedef con alturas,
  suelo/techo triangulados) con UV por textura y luz de sector como
  atributo; los sectores móviles (puerta/ascensor) son mallas separadas
  que se mueven con la lógica.

## Autoría de niveles

Fase 3 decide entre editor propio simple (dibujar sectores en 2D dentro
del proyecto) o autoría en texto asistida por validador. Criterio: lo que
permita producir 20 niveles + 4 secretos con validación automática de
alcanzabilidad en cada guardado. Ningún nivel entra sin pasar el
compilador/validador.

## Rendimiento objetivo

- 60 fps en PC modesto y Android gama media a 1080p/720p según calidad.
- Dibujo solo de sectores potencialmente visibles (portal/visibilidad por
  sectores), materiales compartidos, sin luces dinámicas ilimitadas:
  presupuesto de luces por calidad, luz de sector como base barata.
- Simulación: tick de 60 Hz con coste medido en espejo; objetivo < 2 ms
  por tick en el nivel más poblado (*provisional*, se mide en Fase 2).

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Sin Godot aquí: render/controles sin probar | Lógica en espejo; lista de primera apertura por fase; errores se corrigen desde el mensaje exacto del motor |
| Sprites de enemigos con 8 rotaciones = mucho arte | Generación + revisión pieza a pieza; empezar con rotaciones clave y documentar faltantes |
| Sensaciones de FPS no se prueban en sim | Compuertas por fase: el usuario juega y juzga velocidad/retroceso/sonido antes de seguir |
| 24 niveles es mucho contenido | Formato de datos + validador automático; episodios entregables por separado desde Fase 5 |
| Parecerse demasiado a Doom | Nombres, bestiario, armas, niveles y arte originales; revisión de identidad en cada entrega |
