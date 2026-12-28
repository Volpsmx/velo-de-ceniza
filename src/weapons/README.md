# src/weapons — Armas

**Estado:** Fase 2: `weapon_catalog.gd` con las 6 armas por datos; la máquina de estados vive en `src/combat/combat_sim.gd`.

## Responsabilidad
Catálogo de las 6 armas originales y su máquina de estados (subir, bajar, disparar, recargar, destello), dispersión y radio de alerta por arma.

## Contrato
Expone: Definiciones de arma y avance de su estado por tick.
Emite/escucha: señales de dominio por `EventBus` cuando aplique; sin dependencias circulares.

## Qué NO debe hacer
Aplicar daño por su cuenta: eso pasa por `combat`.
