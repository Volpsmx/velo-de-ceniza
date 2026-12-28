class_name WeaponCatalog
extends RefCounted
## Catálogo de las 6 armas originales (docs/01-diseno-juego.md §4).
## Datos, no código de bucle. Espejo: ARMAS en velo_combate.py;
## el validador comprueba que los números coinciden.
## cadencia_ticks = round(60 / disparos_por_segundo del diseño).
## Radios de alerta provisionales del diseño fijados: cetro 15 m,
## incensario 10 m.

const ORDEN: Array[String] = [
	"daga", "escopeta", "ballesta", "cetro", "incensario", "canon",
]
const ACEITE_POR_SEGUNDO: float = 5.0
const MUNICION_MAX: Dictionary = {
	"cartuchos": 100, "virotes": 180, "cristales": 60,
	"aceite": 200, "nucleos": 20,
}
const ARMAS: Dictionary = {
	"daga": {"nombre": "Daga de ceniza", "tipo": "cuerpo_a_cuerpo", "dano_min": 50.0, "dano_max": 60.0, "perdigones": 1, "cadencia_ticks": 27, "alcance": 1.9, "dispersion_grados": 0.0, "municion": "", "cargador": 0, "recarga_ticks": 0, "radio_alerta": 0.0, "velocidad_proyectil": 0.0, "radio_area": 0.0, "sprite": "arma_daga_ceniza"},
	"escopeta": {"nombre": "Escopeta de trinchera", "tipo": "hitscan", "dano_min": 16.0, "dano_max": 20.0, "perdigones": 7, "cadencia_ticks": 67, "alcance": 60.0, "dispersion_grados": 3.5, "municion": "cartuchos", "cargador": 6, "recarga_ticks": 96, "radio_alerta": 14.0, "velocidad_proyectil": 0.0, "radio_area": 0.0, "sprite": "arma_escopeta_trinchera"},
	"ballesta": {"nombre": "Ballesta de repetición", "tipo": "hitscan", "dano_min": 32.0, "dano_max": 40.0, "perdigones": 1, "cadencia_ticks": 17, "alcance": 80.0, "dispersion_grados": 0.4, "municion": "virotes", "cargador": 12, "recarga_ticks": 72, "radio_alerta": 8.0, "velocidad_proyectil": 0.0, "radio_area": 0.0, "sprite": "arma_ballesta_repeticion"},
	"cetro": {"nombre": "Cetro de cristal", "tipo": "proyectil", "dano_min": 80.0, "dano_max": 80.0, "perdigones": 1, "cadencia_ticks": 43, "alcance": 80.0, "dispersion_grados": 0.0, "municion": "cristales", "cargador": 0, "recarga_ticks": 0, "radio_alerta": 15.0, "velocidad_proyectil": 18.0, "radio_area": 2.0, "sprite": "arma_cetro_cristal"},
	"incensario": {"nombre": "Incensario de guerra", "tipo": "chorro", "dano_min": 25.0, "dano_max": 25.0, "perdigones": 1, "cadencia_ticks": 1, "alcance": 6.0, "dispersion_grados": 14.0, "municion": "aceite", "cargador": 0, "recarga_ticks": 0, "radio_alerta": 10.0, "velocidad_proyectil": 0.0, "radio_area": 0.0, "sprite": "arma_incensario_guerra"},
	"canon": {"nombre": "Cañón de asedio portátil", "tipo": "proyectil", "dano_min": 120.0, "dano_max": 120.0, "perdigones": 1, "cadencia_ticks": 120, "alcance": 80.0, "dispersion_grados": 0.0, "municion": "nucleos", "cargador": 0, "recarga_ticks": 0, "radio_alerta": 40.0, "velocidad_proyectil": 22.0, "radio_area": 4.0, "sprite": "arma_canon_asedio"},
}
