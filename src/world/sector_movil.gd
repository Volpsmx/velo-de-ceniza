class_name SectorMovil
extends RefCounted
## Suelo o techo móvil de un sector (Fase 3): ascensor (alternar al
## usar), plataforma (ciclo continuo con pausa), techo trampa (baja
## al cruzar, pausa, sube) e interruptor (alternar remoto).
## Movimiento lineal a velocidad declarada, por tick.
## Espejo: SectorMovil en velo_reference.py.

var sector: int
var tipo: String
var suelo: float
var techo: float
var suelo_min: float
var suelo_max: float
var techo_min: float
var techo_max: float
var estado: String = "reposo"  # reposo|moviendo|pausa
var destino_suelo: float
var destino_techo: float
var temporizador: float = 0.0
var direccion: int = 1  # plataforma: 1 sube, -1 baja


func _init(sector_idx: int, tipo_in: String, sector_def: Dictionary) -> void:
	sector = sector_idx
	tipo = tipo_in
	suelo = sector_def["suelo"]
	techo = sector_def["techo"]
	suelo_min = sector_def["suelo_min"]
	suelo_max = sector_def["suelo_max"]
	techo_min = sector_def["techo_min"]
	techo_max = sector_def["techo"]
	destino_suelo = suelo
	destino_techo = techo
	if tipo == "plataforma":
		estado = "moviendo"
		destino_suelo = suelo_max


func _velocidad(bajando_techo: bool = false) -> float:
	if tipo == "plataforma":
		return VeloConstants.PLATAFORMA_SPEED
	if tipo == "techo_trampa":
		return VeloConstants.TECHO_TRAMPA_SPEED if bajando_techo \
			else VeloConstants.TECHO_TRAMPA_SUBIDA
	return VeloConstants.ASCENSOR_SPEED


## Ascensor/interruptor: ir al extremo contrario del suelo (o del
## techo si el suelo no tiene rango). Ignora en marcha.
func alternar() -> bool:
	if estado == "moviendo":
		return false
	if suelo_max > suelo_min:
		destino_suelo = suelo_min if suelo >= suelo_max - 1e-9 \
			else suelo_max
	elif techo_min < techo_max:
		destino_techo = techo_max if techo <= techo_min + 1e-9 \
			else techo_min
	else:
		return false
	estado = "moviendo"
	return true


func activar_trampa() -> bool:
	if estado != "reposo" or techo < techo_max - 1e-9:
		return false
	destino_techo = techo_min
	estado = "moviendo"
	return true


## Avanza un tick. True si llegó a destino este tick.
func tick() -> bool:
	if estado == "pausa":
		temporizador -= VeloConstants.DT
		if temporizador <= 0.0:
			if tipo == "plataforma":
				direccion = -direccion
				destino_suelo = suelo_max if direccion > 0 else suelo_min
				estado = "moviendo"
			elif tipo == "techo_trampa":
				destino_techo = techo_max
				estado = "moviendo"
			else:
				estado = "reposo"
		return false
	if estado != "moviendo":
		return false
	var llego := true
	if suelo != destino_suelo:
		var paso := _velocidad() * VeloConstants.DT
		if absf(destino_suelo - suelo) <= paso:
			suelo = destino_suelo
		else:
			suelo += paso if destino_suelo > suelo else -paso
			llego = false
	if techo != destino_techo:
		var bajando := destino_techo < techo
		var paso := _velocidad(bajando) * VeloConstants.DT
		if absf(destino_techo - techo) <= paso:
			techo = destino_techo
		else:
			techo += -paso if bajando else paso
			llego = false
	if llego:
		if tipo == "plataforma":
			estado = "pausa"
			temporizador = VeloConstants.PLATAFORMA_PAUSA
		elif tipo == "techo_trampa" and techo <= techo_min + 1e-9:
			estado = "pausa"
			temporizador = VeloConstants.TECHO_TRAMPA_PAUSA
		else:
			estado = "reposo"
	return llego
