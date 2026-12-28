#!/usr/bin/env python3
"""Autoría del Episodio 1 (Fase 4) — VELO DE CENIZA.

E1M2..E1M5 + nivel secreto de la Catedral Hundida. E1M1 ya existe
(tools/autoria_e1m1.py) y su salida secreta lleva a e1secreto; al
salir del secreto se regresa al siguiente nivel del que se entró
(E1M2), según diseño §7. Este script NO reescribe E1M1.

Uso: python3 tools/autoria_episodio1.py
Escribe assets/levels/e1m2.json, e1m3.json, e1m4.json, e1m5.json y
e1secreto.json, e imprime el resumen de balance (conteo y HP por
dificultad). Validar cada nivel con tools/validar_nivel.py.

Contrato de cosas (Fase 4): enemigos enemigo_acolito/brumol/
sombraulla/centinela (Fase 2) + enemigo_arana/cantor/cuervo/verdugo
(nuevos) y jefe_portero en E1M5. Recogidas/armas/sigilos: los tipos
de RECOGIDAS (tests/reference/velo_combate.py). Dificultades por
cosa: [] = todas; lista no vacía = solo esas. En cada nivel hay
enemigos extra solo en verdugo/corona (alguno solo corona) y alguna
recogida extra solo en novicio; la ruta y el balance base son los
de vigia (cosas con []).

Progresión de armas: E1M1 dio ballesta/cetro (incensario en
secreto). E1M2 da el incensario en ruta principal (anti-araña);
E1M3 ballesta en ruta y cetro en secreto (anti-cuervo/cantor);
E1M4 cetro en ruta y cañón tardío en la cámara final; E1M5 cañón
en la antesala de preparación; el secreto adelanta el cañón. Cada
nivel lleva munición/vida suficientes para completarse también
empezando con daga+escopeta, sin regalar el arsenal entero.

La ruta prevista de cada nivel (orden de salas/sigilos) está en
RUTAS, al final, para el jugador guionizado y el balance.
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nivel_builder import construir_nivel, escribir_nivel  # noqa: E402

# HP por tipo (diseño §5). El HP del Portero lo fija la lógica de
# jefe de la Fase 4; aquí no se inventa: se cuenta aparte.
HP = {"enemigo_acolito": 40, "enemigo_brumol": 90,
      "enemigo_sombraulla": 70, "enemigo_arana": 60,
      "enemigo_centinela": 220, "enemigo_cantor": 80,
      "enemigo_cuervo": 35, "enemigo_verdugo": 160}
DIFICULTADES = ("novicio", "vigia", "verdugo", "corona")
EXTRA = ["verdugo", "corona"]   # enemigos extra en dificultades altas
SOLO_CORONA = ["corona"]
SOLO_NOVICIO = ["novicio"]      # recogidas extra en novicio


def _poli_rect(x1, y1, x2, y2, sur=(), norte=(), oeste=(), este=()):
    """Rectángulo CCW con vértices extra donde otra sala/puerta toca
    cada lado (las aristas compartidas deben coincidir exactas)."""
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
    """Bloque macizo dentro de una sala (como los de E1M1): sector
    relleno con techo-suelo < altura del jugador, no es espacio."""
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
    """Segmento de pared secreta entre dos sectores; el resto de la
    arista compartida debe cerrarse con bloquea_paso (ver cada nivel)
    para que la única entrada sea el panel."""
    return arista(a, b, p, q, especial="pared_secreta",
                  banderas=["secreta"], tex_media=tex)


def bloquea(a, b, p, q, tex="muro_oscuro"):
    return arista(a, b, p, q, banderas=["bloquea_paso"], tex_media=tex)


# ------------------------------------------------------------------
# E1M2 — Las Telarañas del Velo
# Cripta baja de techos cortos: la araña se presenta sola en la
# entrada, luego en el foso de ceniza caliente (dano_5) y en la
# cámara del sigilo de velo bajo techo trampa. Arena final al norte.
# ------------------------------------------------------------------
def e1m2():
    sectores = [
        R("entrada", 0, 0, 10, 9, techo=4.5, luz=170, tag=9,
          este=[2, 4]),
        puerta("puerta_cripta", 10, 2, 11.2, 4),
        R("cripta_sur", 11.2, 0, 24, 4.5, techo=4.2, ts="suelo_ceniza",
          tp="muro_oscuro", luz=140, esp="luz_parpadeante",
          oeste=[2, 4], sur=[14, 16, 18, 20]),
        R("foso_ceniza", 11.2, 4.5, 24, 7, suelo=-0.4, techo=4.2,
          ts="suelo_ceniza", tp="muro_oscuro", luz=120, esp="dano_5"),
        R("cripta_norte", 11.2, 7, 24, 12, techo=4.2,
          ts="suelo_ceniza", tp="muro_oscuro", luz=150,
          este=[8.5, 10.5], norte=[12, 14, 16, 18]),
        R("secreto_telar", 12, 12, 18, 16, techo=4.0, luz=120,
          esp="secreto", tp="muro_oscuro", sur=[14, 16]),
        R("secreto_sur", 14, -6, 20, 0, techo=4.0, luz=115,
          esp="secreto", tp="muro_oscuro", norte=[16, 18]),
        puerta("puerta_galeria", 24, 8.5, 25.2, 10.5),
        R("galeria", 25.2, 6, 36, 12, techo=5.0, ts="marmol_agrietado",
          tp="marmol_agrietado", luz=155, oeste=[8.5, 10.5],
          norte=[26, 28, 30, 32, 34], este=[7, 9, 11]),
        R("secreto_este", 36, 7, 41, 12, techo=4.5, luz=120,
          esp="secreto", tp="muro_oscuro", oeste=[9, 11]),
        R("camara_velo", 30, 12, 36, 16, techo=5.0,
          ts="marmol_agrietado", tp="runas_sigilo", luz=170,
          esp="luz_pulsante", tag=7, techo_min=0.2, sur=[32, 34]),
        puerta("puerta_velo", 26, 12, 28, 13.2),
        R("arena_sur", 18, 13.2, 30, 16, techo=6.5, ts="suelo_ceniza",
          tp="muro_oscuro", luz=150, sur=[26, 28]),
        R("arena", 18, 16, 36, 27, techo=6.5, ts="suelo_ceniza",
          tp="muro_oscuro", luz=160, sur=[30], norte=[26, 28]),
        pilar("pilar_arena_so", 22, 19.5, 6.5),
        pilar("pilar_arena_se", 32, 19.5, 6.5),
        pilar("pilar_arena_no", 22, 23.5, 6.5),
        pilar("pilar_arena_ne", 32, 23.5, 6.5),
        puerta("puerta_salida", 26, 27, 28, 28.2),
        R("sala_salida", 22, 28.2, 32, 34, techo=5.5, luz=180,
          sur=[26, 28], oeste=[30, 32], norte=[26, 28]),
        R("alcoba_tele", 20.5, 30, 22, 32, techo=5.5, tp="runas_sigilo",
          luz=150),
    ]
    reglas = dict([
        par("entrada", "puerta_cripta", especial="puerta_cierre"),
        par("puerta_cripta", "cripta_sur", especial="puerta_cierre"),
        par("cripta_norte", "puerta_galeria", especial="puerta"),
        par("puerta_galeria", "galeria", especial="puerta"),
        par("galeria", "puerta_velo", especial="puerta_sigilo", tag=2,
            tex_media_por_sector={"galeria": "runas_sigilo"}),
        par("puerta_velo", "arena_sur", especial="puerta"),
        par("arena", "puerta_salida", especial="puerta"),
        par("puerta_salida", "sala_salida", especial="puerta"),
        par("sala_salida", "alcoba_tele", especial="teletransporte",
            tag=9),
        # la cámara del velo solo se entra por el segmento trampa;
        # sus otros lados se ven pero no se cruzan (ni desde la arena)
        par("arena_sur", "camara_velo", banderas=["bloquea_paso"],
            tex_media="marmol_agrietado"),
        par("arena", "camara_velo", banderas=["bloquea_paso"],
            tex_media="marmol_agrietado"),
        par("secreto_telar", "arena_sur", banderas=["bloquea_paso"],
            tex_media="muro_oscuro"),
    ])
    reglas_arista = dict([
        # secreto 1: telar sobre la cripta (placas + aceite)
        pared_secreta("cripta_norte", "secreto_telar", (14, 12),
                      (16, 12)),
        bloquea("cripta_norte", "secreto_telar", (12, 12), (14, 12)),
        bloquea("cripta_norte", "secreto_telar", (16, 12), (18, 12)),
        # secreto 2: bajo la cripta sur (virotes + cristales)
        pared_secreta("cripta_sur", "secreto_sur", (16, 0), (18, 0)),
        bloquea("cripta_sur", "secreto_sur", (14, 0), (16, 0)),
        bloquea("cripta_sur", "secreto_sur", (18, 0), (20, 0)),
        # secreto 3: este de la galería (vida + cartuchos)
        pared_secreta("galeria", "secreto_este", (36, 9), (36, 11)),
        bloquea("galeria", "secreto_este", (36, 7), (36, 9)),
        bloquea("galeria", "secreto_este", (36, 11), (36, 12)),
        # techo trampa al entrar a recoger el sigilo de velo
        arista("galeria", "camara_velo", (32, 12), (34, 12),
               especial="techo_trampa", tag=7),
        bloquea("galeria", "camara_velo", (30, 12), (32, 12),
                tex="marmol_agrietado"),
        bloquea("galeria", "camara_velo", (34, 12), (36, 12),
                tex="marmol_agrietado"),
        solida("sala_salida", (26, 34), (28, 34), especial="salida",
               tex_media="vitral_luz"),
    ])
    cosas = [
        T("inicio_jugador", 2, 4.5, 0),
        T("destino_teletransporte", 2, 2, 0),
        T("enemigo_acolito", 8, 7, 180), T("enemigo_arana", 8.5, 2, 180),
        T("municion_cartuchos", 2, 7.5), T("vida", 5, 1.5),
        T("vida", 5, 7.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 8), T("antorcha", 9, 8),
        # cripta: puerta que cierra tras cruzar, foso e incensario
        T("enemigo_brumol", 20, 2.2, 180),
        T("municion_cartuchos", 13, 1.5), T("municion_virotes", 22.5, 1.5),
        T("antorcha", 12, 4), T("antorcha", 23, 4),
        T("enemigo_arana", 16, 5.7, 270), T("enemigo_arana", 21, 5.7, 270),
        T("enemigo_arana", 14, 10.5, 270),
        T("enemigo_sombraulla", 21, 10, 270),
        T("enemigo_brumol", 23, 8, 180, dif=EXTRA),
        T("arma_incensario", 17.5, 9), T("municion_aceite", 19, 9),
        T("vida", 12.5, 11), T("antorcha", 12, 7.8),
        T("antorcha", 23, 11.2),
        # secretos
        T("enemigo_arana", 15, 14.5, 270),
        T("armadura_placas", 13, 15), T("municion_aceite", 17, 15),
        T("vida", 17, 13),
        T("enemigo_arana", 17, -3, 90),
        T("municion_virotes", 15, -5), T("municion_cristales", 19, -5),
        T("enemigo_sombraulla", 38.5, 9.5, 180),
        T("vida", 40, 11), T("municion_cartuchos", 40, 8),
        # galería y cámara del sigilo de velo
        T("enemigo_arana", 28, 10.5, 270), T("enemigo_arana", 34, 7.5, 90),
        T("enemigo_acolito", 35, 11, 180), T("enemigo_brumol", 30, 7, 180),
        T("enemigo_acolito", 33, 10, 270, dif=EXTRA),
        T("armadura_cuero", 26.5, 11), T("municion_cristales", 26.5, 7),
        T("vida", 35, 6.8), T("municion_cartuchos", 28, 6.8,
          dif=SOLO_NOVICIO),
        T("antorcha", 26, 6.8), T("antorcha", 30, 11.2),
        T("enemigo_arana", 31.5, 15, 270),
        T("enemigo_arana", 34, 15.2, 270, dif=EXTRA),
        T("sigilo_velo", 34.5, 14.5), T("vida", 35, 12.8),
        T("antorcha", 30.8, 12.8),
        # arena tras la puerta de velo
        T("enemigo_acolito", 20, 15, 0), T("municion_cartuchos", 29, 14),
        T("enemigo_brumol", 20, 24, 270),
        T("enemigo_sombraulla", 34, 24, 270),
        T("enemigo_arana", 27, 25, 270), T("enemigo_arana", 33, 18, 180),
        T("enemigo_sombraulla", 24, 20, 270, dif=EXTRA),
        T("enemigo_arana", 30, 21, 270, dif=SOLO_CORONA),
        T("municion_aceite", 19, 26), T("municion_virotes", 35, 26),
        T("vida", 27, 17), T("antorcha", 19, 17), T("antorcha", 35, 17),
        T("antorcha", 19, 24), T("antorcha", 35, 24),
        # salida y atajo de teletransporte a la entrada
        T("enemigo_acolito", 24, 32, 270), T("enemigo_acolito", 30, 32, 270),
        T("vida", 23, 29.5), T("antorcha", 23, 33), T("antorcha", 31, 33),
    ]
    return construir_nivel("E1M2 Las Telarañas del Velo", 1, 2, False,
                           sectores, cosas, reglas, reglas_arista)


# ------------------------------------------------------------------
# E1M3 — El Coro de los Cuervos
# Vertical: nave baja (suelo 0) -> ascensor -> galería (suelo 3) ->
# coro alto (suelo 3) -> interruptor + ascensor -> balcón (suelo 6).
# Cantor se presenta en la nave con acólitos (prioridad de objetivo)
# y el cuervo en la entrada y en las alturas. Sigilo de ceniza en la
# capilla este tras foso dano_10; su puerta guarda el coro alto.
# ------------------------------------------------------------------
def e1m3():
    sectores = [
        R("entrada", 0, 0, 10, 8, techo=7.0, luz=165, norte=[4, 6]),
        puerta("puerta_nave", 4, 8, 6, 9.2),
        R("nave_baja", 0, 9.2, 16, 20, techo=8.0, ts="suelo_ceniza",
          tp="muro_oscuro", luz=155, sur=[4, 6], este=[11, 13],
          oeste=[12, 14, 16, 18], norte=[6, 8]),
        pilar("pilar_nave_o", 4, 15, 8.0), pilar("pilar_nave_e", 12, 15, 8.0),
        R("secreto_oeste", -8, 12, 0, 18, techo=5.0, luz=120,
          esp="secreto", tp="muro_oscuro", este=[14, 16]),
        puerta("puerta_capilla", 16, 11, 17.2, 13),
        R("capilla_sur", 17.2, 10, 26, 14, techo=6.0,
          ts="marmol_agrietado", tp="cristal_morado", luz=150, tag=8,
          oeste=[11, 13]),
        R("capilla_foso", 17.2, 14, 26, 16, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp="cristal_morado", luz=125, esp="dano_10"),
        R("capilla_norte", 17.2, 16, 26, 19, techo=6.0,
          ts="marmol_agrietado", tp="cristal_morado", luz=165),
        puerta("puerta_vestibulo", 6, 20, 8, 21.2),
        R("vestibulo", 0, 21.2, 16, 26, techo=9.0, luz=140,
          esp="luz_parpadeante", sur=[6, 8], norte=[6, 10]),
        R("ascensor1", 6, 26, 10, 30, techo=9.0, ts="hierro_herrajes",
          tp="hierro_herrajes", luz=150, tag=3,
          suelo_min=0.0, suelo_max=3.0),
        R("galeria", 0, 30, 16, 40, suelo=3.0, techo=9.0, luz=160,
          sur=[6, 10], este=[32, 34, 36, 38], norte=[7, 9]),
        pilar("pilar_galeria_o", 4, 35, 9.0, suelo_pilar=8.9),
        pilar("pilar_galeria_e", 12, 35, 9.0, suelo_pilar=8.9),
        R("secreto_este", 16, 32, 22, 38, suelo=3.0, techo=8.0, luz=125,
          esp="secreto", tp="muro_oscuro", oeste=[34, 36]),
        puerta("puerta_ceniza", 7, 40, 9, 41.2, suelo=3.0),
        R("coro", 0, 41.2, 16, 52, suelo=3.0, techo=10.0,
          ts="suelo_ceniza", tp="cristal_morado", luz=150,
          esp="luz_pulsante", sur=[7, 9], norte=[2, 4, 12, 15]),
        pilar("pilar_coro_so", 4, 45, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_se", 12, 45, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_no", 4, 49, 10.0, suelo_pilar=9.9),
        pilar("pilar_coro_ne", 12, 49, 10.0, suelo_pilar=9.9),
        # puerta remota: sin linedef de puerta, solo la abre el
        # interruptor del coro (tag 4) y no vuelve a cerrar
        puerta("puerta_remota", 12, 52, 15, 53, suelo=3.0, tag=4),
        R("ascensor2", 12, 53, 15, 56, suelo=3.0, techo=11.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=150, tag=5,
          suelo_min=3.0, suelo_max=6.0),
        R("balcon", 8, 56, 18, 62, suelo=6.0, techo=11.0, luz=175,
          sur=[12, 15], oeste=[57, 59], este=[57, 59], norte=[12, 14]),
        R("plataforma", 2, 57, 8, 59, suelo=6.0, techo=11.0,
          ts="hierro_herrajes", tp="hierro_herrajes", luz=145, tag=6,
          suelo_min=5.2, suelo_max=6.0),
        R("secreto_balcon", -6, 55, 2, 62, suelo=6.0, techo=10.0,
          luz=130, esp="secreto", tp="muro_oscuro", este=[57, 59]),
        R("alcoba_tele", 18, 57, 19.5, 59, suelo=6.0, techo=11.0,
          tp="runas_sigilo", luz=150),
    ]
    reglas = dict([
        par("entrada", "puerta_nave", especial="puerta_cierre"),
        par("puerta_nave", "nave_baja", especial="puerta_cierre"),
        par("nave_baja", "puerta_capilla", especial="puerta"),
        par("puerta_capilla", "capilla_sur", especial="puerta"),
        par("nave_baja", "puerta_vestibulo", especial="puerta"),
        par("puerta_vestibulo", "vestibulo", especial="puerta"),
        par("vestibulo", "ascensor1", especial="ascensor", tag=3),
        par("ascensor1", "galeria", especial="ascensor", tag=3),
        par("galeria", "puerta_ceniza", especial="puerta_sigilo", tag=3,
            tex_media_por_sector={"galeria": "runas_sigilo"}),
        par("puerta_ceniza", "coro", especial="puerta"),
        par("puerta_remota", "ascensor2", especial="ascensor", tag=5),
        par("ascensor2", "balcon", especial="ascensor", tag=5),
        par("balcon", "plataforma", especial="plataforma", tag=6),
        par("plataforma", "secreto_balcon", especial="plataforma",
            tag=6),
        # atajo de vuelta a la capilla (destino tag 8) para secretos
        par("balcon", "alcoba_tele", especial="teletransporte", tag=8),
    ])
    reglas_arista = dict([
        # secreto 1: cetro tras la pared oeste de la nave
        pared_secreta("nave_baja", "secreto_oeste", (0, 14), (0, 16)),
        bloquea("nave_baja", "secreto_oeste", (0, 12), (0, 14)),
        bloquea("nave_baja", "secreto_oeste", (0, 16), (0, 18)),
        # secreto 2: placas al este de la galería (suelo 3)
        pared_secreta("galeria", "secreto_este", (16, 34), (16, 36)),
        bloquea("galeria", "secreto_este", (16, 32), (16, 34)),
        bloquea("galeria", "secreto_este", (16, 36), (16, 38)),
        # interruptor del coro: abre la puerta remota del ascensor 2
        solida("coro", (2, 52), (4, 52), especial="interruptor", tag=4,
               tex_media="runas_sigilo"),
        solida("balcon", (12, 62), (14, 62), especial="salida",
               tex_media="vitral_luz"),
    ])
    cosas = [
        T("inicio_jugador", 5, 2, 90),
        T("enemigo_acolito", 5, 6, 270), T("enemigo_cuervo", 8, 2, 180),
        T("municion_cartuchos", 2, 6.5), T("vida", 8, 6.5),
        T("vida", 2, 1.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 7), T("antorcha", 9, 7),
        # nave baja: el cantor detrás de sus acólitos; ballesta
        T("enemigo_cantor", 13, 18, 270),
        T("enemigo_acolito", 3, 17, 270), T("enemigo_acolito", 13, 11, 180),
        T("enemigo_brumol", 8, 16, 270),
        T("enemigo_cuervo", 3, 12, 0, dif=EXTRA),
        T("arma_ballesta", 8, 12), T("municion_virotes", 9.5, 12),
        T("municion_cartuchos", 2, 10.5), T("vida", 14.5, 10.5),
        T("municion_virotes", 2, 18.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 19), T("antorcha", 15, 19),
        # secreto oeste
        T("enemigo_sombraulla", -4, 15, 0),
        T("arma_cetro", -6.5, 17), T("municion_cristales", -6.5, 13),
        T("vida", -1.5, 17),
        # capilla: sigilo de ceniza tras el foso
        T("destino_teletransporte", 19, 12, 0),
        T("enemigo_cantor", 24, 12, 180, EXTRA), T("enemigo_acolito", 19, 11, 0),
        T("enemigo_acolito", 21, 13, 270, dif=EXTRA),
        T("municion_aceite", 25, 10.8), T("antorcha", 18, 13.2),
        T("enemigo_arana", 21.5, 15, 270),
        T("enemigo_cuervo", 20, 17.5, 270),
        T("sigilo_ceniza", 24.5, 17.5), T("vida", 25, 18.3),
        T("municion_cristales", 18.5, 18.3), T("antorcha", 25, 16.8),
        # vestíbulo y ascensor a la galería (suelo 3): arena de cuervos
        T("enemigo_brumol", 3, 24, 0), T("enemigo_acolito", 13, 24, 180),
        T("municion_cartuchos", 1.5, 22.5), T("vida", 14.5, 22.5),
        T("antorcha", 1, 25), T("antorcha", 15, 25),
        T("enemigo_cuervo", 3, 38, 270), T("enemigo_cuervo", 13, 38, 270),
        T("enemigo_cuervo", 8, 34, 270),
        T("enemigo_cantor", 14, 31.5, 180),
        T("enemigo_acolito", 2, 31.5, 0),
        T("enemigo_cantor", 5, 31.5, 90, dif=EXTRA),
        T("armadura_cuero", 8, 38.5), T("municion_virotes", 2, 39),
        T("vida", 14, 39), T("antorcha", 1, 31), T("antorcha", 15, 31),
        # secreto este
        T("enemigo_cuervo", 19, 35, 180),
        T("armadura_placas", 21, 37), T("vida", 21, 33),
        # coro alto tras la puerta de ceniza: arena de cantores
        T("enemigo_cantor", 3, 50, 270), T("enemigo_cantor", 13, 50, 270),
        T("enemigo_cuervo", 8, 47, 270), T("enemigo_cuervo", 14, 44, 180),
        T("enemigo_brumol", 8, 44, 270),
        T("enemigo_sombraulla", 3, 44, 0),
        T("enemigo_sombraulla", 12, 47, 270, dif=EXTRA),
        T("enemigo_cuervo", 5, 47, 270, dif=SOLO_CORONA),
        T("municion_aceite", 1.5, 42.5), T("municion_cristales", 14.5, 42.5),
        T("municion_cartuchos", 8, 50.5),
        T("vida", 1.5, 50.5), T("vida", 14.5, 50.5),
        T("antorcha", 1, 42), T("antorcha", 15, 42),
        # balcón de salida (suelo 6) y secreto tras la plataforma
        T("enemigo_centinela", 13, 59.5, 270),
        T("enemigo_acolito", 16.5, 57, 180, dif=EXTRA),
        T("vida", 9, 61), T("armadura_cuero", 10.5, 61), T("municion_virotes", 17, 61),
        T("antorcha", 9, 57), T("antorcha", 17, 61),
        T("enemigo_arana", -3, 58.5, 0),
        T("municion_nucleos", -5, 61), T("municion_nucleos", -5, 56.5),
        T("vida", -1, 61),
    ]
    return construir_nivel("E1M3 El Coro de los Cuervos", 1, 3, False,
                           sectores, cosas, reglas, reglas_arista)


# ------------------------------------------------------------------
# E1M4 — El Claustro del Verdugo
# Claustro plano en anillo con dos sigilos en serie: brasa en el ala
# oeste (tras foso dano_20) abre la arena central, donde el verdugo
# se presenta como miniélite con todo el roster; velo en el ala este
# abre la cámara final con el cañón tardío y la salida. Atajo: el
# interruptor de la arena abre la puerta remota (tag 4) del pasillo
# sur entre la entrada y la cámara final, para volver sin rehacer
# las alas. La puerta remota no tiene linedef de puerta: no se abre
# a mano desde la entrada.
# ------------------------------------------------------------------
def e1m4():
    sectores = [
        R("entrada", 0, 0, 14, 9, techo=5.5, luz=165,
          norte=[5, 7], este=[3, 5]),
        puerta("puerta_oeste", 5, 9, 7, 10.2),
        R("ala_oeste_sur", 0, 10.2, 12, 18, techo=6.0,
          ts="marmol_agrietado", tp="marmol_agrietado", luz=150,
          sur=[5, 7], oeste=[12, 14, 16, 17]),
        R("secreto_so", -8, 12, 0, 17, techo=5.0, luz=120,
          esp="secreto", tp="muro_oscuro", este=[14, 16]),
        R("foso_brasa", 0, 18, 12, 20, suelo=-0.4, techo=6.0,
          ts="suelo_ceniza", tp="marmol_agrietado", luz=130,
          esp="dano_20"),
        R("ala_oeste_norte", 0, 20, 12, 24, techo=6.0,
          ts="marmol_agrietado", tp="runas_sigilo", luz=165, este=[22]),
        puerta("puerta_brasa", 12, 20, 13.2, 22),
        R("arena", 13.2, 10, 28, 26, techo=8.0, ts="suelo_ceniza",
          tp="muro_oscuro", luz=155, esp="luz_pulsante",
          oeste=[20, 22], sur=[20, 22], este=[16, 18],
          norte=[18, 21, 23, 26]),
        pilar("pilar_arena_so", 17, 14, 8.0),
        pilar("pilar_arena_se", 24, 14, 8.0),
        pilar("pilar_arena_no", 17, 21, 8.0),
        pilar("pilar_arena_ne", 24, 21, 8.0),
        R("secreto_norte", 18, 26, 26, 31, techo=5.5, luz=125,
          esp="secreto", tp="muro_oscuro", sur=[21, 23]),
        puerta("puerta_este", 28, 16, 29.2, 18),
        R("ala_este", 29.2, 10, 40, 24, techo=6.5, tp="madera_oscura",
          luz=145, esp="luz_parpadeante", oeste=[16, 18],
          sur=[33, 35], este=[14, 16, 18, 20]),
        pilar("pilar_este_s", 34.5, 14, 6.5),
        pilar("pilar_este_n", 34.5, 20, 6.5),
        R("secreto_este", 40, 14, 46, 20, techo=5.0, luz=120,
          esp="secreto", tp="muro_oscuro", oeste=[16, 18]),
        puerta("puerta_velo", 33, 8.8, 35, 10),
        R("camara_final", 29.2, 0, 40, 8.8, techo=6.0,
          ts="marmol_agrietado", tp="runas_sigilo", luz=170,
          norte=[33, 35], oeste=[2, 6], este=[3.5, 5.5]),
        R("pasillo_atajo", 15.2, 2, 29.2, 6, techo=4.0,
          tp="madera_oscura", luz=130, oeste=[3, 5]),
        puerta("puerta_atajo", 14, 3, 15.2, 5, tag=4),
    ]
    reglas = dict([
        par("entrada", "puerta_oeste", especial="puerta_cierre"),
        par("puerta_oeste", "ala_oeste_sur", especial="puerta_cierre"),
        par("ala_oeste_norte", "puerta_brasa", especial="puerta_sigilo",
            tag=1, tex_media_por_sector={"ala_oeste_norte":
                                         "runas_sigilo"}),
        par("puerta_brasa", "arena", especial="puerta"),
        par("arena", "puerta_este", especial="puerta"),
        par("puerta_este", "ala_este", especial="puerta"),
        par("ala_este", "puerta_velo", especial="puerta_sigilo", tag=2,
            tex_media_por_sector={"ala_este": "runas_sigilo"}),
        par("puerta_velo", "camara_final", especial="puerta"),
        # atajo: puerta remota y pasillo, costuras planas a propósito
    ])
    reglas_arista = dict([
        # secreto 1: placas al oeste del ala oeste
        pared_secreta("ala_oeste_sur", "secreto_so", (0, 14), (0, 16)),
        bloquea("ala_oeste_sur", "secreto_so", (0, 12), (0, 14)),
        bloquea("ala_oeste_sur", "secreto_so", (0, 16), (0, 17)),
        # secreto 2: núcleos al norte de la arena
        pared_secreta("arena", "secreto_norte", (21, 26), (23, 26)),
        bloquea("arena", "secreto_norte", (18, 26), (21, 26)),
        bloquea("arena", "secreto_norte", (23, 26), (26, 26)),
        # secreto 3: aceite/cristales al este del ala este
        pared_secreta("ala_este", "secreto_este", (40, 16), (40, 18)),
        bloquea("ala_este", "secreto_este", (40, 14), (40, 16)),
        bloquea("ala_este", "secreto_este", (40, 18), (40, 20)),
        # interruptor de la arena: abre el atajo sur (tag 4)
        solida("arena", (20, 10), (22, 10), especial="interruptor",
               tag=4, tex_media="runas_sigilo"),
        solida("camara_final", (40, 3.5), (40, 5.5), especial="salida",
               tex_media="vitral_luz"),
    ])
    cosas = [
        T("inicio_jugador", 2, 4.5, 0),
        T("enemigo_acolito", 10, 7, 180), T("enemigo_acolito", 12, 2, 180),
        T("enemigo_cuervo", 7, 4.5, 180),
        T("armadura_cuero", 2, 7.5), T("municion_cartuchos", 2, 1.5),
        T("vida", 12, 7.5), T("vida", 5, 1.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 8), T("antorcha", 13, 8),
        # ala oeste: cetro en ruta y sigilo de brasa tras el foso
        T("enemigo_brumol", 3, 16, 270),
        T("enemigo_sombraulla", 9, 12, 180),
        T("enemigo_cantor", 10.5, 17, 270),
        T("enemigo_acolito", 2, 13, 0, dif=EXTRA),
        T("arma_cetro", 6, 11.5), T("municion_cristales", 7.5, 11.5),
        T("municion_cristales", 10, 11, dif=SOLO_NOVICIO),
        T("municion_aceite", 1.5, 11), T("antorcha", 11, 11),
        T("enemigo_arana", 6, 19, 270),
        T("enemigo_arana", 3, 22.5, 270), T("enemigo_arana", 9, 21, 180),
        T("enemigo_acolito", 6, 23, 270),
        T("sigilo_brasa", 10.5, 23), T("vida", 1.5, 23), T("vida", 6, 23), T("armadura_cuero", 8, 23),
        T("antorcha", 1, 20.8),
        # secreto suroeste
        T("enemigo_sombraulla", -4, 14.5, 0),
        T("armadura_placas", -6.5, 16), T("vida", -6.5, 13),
        # arena central: el verdugo se presenta con todo el roster
        T("enemigo_verdugo", 26, 21, 270),
        T("enemigo_brumol", 17, 23, 270), T("enemigo_brumol", 25, 13, 180),
        T("enemigo_cantor", 20, 24.5, 270),
        T("enemigo_cuervo", 16, 14, 0), T("enemigo_cuervo", 26, 24, 270, dif=EXTRA),
        T("enemigo_acolito", 15, 20, 0),
        T("enemigo_sombraulla", 20, 17, 270, dif=EXTRA),
        T("municion_cristales", 14.5, 11.5),
        T("municion_cartuchos", 26.5, 11.5), T("vida", 20, 11.5),
        T("municion_aceite", 14.5, 24.5),
        T("antorcha", 14, 11), T("antorcha", 27, 25),
        # secreto norte
        T("enemigo_cuervo", 22, 28.5, 270),
        T("municion_nucleos", 19.5, 30), T("vida", 24.5, 30),
        # ala este: sigilo de velo guardado por el segundo verdugo
        T("enemigo_cantor", 38, 22, 270, dif=EXTRA), T("vida", 38, 22),
        T("enemigo_sombraulla", 32, 12, 90, dif=EXTRA),
        T("enemigo_cuervo", 38, 12, 180),
        T("enemigo_acolito", 31, 22, 270),
        T("enemigo_verdugo", 35, 18, 270),
        T("enemigo_cuervo", 32, 15, 270, dif=EXTRA),
        T("sigilo_velo", 31, 23.5), T("armadura_placas", 38.5, 11),
        T("municion_virotes", 31, 11), T("vida", 35, 11),
        T("antorcha", 30, 23), T("antorcha", 39, 23),
        # secreto este
        T("enemigo_arana", 43, 17, 180),
        T("municion_aceite", 45, 19), T("municion_cristales", 45, 15),
        T("vida", 41, 19),
        # atajo sur (emboscada) y cámara final: cañón tardío
        T("enemigo_sombraulla", 22, 4, 180),
        T("municion_cartuchos", 18, 3), T("antorcha", 22, 5.2),
        T("enemigo_verdugo", 36, 6, 270, dif=EXTRA),
        T("enemigo_acolito", 31, 2, 0),
        T("enemigo_arana", 32, 5, 0, dif=EXTRA),
        T("enemigo_verdugo", 38, 5, 180, dif=SOLO_CORONA),
        T("arma_canon", 38, 2), T("municion_nucleos", 38.5, 7.5),
        T("municion_nucleos", 30.5, 7.5), T("vida", 34, 1.5),
        T("antorcha", 30, 8), T("antorcha", 39, 8),
    ]
    return construir_nivel("E1M4 El Claustro del Verdugo", 1, 4, False,
                           sectores, cosas, reglas, reglas_arista)


# ------------------------------------------------------------------
# E1M5 — El Portero de la Vigilia (jefe del episodio)
# Antesala de preparación (munición de todo tipo, vida, cuero) y
# capilla con el sigilo de ceniza y el cañón, guardados por verdugo
# y cantor. La puerta de ceniza lleva a un pasillo con
# teletransporte de no retorno a la arena: no se puede volver a la
# antesala ni salir sin cruzar la arena. La salida está tras una
# puerta remota (tag 4, sin linedef de puerta) que solo abre el
# interruptor de la esquina noreste, detrás del jefe; además el
# flujo de campaña exigirá jefe derrotado para terminar. Arena con
# 6 pilares de cobertura y recogidas en esquinas/laterales; el jefe
# llama acólitos al 60 % y 30 % (lógica de jefe, diseño §6), por eso
# solo hay 2 acólitos y 2 cuervos colocados.
# ------------------------------------------------------------------
def e1m5():
    sectores = [
        R("antesala", 0, 0, 16, 10, techo=6.0, ts="marmol_agrietado",
          tp="marmol_agrietado", luz=175, norte=[7, 9], este=[4, 6],
          oeste=[2, 4, 6, 8]),
        R("secreto_antesala", -7, 2, 0, 8, techo=5.0, luz=125,
          esp="secreto", tp="muro_oscuro", este=[4, 6]),
        puerta("puerta_capilla", 7, 10, 9, 11.2),
        R("capilla", 4, 11.2, 14, 19, techo=7.0, ts="marmol_agrietado",
          tp="cristal_morado", luz=165, sur=[7, 9]),
        puerta("puerta_ceniza", 16, 4, 17.2, 6),
        R("pasillo_tele", 17.2, 2, 24, 8, techo=4.5, tp="madera_oscura",
          luz=135, esp="luz_parpadeante", oeste=[4, 6],
          este=[3.5, 6.5]),
        R("alcoba_tele", 24, 3.5, 25.5, 6.5, techo=4.5,
          tp="runas_sigilo", luz=150),
        R("arena", 30, 0, 54, 24, techo=10.0, ts="suelo_ceniza",
          tp="muro_oscuro", luz=160, esp="luz_pulsante", tag=9,
          norte=[40, 44, 48, 50], este=[10, 12, 14, 16]),
        pilar("pilar_s_o", 35, 7, 10.0), pilar("pilar_s_c", 42, 7, 10.0),
        pilar("pilar_s_e", 49, 7, 10.0), pilar("pilar_n_o", 35, 14, 10.0),
        pilar("pilar_n_c", 42, 14, 10.0), pilar("pilar_n_e", 49, 14, 10.0),
        R("secreto_arena", 54, 10, 60, 16, techo=6.0, luz=125,
          esp="secreto", tp="muro_oscuro", oeste=[12, 14]),
        puerta("puerta_salida_remota", 40, 24, 44, 25.2, tag=4),
        R("camara_salida", 36, 25.2, 48, 31, techo=6.5, luz=185,
          sur=[40, 44], norte=[41, 43]),
    ]
    reglas = dict([
        par("antesala", "puerta_capilla", especial="puerta"),
        par("puerta_capilla", "capilla", especial="puerta"),
        par("antesala", "puerta_ceniza", especial="puerta_sigilo",
            tag=3, tex_media_por_sector={"antesala": "runas_sigilo"}),
        par("puerta_ceniza", "pasillo_tele", especial="puerta"),
        par("pasillo_tele", "alcoba_tele", especial="teletransporte",
            tag=9),
        # puerta de salida remota: costuras planas, solo interruptor
    ])
    reglas_arista = dict([
        # secreto 1: núcleos tras la pared oeste de la antesala
        pared_secreta("antesala", "secreto_antesala", (0, 4), (0, 6)),
        bloquea("antesala", "secreto_antesala", (0, 2), (0, 4)),
        bloquea("antesala", "secreto_antesala", (0, 6), (0, 8)),
        # secreto 2: vida/núcleos al este de la arena
        pared_secreta("arena", "secreto_arena", (54, 12), (54, 14)),
        bloquea("arena", "secreto_arena", (54, 10), (54, 12)),
        bloquea("arena", "secreto_arena", (54, 14), (54, 16)),
        # interruptor tras el jefe: abre la puerta de salida (tag 4)
        solida("arena", (48, 24), (50, 24), especial="interruptor",
               tag=4, tex_media="runas_sigilo"),
        solida("camara_salida", (41, 31), (43, 31), especial="salida",
               tex_media="vitral_luz"),
    ])
    cosas = [
        T("inicio_jugador", 2, 5, 0),
        T("enemigo_acolito", 13, 2, 180), T("enemigo_acolito", 13, 8, 180),
        T("enemigo_sombraulla", 8, 5, 180, dif=EXTRA),
        T("municion_cartuchos", 5, 8.5), T("municion_virotes", 8, 8.5),
        T("municion_cristales", 11, 8.5), T("municion_aceite", 5, 1.5),
        T("vida", 8, 1.5), T("armadura_cuero", 11, 1.5),
        T("vida", 2, 8.5, dif=SOLO_NOVICIO),
        T("antorcha", 1, 9), T("antorcha", 15, 9), T("antorcha", 15, 1),
        # secreto de la antesala
        T("enemigo_acolito", -3.5, 5, 0),
        T("municion_nucleos", -6, 7), T("vida", -6, 3),
        # capilla: sigilo de ceniza y cañón, guardados
        T("enemigo_verdugo", 9, 16.5, 270),
        T("enemigo_cantor", 12.5, 18, 270),
        T("enemigo_acolito", 6, 14, 0, dif=EXTRA),
        T("sigilo_ceniza", 5.5, 17.5), T("arma_canon", 12.5, 12.5),
        T("municion_nucleos", 5.5, 12.5),
        T("municion_nucleos", 12.5, 14.5, dif=SOLO_NOVICIO),
        T("armadura_placas", 9, 18.3), T("vida", 5, 18.3),
        T("antorcha", 4.8, 11.8), T("antorcha", 13.2, 11.8),
        # pasillo del teletransporte de no retorno
        T("enemigo_acolito", 20, 5, 180), T("vida", 18.5, 7),
        T("antorcha", 18, 2.8),
        # arena del Portero: destino al sur, jefe al norte
        T("destino_teletransporte", 42, 2.5, 90),
        T("jefe_portero", 42, 19, 270),
        T("enemigo_acolito", 33, 22, 270), T("enemigo_acolito", 51, 22, 270),
        T("enemigo_cuervo", 35, 17, 270), T("enemigo_cuervo", 49, 17, 270),
        T("enemigo_cuervo", 38, 20, 270, dif=EXTRA),
        T("enemigo_cuervo", 46, 20, 270, dif=EXTRA),
        T("enemigo_verdugo", 42, 9.5, 270, dif=SOLO_CORONA),
        T("armadura_placas", 42, 5),
        T("vida", 31.5, 1.5), T("vida", 52.5, 1.5),
        T("vida", 31.5, 22.5), T("vida", 52.5, 22.5),
        T("municion_nucleos", 33, 12), T("municion_nucleos", 51, 12),
        T("municion_nucleos", 38, 22.5), T("municion_nucleos", 46, 22.5),
        T("municion_cristales", 31.5, 7), T("municion_cristales", 52.5, 7),
        T("municion_cartuchos", 31.5, 17), T("municion_cartuchos", 52.5, 17),
        T("municion_virotes", 38, 1.5), T("municion_virotes", 46, 1.5),
        T("municion_aceite", 44.5, 10.5),
        T("antorcha", 31, 23), T("antorcha", 53, 23),
        T("antorcha", 31, 1), T("antorcha", 53, 1),
        # secreto de la arena y cámara de salida
        T("enemigo_sombraulla", 57, 13, 180),
        T("municion_nucleos", 59, 15), T("vida", 59, 11),
        T("vida", 37.5, 29.5), T("antorcha", 47, 30),
    ]
    return construir_nivel("E1M5 El Portero de la Vigilia", 1, 5,
                           False, sectores, cosas, reglas,
                           reglas_arista)


# ------------------------------------------------------------------
# Nivel secreto — La Bóveda Prohibida
# Corto y duro, sin sigilo: puerta que cierra tras cruzar, foso
# dano_10 con plataforma en ciclo, y cámara final con centinela que
# guarda el cañón adelantado + núcleos y placas. Roster de la
# primera mitad del episodio (se entra desde E1M1): arañas, sombras,
# brumoles, acólitos y centinela; sin cantor/cuervo/verdugo, que se
# presentan después en la ruta normal.
# ------------------------------------------------------------------
def e1secreto():
    sectores = [
        R("entrada", 0, 0, 9, 7, techo=5.0, luz=150,
          esp="luz_parpadeante", este=[2.5, 4.5]),
        puerta("puerta_sala", 9, 2.5, 10.2, 4.5),
        R("sala_sur", 10.2, 0, 22, 5, techo=5.5, ts="suelo_ceniza",
          tp="muro_oscuro", luz=145, oeste=[2.5, 4.5], norte=[14, 18]),
        R("foso_oeste", 10.2, 5, 14, 7, suelo=-0.4, techo=5.5,
          ts="suelo_ceniza", tp="muro_oscuro", luz=120, esp="dano_10"),
        R("plataforma", 14, 5, 18, 7, techo=5.5, ts="hierro_herrajes",
          tp="hierro_herrajes", luz=145, tag=5,
          suelo_min=-0.4, suelo_max=0.4),
        R("foso_este", 18, 5, 22, 7, suelo=-0.4, techo=5.5,
          ts="suelo_ceniza", tp="muro_oscuro", luz=120, esp="dano_10"),
        R("sala_norte", 10.2, 7, 22, 12, techo=5.5, ts="suelo_ceniza",
          tp="muro_oscuro", luz=155, sur=[14, 18],
          norte=[13, 15, 17, 19, 20]),
        R("secreto_norte", 13, 12, 19, 16, techo=5.0, luz=125,
          esp="secreto", tp="muro_oscuro", sur=[15, 17]),
        puerta("puerta_camara", 20, 12, 22, 13.2),
        R("camara", 20, 13.2, 32, 24, techo=7.0, ts="marmol_agrietado",
          tp="cristal_morado", luz=160, esp="luz_pulsante",
          sur=[22], este=[16, 18, 20, 22], norte=[25, 27]),
        pilar("pilar_camara_o", 23.5, 18, 7.0),
        pilar("pilar_camara_e", 28.5, 18, 7.0),
        R("secreto_este", 32, 16, 38, 22, techo=5.5, luz=125,
          esp="secreto", tp="muro_oscuro", oeste=[18, 20]),
    ]
    reglas = dict([
        par("entrada", "puerta_sala", especial="puerta_cierre"),
        par("puerta_sala", "sala_sur", especial="puerta_cierre"),
        par("sala_sur", "plataforma", especial="plataforma", tag=5),
        par("plataforma", "sala_norte", especial="plataforma", tag=5),
        par("sala_norte", "puerta_camara", especial="puerta"),
        par("puerta_camara", "camara", especial="puerta"),
    ])
    reglas_arista = dict([
        # secreto interno 1: placas sobre la sala del foso
        pared_secreta("sala_norte", "secreto_norte", (15, 12), (17, 12)),
        bloquea("sala_norte", "secreto_norte", (13, 12), (15, 12)),
        bloquea("sala_norte", "secreto_norte", (17, 12), (19, 12)),
        # secreto interno 2: núcleos al este de la cámara
        pared_secreta("camara", "secreto_este", (32, 18), (32, 20)),
        bloquea("camara", "secreto_este", (32, 16), (32, 18)),
        bloquea("camara", "secreto_este", (32, 20), (32, 22)),
        solida("camara", (25, 24), (27, 24), especial="salida",
               tex_media="vitral_luz"),
    ])
    cosas = [
        T("inicio_jugador", 1.5, 3.5, 0),
        T("enemigo_arana", 7, 5.5, 180), T("enemigo_acolito", 7, 1.5, 180),
        T("armadura_cuero", 1.5, 6), T("municion_cartuchos", 1.5, 1),
        T("vida", 4.5, 6, dif=SOLO_NOVICIO), T("antorcha", 1, 3.5),
        # sala del foso: plataforma en ciclo o ceniza que daña
        T("enemigo_brumol", 13, 2, 0),
        T("enemigo_sombraulla", 20, 3.5, 180),
        T("enemigo_sombraulla", 16, 1.5, 90, dif=EXTRA),
        T("municion_cartuchos", 11.5, 4), T("municion_virotes", 21, 1),
        T("municion_cartuchos", 16, 4, dif=SOLO_NOVICIO),
        T("antorcha", 11, 1), T("antorcha", 21, 4.2),
        T("enemigo_arana", 12, 6, 90), T("enemigo_arana", 20, 6, 270),
        T("enemigo_arana", 12, 10.5, 270),
        T("enemigo_acolito", 16, 8, 270),
        T("municion_cristales", 11.5, 11), T("vida", 21, 11),
        T("antorcha", 11, 7.8), T("antorcha", 21, 7.8),
        # secreto interno norte
        T("enemigo_arana", 16, 14, 270),
        T("armadura_placas", 14, 15), T("vida", 18, 15),
        T("municion_aceite", 18, 13),
        # cámara final: el centinela guarda el cañón adelantado
        T("enemigo_centinela", 23, 20, 270),
        T("enemigo_brumol", 22, 15, 90), T("enemigo_brumol", 30, 15, 90),
        T("enemigo_sombraulla", 30, 22, 270),
        T("enemigo_acolito", 21.5, 22.5, 270),
        T("enemigo_arana", 26, 17, 270),
        T("enemigo_arana", 24, 17, 270, dif=EXTRA),
        T("enemigo_acolito", 29, 19, 270, dif=EXTRA),
        T("enemigo_brumol", 26, 15, 270, dif=SOLO_CORONA),
        T("arma_canon", 29, 22.5),
        T("municion_nucleos", 21, 14.5), T("municion_nucleos", 31, 14.5),
        T("municion_nucleos", 31, 23), T("armadura_placas", 21, 23),
        T("vida", 26, 14.5), T("vida", 26, 23),
        T("antorcha", 21, 13.8), T("antorcha", 31, 13.8),
        # secreto interno este
        T("enemigo_sombraulla", 35, 19, 180),
        T("municion_nucleos", 37, 21), T("vida", 37, 17),
        T("municion_aceite", 33, 21),
    ]
    return construir_nivel("E1 Secreto La Bóveda Prohibida", 1, 6,
                           True, sectores, cosas, reglas,
                           reglas_arista)


# Ruta prevista por nivel (orden de salas/sigilos) para el jugador
# guionizado y el balance. Coordenadas de los puntos clave entre
# paréntesis; los secretos son opcionales y no bloquean la ruta.
RUTAS = {
    "e1m2": [
        "entrada (inicio 2,4.5; araña sola) -> puerta_cierre este",
        "cripta_sur -> cruzar foso_ceniza dano_5 (arañas) -> "
        "cripta_norte: incensario (17.5,9)",
        "puerta este -> galeria (arañas/brumol/acólito)",
        "camara_velo por el segmento de techo_trampa (32-34,12): "
        "sigilo de velo (34.5,14.5)",
        "puerta de velo (26-28,12) -> arena_sur -> arena (pilares)",
        "puerta norte -> sala_salida -> salida (26-28,34); "
        "alcoba oeste = teletransporte a la entrada (atajo)",
        "secretos: pared norte cripta_norte (14-16,12) placas; "
        "pared sur cripta_sur (16-18,0) virotes/cristales; "
        "pared este galeria (36,9-11) vida/cartuchos",
    ],
    "e1m3": [
        "entrada (inicio 5,2; cuervo) -> puerta_cierre norte",
        "nave_baja: cantor (13,18) tras acólitos = prioridad; "
        "ballesta (8,12)",
        "puerta este -> capilla_sur -> foso dano_10 -> capilla_norte: "
        "sigilo de ceniza (24.5,17.5)",
        "volver a nave_baja -> puerta norte -> vestibulo -> "
        "ascensor1 (6-10,26-30) a suelo 3",
        "galeria (cuervos + cantor) -> puerta de ceniza (7-9,40)",
        "coro (2 cantores) -> interruptor (2-4,52) abre puerta "
        "remota (12-15,52)",
        "ascensor2 a suelo 6 -> balcon: centinela -> salida "
        "(12-14,62); alcoba este = teletransporte a la capilla",
        "secretos: pared oeste nave (0,14-16) cetro; pared este "
        "galeria (16,34-36) placas; plataforma oeste del balcón "
        "-> secreto_balcon núcleos",
    ],
    "e1m4": [
        "entrada (inicio 2,4.5) -> puerta_cierre norte",
        "ala_oeste_sur: cetro (6,11.5) -> foso dano_20 -> "
        "ala_oeste_norte: sigilo de brasa (10.5,23)",
        "puerta de brasa (12,20-22) -> arena: verdugo (24,22) con "
        "cantor/cuervos/brumoles; interruptor sur (20-22,10) abre "
        "el atajo",
        "puerta este -> ala_este: segundo verdugo (35,18), "
        "sigilo de velo (31,23.5)",
        "puerta de velo sur (33-35,10) -> camara_final: tercer "
        "verdugo, cañón (38,2) -> salida este (40,3.5-5.5)",
        "atajo: pasillo sur entrada<->camara_final tras el "
        "interruptor de la arena (puerta remota tag 4)",
        "secretos: pared oeste ala_oeste_sur (0,14-16) placas; "
        "pared norte arena (21-23,26) núcleos; pared este "
        "ala_este (40,16-18) aceite/cristales",
    ],
    "e1m5": [
        "antesala (inicio 2,5): recoger munición/vida/cuero",
        "puerta norte -> capilla: verdugo+cantor guardan sigilo de "
        "ceniza (5.5,17.5) y cañón (12.5,12.5)",
        "puerta de ceniza este (16,4-6) -> pasillo_tele -> alcoba "
        "este: teletransporte de no retorno a la arena (42,2.5)",
        "arena: jefe_portero (42,19), pilares de cobertura, "
        "recogidas en esquinas; llamadas de acólitos al 60/30 %",
        "interruptor noreste (48-50,24) abre la puerta remota de "
        "salida (40-44,24); el flujo exige jefe derrotado",
        "camara_salida -> salida (41-43,31)",
        "secretos: pared oeste antesala (0,4-6) núcleos; pared "
        "este arena (54,12-14) vida/núcleos",
    ],
    "e1secreto": [
        "entrada (inicio 1.5,3.5; araña+acólito) -> puerta_cierre "
        "este",
        "sala_sur -> plataforma en ciclo sobre el foso dano_10 "
        "(o cruzar por la ceniza) -> sala_norte",
        "puerta noreste -> camara: centinela (23,20) guarda el "
        "cañón (29,22.5) + núcleos/placas -> salida (25-27,24)",
        "secretos internos: pared norte sala_norte (15-17,12) "
        "placas; pared este camara (32,18-20) núcleos",
        "al salir se regresa a E1M2 (siguiente del que se entró)",
    ],
}

NIVELES = [
    ("e1m2", e1m2), ("e1m3", e1m3), ("e1m4", e1m4),
    ("e1m5", e1m5), ("e1secreto", e1secreto),
]


def resumen(datos):
    """Conteo/HP por dificultad para el balance (jefe aparte)."""
    lineas = []
    for dif in DIFICULTADES:
        cosas = [c for c in datos["cosas"]
                 if not c["dificultades"] or dif in c["dificultades"]]
        enemigos = Counter(c["tipo"] for c in cosas
                           if c["tipo"] in HP)
        hp = sum(HP[t] * n for t, n in enemigos.items())
        recogidas = sum(1 for c in cosas if c["tipo"] not in HP
                        and c["tipo"] not in (
                            "inicio_jugador", "antorcha",
                            "destino_teletransporte", "jefe_portero"))
        lineas.append("  %s: %d enemigos, HP %d, %d recogidas"
                      % (dif, sum(enemigos.values()), hp, recogidas))
    vigia = Counter(c["tipo"] for c in datos["cosas"]
                    if c["tipo"] in HP
                    and (not c["dificultades"]
                         or "vigia" in c["dificultades"]))
    jefe = sum(1 for c in datos["cosas"] if c["tipo"] == "jefe_portero")
    lineas.append("  vigia por tipo: %s%s" % (
        ", ".join("%s×%d" % kv for kv in sorted(vigia.items())),
        " + jefe_portero×%d (HP de lógica)" % jefe if jefe else ""))
    return lineas


if __name__ == "__main__":
    for clave, construir in NIVELES:
        datos = construir()
        escribir_nivel(datos, "assets/levels/%s.json" % clave)
        print(datos["nombre"])
        for linea in resumen(datos):
            print(linea)
