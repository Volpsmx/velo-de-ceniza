# src/save_system — Guardado

**Estado:** Fase 5 implementada (códec + gestor + perfil + ajustes),
probada en espejo Python y con Godot 4.2.2 headless. La integración
en menús y cuándo autoguardar (al entrar en nivel, tras jefe, cada
120 s, diseño §12) es del coordinador.

## Responsabilidad

Guardado versionado con checksum y migración, 3 ranuras manuales +
autoguardado, perfil de campaña separado y ajustes. Ida y vuelta
exacta probada en espejo y cruzada GDScript↔Python (mismo checksum,
archivos intercambiables, re-guardar lo cargado reproduce el archivo
byte a byte en ambos lados).

## Archivos

- `save_codec.gd` — lógica pura sin nodos (`SaveCodec`, todo
  `static`): formato, checksum, migración, metadatos.
- `save_manager.gd` — `SaveManager extends Node`, listo para
  instanciar desde main (`add_child`). Archivos, perfil y ajustes;
  la lógica pura de perfil/ajustes va en funciones `static`.
- Espejo: `tests/reference/velo_guardado.py` +
  `test_fase5_guardado.py` (22 tests). Misma semántica y motivos;
  en Python el gestor es `GestorGuardado(directorio, ruta_ajustes)`
  y sus métodos de registro se llaman `registrar_*` (en GDScript
  `aplicar_*`, porque los `static` puros ya ocupan `registrar_*`).

## Formato v2 (ranuras)

JSON compacto, claves ordenadas, una línea + salto final, en
`user://saves/ranura_1.json` … `ranura_3.json` y `autoguardado.json`:

```json
{"checksum":"<sha256 hex>","formato":"velo-de-ceniza-guardado",
 "metadatos":{"dificultad":"vigia","episodio":1,
              "fecha":"2026-12-25T18:30:00","nivel":1,"secreto":false,
              "tiempo_campana_seg":0.0,"vida":100.0},
 "payload":{...},"save_version":2}
```

- El **payload** es un Dictionary genérico del coordinador (estado
  de campaña + snapshot de sim); el códec no conoce la sim. Tipos
  admitidos: Dictionary con claves String, Array, String, bool,
  null, int con |v| ≤ 2^53−1 y float finito. Fuera de eso,
  `codificar` devuelve `""` y el gestor motivo `payload_invalido`.
- Los **float no integrales** viajan etiquetados
  `{"$f":"<16 hex, bits IEEE-754 little-endian>"}` porque el parser
  numérico JSON de Godot 4.2 no redondea siempre al double exacto
  (pierde 1 ulp a veces y manda a 0 magnitudes < ~1e-14; verificado
  empíricamente). Con la etiqueta la ida y vuelta es bit-exacta
  (incluido `-0.0` y `1e-16`). Un Dictionary con clave `"$f"` o
  `"$dict"` se escapa como `{"$dict":[[clave,valor],...]}`.
- El **float integral** en rango seguro viaja como entero plano:
  valor exacto, tipo no conservado (40.0 vuelve 40 en Python y 40.0
  en GDScript, donde todo número JSON parseado es float; el
  coordinador castea con `int()` donde necesite int).
- **Checksum**: SHA-256 hex de la forma canónica del payload
  (JSON compacto, claves ordenadas por punto de código, escapes
  mínimos, entero decimal, float integral como entero, resto
  `f:<hex bits>`), idéntica en GDScript y Python. Cubre el payload,
  no los metadatos (son solo de exhibición en la lista de ranuras).
- **Metadatos** visibles sin entregar el payload:
  `fecha` (ISO local, el gestor la sella si falta), `episodio` 1–4,
  `nivel` 1–5, `secreto`, `dificultad` (id), `tiempo_campana_seg`,
  `vida`. Se sanean con defaults seguros, nunca rechazan.

### Rechazos (motivo exacto, nunca se inventan datos)

`json_corrupto`, `formato_desconocido`, `version_futura` (con
`save_version` detectada), `version_no_soportada`, `payload_ausente`,
`payload_invalido`, `checksum_ausente`, `checksum_no_coincide`.
Del gestor: `ranura_invalida`, `payload_invalido`, `sin_guardado`,
`confirmacion_requerida`, `error_lectura`, `error_escritura`,
`error_renombrado`, `directorio_no_creado`, `ajustes_corruptos`.

