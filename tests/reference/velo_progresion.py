"""Espejo Python de la progresión y los jefes de VELO DE CENIZA
(Fase 4): catálogo de 12 cartas y 8 reliquias con efectos exactos
(diseño §8), dificultades (§9), catálogo de los 4 jefes (§6),
elección determinista 1 de 3 y estado serializable.

Espejo de src/progression/progression_catalog.gd y
src/bosses/boss_catalog.gd; constantes idénticas en ambos lados.
La simulación que aplica los efectos vive en velo_combate.py /
src/combat/combat_sim.gd.

Contrato de estado (serializable, JSON directo):
    {"cartas_activas": [id, ...], "reliquias": [id, ...]}
Las cartas elegidas tras un nivel quedan en cartas_activas y se
aplican al entrar en el siguiente; al terminar ese nivel están
consumidas (CombatSim.exportar_progresion las devuelve vacías).
Las reliquias son permanentes de campaña y no se repiten.
"""
import math


class Rng:
    """xorshift32 con semilla (mismo algoritmo que velo_combate.Rng
    y VeloRng en GDScript): misma semilla, misma elección."""
    def __init__(self, semilla):
        self.estado = (semilla & 0xFFFFFFFF) or 0x9E3779B9

    def siguiente(self):
        x = self.estado
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.estado = x & 0xFFFFFFFF
        return self.estado

    def uniforme(self):
        return self.siguiente() / 4294967296.0


# ------------------------------------------------------------ dificultades
# Diseño §9: daño enemigo x0,7/1/1,3/1,6. Agresividad exacta:
# reaccion_ticks = espera tras despertar antes de perseguir;
# velocidad_mult multiplica la persecución (no el picado del cuervo);
# enfriamiento_mult multiplica el enfriamiento entre ataques
# (redondeado a ticks, mínimo 1). La preparación telegrafiada no se
# acorta: debe seguir siendo legible.
# Corona es jugable si se selecciona; su desbloqueo persistente y la
# reaparición de enemigos en arenas son Fase 5/QA (no implementados).
DIFICULTADES = {
    "novicio": {"nombre": "Novicio", "dano_enemigo_mult": 0.5,
                "reaccion_ticks": 45, "velocidad_mult": 0.85,
                "enfriamiento_mult": 1.7, "fraccion_enemigos": 0.4},
    "vigia": {"nombre": "Vigía", "dano_enemigo_mult": 0.7,
              "reaccion_ticks": 36, "velocidad_mult": 0.9,
              "enfriamiento_mult": 1.4, "fraccion_enemigos": 0.55},
    "verdugo": {"nombre": "Verdugo", "dano_enemigo_mult": 1.0,
                "reaccion_ticks": 18, "velocidad_mult": 1.0,
                "enfriamiento_mult": 1.0, "fraccion_enemigos": 0.75},
    "corona": {"nombre": "Corona", "dano_enemigo_mult": 1.4,
               "reaccion_ticks": 12, "velocidad_mult": 1.1,
               "enfriamiento_mult": 0.85, "fraccion_enemigos": 1.0},
}
DIFICULTAD_DEFECTO = "vigia"


def dificultad_valida(dificultad):
    """Id desconocido -> vigia (contrato para UI: ids exactos)."""
    return dificultad if dificultad in DIFICULTADES \
        else DIFICULTAD_DEFECTO


def cosa_aparece(cosa, dificultad):
    """Cosas con dificultades=[] aparecen en todas; si la lista no
    está vacía, solo en esas dificultades (diseño §9)."""
    lista = cosa.get("dificultades") or []
    return not lista or dificultad in lista


def enemigo_presente(n, dificultad):
    """Fracción uniforme y determinista de enemigos comunes."""
    fraccion = DIFICULTADES[dificultad_valida(dificultad)][
        "fraccion_enemigos"]
    return (math.ceil(n * fraccion - 0.001)
            > math.ceil((n - 1) * fraccion - 0.001))


