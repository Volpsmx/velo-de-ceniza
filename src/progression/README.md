# src/progression — Progresión

**Estado:** Fase 5: `progression_catalog.gd` con 12 cartas, 8 reliquias, dificultades y elección 1 de 3. Espejo: `tests/reference/velo_progresion.py`. Los efectos se aplican de verdad en `CombatSim` (nada decorativo).

## Responsabilidad
Cartas y reliquias entre niveles con efectos exactos y topes de apilado, dificultades y estado serializable.

- **Estado:** `{"cartas_activas": [...], "reliquias": [...]}`. Las cartas se aplican al entrar en el nivel siguiente y quedan consumidas (`sim.exportar_progresion()` las devuelve vacías); las reliquias son permanentes y no se repiten.
- **Elección:** `ofrecer_cartas(semilla, nivel, estado)` / `ofrecer_reliquias(...)` devuelven 3 ids deterministas sin repetir reliquias poseídas ni superar topes; sin reliquias nuevas la oferta es la sustituta exacta `bendicion_de_la_vigilia` (+50 vida y +50 armadura). `aplicar_eleccion(estado, id, estado_jugador)` aplica la elección.
- **Modificadores:** `modificadores(estado)` (y `sim.modificadores`) expone las magnitudes exactas combinadas para UI: daño de escopeta, radio de alerta, armadura inicial, radio de secretos, recarga, vida máxima, curación inicial, munición máxima/inicial, alcance de daga, resistencia, velocidad, dispersión, segundo aliento, veneno de daga, automapa de dormidos, inmunidad a veneno, escudo, botín extra, sigilo y radio de recogida.
- **Dificultades:** novicio/vigia/verdugo/corona con daño enemigo ×0,7/1/1,3/1,6, reacción 27/18/12/9 ticks, velocidad ×0,9/1/1,08/1,15 y enfriamiento ×1,25/1/0,85/0,75. Cosas con `dificultades=[]` aparecen en todas; con lista, solo en esas. Corona solo se selecciona con el desbloqueo persistente del perfil (campaña completada en Verdugo).

## Contrato
Expone: catálogos `CARTAS`/`RELIQUIAS`/`DIFICULTADES`/`EFECTOS` con nombre, descripción exacta, rareza, duración y `max_apilado`; funciones puras de estado/elección/modificadores. `CombatSim` acepta `dificultad`, `progresion` y `estado_jugador` opcionales.

## Qué NO debe hacer
Efectos decorativos: todo lo declarado funciona en la sim.
