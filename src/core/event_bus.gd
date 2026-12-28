extends Node
## Bus de eventos global de VELO DE CENIZA (autoload EventBus).
##
## Fase 0: esqueleto con las señales de dominio declaradas. Solo señales:
## ninguna regla de juego vive aquí. Los módulos emiten y escuchan por
## este bus para no depender entre sí de forma circular.

# Nivel y campaña
signal level_started(episode: int, level: int, secret: bool)
signal level_finished(episode: int, level: int, stats: Dictionary)
signal secret_found(secret_id: StringName)
signal sigil_acquired(sigil: StringName)
signal campaign_finished(stats: Dictionary)

# Combate
signal player_damaged(amount: int, source: StringName)
signal player_died
signal enemy_died(enemy_type: StringName, position: Vector2)
signal boss_phase_changed(boss_id: StringName, phase: int)
signal boss_defeated(boss_id: StringName)
signal noise_made(position: Vector2, radius: float)

# Progresión y guardado
signal card_chosen(card_id: StringName)
signal relic_acquired(relic_id: StringName)
signal game_saved(slot: int)
signal game_loaded(slot: int)
