# src/bosses — Jefes de episodio

**Estado:** Fase 5: `boss_catalog.gd` con los 4 jefes del diseño §6, los 4 jugables (uno por episodio, en su M5). Espejo: `JEFES` en `tests/reference/velo_progresion.py`.

## Responsabilidad
Los 4 jefes (uno por episodio) con fases, telegrafiado y llamadas de esbirros, sobre la máquina de estados de `enemies` (la lógica vive en `CombatSim`).

- **Portero de la Vigilia** (cosa `jefe_portero`, ep. 1, jugable): 900 vida, golpe de área telegrafiado (radio 3,8 m), llama 2 acólitos al cruzar el 60 % y 3 al 30 %, una vez por umbral, en posiciones deterministas validadas. Fases: 1 (>60 %) vel. 2,4 / preparación 54 ticks / enfriamiento 150 / daño 40; 2 (60–30 %) 2,9 / 42 / 110 / 45; 3 (<30 %) 3,4 / 36 / 84 / 50.
- **Madre de Arañas** (ep. 2: veneno en área y huevos), **Cantor Mayor** (ep. 3: resurrección y escudo de cristales) y **Vharok menor** (ep. 4: aliento y furia): jugables en sus M5 con telegrafiado propio.

## Contrato
Expone: `BossCatalog.JEFES`, `fase_jefe()` y `params_fase_jefe()`. La sim expone `sim.jefe_actual` (dict `{id, nombre, vida, vida_max, fase}` o `null` si no hay jefe vivo) y emite `jefe_aparece` (primer tick), `jefe_prepara_golpe`, `jefe_fase`, `jefe_llama_acolitos`, `enemigo_aparece` y `jefe_muere`.

## Qué NO debe hacer
Saltarse las reglas de daño de `combat`.