### Migración v1 → v2

v1 (solo lectura): mismo sobre sin checksum, campos de campaña
planos en la raíz en vez de bloque `metadatos`, payload sin
empaquetar con la progresión plana (`cartas_activas`/`reliquias` en
la raíz del payload, sin `progresion` ni `secretos_encontrados`).
Al decodificar se migra en memoria (`migrado_desde=1`,
`save_version=2`): la progresión sube a `progresion`, lo ausente se
rellena vacío sin inventar progreso; re-guardar escribe v2.

## API del códec (`SaveCodec`, static)

```gdscript
codificar(payload: Dictionary, metadatos: Variant = {}) -> String  # "" si inválido
decodificar(texto: String) -> Dictionary
  # {ok, motivo, payload, metadatos, save_version, migrado_desde}
metadatos_desde_texto(texto) -> Dictionary  # sin entregar payload
metadatos_normalizados(metadatos) -> Dictionary
canonico(valor) -> String            # "" si no admisible
checksum_canonico(valor) -> String   # SHA-256 hex o ""
empaquetar_valor(valor) -> Dictionary    # {ok, valor} ($f/$dict)
desempaquetar_valor(valor) -> Dictionary  # {ok, valor}
sobre_v2(payload, metadatos = {}) -> Dictionary
serializar_sobre(sobre) -> String
migrar_v1_a_v2(sobre: Dictionary) -> Dictionary  # {} si no es v1
```

## API del gestor (`SaveManager extends Node`)

Propiedades: `directorio_base = "user://saves"`,
`ruta_ajustes = "user://settings.cfg"`, `perfil_actual: Dictionary`.
Señales: `guardado_completado(ranura)`,
`carga_completada(ranura, desde_respaldo)`,
`operacion_fallida(ranura, motivo)`, `perfil_actualizado(perfil)`,
`corona_desbloqueada`, `ajustes_actualizados(ajustes)`.

```gdscript
guardar(ranura, payload, metadatos = {}) -> {ok, motivo, ranura, metadatos}
autoguardar(payload, metadatos = {}) -> idem  # ranura "autoguardado"
cargar(ranura) -> {ok, motivo, ranura, payload, metadatos,
                   save_version, migrado_desde, origen,
                   motivo_principal, motivo_respaldo}
listar_ranuras() -> Array  # 4 entradas {ranura, es_autoguardado,
  # existe, estado: vacia|ok|recuperable|corrupta, motivo,
  # metadatos, save_version, tiene_respaldo}
borrar(ranura, confirmado = false) -> {ok, motivo, ranura}
cargar_perfil() -> {ok, motivo, perfil, origen}  # principal|respaldo|nuevo
guardar_perfil(perfil) -> {ok, motivo, perfil}
aplicar_nivel_completado(episodio, nivel, dificultad = "vigia")
aplicar_secreto_encontrado(episodio)
aplicar_reliquia_campana(reliquia_id)
aplicar_estadisticas(delta)
  # los aplicar_* -> {ok, motivo, perfil, corona_recien_desbloqueada}
cargar_ajustes() -> {ok, motivo, ajustes, origen}  # archivo|defecto
guardar_ajustes(ajustes) -> {ok, motivo, ajustes}
```

Escritura atómica: se escribe `<archivo>.tmp`, el principal anterior
**válido** rota a `<archivo>.bak` y el `.tmp` se renombra encima.
Guardar sobre un principal corrupto no rota (no destruye el último
respaldo bueno). Si al cargar el principal falla y el `.bak` carga,
`ok=true`, `origen="respaldo"` y `motivo_principal` con la causa,
para que la UI lo anuncie. `borrar` exige `confirmado=true`
(confirmación delegada a la UI) y borra principal, `.bak` y `.tmp`.

## Perfil de campaña (`user://saves/perfil.json`)

Sobre propio con checksum y la misma escritura atómica/respaldo:
`{"checksum":...,"datos":{...empaquetado...},
"formato":"velo-de-ceniza-perfil","perfil_version":1}`.

