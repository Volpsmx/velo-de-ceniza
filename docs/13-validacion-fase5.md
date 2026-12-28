# 13 — Validación Fase 5 (campaña completa)

Alcance entregado: episodios 2–4 con sus 15 niveles y 3 secretos
restantes (**20 niveles + 4 secretos y 4 jefes en total**),
guardado versionado con autoguardado, menús completos, audio
adaptativo y dificultades con desbloqueo persistente de Corona.
Sin QA final (Fase 6). Todo original; de Doom solo técnicas.

## Jefes 2–4 jugables

Los 4 jefes `jugable=true`, 3 fases cada uno, catálogo espejado
campo a campo GDScript ↔ Python. Infraestructura común nueva:
entidad destructible (huevo/cristal) con vida propia que reciben
daño de daga, hitscan, incensario, proyectiles y explosiones; al
morir el jefe sus destructibles se marchitan. Render billboard con
textura procedural en código (huevo que pulsa al acercarse la
eclosión, cristal morado facetado).

- **Madre de Arañas del Velo** (750 HP, ep2): veneno en área
  telegrafiado sobre el punto donde estaba el jugador (esquivable),
  daño 10/14/18 + veneno 6/8/10 dps, radio 3,2/3,6/4,0 m por fase;
  huevos destructibles de 30 HP cada 600/480/360 ticks, máximo
  3/4/5 vivos, eclosión a los 480/420/360 ticks en araña en
  persecución.
- **Cantor Mayor del Velo** (800 HP, ep3): resucita caídos de la
  arena al 50 % (máximo 2 veces por enemigo, nunca a un jefe, sí
  a cantores), canto interrumpible; escudo de cristales por fase
  (3/4/5 cristales de 40/50/60 HP, invulnerable mientras quede
  uno, renace en el siguiente umbral); enjambres de cuervos
  0/2/3 al cambiar de fase.
- **Vharok menor, Heraldo de la Corona** (1100 HP, ep4): ciclo
  vuelo/aterrizaje a 3,2 m (en vuelo la daga no lo alcanza),
  aliento en cono telegrafiado 26/32/40 con dirección fijada al
  telegrafiar, golpe de área en suelo 40/46/48 y furia final en
  fase 3.

## Campaña y balance medido

Bot guionizado con ruta conocida en Vigía, en cadena conservando
estado y progresión, carta entre niveles y reliquia tras cada
jefe, salida secreta de cada M2 jugada antes del M3. Es un suelo
de tiempo/daño, no tiempo humano (objetivo de diseño 6–12 min por
nivel para una persona).

Episodio 1 (Fase 4): E1M1 83,9 s/74 daño · secreto 50,1/27,8 ·
E1M2 82,6/118,4 · E1M3 103,5/48,5 · E1M4 88,8/197,1 ·
E1M5 Portero 53,8/79,5.

| Nivel | Enemigos | Secretos | Tiempo bot | Eliminados | Daño recibido | Vida/armadura al salir |
|---|---:|---:|---:|---:|---:|---|
| E2M1 | 17 | 3 | 47,6 s | 14 | 49,5 | 95 / 31 |
| E2M2 | 18 | 3 | 59,1 s | 14 | 57,8 | 87 / 31 |
| E2 secreto | 15 | 2 | 51,8 s | 13 | 84,9 | 125 / 96 |
| E2M3 | 27 | 3 | 102,3 s | 24 | 72,9 | 91 / 100 |
| E2M4 | 25 | 3 | 83,6 s | 21 | 136,0 | 80 / 50 |
| E2M5 Madre | 12 | 2 | 65,7 s | 10 | 136,3 | 94 / 91 |
| E3M1 | 24 | 3 | 70,3 s | 20 | 114,0 | 100 / 17 |
| E3M2 | 18 | 3 | 29,6 s | 12 | 24,0 | 76 / 5 |
| E3 secreto | 14 | 2 | 45,8 s | 11 | 59,1 | 92 / 28 |
| E3M3 | 18 | 3 | 71,1 s | 15 | 101,1 | 94 / 47 |
| E3M4 | 24 | 3 | 93,0 s | 19 | 189,8 | 55 / 29 |
| E3M5 Cantor | 14 | 2 | 98,8 s | 13 | 52,0 | 78 / 67 |
| E4M1 | 24 | 3 | 122,7 s | 22 | 140,3 | 91 / 100 |
| E4M2 | 22 | 3 | 87,7 s | 17 | 180,3 | 10 / 39 |
| E4 secreto | 14 | 2 | 58,6 s | 12 | 95,8 | 100 / 100 |
| E4M3 | 17 | 3 | 88,0 s | 13 | 100,7 | 82 / 50 |
| E4M4 | 15 | 3 | 53,6 s | 11 | 36,9 | 88 / 82 |
| E4M5 Vharok | 9 | 2 | 80,3 s | 7 | 107,3 | 56 / 100 |

Identidad por episodio con texturas/especiales existentes: ep2
muro oscuro/ceniza y fosos; ep3 cristal morado/mármol y luz
pulsante; ep4 piedra de catedral/hierro y daño 20. Cinco
esqueletos parametrizados: no son 18 geometrías únicas.

Ajustes de balance antes/después: el patrón letal dominante era
dos cantores en la misma sala (resurrecciones en cadena); el
segundo cantor pasó a solo Verdugo/Corona en 15 salas (p. ej.
E2M1 daño 103,5→49,5; E3M1 de muerte a completar). Suministros en
ruta donde el bot demostró necesidad. Cantor Mayor: cristales
60/70/80→40/50/60 HP y cuervos 0/3/4→0/2/3 (antes el bot moría
con el jefe a 181 HP; después lo derrota con 52 de daño).
Vharok: aliento 30/38/48→26/32/40 y esbirros de arena a
Verdugo/Corona (antes moría con el jefe a 12,7 HP).

