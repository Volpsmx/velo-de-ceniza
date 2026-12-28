# src/levels — Niveles y campaña

**Estado:** Fase 5: `level_loader.gd` y `level_compiler.gd` (alcanzabilidad con móviles/teletransporte, especiales validados, mallas con anclas); campaña completa: 20 niveles (`e1m1`…`e4m5`) + 4 secretos + arena y nivel de prueba en `assets/levels/` (autoría en `tools/` + `docs/11-autoria-niveles.md`).

## Responsabilidad
Formato de nivel JSON versionado, cargador, compilador/validador (alcanzabilidad, fugas, sigilos, secretos) y estructura de campaña: 4 episodios × 5 niveles = 20, más 1 nivel secreto por episodio.

## Contrato
Expone: Nivel compilado listo para `world`/`render`, catálogo de campaña y desbloqueos.
Emite/escucha: señales de dominio por `EventBus` cuando aplique; sin dependencias circulares.

## Qué NO debe hacer
Contener reglas de enemigos o armas; los niveles son datos.
