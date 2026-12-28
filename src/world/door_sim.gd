class_name DoorSim
extends RefCounted
## Puerta: sector cuyo techo baja hasta el suelo al cerrar.
## Estados: cerrada, abriendo, abierta, cerrando.
## modo_cierre (puerta_cierre): cierra en cuanto el jugador sale
## del sector tras cruzarlo, o a los PUERTA_CIERRE_TIEMPO segundos.
## Espejo: Puerta en velo_reference.py.

var sector: int
var suelo: float
var techo_abierta: float
var techo: float
var estado: String = "cerrada"
var temporizador: float = 0.0
var modo_cierre: bool = false
var permanente: bool = false  # abierta por interruptor: no cierra
var _ocupada: bool = false


func _init(sector_idx: int, suelo_in: float, techo_abierta_in: float) -> void:
	sector = sector_idx
	suelo = suelo_in
	techo_abierta = techo_abierta_in
	techo = suelo


func usar(modo_cierre_in: bool = false) -> bool:
	if estado in ["cerrada", "cerrando"]:
		estado = "abriendo"
		modo_cierre = modo_cierre_in
		_ocupada = false
		return true
	return false


func tick(jugador_en_sector: bool) -> void:
	if modo_cierre and estado in ["abriendo", "abierta"]:
		if jugador_en_sector:
			_ocupada = true
		elif _ocupada:
			estado = "cerrando"
			modo_cierre = false
	match estado:
		"abriendo":
			techo = minf(techo_abierta,
				techo + VeloConstants.DOOR_SPEED * VeloConstants.DT)
			if techo >= techo_abierta:
				estado = "abierta"
				temporizador = VeloConstants.PUERTA_CIERRE_TIEMPO \
					if modo_cierre else VeloConstants.DOOR_OPEN_TIME
		"abierta":
			if permanente:
				return
			if jugador_en_sector:
				temporizador = VeloConstants.PUERTA_CIERRE_TIEMPO \
					if modo_cierre else VeloConstants.DOOR_OPEN_TIME
			else:
				temporizador -= VeloConstants.DT
				if temporizador <= 0.0:
					estado = "cerrando"
					modo_cierre = false
		"cerrando":
			if jugador_en_sector and not modo_cierre:
				estado = "abriendo"
			else:
				techo = maxf(suelo,
					techo - VeloConstants.DOOR_SPEED * VeloConstants.DT)
				if techo <= suelo:
					estado = "cerrada"
