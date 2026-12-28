# src/render — Render 3D por sectores

**Estado:** v1.0.0 (Fase 6): `level_renderer.gd` (sectores a mallas, sin cambios
en esta fase: las texturas del episodio ya existían) y
`combat_renderer.gd` (billboards de los 8 enemigos y 4 jefes con sprite
del catálogo o respaldo por tipo, escala por altura/radio, cuervo
elevado con aleteo si expone `z`, telegrafiado con pulso/escala/tinte,
muerte animada, proyectiles, recogidas carta/reliquia y efectos de
eventos Fase 4: jefe aparece/fase/muere, cantor resucita, veneno,
secreto cercano).

## Responsabilidad
Compila sectores a mallas 3D para GPU, materiales, luz de sector y
dinámica con presupuesto, niebla y partículas. Solo presentación: lee
estado, no lo modifica. `BossCatalog` se carga dinámicamente si existe
para no romper el parseo mientras la lógica llega en paralelo.

## Contrato
Expone: Construir/actualizar mallas desde el mundo, sincronizar combate
desde `CombatSim`, efectos desde eventos de la lógica.

## Qué NO debe hacer
Modificar la simulación ni decidir reglas.
