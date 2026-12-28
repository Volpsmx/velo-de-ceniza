# src/world — Mundo por sectores

**Estado:** Fase 3: `geometry.gd`, `world_model.gd` (colisión, especiales, automapa), `door_sim.gd` y `sector_movil.gd` (ascensor/plataforma/trampa), lógica pura probada en espejo.

## Responsabilidad
Modelo de sectores/linedefs/sidedefs/cosas, especiales de sector y linedef, colisión 2D y alerta por sonido propagada por sectores. Lógica pura sin nodos.

## Contrato
Expone: Carga de nivel ya compilado, consultas de sector en un punto, colisión de círculos, activación de especiales.
Emite/escucha: señales de dominio por `EventBus` cuando aplique; sin dependencias circulares.

## Qué NO debe hacer
Dibujar ni conocer texturas/mallas; eso es `render`.
