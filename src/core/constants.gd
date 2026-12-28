class_name VeloConstants
extends RefCounted
## Constantes transversales de VELO DE CENIZA.
## Espejadas en tests/reference/velo_reference.py; el validador de cada
## fase comprueba que los valores coinciden.

const TICK_RATE: int = 60
const DT: float = 1.0 / 60.0
const PLAYER_RADIUS: float = 0.35
const PLAYER_HEIGHT: float = 1.8
const EYE_HEIGHT: float = 1.62
const MAX_SPEED_FORWARD: float = 7.5
const MAX_SPEED_LATERAL: float = 5.5
const ACCEL_RATE_GROUND: float = 10.0
const ACCEL_RATE_AIR: float = 1.5
const STEP_HEIGHT: float = 0.55
const GRAVITY: float = 22.0
const JUMP_HEIGHT: float = 0.9
const JUMP_VELOCITY: float = 6.47
const DOOR_SPEED: float = 1.2
const DOOR_OPEN_TIME: float = 4.0
const USE_RANGE: float = 1.6
const NAV_CELL: float = 0.5
const TEXTURE_WORLD_SIZE: float = 2.0

const FORMATO_NIVEL: String = "velo-de-ceniza-nivel"
const VERSION_NIVEL: int = 1

const BANDERAS: Array[String] = [
	"solida", "dos_lados", "bloquea_enemigos", "bloquea_proyectiles",
	"bloquea_paso", "secreta", "no_visible_automapa",
]
const ESPECIALES_LINEDEF: Array[String] = [
	"", "puerta", "puerta_sigilo", "puerta_cierre", "ascensor",
	"plataforma", "techo_trampa", "teletransporte", "interruptor",
	"pared_secreta", "salida", "salida_secreta",
]
const ESPECIALES_SECTOR: Array[String] = [
	"", "dano_5", "dano_10", "dano_20", "secreto", "luz_parpadeante",
	"luz_pulsante", "puerta",
]
const TIPOS_COSA: Array[String] = [
	"inicio_jugador", "antorcha", "destino_teletransporte",
	"sigilo_brasa", "sigilo_velo",
	"sigilo_ceniza", "cristal", "municion", "vida", "decoracion",
	"enemigo_acolito", "enemigo_brumol", "enemigo_sombraulla",
	"enemigo_centinela", "enemigo_arana",
	"enemigo_cantor", "enemigo_cuervo", "enemigo_verdugo",
	"jefe_portero", "jefe_madre_aranas",
	"jefe_cantor_mayor", "jefe_vharok_heraldo", "arma_escopeta", "arma_ballesta",
	"arma_cetro", "arma_incensario", "arma_canon",
	"municion_cartuchos", "municion_virotes",
	"municion_cristales", "municion_aceite",
	"municion_nucleos", "armadura_cuero", "armadura_placas",
]
const TEXTURAS: Array[String] = [
	"piedra_catedral", "muro_oscuro", "suelo_losa", "techo_boveda",
	"madera_oscura", "hierro_herrajes", "puerta_piedra", "vitral_luz",
	"suelo_ceniza", "marmol_agrietado", "runas_sigilo", "cristal_morado",
]
const SIGILOS: Array[String] = ["brasa", "velo", "ceniza"]

# Combate (Fase 2), espejadas en velo_combate.py
const VIDA_MAX: float = 100.0
const ARMADURA_MAX: float = 100.0
const CAMBIO_ARMA_TICKS: int = 21
const RADIO_RECOGIDA: float = 0.8
const CONO_VISTA_GRADOS: float = 180.0
const RANGO_VISTA: float = 40.0

# Especiales de nivel (Fase 3), espejadas en velo_reference.py
const ASCENSOR_SPEED: float = 1.0
const PLATAFORMA_SPEED: float = 0.8
const PLATAFORMA_PAUSA: float = 1.0
const TECHO_TRAMPA_SPEED: float = 2.5
const TECHO_TRAMPA_SUBIDA: float = 1.4
const TECHO_TRAMPA_PAUSA: float = 1.0
const DANO_APLASTAMIENTO: float = 10.0
const PUERTA_CIERRE_TIEMPO: float = 1.2
const ESPECIALES_MOVIL: Array[String] = [
	"ascensor", "plataforma", "techo_trampa", "interruptor",
]