## Guardado, perfil y ajustes

Formato v2 JSON con checksum SHA-256 del payload canónico,
metadatos visibles, migración v1→v2 probada y motivos de rechazo
exactos. Hallazgo empírico: el parser JSON de Godot 4.2 pierde
precisión en float, así que los no integrales viajan etiquetados
por bits IEEE-754: ida y vuelta bit-exacta y re-guardar lo cargado
reproduce el archivo byte a byte en GDScript y Python. 3 ranuras +
autoguardado (al entrar en nivel, tras jefe, cada 120 s), escritura
atómica `.tmp` + rotación `.bak` solo de principales válidos, con
recuperación de respaldo anunciada en UI. Snapshot completo de la
sim en mitad de nivel (jugador, enemigos, destructibles,
proyectiles, recogidas, puertas/móviles/secretas, visitados,
secretos, tick y RNG) en GDScript y espejo.

**Prueba reina pasada**: guardar + cargar (con el códec real de
por medio) + seguir = estado exacto y mismos eventos que sin
guardar, en E1M1, E3M5 (escudo de cristales) y E4M5 (Vharok).

Perfil separado con checksum: episodios/niveles desbloqueados y
completados, secretos, reliquias de campaña, estadísticas y
**Corona solo tras completar la campaña en Verdugo** (un perfil
manipulado que la afirme sin Verdugo se corrige al normalizar).
Ajustes en `user://settings.cfg` con saneado: volúmenes, silencio,
sensibilidad, invertir Y, balanceo, sacudida, escala UI y calidad,
todos aplicados de verdad en el juego.

## Menús

Principal (Continuar con autoguardado, Campaña, Cargar, Opciones,
Créditos, Arena, Salir), selector de campaña con los 24 niveles y
candados según perfil, guardar/cargar con metadatos y borrado con
confirmación, opciones completas, créditos, pausa con
guardar/cargar/opciones, fin de nivel/episodio/campaña. Sin
botones muertos: cada señal del HUD está conectada en main y el
validador lo comprueba.

## Audio

72 archivos OGG originales sintetizados localmente (4,95 MiB):
6 temas por estado (menú, exploración, combate, jefe, victoria,
derrota), 5 ambientes (viento + uno por episodio), SFX de armas,
enemigos por familia, jefes, puertas/especiales, recogidas, UI.
Verificación por código: pico máximo −1,46 dBFS, sin clipping,
silencio inicial ≤18,3 ms, salto de loop por debajo de la
pendiente normal de la onda en los 13 loops. Gestor autoload con
buses Musica/Efectos/Ambiente/Interfaz, crossfades, pool 2D/3D
posicional, cooldowns, ducking y tabla evento→SFX; la música de
estado la decide main (jefe > combate > exploración). Nadie lo ha
escuchado todavía: verificación por código, no de oído.

## Pruebas reales

- Suites espejo ejecutadas en el validador: Fase 1–4 (115 tests),
  episodio 1 guionizado, `test_fase5_niveles` (15: campaña
  E2→E4 completa + mecánicas de cada jefe),
  `test_fase5_guardado` (22), `test_fase5_audio` (755
  comprobaciones) y `test_fase5_snapshot` (4, prueba reina).
- `tools/validate_fase5.py`: estructura, 24 niveles sin avisos
  con su jefe, catálogos, audio, menús conectados, referencias
  `res://`, suites ejecutadas y **Godot 4.2.2 headless real desde
  extracción limpia del zip** (importación + arranque 180 frames,
  0 errores de script). El conteo exacto lo imprime el validador.
- Sonda funcional del guardado en Godot real: 34 comprobaciones,
  incluidos archivos cruzados Python↔GDScript byte a byte.

## Errores encontrados y corregidos

- Los tipos de cosa `jefe_madre_aranas/cantor_mayor/vharok_heraldo`
  no estaban registrados en `TIPOS_COSA` (constants.gd y espejo):
  los M5 nuevos habrían sido rechazados en el juego real.
  Registrados; la aserción obsoleta de Fase 4 («solo el Portero
  jugable») actualizada.
- Guardar sobre un principal corrupto destruía el último respaldo
  bueno: ahora solo rota a `.bak` un principal válido.
- Tres `:=` sin tipo inferible en la integración de main.gd,
  cazados por la importación real en Godot y corregidos.
- Balance: ver ajustes antes/después arriba.

## Limitaciones honestas

- Headless no verifica render con ventana, captura de ratón,
  escala/pivotes de sprites (incluidos huevos/cristales nuevos),
  layout de menús ni sensación; el renderer dummy sigue
  reportando `mesh_get_surface_count: Parameter "m" is null`,
  artefacto conocido pendiente de confirmar con ventana real.
- Balance medido con bot de ruta conocida: suelo, no dificultad
  humana. E4M2 sale con vida 10 y E3M4 es el nivel más duro de
  su episodio: juzgar jugando antes de tocar números.
- Enemigos/jefes billboard frontales sin rotaciones; armas de una
  pose con animación procedural; audio sin escuchar de oído.
- Los enteros del payload vuelven como float en GDScript (se
  castea con `int()` al restaurar); el checksum detecta
  corrupción, no es autenticación.
- Sin exportaciones verificadas (Windows/Linux/macOS/Android):
  presets documentados, exportación real en Fase 6/QA.

## Compuerta

¿Fase 5 aprobada y dale a la **Fase 6 — QA y entrega final**
(campaña completa simulada, fuzzing de invariantes, auditoría
completa, balance antes/después, paquete v1.0 y lista exacta de
primera apertura en Godot)?
