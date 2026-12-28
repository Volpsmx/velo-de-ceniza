class_name PlayerSim
extends RefCounted
## Jugador en lógica pura a tick fijo determinista (60 Hz).
## La mirada yaw llega en la entrada; pitch es solo presentación.
## Fase 3: arrastra con el suelo móvil que pisa y dispara los
## especiales de cruce (teletransporte/trampa).
## Espejo: JugadorSim en velo_reference.py.

var mundo: WorldModel
var x: float
var y: float
var z: float
var vx: float = 0.0
var vy: float = 0.0
var vz: float = 0.0
var yaw: float
var sector: int
var en_suelo: bool = true
var ultima_caida: float = 0.0
var tick_count: int = 0
var _z_max_caida: float


func _init(mundo_in: WorldModel, pos: Vector2, angulo_grados: float) -> void:
	mundo = mundo_in
	x = pos.x
	y = pos.y
	sector = mundo.sector_en(pos)
	z = mundo.suelo_en(sector)
	yaw = deg_to_rad(angulo_grados)
	_z_max_caida = z
	mundo.visitados[sector] = true


## adelante/lateral en [-1,1]; yaw en radianes (0 = +x, antihorario).
func tick(adelante: float, lateral: float, yaw_in: float,
		saltar: bool, usar: bool) -> void:
	tick_count += 1
	yaw = yaw_in
	var suelo_prev := mundo.suelo_en(sector)
	mundo.tick_especiales(sector)
	if usar:
		mundo.usar_en(Vector2(x, y))
	if en_suelo:
		z += mundo.suelo_en(sector) - suelo_prev
	var f := clampf(adelante, -1.0, 1.0)
	var s := clampf(lateral, -1.0, 1.0)
	var mag := sqrt(f * f + s * s)
	if mag > 1.0:
		f /= mag
		s /= mag
	var cos_y := cos(yaw)
	var sin_y := sin(yaw)
	var deseada_x := cos_y * f * VeloConstants.MAX_SPEED_FORWARD \
		+ sin_y * s * VeloConstants.MAX_SPEED_LATERAL
	var deseada_y := sin_y * f * VeloConstants.MAX_SPEED_FORWARD \
		- cos_y * s * VeloConstants.MAX_SPEED_LATERAL
	var tasa := VeloConstants.ACCEL_RATE_GROUND if en_suelo \
		else VeloConstants.ACCEL_RATE_AIR
	var k := minf(1.0, tasa * VeloConstants.DT)
	vx += (deseada_x - vx) * k
	vy += (deseada_y - vy) * k
	if saltar and en_suelo:
		vz = VeloConstants.JUMP_VELOCITY
		en_suelo = false
		_z_max_caida = z
	var pos_prev := Vector2(x, y)
	for _i in 2:
		var nueva := mundo.mover_circulo(Vector2(x, y),
			Vector2(vx, vy) * VeloConstants.DT / 2.0,
			VeloConstants.PLAYER_RADIUS, z, en_suelo)
		x = nueva.x
		y = nueva.y
	var destino := mundo.comprobar_cruces(pos_prev, Vector2(x, y))
	if not destino.is_empty():
		x = destino[0].x
		y = destino[0].y
		yaw = deg_to_rad(destino[1])
		vx = 0.0
		vy = 0.0
	var nuevo_sector := mundo.sector_en(Vector2(x, y))
	if nuevo_sector >= 0:
		sector = nuevo_sector
		mundo.visitados[nuevo_sector] = true
	var suelo := mundo.suelo_en(sector)
	if en_suelo:
		if suelo <= z + VeloConstants.STEP_HEIGHT \
				and suelo >= z - VeloConstants.STEP_HEIGHT:
			z = suelo
		elif suelo < z - VeloConstants.STEP_HEIGHT:
			en_suelo = false
			vz = 0.0
			_z_max_caida = z
		else:
			z = minf(z, suelo)
	if not en_suelo:
		vz -= VeloConstants.GRAVITY * VeloConstants.DT
		z += vz * VeloConstants.DT
		_z_max_caida = maxf(_z_max_caida, z)
		if z <= suelo:
			ultima_caida = _z_max_caida - suelo
			z = suelo
			vz = 0.0
			en_suelo = true