Esquema de `datos` (lo garantiza `normalizar_perfil`):

```gdscript
{"episodios_desbloqueados": [1],          # 1..4, siempre incluye 1
 "niveles_desbloqueados": ["e1m1"],       # "e{ep}m{n}"
 "niveles_completados": [],
 "secretos_encontrados": [],              # "e{ep}secreto"
 "reliquias_campana": [],                 # ids del catálogo, sin repetir
 "campana_completada_en": [],             # ids de dificultad
 "corona_desbloqueada": false,            # solo si consta "verdugo"
 "ultima_dificultad": "vigia",
 "estadisticas": {"tiempo_total_seg": 0.0, "enemigos_eliminados": 0,
   "muertes": 0, "disparos": 0, "impactos": 0,
   "partidas_iniciadas": 0, "niveles_superados": 0}}
```

Lógica pura `static`: `perfil_inicial()`, `normalizar_perfil(datos)`,
`dificultad_disponible(perfil, dificultad)`,
`registrar_nivel_completado(perfil, episodio, nivel, dificultad)`
(desbloquea el siguiente nivel o episodio; e4m5 registra fin de
campaña), `registrar_fin_campana(perfil, dificultad)` (solo Verdugo
desbloquea Corona, diseño §9; un perfil manipulado con Corona sin
Verdugo se corrige a `false` al normalizar),
`registrar_secreto_encontrado`, `registrar_reliquia_campana`,
`registrar_estadisticas`. Todas devuelven perfil nuevo, sin mutar la
entrada. Los ids de dificultad/reliquia están duplicados en el
gestor para no depender de `progression`; la suite Python comprueba
que coinciden con el catálogo.

## Ajustes (`user://settings.cfg`, ConfigFile)

Diccionario plano; en el `.cfg` van por secciones
`audio/controles/accesibilidad/interfaz/rendimiento`. Defaults y
rangos (`normalizar_ajustes` recorta y sustituye tipos erróneos):

| clave | default | rango |
|---|---|---|
| `volumen_musica` / `volumen_efectos` / `volumen_ambiente` / `volumen_interfaz` | 0.8 / 1.0 / 0.8 / 0.7 | 0–1 |
| `silencio_general` | false | bool |
| `sensibilidad_raton` | 1.0 | 0.1–3.0 |
| `invertir_y` | false | bool |
| `bobbing` | true | bool |
| `sacudida_camara` | 1.0 | 0–1 (intensidad) |
| `escala_ui` | 1.0 | 0.75–1.5 |
| `calidad` | `"alta"` | baja\|media\|alta\|ultra |

`ajustes_por_defecto()` y `normalizar_ajustes(ajustes)` son
`static`. Sin archivo → defaults (`origen="defecto"`); `.cfg`
corrupto → defaults con `ok=false`, motivo `ajustes_corruptos` (el
juego sigue). Guardar es atómico vía `.tmp` + renombrado, sin `.bak`.

## Qué NO debe hacer

Inventar datos al recuperar: corrupto se rechaza con motivo o se cae
al respaldo anunciándolo. Conocer la sim: el payload es opaco.
Decidir cuándo autoguardar ni confirmar borrados: eso es UI/main.

## Limitaciones honestas

- `listar_ranuras` parsea el sobre JSON entero (no hay parseo
  parcial en Godot); no desempaqueta ni entrega el payload, pero un
  archivo enorme cuesta parsearlo. Los guardados de este juego son
  pequeños.
- Cargar un archivo corrupto hace que el motor imprima un
  `ERROR: Parse JSON failed` en consola (es `JSON.parse_string`);
  el resultado se maneja con motivo, pero el ruido en consola no se
  puede silenciar desde GDScript.
- El checksum detecta corrupción/manipulación accidental, no es
  autenticación: quien edite el payload puede recalcularlo.
- Payloads con anidamiento extremo (miles de niveles) pueden agotar
  la pila de recursión en códec y espejo; el estado real del juego
  no se acerca.
- La fecha de metadatos es hora local sin zona horaria (la que
  muestra la lista de ranuras); no sirve para ordenar entre husos.
