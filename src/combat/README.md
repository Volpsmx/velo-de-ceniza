# src/combat — Combate

**Estado:** Fase 5: `combat_sim.gd` (simulación completa: bestiario de 8, los 4 jefes con fases y mecánicas propias, dificultades, cartas/reliquias aplicadas, veneno, escudo y persistencia entre niveles) y `combat_geometry.gd` (rayos, vista, sonido, A*, daño), espejados en `tests/reference/velo_combate.py` + `velo_progresion.py`.

## Responsabilidad
Daño y armadura, hitscan con dispersión, proyectiles como entidades, botín, IA enemiga y de jefe, efectos de progresión. Lógica pura determinista.

## Contrato
- `CombatSim.new(compilado, semilla, dificultad = "vigia", progresion = {}, estado_jugador = {})`.
- Expone `sim.modificadores` (magnitudes exactas para UI), `sim.jefe_actual` (dict o `null`), `sim.vida_max`, `sim.escudo`, `sim.veneno_ticks/dps`, `sim.enemigos_dormidos_automapa()`.
- `exportar_estado_jugador()`: vida, armadura/tipo, armas, munición, cargadores y arma actual (sin sigilos: no viajan entre niveles). `exportar_progresion()`: cartas consumidas, reliquias intactas. Muerte/reintento lo decide la UI con el estado de entrada.
- Eventos por tick de daño/muerte y los de Fases 4-5: veneno (`veneno_aplicado/tick/termina/bloqueado`), `escudo_absorbe`, `segundo_aliento`, `secreto_cercano`, `enemigo_envenenado`, resurrección, picado y jefe (ver READMEs de enemies/bosses).

## Qué NO debe hacer
Conocer sprites, sonidos ni HUD; avisa por eventos.
