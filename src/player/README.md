# src/player — Jugador

**Estado:** Fase 1: `player_sim.gd`, movimiento a tick fijo con aceleración/fricción, escalones, salto y caída, probado en espejo.

## Responsabilidad
Movimiento con aceleración/fricción, vida/armadura, inventario de sigilos y munición. Lógica pura por tick.

## Contrato
Expone: Estado del jugador y aplicación de entrada por tick.
Emite/escucha: señales de dominio por `EventBus` cuando aplique; sin dependencias circulares.

## Qué NO debe hacer
Leer dispositivos directamente (la entrada llega como comando por tick) ni dibujar el HUD.
