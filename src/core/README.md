# src/core — Núcleo y arranque

**Estado:** Fase 1: `constants.gd` con constantes espejadas y `EventBus`.

## Responsabilidad
Autoloads, bus de eventos global, RNG con semilla y constantes transversales. Sin lógica de juego.

## Contrato
Expone: `EventBus` (autoload, solo señales), `SeededRng`, constantes globales.
Emite/escucha: señales de dominio por `EventBus` cuando aplique; sin dependencias circulares.

## Qué NO debe hacer
Reglas de combate, enemigos o niveles. Ningún dominio depende de UI a través de core.
