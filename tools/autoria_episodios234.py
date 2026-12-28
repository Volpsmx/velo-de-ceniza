#!/usr/bin/env python3
"""Autoría de los Episodios 2, 3 y 4 (Fase 5) — VELO DE CENIZA.

18 niveles: E2M1-E2M5 + secreto (Galerías del Velo, jefe Madre de
Arañas), E3M1-E3M5 + secreto (Coro Ahogado, jefe Cantor Mayor) y
E4M1-E4M5 + secreto (Corona Interior, jefe Vharok menor). Cada
episodio tiene identidad propia de texturas/luz/especiales (sin
texturas nuevas: solo el catálogo existente), 1-2 sigilos, 2-3
secretos internos, al menos una arena de oleada y un atajo
(teletransporte a la entrada, interruptor que abre puerta remota
o pasillo sur). Un nivel por episodio (E2M2, E3M2, E4M2) esconde
la salida_secreta en una cámara secreta; el nivel secreto sale
al nivel siguiente del que se entró (M3), diseño §7. El M5 de
cada episodio es la arena del jefe con pilares de cobertura y
suministros en esquinas/laterales, salida tras puerta remota que
abre el interruptor tras el jefe.

Dificultad creciente ep2 < ep3 < ep4 por conteo/HP de enemigos
(ver resumen al ejecutar) y mezcla de roster: ep2 arañas y
sombras, ep3 cantores/cuervos/verdugos, ep4 todo el roster con
centinelas y verdugos en número. En cada nivel hay enemigos
extra solo en verdugo/corona y alguna recogida solo en novicio;
la ruta y el balance base son los de vigía (cosas con []).

Uso: python3 tools/autoria_episodios234.py
Escribe assets/levels/e{2,3,4}m{1..5}.json y e{2,3,4}secreto.json.
Validar con tools/validar_nivel.py (los tipos jefe_madre_aranas,
jefe_cantor_mayor y jefe_vharok_heraldo deben estar registrados
en TIPOS_COSA del compilador). OBJETIVOS deja la ruta prevista
de cada nivel para el jugador guionizado de
tests/reference/test_fase5_niveles.py.
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nivel_builder import construir_nivel, escribir_nivel  # noqa: E402

HP = {"enemigo_acolito": 40, "enemigo_brumol": 90,
      "enemigo_sombraulla": 70, "enemigo_arana": 60,
      "enemigo_centinela": 220, "enemigo_cantor": 80,
      "enemigo_cuervo": 35, "enemigo_verdugo": 160}
HP_JEFE = {"jefe_madre_aranas": 750, "jefe_cantor_mayor": 800,
           "jefe_vharok_heraldo": 1100}
DIFICULTADES = ("novicio", "vigia", "verdugo", "corona")
EXTRA = ["verdugo", "corona"]
SOLO_CORONA = ["corona"]
SOLO_NOVICIO = ["novicio"]

# Paletas por episodio (texturas existentes del catálogo).
PALETAS = {
    2: {"tp": "muro_oscuro", "ts": "suelo_ceniza",
        "tp_acento": "cristal_morado", "ts_acento": "marmol_agrietado",
        "luz": 145},
    3: {"tp": "cristal_morado", "ts": "marmol_agrietado",
        "tp_acento": "piedra_catedral", "ts_acento": "suelo_losa",
        "luz": 160},
    4: {"tp": "piedra_catedral", "ts": "suelo_losa",
        "tp_acento": "hierro_herrajes", "ts_acento": "marmol_agrietado",
        "luz": 140},
}
SIGILO_TAG = {"brasa": 1, "velo": 2, "ceniza": 3}

OBJETIVOS = {}


def _poli_rect(x1, y1, x2, y2, sur=(), norte=(), oeste=(), este=()):
    pts = [(x1, y1)]
    pts += [(x, y1) for x in sorted(sur)]
    pts.append((x2, y1))
    pts += [(x2, y) for y in sorted(este)]
    pts.append((x2, y2))
    pts += [(x, y2) for x in sorted(norte, reverse=True)]
    pts.append((x1, y2))
    pts += [(x1, y) for y in sorted(oeste, reverse=True)]
    return pts


def R(nombre, x1, y1, x2, y2, suelo=0.0, techo=5.0, ts="suelo_losa",
      tp="piedra_catedral", luz=160, esp="", tag=0, sur=(), norte=(),
      oeste=(), este=(), tt="techo_boveda", **extra):
    s = {"nombre": nombre,
         "poli": _poli_rect(x1, y1, x2, y2, sur, norte, oeste, este),
         "suelo": suelo, "techo": techo, "tex_suelo": ts,
         "tex_techo": tt, "luz": luz, "tex_pared": tp,
         "especial": esp, "tag": tag}
    s.update(extra)
    return s


def puerta(nombre, x1, y1, x2, y2, suelo=0.0, tag=0):
    return R(nombre, x1, y1, x2, y2, suelo=suelo, techo=suelo + 3.4,
             tp="puerta_piedra", luz=140, esp="puerta", tag=tag)


def pilar(nombre, cx, cy, techo, suelo_pilar=None, mitad=0.6):
    return R(nombre, cx - mitad, cy - mitad, cx + mitad, cy + mitad,
             suelo=(techo - 0.1) if suelo_pilar is None else suelo_pilar,
             techo=techo, ts="muro_oscuro", tp="muro_oscuro", luz=110)


def T(tipo, x, y, ang=0, dif=None):
    if dif is None:
        return (tipo, [x, y], ang)
    return (tipo, [x, y], ang, dif)


def par(a, b, **regla):
    return (frozenset((a, b)), regla)


def arista(a, b, p, q, **regla):
    return ((frozenset((a, b)), (float(p[0]), float(p[1])),
             (float(q[0]), float(q[1]))), regla)


def solida(a, p, q, **regla):
    return ((a, (float(p[0]), float(p[1])),
             (float(q[0]), float(q[1]))), regla)


def pared_secreta(a, b, p, q, tex="muro_oscuro"):
    return arista(a, b, p, q, especial="pared_secreta",
                  banderas=["secreta"], tex_media=tex)


def bloquea(a, b, p, q, tex="muro_oscuro"):
    return arista(a, b, p, q, banderas=["bloquea_paso"],
                  tex_media=tex)


# ------------------------------------------------------------------
# Esqueleto S1: cadena horizontal. Entrada -> sala A (oleada, con
# foso de daño opcional) -> cámara del sigilo al norte tras techo
# trampa -> puerta de sigilo -> arena de oleada con pilares ->
# sala de salida con atajo de teletransporte a la entrada.
# Secretos: oeste de la entrada, sur y este de la arena (el este
# puede esconder la salida_secreta).
# ------------------------------------------------------------------
def s1(clave, nombre, episodio, nivel, sigilo, cosas, foso=None,
       salida_secreta=False, secretos=("oeste", "sur", "este"),
       esp_sala="", esp_arena="luz_pulsante", luz_extra=0):
    pal = PALETAS[episodio]
    luz = pal["luz"] + luz_extra
    tag = SIGILO_TAG[sigilo]
    y_puerta = (1.5, 3.5) if foso else (3.5, 5.5)
    y_sigilo = (8.5, 10.5) if foso else (4.5, 6.5)
    sectores = [
        R("entrada", 0, 0, 10, 9, techo=5.0, ts=pal["ts_acento"],
          tp=pal["tp_acento"], luz=luz + 20, tag=9,
          este=list(y_puerta), oeste=[2, 4, 6, 7]),
        puerta("puerta_entrada", 10, y_puerta[0], 11.2, y_puerta[1]),
    ]
    if foso:
        sectores += [
            R("sala_a_sur", 11.2, 0, 24, 5, techo=5.5, ts=pal["ts"],
              tp=pal["tp"], luz=luz, esp=esp_sala,
              oeste=list(y_puerta), este=[4.5]),
            R("foso", 11.2, 5, 24, 7, suelo=-0.4, techo=5.5,
              ts="suelo_ceniza", tp=pal["tp"], luz=luz - 25,
              esp=foso, este=[5.5]),
            R("sala_a", 11.2, 7, 24, 12, techo=5.5, ts=pal["ts"],
              tp=pal["tp"], luz=luz, norte=[14, 17, 19, 22],
              este=list(y_sigilo)),
        ]
        sala_entrada = "sala_a_sur"
    else:
        sectores.append(
            R("sala_a", 11.2, 0, 24, 12, techo=6.0, ts=pal["ts"],
              tp=pal["tp"], luz=luz, esp=esp_sala,
              oeste=list(y_puerta), norte=[14, 17, 19, 22],
              este=list(y_sigilo)))
        sala_entrada = "sala_a"
    sectores += [
        pilar("pilar_sala_s", 15, 2.5, 6.0),
        pilar("pilar_sala_n", 20, 9.5, 6.0),
        R("camara_sigilo", 14, 12, 22, 17, techo=5.5,
          ts=pal["ts_acento"], tp="runas_sigilo", luz=luz + 25,
          esp="luz_pulsante", tag=7, techo_min=0.2, sur=[17, 19]),
        puerta("puerta_sigilo", 24, y_sigilo[0], 25.2, y_sigilo[1]),
        R("arena", 25.2, 0, 40, 14, techo=7.5, ts=pal["ts"],
          tp=pal["tp"], luz=luz + 5, esp=esp_arena,
          oeste=list(y_sigilo), norte=[31, 33],
          sur=[28, 31, 33, 36], este=[4, 6, 8, 10]),
        pilar("pilar_arena_so", 29, 3.5, 7.5),
        pilar("pilar_arena_se", 36.5, 3.5, 7.5),
        pilar("pilar_arena_no", 29, 10.5, 7.5),
        pilar("pilar_arena_ne", 36.5, 10.5, 7.5),
        puerta("puerta_salida", 31, 14, 33, 15.2),
        R("sala_salida", 27, 15.2, 37, 21, techo=6.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 35,
          sur=[31, 33], norte=[31, 33], oeste=[17, 19]),
        R("alcoba_tele", 25.5, 17, 27, 19, techo=6.0,
          tp="runas_sigilo", luz=luz),
    ]
    if "oeste" in secretos:
        sectores.append(R("secreto_oeste", -6, 2, 0, 7, techo=4.5,
                          ts=pal["ts"], tp="muro_oscuro", luz=120,
                          esp="secreto", este=[4, 6]))
    if "sur" in secretos:
        sectores.append(R("secreto_sur", 28, -6, 36, 0, techo=4.5,
                          ts=pal["ts"], tp="muro_oscuro", luz=120,
                          esp="secreto", norte=[31, 33]))
    if "este" in secretos:
        sectores.append(R("secreto_este", 40, 4, 46, 10, techo=5.0,
                          ts=pal["ts_acento"], tp="muro_oscuro",
                          luz=125, esp="secreto", oeste=[6, 8],
                          este=[6, 8]))
    reglas = dict([
        par("entrada", "puerta_entrada", especial="puerta_cierre"),
        par("puerta_entrada", sala_entrada,
            especial="puerta_cierre"),
        par("sala_a", "puerta_sigilo", especial="puerta_sigilo",
            tag=tag,
            tex_media_por_sector={"sala_a": "runas_sigilo"}),
        par("puerta_sigilo", "arena", especial="puerta"),
        par("arena", "puerta_salida", especial="puerta"),
        par("puerta_salida", "sala_salida", especial="puerta"),
        par("sala_salida", "alcoba_tele",
            especial="teletransporte", tag=9),
    ])
    reglas_arista = [
        arista("sala_a", "camara_sigilo", (17, 12), (19, 12),
               especial="techo_trampa", tag=7),
        bloquea("sala_a", "camara_sigilo", (14, 12), (17, 12),
                tex=pal["tp"]),
        bloquea("sala_a", "camara_sigilo", (19, 12), (22, 12),
                tex=pal["tp"]),
        solida("sala_salida", (31, 21), (33, 21), especial="salida",
               tex_media="vitral_luz"),
    ]
    if "oeste" in secretos:
        reglas_arista += [
            pared_secreta("entrada", "secreto_oeste", (0, 4), (0, 6)),
            bloquea("entrada", "secreto_oeste", (0, 2), (0, 4)),
            bloquea("entrada", "secreto_oeste", (0, 6), (0, 7)),
        ]
    if "sur" in secretos:
        reglas_arista += [
            pared_secreta("arena", "secreto_sur", (31, 0), (33, 0)),
            bloquea("arena", "secreto_sur", (28, 0), (31, 0)),
            bloquea("arena", "secreto_sur", (33, 0), (36, 0)),
        ]
    if "este" in secretos:
        reglas_arista += [
            pared_secreta("arena", "secreto_este", (40, 6), (40, 8)),
            bloquea("arena", "secreto_este", (40, 4), (40, 6)),
            bloquea("arena", "secreto_este", (40, 8), (40, 10)),
        ]
        if salida_secreta:
            reglas_arista.append(
                solida("secreto_este", (46, 6), (46, 8),
                       especial="salida_secreta",
                       tex_media="vitral_luz"))
    base = [
        T("inicio_jugador", 2, 4.5, 0),
        T("destino_teletransporte", 2, 2, 0),
        T("sigilo_" + sigilo, 20.5, 15.5),
        T("vida", 15, 15.5),
        T("antorcha", 1, 8), T("antorcha", 9, 8),
        T("antorcha", 14.8, 12.8), T("antorcha", 26, 1),
        T("antorcha", 39, 13), T("antorcha", 28, 20),
        T("antorcha", 36, 20),
    ]
    datos = construir_nivel(nombre, episodio, nivel, False, sectores,
                            base + cosas, reglas,
                            dict(reglas_arista))
    objetivos = [
        ("ir", (5, 4.5)), ("usar", (10.6, (y_puerta[0]
                                          + y_puerta[1]) / 2)),
        ("ir", (17, 3 if foso else 6)),
        ("ir_nc", (20.5, 15.5)), ("ir_nc", (18, 9.5)),
        ("ir", (21, 9.5)),
        ("usar", (24.6, (y_sigilo[0] + y_sigilo[1]) / 2)),
        ("ir", (32.5, 7)),
    ]
    if salida_secreta:
        objetivos += [("ir", (38.5, 7)), ("usar", (40, 7)),
                      ("esperar", 150), ("ir", (43, 7)),
                      ("salida", (45.6, 7))]
    else:
        objetivos += [("usar", (32, 14.6)), ("ir", (32, 18)),
                      ("salida", (32, 20.6))]
    OBJETIVOS[clave] = objetivos
    return datos


# ------------------------------------------------------------------
# Esqueleto S2: vertical. Entrada -> nave (oleada) -> capilla
# lateral con sigilo tras foso -> vestíbulo -> ascensor a galería
# (suelo 3) -> puerta de sigilo -> coro/arena alta con interruptor
# que abre la puerta remota -> ascensor 2 -> balcón (suelo 6) con
# salida; atajo de teletransporte del balcón a la capilla y
# plataforma al secreto del balcón. Secretos: oeste de la nave,
# este de la galería y balcón.
# ------------------------------------------------------------------
def s2(clave, nombre, episodio, nivel, sigilo, cosas,
       foso="dano_10", esp_nave="", luz_extra=0):
    pal = PALETAS[episodio]
    luz = pal["luz"] + luz_extra
    tag = SIGILO_TAG[sigilo]
    sectores = [
        R("entrada", 0, 0, 12, 8, techo=7.0, ts=pal["ts_acento"],
          tp=pal["tp_acento"], luz=luz + 15, norte=[5, 7]),
        puerta("puerta_nave", 5, 8, 7, 9.2),
        R("nave", 0, 9.2, 18, 20, techo=8.0, ts=pal["ts"],
          tp=pal["tp"], luz=luz, esp=esp_nave, sur=[5, 7],
          este=[11, 13], oeste=[12, 14, 16, 18], norte=[7, 9]),
        pilar("pilar_nave_o", 4.5, 15, 8.0),
        pilar("pilar_nave_e", 13.5, 15, 8.0),
        R("secreto_oeste", -8, 12, 0, 18, techo=5.0, ts=pal["ts"],
          tp="muro_oscuro", luz=120, esp="secreto", este=[14, 16]),
        puerta("puerta_capilla", 18, 11, 19.2, 13),
        R("capilla_sur", 19.2, 10, 28, 14, techo=6.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz, tag=8,
          oeste=[11, 13]),
        R("capilla_foso", 19.2, 14, 28, 16, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp=pal["tp_acento"], luz=luz - 25,
          esp=foso),
        R("capilla_norte", 19.2, 16, 28, 19, techo=6.0,
          ts=pal["ts_acento"], tp="runas_sigilo", luz=luz + 15),
        puerta("puerta_vestibulo", 7, 20, 9, 21.2),
        R("vestibulo", 0, 21.2, 18, 26, techo=9.0, ts=pal["ts"],
          tp=pal["tp"], luz=luz - 10, esp="luz_parpadeante",
          sur=[7, 9], norte=[7, 11]),
        R("ascensor1", 7, 26, 11, 30, techo=9.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=luz,
          tag=3, suelo_min=0.0, suelo_max=3.0),
        R("galeria", 0, 30, 18, 40, suelo=3.0, techo=9.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 10,
          sur=[7, 11], este=[32, 34, 36, 38], norte=[8, 10]),
        pilar("pilar_galeria_o", 4.5, 35, 9.0, suelo_pilar=8.9),
        pilar("pilar_galeria_e", 13.5, 35, 9.0, suelo_pilar=8.9),
        R("secreto_este", 18, 32, 24, 38, suelo=3.0, techo=8.0,
          ts=pal["ts"], tp="muro_oscuro", luz=125, esp="secreto",
          oeste=[34, 36]),
        puerta("puerta_sigilo", 8, 40, 10, 41.2, suelo=3.0),
        R("coro", 0, 41.2, 18, 52, suelo=3.0, techo=10.0,
          ts=pal["ts"], tp=pal["tp"], luz=luz, esp="luz_pulsante",
          sur=[8, 10], norte=[2, 4, 13, 16]),
        pilar("pilar_coro_so", 4.5, 45, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_se", 13.5, 45, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_no", 4.5, 49, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_ne", 13.5, 49, 10.0, suelo_pilar=9.9),
        puerta("puerta_remota", 13, 52, 16, 53, suelo=3.0, tag=4),
        R("ascensor2", 13, 53, 16, 56, suelo=3.0, techo=11.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=luz,
          tag=5, suelo_min=3.0, suelo_max=6.0),
        R("balcon", 9, 56, 20, 62, suelo=6.0, techo=11.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 25,
          sur=[13, 16], oeste=[57, 59], este=[57, 59],
          norte=[13, 15]),
        R("plataforma", 3, 57, 9, 59, suelo=6.0, techo=11.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=luz - 5,
          tag=6, suelo_min=5.2, suelo_max=6.0),
        R("secreto_balcon", -5, 55, 3, 62, suelo=6.0, techo=10.0,
          ts=pal["ts"], tp="muro_oscuro", luz=130, esp="secreto",
          este=[57, 59]),
        R("alcoba_tele", 20, 57, 21.5, 59, suelo=6.0, techo=11.0,
          tp="runas_sigilo", luz=luz),
    ]
    reglas = dict([
        par("entrada", "puerta_nave", especial="puerta_cierre"),
        par("puerta_nave", "nave", especial="puerta_cierre"),
        par("nave", "puerta_capilla", especial="puerta"),
        par("puerta_capilla", "capilla_sur", especial="puerta"),
        par("nave", "puerta_vestibulo", especial="puerta"),
        par("puerta_vestibulo", "vestibulo", especial="puerta"),
        par("vestibulo", "ascensor1", especial="ascensor", tag=3),
        par("ascensor1", "galeria", especial="ascensor", tag=3),
        par("galeria", "puerta_sigilo", especial="puerta_sigilo",
            tag=tag,
            tex_media_por_sector={"galeria": "runas_sigilo"}),
        par("puerta_sigilo", "coro", especial="puerta"),
        par("puerta_remota", "ascensor2", especial="ascensor",
            tag=5),
        par("ascensor2", "balcon", especial="ascensor", tag=5),
        par("balcon", "plataforma", especial="plataforma", tag=6),
        par("plataforma", "secreto_balcon",
            especial="plataforma", tag=6),
        par("balcon", "alcoba_tele", especial="teletransporte",
            tag=8),
    ])
    reglas_arista = dict([
        pared_secreta("nave", "secreto_oeste", (0, 14), (0, 16)),
        bloquea("nave", "secreto_oeste", (0, 12), (0, 14)),
        bloquea("nave", "secreto_oeste", (0, 16), (0, 18)),
        pared_secreta("galeria", "secreto_este", (18, 34), (18, 36)),
        bloquea("galeria", "secreto_este", (18, 32), (18, 34)),
        bloquea("galeria", "secreto_este", (18, 36), (18, 38)),
        solida("coro", (2, 52), (4, 52), especial="interruptor",
               tag=4, tex_media="runas_sigilo"),
        solida("balcon", (13, 62), (15, 62), especial="salida",
               tex_media="vitral_luz"),
    ])
    base = [
        T("inicio_jugador", 6, 2, 90),
        T("destino_teletransporte", 21, 12, 0),
        T("sigilo_" + sigilo, 26.5, 17.5),
        T("vida", 27, 18.3),
        T("antorcha", 1, 7), T("antorcha", 11, 7),
        T("antorcha", 1, 19), T("antorcha", 17, 19),
        T("antorcha", 1, 31), T("antorcha", 17, 31),
        T("antorcha", 1, 42), T("antorcha", 17, 42),
        T("antorcha", 10, 57), T("antorcha", 19, 61),
    ]
    datos = construir_nivel(nombre, episodio, nivel, False, sectores,
                            base + cosas, reglas, reglas_arista)
    OBJETIVOS[clave] = [
        ("ir", (6, 5)), ("usar", (6, 8.6)), ("ir", (9, 14)),
        ("usar", (18.6, 12)), ("ir", (23.5, 12)),
        ("ir_nc", (26.5, 17.5)), ("ir_nc", (23, 13)),
        ("ir", (9, 18)), ("usar", (8, 20.6)), ("ir", (9, 28)),
        ("usar", None), ("ascensor", 2.9), ("ir", (9, 35)),
        ("ir", (9, 38.5)), ("usar", (9, 40.6)), ("ir", (9, 46)),
        ("usar", (3, 51.2)), ("esperar", 120),
        ("ir", (14.5, 50.5)), ("ir", (2.5, 50.5)),
        ("ir", (14.5, 50)), ("ir", (14.5, 54.5)),
        ("usar", None), ("ascensor", 5.9), ("ir", (14, 59)),
        ("salida", (14, 61.6)),
    ]
    return datos


# ------------------------------------------------------------------
# Esqueleto S3: anillo con dos sigilos en serie. Ala oeste (sigilo
# 1 tras foso) -> arena central de oleada -> ala este (sigilo 2)
# -> cámara final con salida; atajo: interruptor de la arena abre
# la puerta remota del pasillo sur entrada<->cámara final.
# Secretos: suroeste, norte de la arena y este (puede esconder la
# salida_secreta).
# ------------------------------------------------------------------
def s3(clave, nombre, episodio, nivel, sigilo1, sigilo2, cosas,
       foso="dano_20", salida_secreta=False, luz_extra=0):
    pal = PALETAS[episodio]
    luz = pal["luz"] + luz_extra
    sectores = [
        R("entrada", 0, 0, 14, 9, techo=5.5, ts=pal["ts_acento"],
          tp=pal["tp_acento"], luz=luz + 20, norte=[5, 7],
          este=[3, 5]),
        puerta("puerta_oeste", 5, 9, 7, 10.2),
        R("ala_oeste_sur", 0, 10.2, 12, 18, techo=6.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz,
          sur=[5, 7], oeste=[12, 14, 16, 17]),
        R("secreto_so", -8, 12, 0, 17, techo=5.0, ts=pal["ts"],
          tp="muro_oscuro", luz=120, esp="secreto", este=[14, 16]),
        R("foso", 0, 18, 12, 20, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp=pal["tp_acento"], luz=luz - 20,
          esp=foso),
        R("ala_oeste_norte", 0, 20, 12, 24, techo=6.0,
          ts=pal["ts_acento"], tp="runas_sigilo", luz=luz + 15,
          este=[22]),
        puerta("puerta_sigilo1", 12, 20, 13.2, 22),
        R("arena", 13.2, 9, 29, 27, techo=8.5, ts=pal["ts"],
          tp=pal["tp"], luz=luz + 5, esp="luz_pulsante",
          oeste=[20, 22], sur=[20, 22], este=[16, 18],
          norte=[19, 22, 24, 27]),
        pilar("pilar_arena_so", 17.5, 13.5, 8.5),
        pilar("pilar_arena_se", 25, 13.5, 8.5),
        pilar("pilar_arena_no", 17.5, 22.5, 8.5),
        pilar("pilar_arena_ne", 25, 22.5, 8.5),
        R("secreto_norte", 19, 27, 27, 32, techo=5.5, ts=pal["ts"],
          tp="muro_oscuro", luz=125, esp="secreto", sur=[22, 24]),
        puerta("puerta_este", 29, 16, 30.2, 18),
        R("ala_este", 30.2, 9, 42, 25, techo=7.0, ts=pal["ts"],
          tp="madera_oscura", luz=luz - 5, esp="luz_parpadeante",
          oeste=[16, 18], sur=[34, 36], este=[14, 16, 18, 20]),
        pilar("pilar_este_s", 36, 13.5, 7.0),
        pilar("pilar_este_n", 36, 20.5, 7.0),
        R("secreto_este", 42, 14, 48, 21, techo=5.5, ts=pal["ts"],
          tp="muro_oscuro", luz=120, esp="secreto", oeste=[16, 18],
          este=[16, 18]),
        puerta("puerta_sigilo2", 34, 7.8, 36, 9),
        R("camara_final", 30.2, 0, 42, 7.8, techo=6.5,
          ts=pal["ts_acento"], tp="runas_sigilo", luz=luz + 25,
          norte=[34, 36], oeste=[2, 5.5], este=[3, 5]),
        R("pasillo_atajo", 15.2, 2, 30.2, 5.5, techo=4.0,
          tp="madera_oscura", luz=luz - 15, oeste=[3, 5]),
        puerta("puerta_atajo", 14, 3, 15.2, 5, tag=4),
    ]
    reglas = dict([
        par("entrada", "puerta_oeste", especial="puerta_cierre"),
        par("puerta_oeste", "ala_oeste_sur",
            especial="puerta_cierre"),
        par("ala_oeste_norte", "puerta_sigilo1",
            especial="puerta_sigilo", tag=SIGILO_TAG[sigilo1],
            tex_media_por_sector={
                "ala_oeste_norte": "runas_sigilo"}),
        par("puerta_sigilo1", "arena", especial="puerta"),
        par("arena", "puerta_este", especial="puerta"),
        par("puerta_este", "ala_este", especial="puerta"),
        par("ala_este", "puerta_sigilo2",
            especial="puerta_sigilo", tag=SIGILO_TAG[sigilo2],
            tex_media_por_sector={"ala_este": "runas_sigilo"}),
        par("puerta_sigilo2", "camara_final", especial="puerta"),
    ])
    reglas_arista = [
        pared_secreta("ala_oeste_sur", "secreto_so", (0, 14),
                      (0, 16)),
        bloquea("ala_oeste_sur", "secreto_so", (0, 12), (0, 14)),
        bloquea("ala_oeste_sur", "secreto_so", (0, 16), (0, 17)),
        pared_secreta("arena", "secreto_norte", (22, 27), (24, 27)),
        bloquea("arena", "secreto_norte", (19, 27), (22, 27)),
        bloquea("arena", "secreto_norte", (24, 27), (27, 27)),
        pared_secreta("ala_este", "secreto_este", (42, 16),
                      (42, 18)),
        bloquea("ala_este", "secreto_este", (42, 14), (42, 16)),
        bloquea("ala_este", "secreto_este", (42, 18), (42, 20)),
        solida("arena", (20, 9), (22, 9), especial="interruptor",
               tag=4, tex_media="runas_sigilo"),
        solida("camara_final", (42, 3), (42, 5), especial="salida",
               tex_media="vitral_luz"),
    ]
    if salida_secreta:
        reglas_arista.append(
            solida("secreto_este", (48, 16), (48, 18),
                   especial="salida_secreta",
                   tex_media="vitral_luz"))
    base = [
        T("inicio_jugador", 2, 4.5, 0),
        T("sigilo_" + sigilo1, 10.5, 23),
        T("sigilo_" + sigilo2, 32, 23.5),
        T("antorcha", 1, 8), T("antorcha", 13, 8),
        T("antorcha", 1, 20.8), T("antorcha", 14, 10),
        T("antorcha", 28, 26), T("antorcha", 31, 24),
        T("antorcha", 41, 24), T("antorcha", 31, 7),
        T("antorcha", 41, 7),
    ]
    datos = construir_nivel(nombre, episodio, nivel, False, sectores,
                            base + cosas, reglas,
                            dict(reglas_arista))
    objetivos = [
        ("ir", (6, 4.5)), ("ir", (6, 7.5)), ("usar", (6, 9.6)),
        ("ir", (6, 14)), ("ir_nc", (10.5, 23)), ("ir_nc", (6, 21)),
        ("usar", (12.6, 21)), ("ir", (21, 21)),
        ("ir", (21, 12)), ("usar", (21, 9.8)), ("esperar", 90),
        ("ir", (25, 17)), ("usar", (29.6, 17)),
        ("ir", (36, 17)),
    ]
    if salida_secreta:
        objetivos += [("ir", (40.5, 17)), ("usar", (42, 17)),
                      ("esperar", 150), ("ir", (45, 17)),
                      ("salida", (47.6, 17))]
    else:
        objetivos += [("ir", (32, 23.5)), ("ir", (36, 11)),
                      ("usar", (35, 8.4)),
                      ("ir", (36, 4)), ("salida", (41.6, 4))]
    OBJETIVOS[clave] = objetivos
    return datos


# ------------------------------------------------------------------
# Esqueleto S4: nivel secreto. Corto y duro, sin sigilo: puerta
# que cierra tras cruzar, foso de daño con plataforma en ciclo y
# cámara final de oleada con recompensa fuerte. 2 secretos
# internos. Al salir se regresa al nivel siguiente del que se
# entró (flujo de campaña, no del nivel).
# ------------------------------------------------------------------
def s4(clave, nombre, episodio, cosas, foso="dano_10",
       luz_extra=0):
    pal = PALETAS[episodio]
    luz = pal["luz"] + luz_extra
    sectores = [
        R("entrada", 0, 0, 10, 8, techo=5.5, ts=pal["ts_acento"],
          tp=pal["tp_acento"], luz=luz, esp="luz_parpadeante",
          este=[2.5, 4.5]),
        puerta("puerta_sala", 10, 2.5, 11.2, 4.5),
        R("sala_sur", 11.2, 0, 24, 5, techo=6.0, ts=pal["ts"],
          tp=pal["tp"], luz=luz, oeste=[2.5, 4.5], norte=[15, 19]),
        R("foso_oeste", 11.2, 5, 15, 7.5, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp=pal["tp"], luz=luz - 25, esp=foso),
        R("plataforma", 15, 5, 19, 7.5, techo=6.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=luz,
          tag=5, suelo_min=-0.4, suelo_max=0.4),
        R("foso_este", 19, 5, 24, 7.5, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp=pal["tp"], luz=luz - 25, esp=foso),
        R("sala_norte", 11.2, 7.5, 24, 13, techo=6.0, ts=pal["ts"],
          tp=pal["tp"], luz=luz + 10, sur=[15, 19],
          norte=[14, 16, 18, 20, 21, 23]),
        R("secreto_norte", 14, 13, 20, 17, techo=5.5, ts=pal["ts"],
          tp="muro_oscuro", luz=125, esp="secreto", sur=[16, 18]),
        puerta("puerta_camara", 21, 13, 23, 14.2),
        R("camara", 21, 14.2, 34, 25, techo=8.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 15,
          esp="luz_pulsante", sur=[23], este=[17, 19, 21, 23],
          norte=[26, 28]),
        pilar("pilar_camara_o", 24.5, 19.5, 8.0),
        pilar("pilar_camara_e", 30.5, 19.5, 8.0),
        R("secreto_este", 34, 17, 40, 23, techo=6.0, ts=pal["ts"],
          tp="muro_oscuro", luz=125, esp="secreto", oeste=[19, 21]),
    ]
    reglas = dict([
        par("entrada", "puerta_sala", especial="puerta_cierre"),
        par("puerta_sala", "sala_sur", especial="puerta_cierre"),
        par("sala_sur", "plataforma", especial="plataforma",
            tag=5),
        par("plataforma", "sala_norte", especial="plataforma",
            tag=5),
        par("sala_norte", "puerta_camara", especial="puerta"),
        par("puerta_camara", "camara", especial="puerta"),
    ])
    reglas_arista = dict([
        pared_secreta("sala_norte", "secreto_norte", (16, 13),
                      (18, 13)),
        bloquea("sala_norte", "secreto_norte", (14, 13), (16, 13)),
        bloquea("sala_norte", "secreto_norte", (18, 13), (20, 13)),
        pared_secreta("camara", "secreto_este", (34, 19), (34, 21)),
        bloquea("camara", "secreto_este", (34, 17), (34, 19)),
        bloquea("camara", "secreto_este", (34, 21), (34, 23)),
        solida("camara", (26, 25), (28, 25), especial="salida",
               tex_media="vitral_luz"),
    ])
    base = [
        T("inicio_jugador", 1.5, 4, 0),
        T("vida", 4.5, 1), T("vida", 17, 4.2),
        T("antorcha", 1, 4), T("antorcha", 12, 1),
        T("antorcha", 23, 4.2), T("antorcha", 22, 15),
        T("antorcha", 33, 15),
    ]
    datos = construir_nivel(nombre, episodio, 6, True, sectores,
                            base + cosas, reglas, reglas_arista)
    OBJETIVOS[clave] = [
        ("ir", (7, 3.5)), ("usar", (10.6, 3.5)), ("ir", (17, 2.5)),
        ("ir", (17, 10)), ("usar", (22, 13.6)),
        ("ir", (27.5, 19)), ("salida", (27, 24.6)),
    ]
    return datos


# ------------------------------------------------------------------
# Esqueleto S5: nivel de jefe. Antesala de preparación + capilla
# con sigilo y cañón guardados; puerta de sigilo a pasillo con
# teletransporte de no retorno a la arena; salida tras puerta
# remota que abre el interruptor tras el jefe. Arena, pilares y
# suministros según el jefe (huevos de la Madre, anillo de
# cristales del Cantor Mayor a 7 m, vuelo de Vharok con techo
# alto). Secretos: oeste de la antesala y este de la arena.
# ------------------------------------------------------------------
ARENAS_JEFE = {
    # clave: (arena x1,y1,x2,y2, techo, jefe_x, jefe_y, pilares,
    #         destino_x, interruptor_x, puerta_remota_x)
    "madre_aranas": ((30, 0, 52, 22), 8.5, (41, 17),
                     [(35, 6), (41, 6), (47, 6), (35, 12),
                      (47, 12)], 41, (46, 48), (39, 43)),
    "cantor_mayor": ((28, 0, 56, 26), 10.0, (42, 18),
                     [(33, 6), (42, 6), (51, 6), (32, 22),
                      (52, 22)], 42, (50, 52), (40, 44)),
    "vharok_heraldo": ((28, 0, 56, 28), 13.0, (42, 20),
                       [(34, 7), (42, 7), (50, 7), (34, 15),
                        (50, 15)], 42, (50, 52), (40, 44)),
}


def s5(clave, nombre, episodio, sigilo, jefe, cosas_antesala,
       cosas_arena, luz_extra=0):
    pal = PALETAS[episodio]
    luz = pal["luz"] + luz_extra
    (ax1, ay1, ax2, ay2), techo_arena, (jx, jy), pilares, dx, \
        inter_x, remota_x = ARENAS_JEFE[jefe]
    sec_y = (ay1 + ay2) / 2 - 3
    sectores = [
        R("antesala", 0, 0, 16, 10, techo=6.0,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 30,
          norte=[7, 9], este=[4, 6], oeste=[2, 4, 6, 8]),
        R("secreto_antesala", -7, 2, 0, 8, techo=5.0, ts=pal["ts"],
          tp="muro_oscuro", luz=125, esp="secreto", este=[4, 6]),
        puerta("puerta_capilla", 7, 10, 9, 11.2),
        R("capilla", 4, 11.2, 14, 19, techo=7.0,
          ts=pal["ts_acento"], tp="runas_sigilo", luz=luz + 20,
          sur=[7, 9]),
        puerta("puerta_sigilo", 16, 4, 17.2, 6),
        R("pasillo_tele", 17.2, 2, 24, 8, techo=4.5,
          tp="madera_oscura", luz=luz - 10,
          esp="luz_parpadeante", oeste=[4, 6], este=[3.5, 6.5]),
        R("alcoba_tele", 24, 3.5, 25.5, 6.5, techo=4.5,
          tp="runas_sigilo", luz=luz),
        R("arena", ax1, ay1, ax2, ay2, techo=techo_arena,
          ts=pal["ts"], tp=pal["tp"], luz=luz + 15,
          esp="luz_pulsante", tag=9,
          norte=[remota_x[0], remota_x[1], inter_x[0], inter_x[1]],
          este=[sec_y, sec_y + 2, sec_y + 4, sec_y + 6]),
    ]
    for i, (px, py) in enumerate(pilares):
        sectores.append(pilar("pilar_arena_%d" % i, px, py,
                              techo_arena))
    sectores += [
        R("secreto_arena", ax2, sec_y, ax2 + 6, sec_y + 6,
          techo=6.0, ts=pal["ts"], tp="muro_oscuro", luz=125,
          esp="secreto", oeste=[sec_y + 2, sec_y + 4]),
        puerta("puerta_salida_remota", remota_x[0], ay2,
               remota_x[1], ay2 + 1.2, tag=4),
        R("camara_salida", remota_x[0] - 4, ay2 + 1.2,
          remota_x[1] + 4, ay2 + 7, techo=6.5,
          ts=pal["ts_acento"], tp=pal["tp_acento"], luz=luz + 40,
          sur=list(remota_x),
          norte=[remota_x[0] + 1, remota_x[0] + 3]),
    ]
    reglas = dict([
        par("antesala", "puerta_capilla", especial="puerta"),
        par("puerta_capilla", "capilla", especial="puerta"),
        par("antesala", "puerta_sigilo",
            especial="puerta_sigilo", tag=SIGILO_TAG[sigilo],
            tex_media_por_sector={"antesala": "runas_sigilo"}),
        par("puerta_sigilo", "pasillo_tele", especial="puerta"),
        par("pasillo_tele", "alcoba_tele",
            especial="teletransporte", tag=9),
    ])
    reglas_arista = dict([
        pared_secreta("antesala", "secreto_antesala", (0, 4),
                      (0, 6)),
        bloquea("antesala", "secreto_antesala", (0, 2), (0, 4)),
        bloquea("antesala", "secreto_antesala", (0, 6), (0, 8)),
        pared_secreta("arena", "secreto_arena",
                      (ax2, sec_y + 2), (ax2, sec_y + 4)),
        bloquea("arena", "secreto_arena", (ax2, sec_y),
                (ax2, sec_y + 2)),
        bloquea("arena", "secreto_arena", (ax2, sec_y + 4),
                (ax2, sec_y + 6)),
        solida("arena", (inter_x[0], ay2), (inter_x[1], ay2),
               especial="interruptor", tag=4,
               tex_media="runas_sigilo"),
        solida("camara_salida", (remota_x[0] + 1, ay2 + 7),
               (remota_x[0] + 3, ay2 + 7), especial="salida",
               tex_media="vitral_luz"),
    ])
    base = [
        T("inicio_jugador", 2, 5, 0),
        T("sigilo_" + sigilo, 5.5, 17.5),
        T("arma_canon", 12.5, 12.5),
        T("municion_nucleos", 5.5, 12.5),
        T("armadura_placas", 9, 18.3), T("vida", 5, 18.3),
        T("municion_cartuchos", 5, 8.5),
        T("municion_virotes", 8, 8.5),
        T("municion_cristales", 11, 8.5),
        T("municion_aceite", 5, 1.5), T("vida", 8, 1.5),
        T("armadura_cuero", 11, 1.5),
        T("vida", 2, 8.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 9), T("antorcha", 15, 9),
        T("antorcha", 15, 1), T("antorcha", 4.8, 11.8),
        T("antorcha", 13.2, 11.8),
        T("enemigo_acolito", -3.5, 5, 0),
        T("municion_nucleos", -6, 7), T("vida", -6, 3),
        T("vida", 18.5, 7), T("antorcha", 18, 2.8),
        T("destino_teletransporte", dx, 2.5, 90),
        T("jefe_" + jefe, jx, jy, 270),
        T("armadura_placas", dx, 5),
        T("vida", ax1 + 1.5, 1.5), T("vida", ax2 - 1.5, 1.5),
        T("vida", ax1 + 1.5, ay2 - 1.5),
        T("vida", ax2 - 1.5, ay2 - 1.5),
        T("municion_nucleos", ax1 + 3, ay2 / 2),
        T("municion_nucleos", ax2 - 3, ay2 / 2),
        T("municion_nucleos", dx - 4, ay2 - 1.5),
        T("municion_nucleos", dx + 4, ay2 - 1.5),
        T("municion_cristales", ax1 + 1.5, 7),
        T("municion_cristales", ax2 - 1.5, 7),
        T("municion_cartuchos", ax1 + 1.5, ay2 - 7),
        T("municion_cartuchos", ax2 - 1.5, ay2 - 7),
        T("municion_virotes", dx - 4, 1.5),
        T("municion_virotes", dx + 4, 1.5),
        T("municion_aceite", dx + 2.5, 10.5),
        T("antorcha", ax1 + 1, ay2 - 1),
        T("antorcha", ax2 - 1, ay2 - 1),
        T("antorcha", ax1 + 1, 1), T("antorcha", ax2 - 1, 1),
        T("municion_nucleos", ax2 + 5, sec_y + 5),
        T("vida", ax2 + 5, sec_y + 1),
        T("vida", remota_x[0] - 2.5, ay2 + 5.5),
        T("antorcha", remota_x[1] + 3, ay2 + 6),
    ]
    datos = construir_nivel(nombre, episodio, 5, False, sectores,
                            base + cosas_antesala + cosas_arena,
                            reglas, reglas_arista)
    OBJETIVOS[clave] = [
        ("ir", (8, 5)), ("ir", (11, 8.5)), ("usar", (8, 10.6)),
        ("ir", (9, 15)), ("ir", (5.5, 17.5)), ("ir", (12.5, 12.5)),
        ("ir", (8, 5)), ("usar", (16.6, 5)), ("ir", (20, 5)),
        ("ir", (24.7, 5)), ("jefe", (dx, 10)),
        ("usar", ((inter_x[0] + inter_x[1]) / 2, ay2 - 0.4)),
        ("esperar", 150),
        ("ir_nc", ((remota_x[0] + remota_x[1]) / 2, ay2 + 3)),
        ("salida", (remota_x[0] + 2, ay2 + 6.6)),
    ]
    return datos


# ==================================================================
# EPISODIO 2 — Las Galerías del Velo (Madre de Arañas)
# Muro oscuro y ceniza, luz baja, fosos de ceniza caliente y
# techos trampa. Roster de arañas/sombras con brumoles y el
# primer verdugo tardío; cantor y cuervo de apoyo.
# ==================================================================
def e2m1():
    cosas = [
        T("enemigo_arana", 8, 7, 180), T("enemigo_acolito", 8, 2, 180),
        T("municion_cartuchos", 2, 7.5), T("vida", 5, 1.5),
        T("vida", 5, 7.5, dif=SOLO_NOVICIO),
        # sala A: telarañas
        T("enemigo_arana", 14, 10, 270), T("enemigo_arana", 22, 3, 180),
        T("enemigo_brumol", 18, 6, 270),
        T("enemigo_sombraulla", 22, 10.5, 270),
        T("enemigo_arana", 12.5, 6, 0, dif=EXTRA),
        T("arma_incensario", 17.5, 9), T("municion_aceite", 19, 9),
        T("municion_cartuchos", 12.5, 1.5), T("vida", 23, 11),
        T("antorcha", 12, 11), T("antorcha", 23, 1),
        # cámara del sigilo de velo
        T("enemigo_arana", 16, 16, 270),
        T("enemigo_arana", 21, 13.5, 180, dif=EXTRA),
        # arena
        T("enemigo_brumol", 28, 12, 270),
        T("enemigo_sombraulla", 38, 12, 270),
        T("enemigo_arana", 32.5, 12.5, 270),
        T("enemigo_arana", 38, 2, 180),
        T("enemigo_acolito", 27, 7, 0),
        T("enemigo_cantor", 38, 7, 180, dif=EXTRA),
        T("enemigo_sombraulla", 32.5, 2, 90, dif=EXTRA),
        T("enemigo_arana", 27, 12, 0, dif=SOLO_CORONA),
        T("municion_aceite", 26, 13), T("municion_virotes", 39, 13),
        T("vida", 32.5, 8.5), T("armadura_cuero", 26, 1),
        T("armadura_placas", 32.5, 1),
        # secretos
        T("enemigo_arana", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("municion_aceite", -5, 3),
        T("enemigo_sombraulla", 32, -3, 90),
        T("municion_virotes", 29, -5), T("municion_cristales", 35, -5),
        T("enemigo_arana", 43, 7, 180),
        T("vida", 45, 9), T("municion_cartuchos", 45, 5),
        # salida
        T("enemigo_acolito", 29, 19.5, 270),
        T("enemigo_acolito", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e2m1", "E2M1 Las Galerías del Velo", 2, 1, "velo",
              cosas, esp_sala="luz_parpadeante")


def e2m2():
    # salida secreta en la cámara este de la arena
    cosas = [
        T("enemigo_sombraulla", 8, 6, 180),
        T("enemigo_arana", 8, 2, 180),
        T("municion_cartuchos", 2, 7.5), T("armadura_cuero", 2, 1.5),
        # sala A con foso dano_5
        T("enemigo_brumol", 20, 2.5, 180),
        T("enemigo_arana", 16, 6, 270), T("enemigo_arana", 21, 6, 270),
        T("enemigo_arana", 14, 10.5, 270),
        T("enemigo_sombraulla", 21, 9, 270),
        T("enemigo_acolito", 23, 11, 270, dif=EXTRA),
        T("arma_ballesta", 17.5, 9), T("municion_virotes", 19, 9),
        T("municion_cartuchos", 12.5, 1.5), T("vida", 12.5, 11),
        T("antorcha", 12, 8), T("antorcha", 23, 8),
        T("enemigo_arana", 16, 16, 270),
        T("enemigo_cantor", 21, 16, 270, dif=EXTRA),
        # arena
        T("enemigo_cuervo", 28, 12, 270),
        T("enemigo_cuervo", 38, 12, 270),
        T("enemigo_brumol", 32.5, 11, 270),
        T("enemigo_arana", 38, 2, 180),
        T("enemigo_arana", 27, 2, 0),
        T("enemigo_cantor", 32.5, 13, 270, dif=EXTRA),
        T("enemigo_sombraulla", 36, 7, 180, dif=EXTRA),
        T("municion_aceite", 26, 13), T("municion_cristales", 39, 13),
        T("vida", 32.5, 8.5), T("municion_cartuchos", 26, 1),
        T("armadura_placas", 39, 1), T("vida", 27, 12.5),
        # secretos; el este esconde la salida secreta
        T("enemigo_arana", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("vida", -5, 3),
        T("enemigo_sombraulla", 32, -3, 90),
        T("municion_nucleos", 29, -5), T("vida", 35, -5),
        T("enemigo_verdugo", 44, 7, 180),
        T("arma_cetro", 45, 9), T("municion_cristales", 45, 5),
        T("vida", 41, 9),
        T("enemigo_acolito", 29, 19.5, 270),
        T("enemigo_acolito", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e2m2", "E2M2 El Foso de las Telas", 2, 2, "brasa",
              cosas, foso="dano_5", salida_secreta=True,
              esp_sala="luz_parpadeante")


def e2secreto():
    cosas = [
        T("enemigo_arana", 8, 6, 180), T("enemigo_acolito", 8, 2, 180),
        T("armadura_cuero", 1.5, 7), T("municion_cartuchos", 1.5, 1),
        T("vida", 4.5, 7, dif=SOLO_NOVICIO),
        T("enemigo_brumol", 14, 2.5, 0),
        T("enemigo_sombraulla", 21, 3.5, 180),
        T("enemigo_sombraulla", 17, 1.5, 90, dif=EXTRA),
        T("municion_cartuchos", 12, 4), T("municion_aceite", 23, 1),
        T("enemigo_arana", 13, 6.2, 90), T("enemigo_arana", 22, 6.2, 270),
        T("enemigo_arana", 13, 11.5, 270),
        T("enemigo_cantor", 17, 9, 270, dif=EXTRA),
        T("enemigo_acolito", 22, 12, 270),
        T("municion_cristales", 12, 12), T("vida", 23, 12),
        T("enemigo_arana", 17, 15.5, 270),
        T("armadura_placas", 15, 16), T("vida", 19, 16),
        T("municion_aceite", 19, 14),
        # cámara: el centinela guarda el cañón
        T("enemigo_centinela", 24, 22, 270),
        T("enemigo_brumol", 23, 16, 90), T("enemigo_brumol", 32, 16, 90),
        T("enemigo_sombraulla", 32, 23, 270),
        T("enemigo_arana", 27.5, 18, 270),
        T("enemigo_acolito", 22.5, 23.5, 270, dif=EXTRA),
        T("arma_canon", 31, 23.5),
        T("municion_nucleos", 22, 15.2), T("municion_nucleos", 33, 15.2),
        T("municion_nucleos", 33, 24), T("armadura_placas", 22, 24),
        T("vida", 27.5, 15.2), T("vida", 27.5, 24),
        T("enemigo_sombraulla", 37, 20, 180),
        T("municion_nucleos", 39, 22), T("vida", 39, 18),
        T("municion_aceite", 35, 22),
    ]
    return s4("e2secreto", "E2 Secreto La Cámara de Huevos", 2,
              cosas, foso="dano_10")


def e2m3():
    cosas = [
        T("enemigo_acolito", 6, 6.5, 270),
        T("enemigo_cuervo", 9.5, 2, 180),
        T("municion_cartuchos", 2, 6.5), T("vida", 10, 6.5),
        T("vida", 2, 1.5, dif=SOLO_NOVICIO),
        # nave: cantor tras acólitos, arañas en los pilares
        T("enemigo_cantor", 15, 18.5, 270),
        T("enemigo_acolito", 3, 18, 270),
        T("enemigo_acolito", 15, 11, 180),
        T("enemigo_arana", 3, 12, 0),
        T("enemigo_brumol", 9, 12.5, 270),
        T("vida", 9, 19.3), T("armadura_placas", 16.5, 19.3),
        T("enemigo_cuervo", 3, 12, 0, dif=EXTRA),
        T("arma_cetro", 9, 14), T("municion_cristales", 10.5, 14),
        T("municion_cartuchos", 2, 10.5), T("vida", 16.5, 10.5),
        T("enemigo_sombraulla", -4, 15, 0),
        T("municion_aceite", -6.5, 17), T("vida", -1.5, 17),
        T("municion_nucleos", -6.5, 13),
        # capilla: sigilo de ceniza tras el foso
        T("enemigo_acolito", 21, 11, 0),
        T("enemigo_arana", 23, 15, 270),
        T("enemigo_cuervo", 22, 17.5, 270),
        T("enemigo_cantor", 26, 12, 180, dif=EXTRA),
        T("municion_aceite", 27, 10.8),
        T("municion_cristales", 20.5, 18.3),
        # vestíbulo y galería
        T("enemigo_brumol", 3, 24, 0), T("enemigo_acolito", 15, 24, 180),
        T("municion_cartuchos", 1.5, 22.5), T("vida", 16.5, 22.5),
        T("enemigo_cuervo", 3, 38, 270),
        T("enemigo_cuervo", 15, 38, 270),
        T("enemigo_arana", 9, 36, 270),
        T("enemigo_cantor", 16, 31.5, 180),
        T("enemigo_acolito", 2, 31.5, 0),
        T("armadura_cuero", 9, 38.5), T("municion_virotes", 2, 39),
        T("vida", 16, 39),
        T("enemigo_cuervo", 21, 35, 180),
        T("armadura_placas", 23, 37), T("vida", 23, 33),
        # coro alto tras la puerta de ceniza
        T("enemigo_cantor", 3, 50, 270),
        T("enemigo_cantor", 15, 50, 270),
        T("enemigo_arana", 9, 48, 270),
        T("enemigo_arana", 15, 44, 180),
        T("enemigo_brumol", 9, 44, 270),
        T("enemigo_sombraulla", 3, 44, 0),
        T("enemigo_cuervo", 6, 47, 270, dif=SOLO_CORONA),
        T("municion_aceite", 1.5, 42.5),
        T("municion_cristales", 16.5, 42.5),
        T("municion_cartuchos", 9, 50.5),
        T("vida", 1.5, 50.5), T("vida", 16.5, 50.5),
        # balcón y secreto
        T("enemigo_centinela", 14.5, 59.5, 270),
        T("vida", 10, 61), T("armadura_cuero", 11.5, 61),
        T("municion_virotes", 19, 61),
        T("enemigo_arana", -1, 58.5, 0),
        T("municion_nucleos", -4, 61), T("municion_nucleos", -4, 56.5),
        T("vida", 1, 61),
    ]
    return s2("e2m3", "E2M3 La Torre de las Telas", 2, 3, "ceniza",
              cosas, foso="dano_10")


def e2m4():
    cosas = [
        T("enemigo_acolito", 11, 7, 180),
        T("enemigo_acolito", 12, 2, 180),
        T("enemigo_cuervo", 7, 4.5, 180),
        T("armadura_cuero", 2, 7.5), T("municion_cartuchos", 2, 1.5),
        T("vida", 12, 7.5), T("vida", 5, 1.5, dif=SOLO_NOVICIO),
        # ala oeste: incensario y sigilo de brasa tras el foso
        T("enemigo_brumol", 3, 16, 270),
        T("enemigo_arana", 9, 12, 180),
        T("enemigo_cantor", 10.5, 17, 270),
        T("arma_incensario", 6, 11.5), T("municion_aceite", 7.5, 11.5),
        T("municion_aceite", 1.5, 11),
        T("enemigo_arana", 6, 19, 270),
        T("enemigo_arana", 3, 22.5, 270),
        T("enemigo_arana", 9, 21, 180),
        T("enemigo_acolito", 6, 23, 270),
        T("vida", 1.5, 23), T("vida", 6, 23),
        T("armadura_cuero", 8, 23),
        T("enemigo_sombraulla", -4, 14.5, 0),
        T("armadura_placas", -6.5, 16), T("vida", -6.5, 13),
        # arena central
        T("enemigo_verdugo", 27, 23, 270),
        T("enemigo_brumol", 17, 25, 270),
        T("enemigo_brumol", 26, 12, 180),
        T("enemigo_cantor", 21, 25.5, 270),
        T("enemigo_arana", 15, 15, 0),
        T("enemigo_cuervo", 27, 25, 270, dif=EXTRA),
        T("enemigo_acolito", 15, 21, 0),
        T("municion_cristales", 14.5, 10.5),
        T("municion_cartuchos", 27.5, 10.5), T("vida", 21, 10.5),
        T("municion_aceite", 14.5, 25.5),
        T("enemigo_cuervo", 23, 29.5, 270),
        T("municion_nucleos", 20.5, 31), T("vida", 25.5, 31),
        # ala este: sigilo de velo
        T("enemigo_sombraulla", 40, 23, 270),
        T("enemigo_cuervo", 40, 11, 180),
        T("enemigo_acolito", 32, 23, 270),
        T("enemigo_verdugo", 36, 17, 270),
        T("enemigo_arana", 33, 11, 90, dif=EXTRA),
        T("armadura_placas", 40.5, 10), T("municion_virotes", 32, 10),
        T("vida", 36, 10),
        T("enemigo_arana", 45, 17.5, 180),
        T("municion_aceite", 47, 20), T("municion_cristales", 47, 15),
        T("vida", 43, 20),
        # atajo y cámara final
        T("enemigo_sombraulla", 22, 3.8, 180),
        T("municion_cartuchos", 18, 3),
        T("enemigo_acolito", 32, 2, 0),
        T("enemigo_arana", 33, 5, 0, dif=EXTRA),
        T("arma_canon", 40, 2), T("municion_nucleos", 40.5, 6.8),
        T("municion_nucleos", 31.5, 6.8), T("vida", 36, 1.5),
    ]
    return s3("e2m4", "E2M4 El Claustro de la Madre", 2, 4, "brasa",
              "velo", cosas, foso="dano_10")


def e2m5():
    antesala = [
        T("enemigo_acolito", 13, 2, 180),
        T("enemigo_arana", 13, 8, 180),
        T("enemigo_sombraulla", 8, 5, 180, dif=EXTRA),
        T("enemigo_verdugo", 9, 16.5, 270),
        T("enemigo_cantor", 12.5, 18, 270),
        T("enemigo_acolito", 20, 5, 180),
    ]
    arena = [
        T("enemigo_arana", 33, 20, 270),
        T("enemigo_arana", 49, 20, 270),
        T("enemigo_acolito", 33, 10, 0),
        T("enemigo_acolito", 49, 10, 180),
        T("enemigo_cuervo", 36, 15, 270, dif=EXTRA),
        T("enemigo_cuervo", 46, 15, 270, dif=EXTRA),
        T("enemigo_sombraulla", 57, 10, 180),
    ]
    return s5("e2m5", "E2M5 La Madre de Arañas del Velo", 2,
              "ceniza", "madre_aranas", antesala, arena)


# ==================================================================
# EPISODIO 3 — El Coro Ahogado (Cantor Mayor)
# Cristal morado y mármol, luz pulsante, fosos dano_10. Cantores
# que resucitan, cuervos y verdugos como presión constante.
# ==================================================================
def e3m1():
    cosas = [
        T("enemigo_acolito", 11, 7, 180),
        T("enemigo_cuervo", 12, 2, 180),
        T("enemigo_cantor", 7, 7.5, 270, dif=EXTRA),
        T("armadura_cuero", 2, 7.5), T("municion_virotes", 2, 1.5),
        T("vida", 12, 7.5),
        T("enemigo_brumol", 3, 16, 270),
        T("enemigo_sombraulla", 9, 12, 180),
        T("enemigo_cantor", 10.5, 17, 270),
        T("arma_ballesta", 6, 11.5), T("municion_virotes", 7.5, 11.5),
        T("municion_cristales", 1.5, 11),
        T("enemigo_arana", 6, 19, 270),
        T("enemigo_cuervo", 3, 22.5, 270),
        T("enemigo_acolito", 9, 21, 180),
        T("enemigo_acolito", 6, 23, 270),
        T("vida", 1.5, 23), T("vida", 6, 23),
        T("armadura_cuero", 8, 23),
        T("enemigo_sombraulla", -4, 14.5, 0),
        T("armadura_placas", -6.5, 16), T("vida", -6.5, 13),
        # arena: dos cantores tras la oleada
        T("enemigo_verdugo", 27, 23, 270),
        T("enemigo_brumol", 17, 25, 270),
        T("enemigo_brumol", 26, 12, 180),
        T("enemigo_cantor", 18, 25.5, 270),
        T("enemigo_cantor", 25, 25.5, 270, dif=EXTRA),
        T("vida", 14.5, 18), T("armadura_placas", 27.5, 18),
        T("enemigo_cuervo", 15, 15, 0),
        T("enemigo_cuervo", 27, 15, 180, dif=EXTRA),
        T("enemigo_acolito", 15, 21, 0),
        T("municion_cristales", 14.5, 10.5),
        T("municion_cartuchos", 27.5, 10.5), T("vida", 21, 10.5),
        T("municion_virotes", 14.5, 25.5),
        T("enemigo_cuervo", 23, 29.5, 270),
        T("municion_nucleos", 20.5, 31), T("vida", 25.5, 31),
        # ala este
        T("enemigo_cantor", 40, 23, 270),
        T("enemigo_cuervo", 40, 11, 180),
        T("enemigo_acolito", 32, 23, 270),
        T("enemigo_verdugo", 36, 17, 270),
        T("enemigo_sombraulla", 33, 11, 90, dif=EXTRA),
        T("armadura_placas", 40.5, 10), T("municion_virotes", 32, 10),
        T("vida", 36, 10),
        T("enemigo_arana", 45, 17.5, 180),
        T("municion_aceite", 47, 20), T("municion_cristales", 47, 15),
        T("vida", 43, 20),
        T("enemigo_sombraulla", 22, 3.8, 180),
        T("municion_cartuchos", 18, 3),
        T("enemigo_acolito", 32, 2, 0),
        T("enemigo_verdugo", 38, 5, 180, dif=EXTRA),
        T("arma_cetro", 40, 2), T("municion_cristales", 40.5, 6.8),
        T("municion_nucleos", 31.5, 6.8), T("vida", 36, 1.5),
    ]
    return s3("e3m1", "E3M1 El Coro Ahogado", 3, 1, "velo",
              "ceniza", cosas, foso="dano_10")


def e3m2():
    cosas = [
        T("enemigo_cuervo", 8, 7, 180),
        T("enemigo_acolito", 8, 2, 180),
        T("municion_virotes", 2, 7.5), T("vida", 5, 1.5),
        T("enemigo_cantor", 22, 10.5, 270),
        T("enemigo_acolito", 14, 10, 270),
        T("enemigo_acolito", 22, 3, 180),
        T("enemigo_brumol", 17, 6, 270),
        T("enemigo_cuervo", 13, 3, 0, dif=EXTRA),
        T("arma_cetro", 17.5, 9), T("municion_cristales", 19, 9),
        T("municion_cartuchos", 12.5, 1.5), T("vida", 23, 11),
        T("antorcha", 12, 11), T("antorcha", 23, 1),
        T("enemigo_cantor", 16, 16, 270),
        T("enemigo_cuervo", 21, 14, 180, dif=EXTRA),
        # arena de cuervos y cantores
        T("enemigo_cuervo", 28, 12, 270),
        T("enemigo_cuervo", 38, 12, 270),
        T("enemigo_cuervo", 32.5, 12.5, 270),
        T("enemigo_brumol", 32.5, 9, 270),
        T("enemigo_cantor", 38, 2, 180),
        T("enemigo_cantor", 27, 2, 0),
        T("enemigo_verdugo", 36, 7, 180, dif=EXTRA),
        T("municion_virotes", 26, 13), T("municion_cristales", 39, 13),
        T("vida", 32.5, 8.5), T("armadura_cuero", 26, 1),
        T("enemigo_sombraulla", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("municion_virotes", -5, 3),
        T("enemigo_brumol", 32, -3, 90),
        T("municion_nucleos", 29, -5), T("vida", 35, -5),
        # cámara este con la salida secreta
        T("enemigo_centinela", 44, 7, 180),
        T("arma_canon", 45, 9), T("municion_nucleos", 45, 5),
        T("vida", 41, 9),
        T("enemigo_acolito", 29, 19.5, 270),
        T("enemigo_cantor", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e3m2", "E3M2 La Nave de los Cuervos", 3, 2, "brasa",
              cosas, salida_secreta=True, esp_sala="luz_pulsante")


def e3secreto():
    cosas = [
        T("enemigo_cuervo", 8, 6, 180),
        T("enemigo_acolito", 8, 2, 180),
        T("armadura_placas", 5, 4.3), T("municion_virotes", 1.5, 1),
        T("enemigo_brumol", 14, 2.5, 0),
        T("enemigo_cantor", 21, 3.5, 180, dif=EXTRA),
        T("enemigo_sombraulla", 17, 1.5, 90, dif=EXTRA),
        T("municion_cartuchos", 12, 4), T("municion_cristales", 23, 1),
        T("enemigo_arana", 13, 6.2, 90, dif=EXTRA),
        T("enemigo_cuervo", 22, 6.2, 270),
        T("enemigo_cantor", 13, 11.5, 270),
        T("enemigo_acolito", 17, 9, 270),
        T("enemigo_verdugo", 22, 12, 270),
        T("municion_cristales", 12, 12), T("vida", 23, 12),
        T("enemigo_cuervo", 17, 15.5, 270),
        T("armadura_placas", 15, 16), T("vida", 19, 16),
        T("municion_nucleos", 19, 14),
        T("enemigo_centinela", 24, 22, 270),
        T("enemigo_cantor", 32, 22, 270),
        T("enemigo_brumol", 23, 16, 90),
        T("enemigo_brumol", 32, 16, 90),
        T("enemigo_cuervo", 27.5, 18, 270),
        T("enemigo_acolito", 22.5, 23.5, 270, dif=EXTRA),
        T("arma_canon", 31, 23.5),
        T("municion_nucleos", 22, 15.2),
        T("municion_nucleos", 33, 15.2),
        T("municion_nucleos", 33, 24), T("armadura_placas", 22, 24),
        T("vida", 27.5, 15.2), T("vida", 27.5, 24),
        T("enemigo_verdugo", 37, 20, 180),
        T("municion_nucleos", 39, 22), T("vida", 39, 18),
        T("municion_cristales", 35, 22),
    ]
    return s4("e3secreto", "E3 Secreto La Cripta del Cantor", 3,
              cosas, foso="dano_10")


def e3m3():
    cosas = [
        T("enemigo_cuervo", 8, 6, 180),
        T("enemigo_acolito", 8, 2, 180),
        T("municion_cartuchos", 2, 7.5), T("armadura_cuero", 2, 1.5),
        T("enemigo_brumol", 20, 2.5, 180),
        T("enemigo_cantor", 22, 10.5, 270),
        T("enemigo_arana", 16, 6, 270),
        T("enemigo_arana", 21, 6, 270),
        T("enemigo_acolito", 14, 10.5, 270),
        T("enemigo_sombraulla", 18, 9, 270, dif=EXTRA),
        T("arma_incensario", 17.5, 9), T("municion_aceite", 19, 9),
        T("municion_virotes", 12.5, 1.5), T("vida", 12.5, 11),
        T("antorcha", 12, 8), T("antorcha", 23, 8),
        T("enemigo_verdugo", 18, 15, 270),
        T("enemigo_cantor", 21, 16, 270, dif=EXTRA),
        # arena
        T("enemigo_verdugo", 32.5, 11.5, 270),
        T("enemigo_cantor", 28, 12.5, 270),
        T("enemigo_cantor", 38, 12.5, 270, dif=EXTRA),
        T("enemigo_cuervo", 38, 2, 180),
        T("enemigo_brumol", 27, 2, 0),
        T("enemigo_sombraulla", 32.5, 3, 90),
        T("enemigo_cuervo", 36, 7, 180, dif=EXTRA),
        T("municion_cristales", 26, 13), T("municion_virotes", 39, 13),
        T("vida", 32.5, 8.5), T("armadura_placas", 39, 1), T("municion_cartuchos", 26, 1),
        T("enemigo_cantor", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("vida", -5, 3),
        T("enemigo_verdugo", 32, -3, 90),
        T("municion_nucleos", 29, -5), T("vida", 35, -5),
        T("enemigo_cuervo", 43, 7, 180),
        T("vida", 45, 9), T("municion_cristales", 45, 5),
        T("enemigo_cantor", 29, 19.5, 270),
        T("enemigo_acolito", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e3m3", "E3M3 El Foso del Coro", 3, 3, "ceniza",
              cosas, foso="dano_10", esp_sala="luz_parpadeante")


def e3m4():
    cosas = [
        T("enemigo_acolito", 6, 6.5, 270),
        T("enemigo_cuervo", 9.5, 2, 180),
        T("enemigo_cuervo", 2.5, 2, 0, dif=EXTRA),
        T("municion_virotes", 2, 6.5), T("vida", 10, 6.5),
        T("enemigo_cantor", 15, 18.5, 270),
        T("enemigo_cantor", 3, 18, 270, dif=EXTRA),
        T("enemigo_acolito", 15, 11, 180),
        T("enemigo_verdugo", 9, 16, 270),
        T("enemigo_brumol", 9, 12, 270),
        T("arma_cetro", 9, 14), T("municion_cristales", 10.5, 14),
        T("municion_cartuchos", 2, 10.5), T("vida", 16.5, 10.5),
        T("enemigo_sombraulla", -4, 15, 0),
        T("municion_nucleos", -6.5, 17), T("vida", -1.5, 17),
        T("armadura_placas", -6.5, 13),
        T("enemigo_acolito", 21, 11, 0),
        T("enemigo_arana", 23, 15, 270),
        T("enemigo_cantor", 26, 17.5, 270, dif=EXTRA),
        T("municion_cristales", 27, 10.8),
        T("municion_virotes", 20.5, 18.3),
        T("enemigo_brumol", 3, 24, 0),
        T("enemigo_cantor", 15, 24, 180, dif=EXTRA),
        T("municion_cartuchos", 1.5, 22.5), T("vida", 16.5, 22.5),
        T("enemigo_cuervo", 3, 38, 270),
        T("enemigo_cuervo", 15, 38, 270),
        T("enemigo_cuervo", 9, 36, 270),
        T("enemigo_cantor", 16, 31.5, 180),
        T("enemigo_verdugo", 2, 33, 0),
        T("armadura_cuero", 9, 38.5), T("municion_virotes", 2, 39),
        T("vida", 16, 39),
        T("enemigo_cantor", 21, 35, 180),
        T("armadura_placas", 23, 37), T("vida", 23, 33),
        # coro alto
        T("enemigo_cantor", 3, 50, 270),
        T("enemigo_cantor", 15, 50, 270),
        T("enemigo_verdugo", 9, 47, 270),
        T("enemigo_cuervo", 15, 44, 180),
        T("enemigo_brumol", 9, 44, 270),
        T("enemigo_sombraulla", 3, 44, 0),
        T("enemigo_cuervo", 6, 47, 270, dif=SOLO_CORONA),
        T("municion_cristales", 1.5, 42.5),
        T("municion_virotes", 16.5, 42.5),
        T("municion_cartuchos", 9, 50.5),
        T("vida", 1.5, 50.5), T("vida", 16.5, 50.5),
        T("enemigo_centinela", 14.5, 59.5, 270),
        T("enemigo_cantor", 19, 57, 180, dif=EXTRA),
        T("vida", 10, 61), T("armadura_cuero", 11.5, 61),
        T("municion_virotes", 19, 61),
        T("enemigo_cuervo", -1, 58.5, 0),
        T("municion_nucleos", -4, 61), T("municion_nucleos", -4, 56.5),
        T("vida", 1, 61),
    ]
    return s2("e3m4", "E3M4 La Torre Ahogada", 3, 4, "velo",
              cosas, foso="dano_10", esp_nave="luz_pulsante")


def e3m5():
    antesala = [
        T("enemigo_cantor", 13, 2, 180),
        T("enemigo_acolito", 13, 8, 180),
        T("enemigo_cuervo", 8, 5, 180, dif=EXTRA),
        T("enemigo_verdugo", 9, 16.5, 270),
        T("enemigo_cantor", 12.5, 18, 270, dif=EXTRA),
        T("enemigo_acolito", 20, 5, 180),
    ]
    # caídos resucitables de la arena: el Cantor Mayor los levanta
    arena = [
        T("enemigo_brumol", 34, 21, 270),
        T("enemigo_brumol", 50, 21, 270, dif=EXTRA),
        T("enemigo_verdugo", 42, 12, 270, dif=EXTRA),
        T("enemigo_acolito", 31, 14, 0),
        T("enemigo_acolito", 53, 14, 180),
        T("enemigo_cuervo", 36, 10, 270, dif=EXTRA),
        T("enemigo_cuervo", 48, 10, 270, dif=EXTRA),
        T("enemigo_sombraulla", 59, 13, 180, dif=EXTRA),
        T("vida", 31.5, 13), T("vida", 52.5, 13),
        T("armadura_placas", 42, 8), T("vida", 42, 13),
    ]
    return s5("e3m5", "E3M5 El Cantor Mayor del Velo", 3, "brasa",
              "cantor_mayor", antesala, arena)


# ==================================================================
# EPISODIO 4 — La Corona Interior (Vharok menor)
# Piedra de catedral e hierro, luz dura, fosos dano_20. Todo el
# roster en número: centinelas y verdugos como élite corriente.
# ==================================================================
def e4m1():
    cosas = [
        T("enemigo_verdugo", 9.5, 6, 180),
        T("enemigo_acolito", 6, 6.5, 270, dif=EXTRA),
        T("municion_cartuchos", 2, 6.5), T("vida", 10, 6.5),
        T("armadura_cuero", 2, 1.5),
        T("enemigo_cantor", 15, 18.5, 270, dif=EXTRA),
        T("enemigo_verdugo", 9, 16, 270),
        T("enemigo_brumol", 3, 17, 270),
        T("enemigo_brumol", 15, 11, 180),
        T("enemigo_sombraulla", 9, 12, 270),
        T("arma_canon", 9, 14), T("municion_nucleos", 10.5, 14),
        T("municion_cartuchos", 2, 10.5), T("vida", 16.5, 10.5),
        T("enemigo_verdugo", -4, 15, 0),
        T("municion_nucleos", -6.5, 17), T("vida", -1.5, 17),
        T("armadura_placas", -6.5, 13),
        T("enemigo_acolito", 21, 11, 0),
        T("enemigo_arana", 23, 15, 270),
        T("enemigo_cuervo", 22, 17.5, 270),
        T("enemigo_cantor", 26, 12, 180, dif=EXTRA),
        T("municion_nucleos", 27, 10.8),
        T("municion_cristales", 20.5, 18.3),
        T("enemigo_brumol", 3, 24, 0),
        T("enemigo_verdugo", 15, 24, 180),
        T("municion_cartuchos", 1.5, 22.5), T("vida", 16.5, 22.5),
        T("enemigo_cuervo", 3, 38, 270),
        T("enemigo_cuervo", 15, 38, 270),
        T("enemigo_cantor", 16, 31.5, 180),
        T("enemigo_verdugo", 2, 33, 0),
        T("enemigo_brumol", 9, 36, 270, dif=EXTRA),
        T("armadura_placas", 9, 38.5), T("municion_virotes", 2, 39),
        T("vida", 16, 39),
        T("enemigo_centinela", 21, 35, 180),
        T("armadura_placas", 23, 37), T("vida", 23, 33),
        T("enemigo_cantor", 3, 50, 270),
        T("enemigo_cantor", 15, 50, 270),
        T("enemigo_verdugo", 9, 47, 270),
        T("enemigo_centinela", 15, 44, 180),
        T("enemigo_brumol", 9, 44, 270),
        T("enemigo_sombraulla", 3, 44, 0),
        T("enemigo_cuervo", 6, 47, 270, dif=SOLO_CORONA),
        T("municion_nucleos", 1.5, 42.5),
        T("municion_cristales", 16.5, 42.5),
        T("municion_cartuchos", 9, 50.5),
        T("vida", 1.5, 50.5), T("vida", 16.5, 50.5),
        T("enemigo_centinela", 14.5, 59.5, 270),
        T("vida", 10, 61), T("armadura_cuero", 11.5, 61),
        T("municion_nucleos", 19, 61),
        T("enemigo_verdugo", -1, 58.5, 0),
        T("municion_nucleos", -4, 61), T("municion_nucleos", -4, 56.5),
        T("vida", 1, 61),
    ]
    return s2("e4m1", "E4M1 La Corona Interior", 4, 1, "ceniza",
              cosas, foso="dano_20", luz_extra=-10)


def e4m2():
    cosas = [
        T("enemigo_verdugo", 11, 7, 180),
        T("enemigo_acolito", 12, 2, 180),
        T("enemigo_cuervo", 7, 4.5, 180, dif=EXTRA),
        T("armadura_cuero", 2, 7.5), T("municion_nucleos", 2, 1.5),
        T("vida", 12, 7.5),
        T("enemigo_brumol", 3, 16, 270),
        T("enemigo_verdugo", 9, 13, 180),
        T("enemigo_cantor", 10.5, 17, 270, dif=EXTRA),
        T("arma_cetro", 6, 11.5), T("municion_cristales", 7.5, 11.5),
        T("municion_aceite", 1.5, 11),
        T("enemigo_arana", 6, 19, 270),
        T("enemigo_centinela", 6, 22.5, 270),
        T("enemigo_acolito", 10, 21, 180),
        T("vida", 1.5, 23), T("vida", 6, 23),
        T("armadura_placas", 8, 23),
        T("enemigo_sombraulla", -4, 14.5, 0),
        T("armadura_placas", -6.5, 16), T("vida", -6.5, 13),
        T("enemigo_verdugo", 27, 23, 270),
        T("enemigo_centinela", 17, 24, 270),
        T("enemigo_brumol", 26, 12, 180),
        T("enemigo_cantor", 21, 25.5, 270),
        T("enemigo_cuervo", 15, 15, 0),
        T("enemigo_cuervo", 27, 15, 180, dif=EXTRA),
        T("enemigo_acolito", 15, 21, 0),
        T("municion_nucleos", 14.5, 10.5),
        T("municion_cartuchos", 27.5, 10.5), T("vida", 21, 10.5),
        T("municion_cristales", 14.5, 25.5),
        T("enemigo_cuervo", 23, 29.5, 270),
        T("municion_nucleos", 20.5, 31), T("vida", 25.5, 31),
        T("enemigo_cantor", 40, 23, 270),
        T("enemigo_verdugo", 36, 17, 270),
        T("enemigo_acolito", 32, 23, 270),
        T("enemigo_brumol", 40, 11, 180),
        T("enemigo_sombraulla", 33, 11, 90, dif=EXTRA),
        T("armadura_placas", 40.5, 10), T("municion_virotes", 32, 10),
        T("vida", 36, 10),
        # cámara este con la salida secreta
        T("enemigo_centinela", 45, 17.5, 180),
        T("arma_canon", 47, 20), T("municion_nucleos", 47, 15),
        T("vida", 43, 20),
        T("enemigo_sombraulla", 22, 3.8, 180),
        T("municion_cartuchos", 18, 3),
        T("enemigo_acolito", 32, 2, 0),
        T("enemigo_verdugo", 38, 5, 180, dif=EXTRA),
        T("municion_nucleos", 40.5, 6.8),
        T("municion_nucleos", 31.5, 6.8), T("vida", 36, 1.5),
    ]
    return s3("e4m2", "E4M2 El Anillo de Hierro", 4, 2, "brasa",
              "velo", cosas, foso="dano_20", salida_secreta=True,
              luz_extra=-10)


def e4secreto():
    cosas = [
        T("enemigo_verdugo", 8, 6, 180),
        T("enemigo_acolito", 8, 2, 180),
        T("armadura_placas", 5, 4.3), T("vida", 5, 3.5), T("municion_nucleos", 1.5, 1),
        T("enemigo_brumol", 14, 2.5, 0),
        T("enemigo_cantor", 21, 3.5, 180, dif=EXTRA),
        T("enemigo_sombraulla", 17, 1.5, 90, dif=EXTRA),
        T("municion_cartuchos", 12, 4), T("municion_nucleos", 23, 1),
        T("enemigo_arana", 13, 6.2, 90),
        T("enemigo_cuervo", 22, 6.2, 270),
        T("enemigo_verdugo", 13, 11.5, 270),
        T("enemigo_cantor", 17, 9, 270, dif=EXTRA),
        T("enemigo_acolito", 22, 12, 270),
        T("municion_cristales", 12, 12), T("vida", 23, 12),
        T("enemigo_centinela", 17, 15, 270),
        T("armadura_placas", 15, 16), T("vida", 19, 16),
        T("municion_nucleos", 19, 14),
        T("enemigo_centinela", 24, 22, 270),
        T("enemigo_verdugo", 32, 22, 270),
        T("enemigo_cantor", 27.5, 23.5, 270),
        T("enemigo_brumol", 23, 16, 90),
        T("enemigo_brumol", 32, 16, 90),
        T("enemigo_cuervo", 27.5, 18, 270, dif=EXTRA),
        T("arma_canon", 31, 23.5),
        T("municion_nucleos", 22, 15.2),
        T("municion_nucleos", 33, 15.2),
        T("municion_nucleos", 33, 24), T("armadura_placas", 22, 24),
        T("vida", 27.5, 15.2), T("vida", 27.5, 24),
        T("enemigo_verdugo", 37, 20, 180),
        T("municion_nucleos", 39, 22), T("vida", 39, 18),
        T("municion_cristales", 35, 22),
    ]
    return s4("e4secreto", "E4 Secreto La Cámara de la Corona", 4,
              cosas, foso="dano_20", luz_extra=-10)


def e4m3():
    cosas = [
        T("enemigo_verdugo", 8, 6, 180),
        T("enemigo_cuervo", 8, 2, 180),
        T("municion_cartuchos", 2, 7.5), T("armadura_cuero", 2, 1.5),
        T("enemigo_brumol", 20, 2.5, 180),
        T("enemigo_cantor", 22, 10.5, 270, dif=EXTRA),
        T("enemigo_arana", 16, 6, 270),
        T("enemigo_arana", 21, 6, 270, dif=EXTRA),
        T("enemigo_verdugo", 14, 10.5, 270),
        T("enemigo_sombraulla", 18, 9, 270, dif=EXTRA),
        T("arma_incensario", 17.5, 9), T("municion_aceite", 19, 9),
        T("municion_nucleos", 12.5, 1.5), T("vida", 12.5, 11),
        T("antorcha", 12, 8), T("antorcha", 23, 8),
        T("enemigo_centinela", 18, 15, 270),
        T("enemigo_cantor", 21, 16, 270, dif=EXTRA),
        T("enemigo_verdugo", 32.5, 11.5, 270),
        T("enemigo_centinela", 28, 12, 270),
        T("enemigo_cantor", 38, 12.5, 270),
        T("enemigo_cuervo", 38, 2, 180),
        T("enemigo_brumol", 27, 2, 0),
        T("enemigo_sombraulla", 32.5, 3, 90),
        T("enemigo_cuervo", 36, 7, 180, dif=EXTRA),
        T("municion_nucleos", 26, 13), T("municion_virotes", 39, 13),
        T("vida", 32.5, 8.5), T("municion_cartuchos", 26, 1),
        T("enemigo_verdugo", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("vida", -5, 3),
        T("enemigo_centinela", 32, -3, 90),
        T("municion_nucleos", 29, -5), T("vida", 35, -5),
        T("enemigo_cuervo", 43, 7, 180),
        T("vida", 45, 9), T("municion_cristales", 45, 5),
        T("enemigo_cantor", 29, 19.5, 270),
        T("enemigo_verdugo", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e4m3", "E4M3 El Foso de la Corona", 4, 3, "ceniza",
              cosas, foso="dano_20", esp_sala="luz_parpadeante",
              luz_extra=-10)


def e4m4():
    cosas = [
        T("enemigo_centinela", 8, 6, 180),
        T("enemigo_acolito", 8, 2, 180),
        T("municion_nucleos", 2, 7.5), T("vida", 5, 1.5),
        T("vida", 5, 7.5, dif=SOLO_NOVICIO),
        T("enemigo_cantor", 22, 10.5, 270),
        T("enemigo_verdugo", 14, 10, 270),
        T("enemigo_brumol", 22, 3, 180),
        T("enemigo_sombraulla", 17, 6, 270),
        T("enemigo_cuervo", 13, 3, 0, dif=EXTRA),
        T("arma_cetro", 17.5, 9), T("municion_cristales", 19, 9),
        T("municion_cartuchos", 12.5, 1.5), T("vida", 23, 11),
        T("antorcha", 12, 11), T("antorcha", 23, 1),
        T("enemigo_verdugo", 16, 16, 270),
        T("enemigo_cantor", 21, 14, 180, dif=EXTRA),
        T("enemigo_centinela", 32.5, 11.5, 270),
        T("enemigo_verdugo", 28, 12, 270),
        T("enemigo_verdugo", 38, 12, 270, dif=EXTRA),
        T("enemigo_cantor", 38, 2, 180, dif=EXTRA),
        T("enemigo_cantor", 27, 2, 0, dif=EXTRA),
        T("enemigo_cuervo", 32.5, 3, 90),
        T("enemigo_sombraulla", 36, 7, 180, dif=EXTRA),
        T("municion_nucleos", 26, 13), T("municion_cristales", 39, 13),
        T("vida", 32.5, 8.5), T("armadura_placas", 26, 1),
        T("enemigo_verdugo", -3, 4.5, 0),
        T("armadura_placas", -5, 6), T("municion_nucleos", -5, 3),
        T("enemigo_verdugo", 32, -3, 90),
        T("municion_nucleos", 29, -5), T("vida", 35, -5),
        T("enemigo_centinela", 43, 7, 180),
        T("vida", 45, 9), T("municion_nucleos", 45, 5),
        T("enemigo_cantor", 29, 19.5, 270),
        T("enemigo_verdugo", 35, 19.5, 270),
        T("vida", 28, 16.2),
    ]
    return s1("e4m4", "E4M4 La Antesala del Heraldo", 4, 4, "brasa",
              cosas, esp_sala="luz_parpadeante", luz_extra=-15)


def e4m5():
    antesala = [
        T("enemigo_verdugo", 13, 2, 180),
        T("enemigo_cantor", 13, 8, 180),
        T("enemigo_cuervo", 8, 5, 180, dif=EXTRA),
        T("enemigo_centinela", 9, 16.5, 270),
        T("enemigo_cantor", 12.5, 18, 270),
        T("enemigo_verdugo", 20, 5, 180),
    ]
    arena = [
        T("enemigo_verdugo", 33, 23, 270),
        T("enemigo_verdugo", 51, 23, 270, dif=EXTRA),
        T("enemigo_cuervo", 36, 12, 270),
        T("enemigo_cuervo", 48, 12, 270, dif=EXTRA),
        T("enemigo_cantor", 42, 25.5, 270, dif=EXTRA),
        T("enemigo_centinela", 42, 10, 270, dif=EXTRA),
        T("enemigo_sombraulla", 59, 15, 180, dif=EXTRA),
        T("vida", 31.5, 14), T("vida", 52.5, 14),
        T("armadura_placas", 42, 8), T("vida", 42, 13),
    ]
    return s5("e4m5", "E4M5 Vharok menor, Heraldo de la Corona", 4,
              "velo", "vharok_heraldo", antesala, arena,
              luz_extra=-10)


NIVELES = [
    ("e2m1", e2m1), ("e2m2", e2m2), ("e2secreto", e2secreto),
    ("e2m3", e2m3), ("e2m4", e2m4), ("e2m5", e2m5),
    ("e3m1", e3m1), ("e3m2", e3m2), ("e3secreto", e3secreto),
    ("e3m3", e3m3), ("e3m4", e3m4), ("e3m5", e3m5),
    ("e4m1", e4m1), ("e4m2", e4m2), ("e4secreto", e4secreto),
    ("e4m3", e4m3), ("e4m4", e4m4), ("e4m5", e4m5),
]


def resumen(datos):
    lineas = []
    for dif in DIFICULTADES:
        cosas = [c for c in datos["cosas"]
                 if not c["dificultades"]
                 or dif in c["dificultades"]]
        enemigos = Counter(c["tipo"] for c in cosas
                           if c["tipo"] in HP)
        hp = sum(HP[t] * n for t, n in enemigos.items())
        jefe = [c["tipo"] for c in cosas if c["tipo"] in HP_JEFE]
        hp += sum(HP_JEFE[t] for t in jefe)
        secretos = sum(1 for s in datos["sectores"]
                       if s["especial"] == "secreto")
        lineas.append("  %s: %d enemigos%s, HP %d, %d secretos"
                      % (dif, sum(enemigos.values()),
                         " + jefe" if jefe else "", hp, secretos))
    return lineas


if __name__ == "__main__":
    for clave, construir in NIVELES:
        datos = construir()
        escribir_nivel(datos, "assets/levels/%s.json" % clave)
        print(datos["nombre"])
        for linea in resumen(datos):
            print(linea)