# ------------------------------------------------------------------ cartas
# duracion: "proximo_nivel" (se consume al jugar el nivel siguiente).
# max_apilado: copias máximas activas a la vez.
CARTAS = {
    "escopeta_consagrada": {
        "nombre": "Escopeta consagrada", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "+25 % de daño de escopeta el próximo nivel "
                       "(apilable: ×1,5625 con dos)."},
    "pasos_silenciosos": {
        "nombre": "Pasos silenciosos", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Radio de alerta de tus armas −50 % el "
                       "próximo nivel (apilable: −75 % con dos)."},
    "piel_piedra": {
        "nombre": "Piel de piedra", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "+50 de armadura al empezar el próximo nivel "
                       "(de cuero si no llevas otra; tope 100)."},
    "ojo_vigia": {
        "nombre": "Ojo del Vigía", "rareza": "rara",
        "duracion": "proximo_nivel", "max_apilado": 1,
        "descripcion": "Los secretos sin encontrar a 12 m o menos "
                       "suenan el próximo nivel (cada 5 s "
                       "por secreto)."},
    "manos_rapidas": {
        "nombre": "Manos rápidas", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Recarga −30 % el próximo nivel (apilable: "
                       "×0,49 con dos)."},
    "sangre_vigia": {
        "nombre": "Sangre del Vigía", "rareza": "rara",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Vida máxima +25 y curación de 25 al empezar "
                       "el próximo nivel (apilable)."},
    "bolsillos_hondos": {
        "nombre": "Bolsillos hondos", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Munición máxima +50 % el próximo nivel y "
                       "al empezarlo recibes 12 cartuchos, 24 "
                       "virotes, 6 cristales, 50 de aceite y 2 "
                       "núcleos por copia (con el nuevo tope)."},
    "filo_largo": {
        "nombre": "Filo largo", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Alcance de la daga +0,7 m el próximo nivel "
                       "(1,9 m a 2,6 m; 3,3 m con dos)."},
    "corazon_brasa": {
        "nombre": "Corazón de brasa", "rareza": "rara",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Resistencia: recibes −15 % de daño el "
                       "próximo nivel (apilable: −30 % con dos)."},
    "velo_ligero": {
        "nombre": "Velo ligero", "rareza": "comun",
        "duracion": "proximo_nivel", "max_apilado": 2,
        "descripcion": "Velocidad de movimiento +12 % el próximo "
                       "nivel (apilable: ×1,2544 con dos)."},
    "punteria_firme": {
        "nombre": "Puntería firme", "rareza": "rara",
        "duracion": "proximo_nivel", "max_apilado": 1,
        "descripcion": "Dispersión de la escopeta y la ballesta "
                       "−50 % el próximo nivel."},
    "segundo_aliento": {
        "nombre": "Segundo aliento", "rareza": "epica",
        "duracion": "proximo_nivel", "max_apilado": 1,
        "descripcion": "Si caes el próximo nivel, revives una sola "
                       "vez con 50 de vida y sin veneno."},
}

# --------------------------------------------------------------- reliquias
# duracion: "permanente" (toda la campaña). Únicas: max_apilado 1 y
# nunca se ofrecen dos veces.
RELIQUIAS = {
    "corazon_piedra": {
        "nombre": "Corazón de piedra", "rareza": "rara",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Vida máxima 125 (100 + 25) de forma "
                       "permanente; las recogidas de vida curan "
                       "hasta 125."},
    "filo_ceniza": {
        "nombre": "Filo de ceniza", "rareza": "rara",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "La daga envenena: 4 de daño por segundo "
                       "durante 3 s (12 en total), ignora la "
                       "armadura del verdugo y se refresca al "
                       "volver a golpear."},
    "campana_vigia": {
        "nombre": "Campana de vigía", "rareza": "rara",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Los enemigos dormidos se ven en el "
                       "automapa."},
    "frasco_antiveneno": {
        "nombre": "Frasco antiveneno", "rareza": "comun",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Inmunidad al veneno: el veneno de la araña "
                       "no se aplica."},
    "escudo_umbral": {
        "nombre": "Escudo del umbral", "rareza": "epica",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Escudo de 20 puntos que absorbe daño antes "
                       "que la armadura (también veneno); se "
                       "regenera a 5/s tras 5 s sin recibir daño."},
    "moneda_cuervo": {
        "nombre": "Moneda del cuervo", "rareza": "comun",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Probabilidad de botín de cada enemigo "
                       "+25 puntos porcentuales (tope 100 %)."},
    "manto_ceniza": {
        "nombre": "Manto de ceniza", "rareza": "rara",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Sigilo: los enemigos te ven a −30 % de "
                       "distancia (40 m a 28 m) y tardan 0,2 s "
                       "más en reaccionar al despertar."},
    "ojo_explorador": {
        "nombre": "Ojo explorador", "rareza": "rara",
        "duracion": "permanente", "max_apilado": 1,
        "descripcion": "Radio de recogida ×2 (0,8 m a 1,6 m) y los "
                       "secretos sin encontrar a 16 m o menos "
                       "suenan."},
}

# Recompensa sustituta exacta cuando no quedan reliquias nuevas.
RECOMPENSA_SUSTITUTA = {
    "id": "bendicion_de_la_vigilia",
    "nombre": "Bendición de la Vigilia",
    "rareza": "rara", "duracion": "inmediata", "max_apilado": 99,
    "descripcion": "Sin reliquias nuevas: +50 de vida y +50 de "
                   "armadura (de cuero si no llevas otra; topes "
                   "vida máxima y 100) sobre el estado del jugador "
                   "que entra en el próximo nivel.",
}

# Magnitudes exactas de los efectos (una sola fuente para sim y UI).
EFECTOS = {
    "escopeta_dano_mult_por_carta": 1.25,
    "radio_alerta_mult_por_carta": 0.5,
    "armadura_inicial_por_carta": 50.0,
    "secretos_radio_ojo_vigia": 12.0,
    "secretos_radio_ojo_explorador": 16.0,
    "secretos_evento_enfriamiento_ticks": 300,
    "recarga_mult_por_carta": 0.7,
    "vida_max_por_sangre": 25.0,
    "curacion_inicial_por_sangre": 25.0,
    "municion_max_mult_por_carta": 1.5,
    "municion_inicial_por_carta": {"cartuchos": 12, "virotes": 24,
                                   "cristales": 6, "aceite": 50,
                                   "nucleos": 2},
    "alcance_daga_extra_por_carta": 0.7,
    "resistencia_por_carta": 0.15,
    "velocidad_mult_por_carta": 1.12,
    "dispersion_mult_punteria": 0.5,
    "segundo_aliento_vida": 50.0,
    "vida_max_extra_corazon_piedra": 25.0,
    "daga_veneno_dps": 4.0,
    "daga_veneno_ticks": 180,
    "escudo_max": 20.0,
    "escudo_regen_por_segundo": 5.0,
    "escudo_regen_espera_ticks": 300,
    "prob_botin_extra_moneda": 0.25,
    "rango_vista_mult_manto": 0.7,
    "reaccion_extra_ticks_manto": 12,
    "radio_recogida_mult_explorador": 2.0,
    "sustituta_vida": 50.0,
    "sustituta_armadura": 50.0,
}


# ------------------------------------------------------------------- jefes
# Catálogo de los 4 jefes del diseño §6. Fase 5: los 4 son
# jugables (jugable=True) con fases y telegrafiados; cada fase
# declara velocidad/preparación/enfriamiento/daño y los números de
# su mecánica (huevos/veneno, cristales/cuervos/resurrección,
# vuelo/aliento/furia). Espejo campo a campo en boss_catalog.gd.
# Los campos coinciden con el esquema de enemigo para que el jefe
# jugable entre en la misma máquina de estados.
JEFES = {
    "portero": {
        "nombre": "Portero de la Vigilia", "episodio": 1,
        "jugable": True,
        "descripcion": "Centinela gigante: golpe de área "
                       "telegrafiado y llamada de acólitos al 60 % "
                       "(2) y al 30 % (3) de vida, una vez por "
                       "umbral. Fases: 1 (>60 %) velocidad 2,4, "
                       "preparación 54 ticks, enfriamiento 150, "
                       "daño 40; 2 (60-30 %) 2,9 / 42 / 110 / 45; "
                       "3 (<30 %) 3,4 / 36 / 84 / 50.",
        "vida": 900.0, "velocidad": 2.4, "radio": 0.9, "altura": 3.4,
        "ataque": "area", "dano": 40.0, "alcance_ataque": 3.2,
        "distancia_ideal": 0.0, "preparacion_ticks": 54,
        "enfriamiento_ticks": 150, "velocidad_proyectil": 0.0,
        "prob_dolor": 0.05, "dolor_ticks": 14, "prob_botin": 1.0,
        "botin": "armadura_placas", "sprite": "jefe_portero_vigilia",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0,
        "fases": [
            {"fase": 1, "umbral": 0.6, "velocidad": 2.4,
             "preparacion_ticks": 54, "enfriamiento_ticks": 150,
             "dano": 40.0, "llamada_acolitos": 0},
            {"fase": 2, "umbral": 0.3, "velocidad": 2.9,
             "preparacion_ticks": 42, "enfriamiento_ticks": 110,
             "dano": 45.0, "llamada_acolitos": 2},
            {"fase": 3, "umbral": 0.0, "velocidad": 3.4,
             "preparacion_ticks": 36, "enfriamiento_ticks": 84,
             "dano": 50.0, "llamada_acolitos": 3},
        ]},
    "madre_aranas": {
        "nombre": "Madre de Arañas del Velo", "episodio": 2,
        "jugable": True,
        "descripcion": "Veneno en área telegrafiado sobre el punto "
                       "donde estaba el jugador (radio 3,2/3,6/4,0 m, "
                       "daño 10/14/18 + veneno 6/8/10 dps) y huevos "
                       "destructibles (30 HP) que eclosionan en "
                       "arañas a los 480/420/360 ticks si no se "
                       "destruyen; pone uno cada 600/480/360 ticks "
                       "con máximo 3/4/5 huevos vivos por fase "
                       "(60 % / 30 %).",
        "vida": 750.0, "velocidad": 3.0, "radio": 1.0, "altura": 2.8,
        "ataque": "veneno_area", "dano": 10.0, "alcance_ataque": 9.0,
        "distancia_ideal": 6.0, "preparacion_ticks": 48,
        "enfriamiento_ticks": 150, "velocidad_proyectil": 0.0,
        "prob_dolor": 0.08, "dolor_ticks": 12, "prob_botin": 1.0,
        "botin": "armadura_placas", "sprite": "jefe_madre_aranas",
        "armadura_pct": 0.0, "veneno_dps": 6.0, "veneno_ticks": 180,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0,
        "fases": [
            {"fase": 1, "umbral": 0.6, "velocidad": 3.0,
             "preparacion_ticks": 48, "enfriamiento_ticks": 150,
             "dano": 10.0, "llamada_acolitos": 0,
             "veneno_dps": 6.0, "veneno_ticks": 180,
             "radio_veneno": 3.2, "huevo_cada_ticks": 600,
             "max_huevos": 3, "huevo_vida": 30.0,
             "huevo_eclosion_ticks": 480},
            {"fase": 2, "umbral": 0.3, "velocidad": 3.4,
             "preparacion_ticks": 42, "enfriamiento_ticks": 120,
             "dano": 14.0, "llamada_acolitos": 0,
             "veneno_dps": 8.0, "veneno_ticks": 180,
             "radio_veneno": 3.6, "huevo_cada_ticks": 480,
             "max_huevos": 4, "huevo_vida": 30.0,
             "huevo_eclosion_ticks": 420},
            {"fase": 3, "umbral": 0.0, "velocidad": 3.8,
             "preparacion_ticks": 36, "enfriamiento_ticks": 96,
             "dano": 18.0, "llamada_acolitos": 0,
             "veneno_dps": 10.0, "veneno_ticks": 210,
             "radio_veneno": 4.0, "huevo_cada_ticks": 360,
             "max_huevos": 5, "huevo_vida": 30.0,
             "huevo_eclosion_ticks": 360},
        ]},
    "cantor_mayor": {
        "nombre": "Cantor Mayor del Velo", "episodio": 3,
        "jugable": True,
        "descripcion": "Resucita caídos de la arena al 50 % (cada "
                       "enemigo hasta 2 veces, nunca a un jefe; "
                       "alcance 16 m, canto de 72/66/60 ticks "
                       "interrumpible por dolor) tras un escudo de "
                       "cristales destructibles por fase (3/4/5 "
                       "cristales de 40/50/60 HP: invulnerable "
                       "mientras quede uno; al caer el escudo es "
                       "vulnerable hasta el siguiente umbral, "
                       "66 % / 33 %, donde el escudo renace) y "
                       "llama enjambres de cuervos al cambiar de "
                       "fase (0/2/3).",
        "vida": 800.0, "velocidad": 2.8, "radio": 0.7, "altura": 3.0,
        "ataque": "resurreccion", "dano": 0.0, "alcance_ataque": 16.0,
        "distancia_ideal": 10.0, "preparacion_ticks": 72,
        "enfriamiento_ticks": 300, "velocidad_proyectil": 0.0,
        "prob_dolor": 0.08, "dolor_ticks": 12, "prob_botin": 1.0,
        "botin": "armadura_placas", "sprite": "jefe_cantor_mayor",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 0.0, "velocidad_picado": 0.0,
        "fases": [
            {"fase": 1, "umbral": 0.66, "velocidad": 2.8,
             "preparacion_ticks": 72, "enfriamiento_ticks": 300,
             "dano": 0.0, "llamada_acolitos": 0,
             "cristales": 3, "cristal_vida": 40.0,
             "escudo_factor_dano": 0.0, "llamada_cuervos": 0,
             "resurreccion_max": 2},
            {"fase": 2, "umbral": 0.33, "velocidad": 3.0,
             "preparacion_ticks": 66, "enfriamiento_ticks": 270,
             "dano": 0.0, "llamada_acolitos": 0,
             "cristales": 4, "cristal_vida": 50.0,
             "escudo_factor_dano": 0.0, "llamada_cuervos": 2,
             "resurreccion_max": 2},
            {"fase": 3, "umbral": 0.0, "velocidad": 3.2,
             "preparacion_ticks": 60, "enfriamiento_ticks": 240,
             "dano": 0.0, "llamada_acolitos": 0,
             "cristales": 5, "cristal_vida": 60.0,
             "escudo_factor_dano": 0.0, "llamada_cuervos": 3,
             "resurreccion_max": 2},
        ]},
    "vharok_heraldo": {
        "nombre": "Vharok menor, Heraldo de la Corona", "episodio": 4,
        "jugable": True,
        "descripcion": "Vuelo a 3,2 m (la daga no lo alcanza) con "
                       "aliento telegrafiado en cono de 50 grados y "
                       "alcance 14 m (daño 26/32/40), aterrizaje "
                       "con golpe de área cuerpo a cuerpo "
                       "(40/46/48) y furia final bajo el 25 %: más "
                       "rápido, preparación 36 ticks, vuelo y suelo "
                       "más cortos. Ciclo por fase (55 % / 25 %): "
                       "vuelo 600/540/420 ticks, suelo 480/420/300.",
        "vida": 1100.0, "velocidad": 3.2, "radio": 0.9, "altura": 3.6,
        "ataque": "aliento", "dano": 40.0, "alcance_ataque": 3.6,
        "distancia_ideal": 0.0, "preparacion_ticks": 54,
        "enfriamiento_ticks": 150, "velocidad_proyectil": 0.0,
        "prob_dolor": 0.05, "dolor_ticks": 14, "prob_botin": 1.0,
        "botin": "armadura_placas", "sprite": "jefe_vharok_heraldo",
        "armadura_pct": 0.0, "veneno_dps": 0.0, "veneno_ticks": 0,
        "altura_vuelo": 3.2, "velocidad_picado": 0.0,
        "fases": [
            {"fase": 1, "umbral": 0.55, "velocidad": 3.2,
             "preparacion_ticks": 54, "enfriamiento_ticks": 150,
             "dano": 40.0, "llamada_acolitos": 0,
             "velocidad_vuelo": 5.0, "vuelo_ticks": 600,
             "suelo_ticks": 480, "aliento_dano": 26.0,
             "aliento_alcance": 14.0, "aliento_cono_grados": 50.0,
             "furia": False},
            {"fase": 2, "umbral": 0.25, "velocidad": 3.6,
             "preparacion_ticks": 48, "enfriamiento_ticks": 126,
             "dano": 46.0, "llamada_acolitos": 0,
             "velocidad_vuelo": 5.6, "vuelo_ticks": 540,
             "suelo_ticks": 420, "aliento_dano": 32.0,
             "aliento_alcance": 14.0, "aliento_cono_grados": 50.0,
             "furia": False},
            {"fase": 3, "umbral": 0.0, "velocidad": 4.2,
             "preparacion_ticks": 36, "enfriamiento_ticks": 90,
             "dano": 48.0, "llamada_acolitos": 0,
             "velocidad_vuelo": 6.5, "vuelo_ticks": 420,
             "suelo_ticks": 300, "aliento_dano": 40.0,
             "aliento_alcance": 15.0, "aliento_cono_grados": 60.0,
             "furia": True},
        ]},
}


def fase_jefe(jefe_id, vida, vida_max):
    """Fase actual según la fracción de vida (1 si no tiene fases)."""
    fases = JEFES[jefe_id]["fases"]
    if not fases or vida_max <= 0:
        return 1
    fraccion = vida / vida_max
    for f in fases:
        if fraccion > f["umbral"]:
            return f["fase"]
    return fases[-1]["fase"]


def params_fase_jefe(jefe_id, fase):
    for f in JEFES[jefe_id]["fases"]:
        if f["fase"] == fase:
            return f
    return None


# ------------------------------------------------------------- estado base
def estado_inicial():
    return {"cartas_activas": [], "reliquias": []}


def normalizar_estado(estado):
    """Copia saneada: ids desconocidos fuera, topes de apilado
    respetados, reliquias sin repetir. Nunca muta la entrada."""
    estado = estado or {}
    cartas = []
    conteo = {}
    for cid in estado.get("cartas_activas", []) or []:
        if cid in CARTAS and conteo.get(cid, 0) < \
                CARTAS[cid]["max_apilado"]:
            cartas.append(cid)
            conteo[cid] = conteo.get(cid, 0) + 1
    reliquias = []
    for rid in estado.get("reliquias", []) or []:
        if rid in RELIQUIAS and rid not in reliquias:
            reliquias.append(rid)
    return {"cartas_activas": cartas, "reliquias": reliquias}


def modificadores(estado):
    """Magnitudes exactas combinadas de cartas activas + reliquias.
    Es lo que la sim aplica y lo que la UI muestra (sim.modificadores)."""
    estado = normalizar_estado(estado)
    cartas = estado["cartas_activas"]
    reliquias = set(estado["reliquias"])
    n = {cid: cartas.count(cid) for cid in set(cartas)}
    e = EFECTOS
    secretos_radio = 0.0
    if "ojo_vigia" in n:
        secretos_radio = max(secretos_radio,
                             e["secretos_radio_ojo_vigia"])
    if "ojo_explorador" in reliquias:
        secretos_radio = max(secretos_radio,
                             e["secretos_radio_ojo_explorador"])
    vida_max = 100.0 \
        + e["vida_max_por_sangre"] * n.get("sangre_vigia", 0) \
        + (e["vida_max_extra_corazon_piedra"]
           if "corazon_piedra" in reliquias else 0.0)
    municion_inicial = {tipo: cantidad * n.get("bolsillos_hondos", 0)
                        for tipo, cantidad in
                        e["municion_inicial_por_carta"].items()}
    return {
        "dano_escopeta_mult":
            e["escopeta_dano_mult_por_carta"]
            ** n.get("escopeta_consagrada", 0),
        "radio_alerta_mult":
            e["radio_alerta_mult_por_carta"]
            ** n.get("pasos_silenciosos", 0),
        "armadura_inicial_extra":
            e["armadura_inicial_por_carta"] * n.get("piel_piedra", 0),
        "secretos_radio": secretos_radio,
        "recarga_mult": e["recarga_mult_por_carta"]
        ** n.get("manos_rapidas", 0),
        "vida_max": vida_max,
        "curacion_inicial": e["curacion_inicial_por_sangre"]
        * n.get("sangre_vigia", 0),
        "municion_max_mult": e["municion_max_mult_por_carta"]
        ** n.get("bolsillos_hondos", 0),
        "municion_inicial": municion_inicial,
        "alcance_daga_extra": e["alcance_daga_extra_por_carta"]
        * n.get("filo_largo", 0),
        "resistencia": min(0.6, e["resistencia_por_carta"]
                           * n.get("corazon_brasa", 0)),
        "velocidad_mult": e["velocidad_mult_por_carta"]
        ** n.get("velo_ligero", 0),
        "dispersion_mult": e["dispersion_mult_punteria"]
        if "punteria_firme" in n else 1.0,
        "segundo_aliento": "segundo_aliento" in n,
        "segundo_aliento_vida": e["segundo_aliento_vida"],
        "daga_veneno_dps": e["daga_veneno_dps"]
        if "filo_ceniza" in reliquias else 0.0,
        "daga_veneno_ticks": e["daga_veneno_ticks"]
        if "filo_ceniza" in reliquias else 0,
        "automapa_dormidos": "campana_vigia" in reliquias,
        "inmunidad_veneno": "frasco_antiveneno" in reliquias,
        "escudo_max": e["escudo_max"]
        if "escudo_umbral" in reliquias else 0.0,
        "escudo_regen_por_segundo": e["escudo_regen_por_segundo"],
        "escudo_regen_espera_ticks": e["escudo_regen_espera_ticks"],
        "prob_botin_extra": e["prob_botin_extra_moneda"]
        if "moneda_cuervo" in reliquias else 0.0,
        "rango_vista_mult": e["rango_vista_mult_manto"]
        if "manto_ceniza" in reliquias else 1.0,
        "reaccion_extra_ticks": e["reaccion_extra_ticks_manto"]
        if "manto_ceniza" in reliquias else 0,
        "radio_recogida_mult": e["radio_recogida_mult_explorador"]
        if "ojo_explorador" in reliquias else 1.0,
    }


def consumir_cartas(estado):
    """Al entrar en un nivel las cartas quedan consumidas para el
    siguiente: devuelve (estado_sin_cartas, cartas_consumidas)."""
    estado = normalizar_estado(estado)
    return ({"cartas_activas": [], "reliquias": list(estado["reliquias"])},
            list(estado["cartas_activas"]))


# --------------------------------------------------------- elección 1 de 3
def _barajar(ids, semilla, nivel, sal):
    """Fisher-Yates determinista por semilla+nivel+sal."""
    rng = Rng((semilla & 0xFFFFFFFF)
              ^ ((nivel * 0x9E3779B9) & 0xFFFFFFFF) ^ sal)
    lista = list(ids)
    for i in range(len(lista) - 1, 0, -1):
        j = int(rng.uniforme() * (i + 1))
        if j > i:
            j = i
        lista[i], lista[j] = lista[j], lista[i]
    return lista


def ofrecer_cartas(semilla, nivel, estado=None):
    """3 cartas distintas, deterministas por semilla+nivel, sin
    superar el tope de apilado con las ya activas. Si el mazo
    disponible no llega a 3, se rellena con la recompensa
    sustituta (una sola vez)."""
    estado = normalizar_estado(estado)
    conteo = {cid: estado["cartas_activas"].count(cid)
              for cid in set(estado["cartas_activas"])}
    disponibles = [cid for cid in CARTAS
                   if conteo.get(cid, 0) < CARTAS[cid]["max_apilado"]]
    oferta = _barajar(disponibles, semilla, nivel, 0xCA27A)[:3]
    if len(oferta) < 3:
        oferta.append(RECOMPENSA_SUSTITUTA["id"])
    return oferta


def ofrecer_reliquias(semilla, nivel, estado=None):
    """3 reliquias distintas que no posees, deterministas por
    semilla+nivel. Si quedan menos de 3, se completa con la
    recompensa sustituta; si no queda ninguna, la oferta es solo
    la sustituta exacta."""
    estado = normalizar_estado(estado)
    disponibles = [rid for rid in RELIQUIAS
                   if rid not in estado["reliquias"]]
    oferta = _barajar(disponibles, semilla, nivel, 0x9E11C)[:3]
    if len(oferta) < 3:
        oferta.append(RECOMPENSA_SUSTITUTA["id"])
    return oferta


def aplicar_eleccion(estado, eleccion_id, estado_jugador=None):
    """Aplica la elección 1 de 3. Devuelve dict con la progresión
    nueva y el estado_jugador resultante (solo cambia con la
    recompensa sustituta). Carta -> cartas_activas (tope respetado);
    reliquia -> reliquias (sin repetir); sustituta -> +50 vida y
    +50 armadura sobre estado_jugador (si no se pasa, se crea uno
    mínimo con vida 100 y sin armadura antes de aplicar)."""
    estado = normalizar_estado(estado)
    jugador = dict(estado_jugador) if estado_jugador else None
    if eleccion_id in CARTAS:
        if estado["cartas_activas"].count(eleccion_id) < \
                CARTAS[eleccion_id]["max_apilado"]:
            estado["cartas_activas"].append(eleccion_id)
    elif eleccion_id in RELIQUIAS:
        if eleccion_id not in estado["reliquias"]:
            estado["reliquias"].append(eleccion_id)
    elif eleccion_id == RECOMPENSA_SUSTITUTA["id"]:
        if jugador is None:
            jugador = {"vida": 100.0, "armadura": 0.0,
                       "tipo_armadura": ""}
        vida_max = modificadores(estado)["vida_max"]
        jugador["vida"] = min(vida_max, float(jugador.get("vida", 100.0))
                              + EFECTOS["sustituta_vida"])
        if not jugador.get("tipo_armadura"):
            jugador["tipo_armadura"] = "cuero"
        jugador["armadura"] = min(
            100.0, float(jugador.get("armadura", 0.0))
            + EFECTOS["sustituta_armadura"])
    else:
        raise ValueError("eleccion_desconocida: %s" % eleccion_id)
    return {"progresion": estado, "estado_jugador": jugador}


def municion_maxima(base, modificadores_dict):
    """Tope de munición con bolsillos hondos (entero, suelo)."""
    return int(math.floor(base * modificadores_dict["municion_max_mult"]))
