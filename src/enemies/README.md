# src/enemies — Enemigos

**Estado:** Fase 4: `enemy_catalog.gd` con el bestiario completo de 8 enemigos; IA por estados en `src/combat/combat_sim.gd`. Espejo: `ENEMIGOS` en `tests/reference/velo_combate.py`.

## Responsabilidad
Catálogo de 8 enemigos y máquina de estados por datos (dormir, despertar, perseguir, atacar, dolor, morir), alerta por vista/sonido y navegación sobre rejilla.

| Enemigo (cosa) | Vida | Vel. | Ataque |
|---|---|---|---|
| Acólito (`enemigo_acolito`) | 40 | 3,2 | Proyectil 10, mantiene 9 m |
| Brumol (`enemigo_brumol`) | 90 | 4,5 (carga ×1,45) | Embestida 18 |
| Sombraúlla (`enemigo_sombraulla`) | 70 | 5,5 (salto ×1,6) | Mordida 14 |
| Araña de Velo (`enemigo_arana`) | 60 | 3,8 | Veneno 6/s × 4 s (240 ticks, ignora armadura) |
| Centinela (`enemigo_centinela`) | 220 | 2,2 | Golpe de área 30 telegrafiado |
| Cantor (`enemigo_cantor`) | 80 | 3,0 | Resucita caídos a ≤10 m: 50 % vida, 1 vez por enemigo, nunca cantor/jefe, canto 60 ticks interrumpible, enfriamiento 360 |
| Cuervo (`enemigo_cuervo`) | 35 | 6,5 vuelo | Picado 12 esquivable; `altura_vuelo` 2,2 m, `z = suelo + altura_vuelo` |
| Verdugo (`enemigo_verdugo`) | 160 | 3,6 | Hacha 30, armadura 30 % (veneno y aplastamiento la ignoran) |

## Contrato
Expone: catálogo por datos; instancias y avance por tick en `CombatSim` (cada enemigo expone `z` y `altura_vuelo` para el renderer). Emite eventos por tick (`enemigo_despierta`, `enemigo_prepara_ataque`, `veneno_aplicado`, `cantor_prepara_resurreccion`, `enemigo_resucita`, `cuervo_prepara_picado`, `cuervo_picado_inicio/impacta/falla`, `enemigo_muere`, `botin`).

## Qué NO debe hacer
Dibujarse ni conocer la UI.
