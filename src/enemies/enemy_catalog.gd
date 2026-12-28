class_name EnemyCatalog
extends RefCounted
## Bestiario completo de 8 enemigos (docs/01-diseno-juego.md §5,
## Fase 4). Campos extra: armadura_pct (fracción de daño que
## ignora), veneno_dps/veneno_ticks (veneno al jugador al acertar),
## altura_vuelo (m sobre el suelo en vuelo; 0 = terrestre) y
## velocidad_picado (cuervo). Espejo: ENEMIGOS en velo_combate.py.

const ENEMIGOS: Dictionary = {
	"acolito": {"nombre": "Acólito de ceniza", "vida": 40.0, "velocidad": 3.2, "radio": 0.35, "altura": 1.8, "ataque": "proyectil", "dano": 10.0, "alcance_ataque": 30.0, "distancia_ideal": 9.0, "preparacion_ticks": 30, "enfriamiento_ticks": 132, "velocidad_proyectil": 12.0, "prob_dolor": 0.6, "dolor_ticks": 12, "prob_botin": 0.4, "botin": "municion_cristales", "sprite": "enemigo_acolito_ceniza", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"brumol": {"nombre": "Brumol corrupto", "vida": 90.0, "velocidad": 4.5, "radio": 0.45, "altura": 1.5, "ataque": "cuerpo_a_cuerpo", "dano": 18.0, "alcance_ataque": 1.7, "distancia_ideal": 0.0, "preparacion_ticks": 27, "enfriamiento_ticks": 66, "velocidad_proyectil": 0.0, "prob_dolor": 0.35, "dolor_ticks": 10, "prob_botin": 0.3, "botin": "vida", "sprite": "enemigo_brumol_corrupto", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"sombraulla": {"nombre": "Sombraúlla", "vida": 70.0, "velocidad": 5.5, "radio": 0.4, "altura": 1.2, "ataque": "cuerpo_a_cuerpo", "dano": 14.0, "alcance_ataque": 1.6, "distancia_ideal": 0.0, "preparacion_ticks": 18, "enfriamiento_ticks": 54, "velocidad_proyectil": 0.0, "prob_dolor": 0.45, "dolor_ticks": 10, "prob_botin": 0.25, "botin": "municion_cartuchos", "sprite": "enemigo_sombraulla", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"arana": {"nombre": "Araña de Velo", "vida": 60.0, "velocidad": 3.8, "radio": 0.4, "altura": 0.9, "ataque": "veneno", "dano": 0.0, "alcance_ataque": 1.6, "distancia_ideal": 0.0, "preparacion_ticks": 24, "enfriamiento_ticks": 90, "velocidad_proyectil": 0.0, "prob_dolor": 0.5, "dolor_ticks": 10, "prob_botin": 0.35, "botin": "municion_aceite", "sprite": "enemigo_arana_velo", "armadura_pct": 0.0, "veneno_dps": 6.0, "veneno_ticks": 150, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"centinela": {"nombre": "Centinela de piedra", "vida": 220.0, "velocidad": 2.2, "radio": 0.6, "altura": 2.6, "ataque": "area", "dano": 30.0, "alcance_ataque": 2.8, "distancia_ideal": 0.0, "preparacion_ticks": 48, "enfriamiento_ticks": 150, "velocidad_proyectil": 0.0, "prob_dolor": 0.12, "dolor_ticks": 14, "prob_botin": 1.0, "botin": "armadura_placas", "sprite": "enemigo_centinela_piedra", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"cantor": {"nombre": "Cantor del Velo", "vida": 80.0, "velocidad": 3.0, "radio": 0.35, "altura": 1.9, "ataque": "resurreccion", "dano": 0.0, "alcance_ataque": 10.0, "distancia_ideal": 8.0, "preparacion_ticks": 60, "enfriamiento_ticks": 360, "velocidad_proyectil": 0.0, "prob_dolor": 0.55, "dolor_ticks": 12, "prob_botin": 0.5, "botin": "vida", "sprite": "enemigo_cantor_velo", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
	"cuervo": {"nombre": "Cuervo de guerra", "vida": 35.0, "velocidad": 6.5, "radio": 0.3, "altura": 0.7, "ataque": "picado", "dano": 12.0, "alcance_ataque": 9.0, "distancia_ideal": 0.0, "preparacion_ticks": 18, "enfriamiento_ticks": 72, "velocidad_proyectil": 0.0, "prob_dolor": 0.65, "dolor_ticks": 8, "prob_botin": 0.3, "botin": "municion_cartuchos", "sprite": "enemigo_cuervo_guerra", "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 2.2, "velocidad_picado": 10.0},
	"verdugo": {"nombre": "Verdugo", "vida": 160.0, "velocidad": 3.6, "radio": 0.45, "altura": 2.0, "ataque": "cuerpo_a_cuerpo", "dano": 30.0, "alcance_ataque": 1.9, "distancia_ideal": 0.0, "preparacion_ticks": 36, "enfriamiento_ticks": 96, "velocidad_proyectil": 0.0, "prob_dolor": 0.2, "dolor_ticks": 12, "prob_botin": 0.6, "botin": "armadura_cuero", "sprite": "enemigo_verdugo", "armadura_pct": 0.3, "veneno_dps": 0.0, "veneno_ticks": 0, "altura_vuelo": 0.0, "velocidad_picado": 0.0},
}

# Resurrección del cantor: límites anti-bucle exactos. Resucita con
# el 50 % de su vida máxima, una sola vez por enemigo, nunca a otro
# cantor ni a un jefe; enfriamiento 360 ticks (6 s) entre cantos y
# preparación telegrafiada de 60 ticks interrumpible por dolor.
const RESURRECCION_VIDA_FRACCION: float = 0.5
const RESURRECCION_MAX_POR_ENEMIGO: int = 1
const RESURRECCION_BUSQUEDA_RADIO: float = 20.0
# Cuervo: sube/baja a 3 m/s hasta su altura de vuelo; en picado
# desciende hasta 0,6 m sobre el suelo a 4,5 m/s verticales.
const CUERVO_SUBIDA_POR_SEGUNDO: float = 3.0
const CUERVO_DESCENSO_PICADO_POR_SEGUNDO: float = 4.5
const CUERVO_ALTURA_PICADO: float = 0.6
const CUERVO_PICADO_MAX_TICKS: int = 75
const CUERVO_PICADO_RADIO_IMPACTO: float = 1.0
