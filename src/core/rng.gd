class_name VeloRng
extends RefCounted
## xorshift32 con semilla: misma semilla, misma partida.
## Espejo: Rng en tests/reference/velo_combate.py.

var estado: int


func _init(semilla: int) -> void:
	estado = semilla & 0xFFFFFFFF
	if estado == 0:
		estado = 0x9E3779B9


func siguiente() -> int:
	var x := estado
	x ^= (x << 13) & 0xFFFFFFFF
	x ^= x >> 17
	x ^= (x << 5) & 0xFFFFFFFF
	estado = x & 0xFFFFFFFF
	return estado


func uniforme() -> float:
	return float(siguiente()) / 4294967296.0


func rango(minimo: float, maximo: float) -> float:
	return minimo + (maximo - minimo) * uniforme()


func probabilidad(p: float) -> bool:
	return uniforme() < p
