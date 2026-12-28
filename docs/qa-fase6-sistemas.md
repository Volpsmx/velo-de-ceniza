# QA de sistemas — Fase 6

Fecha de las corridas: 2026-12-25. Herramienta:
`tools/qa_fase6_sistemas.py`; tests:
`tests/reference/test_fase6_sistemas.py`.

## Resumen ejecutivo

- **Campaña completa en cadena (E1M1→E4M5 + 4 niveles secretos,
  24 niveles, 4 jefes muertos y las 4 salidas secretas tomadas)
  demostrada en dos dificultades**: Novicio (corrida final,
  0 muertes, 2 reintentos por no-completado del bot) y Vigía
  (corrida completa anterior con el mismo código de juego,
  10 muertes y 14 reintentos; ver «Varianza del bot»).
- **Verdugo no se cerró en cadena**: episodio 1 completo
  (6/6, incluido el secreto y el Portero) y atasco en E2M1 con
  estado de entrada débil (vida 53,4, armadura 0 tras el jefe).
  E2M1 en Verdugo sí se completa con entrada razonable
  (vida 100/armadura 100 y vida 75/armadura 50, medido), así
  que no hay evidencia de nivel imposible; hay evidencia de
  que la transición de episodio con poca vida es muy dura y de
  que el bot no juega como un humano que repite el jefe para
  salir mejor.
- **Corona no se cerró**: 4 niveles (E1M1, E1SECRETO, E1M2,
  E1M3) y atasco en E1M4. Corona no estaba desbloqueada por
  juego (Verdugo no se completó); en la prueba se forzó solo
  en el perfil de QA registrando fin de campaña en Verdugo
  (`registrar_fin_campana`), sin tocar el perfil real ni el
  código de desbloqueo. El desbloqueo legal sigue siendo:
  completar la campaña en Verdugo.
- **Fuzzing**: ver sección propia; 0 violaciones en la corrida
  final tras corregir 3 errores reales.
- **Balance ajustado**: duración del veneno de araña y de la
  Madre de Arañas (antes/después medido abajo).
- Ningún nivel resultó trivial en Vigía: daño bruto por nivel
  entre 35,0 y 244,0, vida mínima global 5,03 y 10 muertes en
  la cadena completa. En Novicio hay niveles flojos con
  reliquias defensivas (E2SECRETO/E2M3/E2M4 con 0,0 de vida
  perdida en la corrida final), esperable en la dificultad
  fácil, pero la campaña Novicio aún acumula 2.627,4 de daño
  bruto y vida mínima 31,0.

## Método

- Bot guionizado que solo emite entradas por tick (moverse,
  mirar, disparar, usar, saltar, cambiar de arma). No edita
  estado, no usa invulnerabilidad ni teletransporte. Tiene
  ruta conocida por nivel y puntería al centro del blanco
  visible: sus tiempos y daño son un suelo optimista, no
  tiempos humanos. Reacción de 66 ms (línea de vista
  recalculada cada 4 ticks).
- Flujo de campaña idéntico a `src/main.gd`: semilla base
  20261224; semilla de nivel
  `20261224 + episodio*100003 + indice*101 + (7001 si secreto)
  + indice_dificultad*17`; salida secreta directa al secreto
  sin carta (origen: E1 tras M1; E2–E4 tras M2); carta tras
  nivel normal no final y tras secreto; reliquia tras M5;
  al siguiente episodio viajan estado y reliquias, cartas
  vacías; sigilos no viajan. Ofertas de cartas/reliquias con
  las mismas semillas que `main.gd` y elección por preferencia
  determinista registrada en la herramienta.
- Reintento tras muerte/no-completado: mismo estado y semilla
  de entrada, variante de bot distinta (como un humano que
  reintenta), hasta 16 intentos por nivel.
- «Daño bruto» = daño entrante antes de resistencia, escudo y
  armadura (envoltura sobre `danar_jugador`). «Vida perdida» =
  `sim.dano_recibido`, solo vida efectivamente perdida.
  «Secretos» en tablas = sectores secreto encontrados, no
  salidas secretas; las 4 salidas secretas se tomaron en las
  campañas completas. «Eliminados/total» puede superar los
  enemigos de mapa por invocaciones, huevos y resurrecciones.
- El bot sobrescribe el yaw cada tick según ruta/combate, así
  que la campaña simulada **no depende del ángulo inicial de
  E1M1** (spawn `[5, 2]`, ángulo 90, sin cambios durante el
  trabajo; ningún archivo ajeno a este frente cambió después
  de las 21:40 UTC del 2026-12-25 en la comprobación final).

## Varianza del bot (honestidad de la evidencia)

La cadena es muy sensible al estado de entrada de cada nivel:
pequeños cambios de táctica del bot cambian vida/munición de
salida y una cadena que cerraba puede atascarse dos episodios
después, sin que cambie el código del juego. Medido:

- Vigía, corrida completa (mismo código de juego y mismo
  balance de veneno que la corrida final): 24/24, 10 muertes,
  14 reintentos, 3.318,12 s de bot, daño bruto 3.030,99,
  vida mínima global 5,03. Es la tabla «Vigía (cadena
  completa)» de abajo.
- Vigía, repetición final con ajustes posteriores de táctica
  del bot (tope de umbral de vida en arena de jefe, distancia
  mínima del cañón 9,5→12 m, disciplina de gatillo, estilos de
  reintento): 18/24 y atasco en E4M1 con entrada
  vida 108,0/armadura 13,0. E4M1–E4M5 sí se completaron en la
  cadena completa anterior, así que el atasco es del bot y de
  su estado de entrada, no un nivel imposible.
- Por eso la afirmación defendible es: la campaña es
  completable en cadena en Novicio y Vigía con entradas
  legales por tick; en Verdugo/Corona el bot actual no la
  cierra y no se afirma que un humano no pueda.

## Campañas

### Novicio (corrida final)

| Nivel | Intento | t bot (s) | Daño bruto | Vida perdida | Vida mín | Vida/arm. salida | Mun. c/v/cr/a/n | Elim. | Secretos | Recog. | Prec. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| E1M1 | 0 | 196,2 | 129,0 | 91,8 | 46,7 | 86,2/89,5 | 36/72/17/50/4 | 14/16 | 2/2 | 18/24 | 56 % |
| E1SECRETO | 0 | 91,9 | 41,8 | 20,9 | 79,1 | 100,0/68,6 | 42/96/13/100/12 | 15/16 | 1/2 | 9/21 | 65 % |
| E1M2 | 0 | 101,0 | 127,8 | 67,4 | 80,3 | 96,0/43,0 | 48/96/18/174/12 | 19/22 | 0/3 | 10/26 | 54 % |
| E1M3 | 0 | 183,3 | 30,8 | 20,5 | 79,5 | 100,0/100,0 | 30/84/24/154/12 | 21/26 | 0/3 | 7/33 | 58 % |
| E1M4 | 0 | 178,3 | 193,2 | 106,4 | 31,0 | 100,0/100,0 | 36/84/60/238/14 | 21/24 | 0/3 | 17/33 | 68 % |
| E1M5 | 0 | 112,8 | 36,4 | 18,2 | 88,8 | 100,0/100,0 | 42/48/40/200/20 | 14/17 | 0/2 | 11/35 | 73 % |
| E2M1 | 0 | 86,7 | 100,0 | 41,8 | 58,2 | 100,0/68,8 | 36/36/39/200/20 | 14/17 | 0/3 | 5/21 | 62 % |
| E2M2 | 0 | 108,7 | 103,8 | 33,7 | 91,3 | 125,0/100,0 | 48/60/39/200/20 | 14/18 | 1/3 | 9/22 | 61 % |
| E2SECRETO | 0 | 64,1 | 18,0 | 0,0 | 100,0 | 100,0/100,0 | 54/48/40/200/20 | 13/15 | 0/2 | 5/22 | 62 % |
| E2M3 | 0 | 176,2 | 35,0 | 0,0 | 100,0 | 100,0/100,0 | 36/48/40/200/20 | 24/27 | 0/3 | 3/34 | 62 % |
| E2M4 | 0 | 138,0 | 70,5 | 4,2 | 97,8 | 100,0/95,8 | 24/36/40/198/20 | 20/25 | 0/3 | 8/31 | 66 % |
| E2M5 | 0 | 100,4 | 112,7 | 50,1 | 49,9 | 74,8/93,7 | 18/36/28/171/20 | 11/13 | 0/2 | 6/34 | 65 % |
| E3M1 | 0 | 129,6 | 39,7 | 2,2 | 74,8 | 125,0/91,5 | 0/36/40/146/20 | 18/24 | 0/3 | 10/32 | 69 % |
| E3M2 | 0 | 104,1 | 80,0 | 26,5 | 123,5 | 150,0/65,0 | 18/0/40/145/20 | 14/18 | 1/3 | 5/20 | 74 % |
| E3SECRETO | 0 | 79,2 | 39,7 | 5,8 | 119,2 | 125,0/100,0 | 12/24/40/145/20 | 10/14 | 0/2 | 5/21 | 69 % |
| E3M3 | 0 | 90,4 | 177,5 | 55,9 | 77,8 | 125,0/44,1 | 6/24/40/150/20 | 15/18 | 0/3 | 8/20 | 64 % |
| E3M4 | 0 | 198,0 | 68,6 | 11,6 | 116,5 | 125,0/100,0 | 6/0/39/139/20 | 20/24 | 0/3 | 9/31 | 82 % |
| E3M5 | 0 | 126,8 | 79,8 | 6,7 | 118,3 | 125,0/93,3 | 18/12/20/111/20 | 13/14 | 0/2 | 9/38 | 58 % |
| E4M1 | 1 | 261,4 | 219,4 | 55,1 | 97,5 | 122,8/100,0 | 0/12/29/118/20 | 22/24 | 0/3 | 16/32 | 72 % |
| E4M2 | 0 | 199,9 | 244,8 | 47,6 | 101,0 | 104,0/54,9 | 0/12/36/10/20 | 17/22 | 1/3 | 9/29 | 59 % |
| E4SECRETO | 0 | 84,6 | 108,4 | 29,0 | 98,2 | 125,0/100,0 | 0/0/33/9/20 | 11/14 | 0/2 | 6/22 | 76 % |
| E4M3 | 0 | 141,4 | 155,4 | 31,5 | 123,0 | 150,0/100,0 | 18/0/33/53/20 | 14/17 | 0/3 | 12/19 | 66 % |
| E4M4 | 0 | 116,4 | 249,4 | 90,5 | 86,8 | 109,5/97,8 | 6/0/38/42/20 | 11/15 | 0/3 | 7/20 | 75 % |
| E4M5 | 1 | 131,7 | 165,9 | 53,9 | 73,4 | 73,4/48,4 | 12/0/24/91/20 | 8/9 | 0/2 | 9/38 | 74 % |

Resumen novicio: completada=True, niveles OK 24/24, muertes 0, reintentos 2, tiempo bot 3201,2 s, daño bruto 2627,4, vida perdida 871,1, eliminados 373/449, secretos de sector 6/63, recogidas 213/658, disparos/impactos 3999/2656, vida mínima global 30,96, vida/armadura final 73,4/48,4, munición final {'cartuchos': 12, 'virotes': 0, 'cristales': 24, 'aceite': 91, 'nucleos': 20}.

| Episodio | Niveles | t bot (s) | Daño bruto | Elim. | Secretos | Vida/arm. salida |
|---|---:|---:|---:|---:|---:|---|
| 1 | 6 | 863,5 | 558,9 | 104/121 | 3/15 | 100,0/100,0 |
| 2 | 6 | 674,2 | 440,0 | 96/115 | 1/16 | 74,8/93,7 |
| 3 | 6 | 728,1 | 485,3 | 90/112 | 1/16 | 125,0/93,3 |
| 4 | 6 | 935,4 | 1143,3 | 83/101 | 1/16 | 73,4/48,4 |

Elecciones: tras E1SECRETO carta sangre_vigia; tras E1M2 carta piel_piedra; tras E1M3 carta bolsillos_hondos; tras E1M4 carta piel_piedra; tras E1M5 reliquia escudo_umbral; tras E2M1 carta sangre_vigia; tras E2SECRETO carta segundo_aliento; tras E2M3 carta velo_ligero; tras E2M4 carta segundo_aliento; tras E2M5 reliquia corazon_piedra; tras E3M1 carta sangre_vigia; tras E3SECRETO carta piel_piedra; tras E3M3 carta segundo_aliento; tras E3M4 carta corazon_brasa; tras E3M5 reliquia moneda_cuervo; tras E4M1 carta corazon_brasa; tras E4SECRETO carta sangre_vigia; tras E4M3 carta sangre_vigia; tras E4M4 carta segundo_aliento; tras E4M5 reliquia frasco_antiveneno.

Daño bruto por fuente (niveles OK): verdugo 784,0, aplastamiento 584,0, acolito 385,0, brumol 214,2, centinela 168,0, vharok_heraldo 141,4, cuervo 126,0, veneno 84,9, sombraulla 68,6, cetro 26,8, madre_aranas 22,4, suelo_danino 22,2.

### Vigía (cadena completa)

| Nivel | Intento | t bot (s) | Daño bruto | Vida perdida | Vida mín | Vida/arm. salida | Mun. c/v/cr/a/n | Elim. | Secretos | Recog. | Prec. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| E1M1 | 0 | 229,7 | 123,0 | 88,7 | 46,3 | 86,3/90,0 | 24/48/23/100/4 | 14/16 | 2/2 | 17/24 | 54 % |
| E1SECRETO | 0 | 84,5 | 65,2 | 32,6 | 72,4 | 97,4/82,4 | 36/72/29/166/12 | 15/16 | 1/2 | 12/19 | 73 % |
| E1M2 | 0 | 107,7 | 118,0 | 56,5 | 71,8 | 100,0/50,0 | 54/72/35/162/12 | 19/22 | 0/3 | 12/24 | 55 % |
| E1M3 | 0 | 156,3 | 36,0 | 24,0 | 82,7 | 100,0/100,0 | 42/96/40/195/12 | 19/26 | 0/3 | 9/31 | 66 % |
| E1M4 | 0 | 171,3 | 216,0 | 96,2 | 39,1 | 83,5/100,0 | 30/84/40/190/12 | 17/24 | 0/3 | 12/31 | 63 % |
| E1M5 | 0 | 116,5 | 60,0 | 30,0 | 78,5 | 95,0/100,0 | 30/60/57/235/22 | 13/17 | 0/2 | 11/33 | 75 % |
| E2M1 | 1 | 80,4 | 93,0 | 46,5 | 63,5 | 95,0/53,5 | 24/36/40/196/20 | 14/17 | 0/3 | 4/20 | 71 % |
| E2M2 | 0 | 94,6 | 88,0 | 51,5 | 68,5 | 118,5/17,0 | 36/36/39/181/20 | 14/18 | 1/3 | 7/22 | 70 % |
| E2SECRETO | 0 | 66,8 | 38,0 | 21,0 | 91,0 | 100,0/0,0 | 42/36/36/200/20 | 13/15 | 0/2 | 6/21 | 68 % |
| E2M3 | 4 | 243,1 | 202,3 | 165,0 | 5,0 | 60,0/100,0 | 30/24/40/200/20 | 25/27 | 0/3 | 13/33 | 56 % |
| E2M4 | 0 | 159,4 | 150,2 | 75,1 | 69,5 | 110,0/24,9 | 18/12/40/192/20 | 22/25 | 0/3 | 10/30 | 64 % |
| E2M5 | 2 | 142,9 | 115,0 | 65,0 | 45,0 | 100,0/100,0 | 12/12/40/197/20 | 11/13 | 0/2 | 11/33 | 61 % |
| E3M1 | 0 | 152,4 | 112,3 | 56,2 | 79,4 | 120,0/43,8 | 6/24/40/148/20 | 20/24 | 0/3 | 12/32 | 65 % |
| E3M2 | 0 | 91,5 | 113,0 | 69,2 | 69,8 | 94,8/0,0 | 12/36/38/124/20 | 13/18 | 1/3 | 6/20 | 75 % |
| E3SECRETO | 0 | 72,3 | 35,0 | 35,0 | 59,8 | 125,0/100,0 | 12/48/40/106/20 | 11/14 | 0/2 | 7/21 | 84 % |
| E3M3 | 0 | 100,7 | 187,2 | 93,6 | 86,4 | 106,4/6,4 | 0/36/39/177/20 | 15/18 | 0/3 | 6/20 | 55 % |
| E3M4 | 0 | 190,4 | 145,0 | 105,9 | 71,0 | 72,7/100,0 | 6/24/40/154/20 | 19/24 | 0/3 | 11/31 | 82 % |
| E3M5 | 0 | 136,5 | 138,0 | 69,0 | 71,7 | 103,7/36,0 | 18/24/25/62/20 | 13/14 | 0/2 | 12/37 | 50 % |
| E4M1 | 3 | 234,3 | 71,0 | 47,3 | 57,0 | 125,0/100,0 | 30/12/25/52/20 | 21/24 | 0/3 | 12/32 | 78 % |
| E4M2 | 0 | 194,4 | 221,0 | 121,0 | 52,0 | 125,0/100,0 | 6/24/37/81/20 | 18/22 | 1/3 | 14/29 | 81 % |
| E4SECRETO | 1 | 67,7 | 136,0 | 68,0 | 80,0 | 125,0/100,0 | 0/0/39/131/20 | 12/14 | 0/2 | 11/22 | 80 % |
| E4M3 | 1 | 156,7 | 215,0 | 107,5 | 60,5 | 125,0/100,0 | 0/24/38/102/20 | 14/17 | 0/3 | 14/19 | 77 % |
| E4M4 | 2 | 142,8 | 244,0 | 122,0 | 63,0 | 115,0/100,0 | 6/0/40/94/19 | 12/15 | 0/3 | 12/19 | 88 % |
| E4M5 | 0 | 125,0 | 108,8 | 54,4 | 60,6 | 85,6/60,0 | 12/12/30/194/20 | 8/9 | 0/2 | 11/37 | 74 % |

Resumen vigia: completada=True, niveles OK 24/24, muertes 10, reintentos 14, tiempo bot 3318,1 s, daño bruto 3031,0, vida perdida 1701,1, eliminados 372/449, secretos de sector 6/63, recogidas 252/640, disparos/impactos 4071/2833, vida mínima global 5,03, vida/armadura final 85,6/60,0, munición final {'cartuchos': 12, 'virotes': 12, 'cristales': 30, 'aceite': 194, 'nucleos': 20}.

| Episodio | Niveles | t bot (s) | Daño bruto | Elim. | Secretos | Vida/arm. salida |
|---|---:|---:|---:|---:|---:|---|
| 1 | 6 | 866,0 | 618,2 | 97/121 | 3/15 | 95,0/100,0 |
| 2 | 6 | 787,3 | 686,5 | 99/115 | 1/16 | 100,0/100,0 |
| 3 | 6 | 744,0 | 730,5 | 91/112 | 1/16 | 103,7/36,0 |
| 4 | 6 | 920,9 | 995,9 | 85/101 | 1/16 | 85,6/60,0 |

Elecciones: tras E1SECRETO carta corazon_brasa; tras E1M2 carta segundo_aliento; tras E1M3 carta corazon_brasa; tras E1M4 carta bolsillos_hondos; tras E1M5 reliquia manto_ceniza; tras E2M1 carta sangre_vigia; tras E2SECRETO carta segundo_aliento; tras E2M3 carta sangre_vigia; tras E2M4 carta piel_piedra; tras E2M5 reliquia corazon_piedra; tras E3M1 carta segundo_aliento; tras E3SECRETO carta sangre_vigia; tras E3M3 carta punteria_firme; tras E3M4 carta segundo_aliento; tras E3M5 reliquia moneda_cuervo; tras E4M1 carta piel_piedra; tras E4SECRETO carta segundo_aliento; tras E4M3 carta segundo_aliento; tras E4M4 carta escopeta_consagrada; tras E4M5 reliquia escudo_umbral.

Daño bruto por fuente (niveles OK): verdugo 945,0, aplastamiento 657,0, acolito 640,0, brumol 216,0, sombraulla 140,0, centinela 120,0, cuervo 108,0, vharok_heraldo 80,0, veneno 79,3, cetro 28,9, suelo_danino 16,8.

Perfil final de esa corrida: campaña completada en Vigía,
los 4 secretos encontrados, Corona no desbloqueada.

### Vigía (repetición final, atasco del bot en E4M1)

| Nivel | Intento | t bot (s) | Daño bruto | Vida perdida | Vida mín | Vida/arm. salida | Mun. c/v/cr/a/n | Elim. | Secretos | Recog. | Prec. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| E1M1 | 0 | 229,7 | 123,0 | 88,7 | 46,3 | 86,3/90,0 | 24/48/23/100/4 | 14/16 | 2/2 | 17/24 | 54 % |
| E1SECRETO | 0 | 84,5 | 65,2 | 32,6 | 72,4 | 97,4/82,4 | 36/72/29/166/12 | 15/16 | 1/2 | 12/19 | 73 % |
| E1M2 | 0 | 107,7 | 118,0 | 56,5 | 71,8 | 100,0/50,0 | 54/72/35/162/12 | 19/22 | 0/3 | 12/24 | 55 % |
| E1M3 | 0 | 156,3 | 36,0 | 24,0 | 82,7 | 100,0/100,0 | 42/96/40/195/12 | 19/26 | 0/3 | 9/31 | 66 % |
| E1M4 | 0 | 171,3 | 216,0 | 96,2 | 39,1 | 83,5/100,0 | 30/84/40/190/12 | 17/24 | 0/3 | 12/31 | 63 % |
| E1M5 | 0 | 107,0 | 90,0 | 45,0 | 70,0 | 90,0/65,0 | 42/60/57/235/18 | 13/17 | 0/2 | 10/33 | 76 % |
| E2M1 | 0 | 142,8 | 117,7 | 75,2 | 39,8 | 89,8/44,0 | 48/48/40/185/18 | 14/17 | 0/3 | 8/20 | 71 % |
| E2M2 | 1 | 110,8 | 117,9 | 84,9 | 62,9 | 125,0/100,0 | 60/48/39/150/18 | 14/18 | 1/3 | 10/22 | 54 % |
| E2SECRETO | 0 | 73,2 | 29,0 | 22,0 | 85,0 | 100,0/93,0 | 54/48/40/132/20 | 13/15 | 0/2 | 7/21 | 75 % |
| E2M3 | 4 | 215,2 | 131,0 | 73,0 | 51,0 | 61,0/100,0 | 24/36/40/179/20 | 22/27 | 0/3 | 9/33 | 35 % |
| E2M4 | 2 | 162,6 | 198,3 | 126,7 | 0,4 | 125,0/38,3 | 0/36/40/150/20 | 21/25 | 0/3 | 14/30 | 57 % |
| E2M5 | 3 | 133,2 | 156,0 | 123,7 | 13,0 | 38,0/56,0 | 12/48/21/138/20 | 11/13 | 0/2 | 9/33 | 47 % |
| E3M1 | 0 | 149,3 | 87,2 | 63,1 | 28,7 | 124,9/46,7 | 12/60/15/83/20 | 18/24 | 0/3 | 13/32 | 66 % |
| E3M2 | 0 | 118,8 | 203,0 | 156,3 | 23,6 | 43,6/100,0 | 0/24/21/39/20 | 14/18 | 1/3 | 6/20 | 54 % |
| E3SECRETO | 0 | 81,7 | 115,2 | 57,6 | 17,6 | 86,0/100,0 | 0/0/24/39/20 | 11/14 | 0/2 | 8/21 | 72 % |
| E3M3 | 3 | 139,9 | 250,2 | 150,2 | 55,8 | 85,8/0,0 | 0/0/24/58/20 | 14/18 | 0/3 | 9/20 | 63 % |
| E3M4 | 12 | 310,4 | 84,2 | 59,4 | 75,8 | 125,0/100,0 | 6/0/38/10/20 | 19/24 | 0/3 | 16/31 | 45 % |
| E3M5 | 0 | 185,9 | 184,0 | 92,0 | 75,0 | 108,0/13,0 | 12/24/18/42/20 | 13/14 | 0/2 | 17/37 | 33 % |

Resumen vigia: completada=False, niveles OK 18/24, muertes 33, reintentos 41, tiempo bot 2680,2 s, daño bruto 2321,7, vida perdida 1427,0, eliminados 281/348, secretos de sector 5/47, recogidas 198/482, disparos/impactos 2908/1572, vida mínima global 0,40, vida/armadura final 108,0/13,0, munición final {'cartuchos': 12, 'virotes': 24, 'cristales': 18, 'aceite': 41.83333333333526, 'nucleos': 20}.

| Episodio | Niveles | t bot (s) | Daño bruto | Elim. | Secretos | Vida/arm. salida |
|---|---:|---:|---:|---:|---:|---|
| 1 | 6 | 856,6 | 648,2 | 97/121 | 3/15 | 90,0/65,0 |
| 2 | 6 | 837,7 | 749,9 | 95/115 | 1/16 | 38,0/56,0 |
| 3 | 6 | 985,9 | 923,7 | 89/112 | 1/16 | 108,0/13,0 |

Elecciones: tras E1SECRETO carta corazon_brasa; tras E1M2 carta segundo_aliento; tras E1M3 carta corazon_brasa; tras E1M4 carta bolsillos_hondos; tras E1M5 reliquia manto_ceniza; tras E2M1 carta sangre_vigia; tras E2SECRETO carta segundo_aliento; tras E2M3 carta sangre_vigia; tras E2M4 carta piel_piedra; tras E2M5 reliquia corazon_piedra; tras E3M1 carta segundo_aliento; tras E3SECRETO carta sangre_vigia; tras E3M3 carta punteria_firme; tras E3M4 carta segundo_aliento; tras E3M5 reliquia moneda_cuervo.

Daño bruto por fuente (niveles OK): acolito 660,0, aplastamiento 511,0, verdugo 315,0, brumol 252,0, veneno 222,2, cuervo 144,0, sombraulla 112,0, centinela 60,0, madre_aranas 32,0, suelo_danino 13,5.

### Verdugo (parcial: episodio 1 completo, atasco en E2M1)

| Nivel | Intento | t bot (s) | Daño bruto | Vida perdida | Vida mín | Vida/arm. salida | Mun. c/v/cr/a/n | Elim. | Secretos | Recog. | Prec. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| E1M1 | 0 | 222,4 | 99,0 | 63,8 | 42,7 | 86,2/93,5 | 12/72/30/100/4 | 14/16 | 2/2 | 17/24 | 52 % |
| E1SECRETO | 7 | 109,8 | 155,7 | 77,9 | 47,5 | 83,3/100,0 | 18/96/35/200/12 | 18/19 | 1/2 | 13/19 | 60 % |
| E1M2 | 0 | 103,8 | 200,4 | 100,4 | 76,1 | 107,9/0,0 | 18/96/32/200/12 | 23/26 | 0/3 | 11/24 | 59 % |
| E1M3 | 0 | 214,4 | 54,6 | 50,3 | 71,4 | 100,0/100,0 | 30/120/40/171/12 | 28/32 | 0/3 | 15/31 | 45 % |
| E1M4 | 0 | 222,3 | 357,9 | 191,8 | 2,2 | 77,9/77,9 | 48/108/40/97/12 | 28/32 | 0/3 | 17/31 | 66 % |
| E1M5 | 7 | 161,1 | 336,7 | 174,5 | 28,4 | 53,4/0,0 | 60/0/40/163/15 | 18/21 | 0/2 | 16/33 | 46 % |

Resumen verdugo: completada=False, niveles OK 6/24, muertes 29, reintentos 30, tiempo bot 1034,0 s, daño bruto 1204,3, vida perdida 658,7, eliminados 129/146, secretos de sector 3/15, recogidas 89/162, disparos/impactos 1165/627, vida mínima global 2,20, vida/armadura final 53,4/0,0, munición final {'cartuchos': 60, 'virotes': 0, 'cristales': 40, 'aceite': 162.9999999999987, 'nucleos': 15}.

| Episodio | Niveles | t bot (s) | Daño bruto | Elim. | Secretos | Vida/arm. salida |
|---|---:|---:|---:|---:|---:|---|
| 1 | 6 | 1034,0 | 1204,3 | 129/146 | 3/15 | 53,4/0,0 |

Elecciones: tras E1SECRETO carta sangre_vigia; tras E1M2 carta escopeta_consagrada; tras E1M3 carta segundo_aliento; tras E1M4 carta sangre_vigia; tras E1M5 reliquia moneda_cuervo.

Daño bruto por fuente (niveles OK): acolito 429,0, aplastamiento 146,0, brumol 140,4, verdugo 136,5, portero 130,0, sombraulla 127,4, centinela 39,0, cuervo 31,2, veneno 19,5, suelo_danino 5,3.

### Corona (parcial, forzada solo en perfil de QA; atasco en E1M4)

| Nivel | Intento | t bot (s) | Daño bruto | Vida perdida | Vida mín | Vida/arm. salida | Mun. c/v/cr/a/n | Elim. | Secretos | Recog. | Prec. |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| E1M1 | 0 | 252,3 | 223,4 | 164,4 | 34,2 | 100,0/72,8 | 24/48/18/100/4 | 14/16 | 2/2 | 21/24 | 57 % |
| E1SECRETO | 2 | 78,6 | 176,0 | 103,2 | 20,8 | 95,8/100,0 | 48/48/18/83/12 | 19/20 | 1/2 | 12/19 | 74 % |
| E1M2 | 0 | 135,8 | 193,0 | 111,2 | 44,0 | 90,3/44,7 | 36/48/28/200/12 | 24/27 | 0/3 | 15/24 | 56 % |
| E1M3 | 0 | 194,7 | 80,0 | 53,3 | 94,0 | 125,0/100,0 | 60/60/40/135/12 | 29/33 | 0/3 | 16/31 | 60 % |

Resumen corona: completada=False, niveles OK 4/24, muertes 18, reintentos 18, tiempo bot 661,4 s, daño bruto 672,4, vida perdida 432,1, eliminados 86/96, secretos de sector 3/10, recogidas 64/98, disparos/impactos 617/369, vida mínima global 20,80, vida/armadura final 125,0/100,0, munición final {'cartuchos': 60, 'virotes': 60, 'cristales': 40, 'aceite': 135.41666666665932, 'nucleos': 12}.

| Episodio | Niveles | t bot (s) | Daño bruto | Elim. | Secretos | Vida/arm. salida |
|---|---:|---:|---:|---:|---:|---|
| 1 | 4 | 661,4 | 672,4 | 86/96 | 3/10 | 125,0/100,0 |

Elecciones: tras E1SECRETO carta segundo_aliento; tras E1M2 carta sangre_vigia; tras E1M3 carta manos_rapidas.

Daño bruto por fuente (niveles OK): acolito 304,0, aplastamiento 146,0, centinela 96,0, brumol 57,6, sombraulla 44,8, veneno 24,0.

Perfil final de la corrida conjunta: completada en Novicio;
Corona desbloqueada solo por el forzado en el perfil de QA
(fin de campaña en Verdugo registrado en prueba).

## Fuzzing y anti-soft-lock

Corrida final: **240 partidas** (60 por dificultad,
10 por cada uno de los 24 niveles), **432.000 ticks/órdenes**
aleatorias deterministas (semilla de partida
`20261225 + i*1000003`, registrada en el JSON de la herramienta;
órdenes por tramos de 5–30 ticks con extremos finitos y cambios
de arma incluso no poseídas; estado/progresión inicial aleatorio
válido), **125.325.076 invariantes comprobados**,
**40 guardados ida/vuelta** (snapshot → códec real
→ decodificar → restaurar → snapshot canónico idéntico →
re-guardar byte a byte idéntico → seguir con las mismas órdenes
con eventos idénticos por tick), **24 comprobaciones
de determinismo** (misma semilla y órdenes en dos sims, hash del
snapshot canónico idéntico), 195 muertes,
0 completados y **0 violaciones**.

Invariantes por tick: vida/armadura/munición/recursos en rango y
nunca sobre el máximo; arma y sigilos válidos; veneno coherente;
jugador y enemigos finitos y dentro de sector válido; enemigos en
estados/modos de vuelo válidos, vida en rango y resurrecciones
acotadas; jefe con fase/escudo/huevos coherentes; destructibles y
proyectiles finitos; puertas/móviles/paredes secretas en rango;
sin NaN ni infinitos (también recursivo en el snapshot en la
comprobación profunda).

Eventos más cubiertos: disparo 22490, enemigo_danado 6052, impacto_pared 4607, enemigo_prepara_ataque 3223, jugador_danado 2869, arma_baja 1796, arma_sube 1790, veneno_tick 1789, enemigo_dispara 1667, impacto_aire 1414, movil_llega 1360, enemigo_despierta 1023, explosion 792, recarga_inicio 344, recogida 338, escudo_absorbe 323, secreto_cercano 317, enemigo_falla 246.

Análisis anti-soft-lock estático de los 24 niveles:
**435 invariantes, 0 violaciones**.
Comprueba compilador sin avisos, exactamente una salida normal,
salida secreta solo en el nivel origen esperado, destinos de
ascensor/interruptor/techo trampa/plataforma/teletransporte por
tag, puertas de sigilo con tag 1–3 y alcanzabilidad en grafo de
sectores con sigilos progresivos de salida, salida secreta,
sectores secreto (≥2 por nivel), sigilos y jefes.

## Errores reales encontrados y corregidos

1. **`mover_circulo` atravesaba paredes con deltas grandes**
   (fuzz, E1M3). Desde `(9,34, 7,65)` con radio 0,35, un delta
   `(0, 0,7)` dejaba la entidad en `(9,34, 8,35)`, fuera de
   todo sector: se aplicaba todo el delta y el empuje de
   salida quedaba al otro lado de la linedef. Arreglo en
   `src/world/world_model.gd` y espejo
   `tests/reference/velo_reference.py`: subpasos de
   ≤ `radio/2`, máximo 32. Después, ese delta deja la entidad
   en `(9,34, 7,65)`, sector válido. Regresión:
   `TestMoverCirculoSinTunel`.
2. **Snapshot sin el enfriamiento de `secreto_cercano`**
   (fuzz, E2M2): al cargar se re-emitía el aviso y los eventos
   divergían al tick siguiente. Arreglo en
   `src/combat/combat_sim.gd` y espejo `velo_combate.py`:
   se guarda/restaura `secreto_ultimo_aviso` (con defecto
   vacío para snapshots viejos). Regresión:
   `TestSnapshotSecretoCercano`.
3. **Snapshot truncaba el aceite fraccionario** (fuzz, E4M4):
   aceite 44,74999999999954 volvía como 44 porque al restaurar
   toda la munición se convertía a entero; el aceite es
   continuo (incensario, 5/s). Arreglo en GDScript y espejo:
   aceite como `float`, resto como `int`. Regresión:
   `TestSnapshotAceite`.

## Balance ajustado: veneno de araña y Madre de Arañas

Motivo medido: en cadena Vigía el bot llegaba a E2M5 con
entrada real (vida 120/125, armadura 32,4) y las 16 variantes
morían; el veneno aportaba 40,4–84,3 de daño por intento. En
Novicio, E2M5 se completaba con vida mínima global de campaña
0,79 en ese nivel: el veneno era el pico incluso en fácil.
La araña aplicaba 6 dps durante 240 ticks (24 de daño total
por mordida, refrescable) y la Madre 6/8/10 dps durante
240/240/300 ticks (24/32/50 por aplicación), además del daño
directo del área.

Cambio (GDScript y espejo Python, constantes idénticas):

- Araña común: `veneno_ticks` 240→150 (total 24→15).
  `src/enemies/enemy_catalog.gd`,
  `tests/reference/velo_combate.py`.
- Madre de Arañas: fase 1 240→180 ticks (24→18), fase 2
  240→180 (32→24), fase 3 300→210 (50→35).
  `src/bosses/boss_catalog.gd`,
  `tests/reference/velo_progresion.py`.
- Test actualizado: `test_fase4_reference.py` espera 150.

Antes/después en E2M5 Vigía aislado, misma entrada real y
semilla, variantes 0–7: antes 0/8 completadas (Madre viva a
7,87–271,77 HP o muerta con el jugador muerto por veneno);
después 1/8 (variante 2: completado en 130,07 s, daño bruto
140,9, vida de salida 37,1) y en cadena Vigía E2M5 se
completó en el intento 2 (vida mínima 45,0). En Novicio final
E2M5: daño bruto 112,7, vida mínima 49,9, salida 74,8/93,7,
frente a vida mínima 0,79 antes del ajuste. Sigue siendo un
nivel duro; no se volvió trivial.

Sin otros cambios de balance: Verdugo/Corona no se cerraron
por el bot, pero tampoco se demostró imposibilidad (niveles
de atasco completados con entradas razonables o en otras
cadenas), así que no se tocó más balance a ciegas.

## Economía y trivialidad

Enemigos+jefes de mapa y suministros por dificultad (24
niveles): Novicio/Vigía 438 enemigos y 37.795 HP; Verdugo
540 (+23,3 %) y 44.835 HP; Corona 549 y 45.505 HP, sin
suministros extra frente a Vigía. La campaña Vigía completa
terminó con vida/armadura 85,6/60,0 y munición
12/12/30/194/20 tras eliminar 372/449 y recoger 252/640: no
hay hambruna de recursos ni sobra trivial. Secretos de
sector encontrados: 6/63 en Novicio y Vigía (el bot no busca
paredes secretas; las 4 salidas secretas sí se tomaron).

## Limitaciones

- Bot con ruta conocida y puntería al centro: suelo de
  tiempo/daño, no dificultad humana. Su varianza entre
  cadenas es alta (ver arriba).
- Fuzzing con órdenes aleatorias finitas: no se inyectan
  NaN/infinitos en la entrada porque la entrada real de
  ratón/joystick es finita; los invariantes sí comprueban que
  el estado nunca produce NaN/infinitos.
- El snapshot no guarda dificultad/progresión; al restaurar
  en QA se crea la sim con la misma dificultad, progresión y
  estado de entrada, como el flujo de campaña.
- Godot headless no verifica render, captura de ratón,
  escala/pivotes de sprites, layout, feel ni rendimiento.
- Corona forzada solo en perfil de QA (ver resumen); no es
  evidencia de desbloqueo por juego.

## Comandos ejecutados (corridas finales)

```bash
cd ~/workspace/velo-de-ceniza
python3 -u tools/qa_fase6_sistemas.py campana \
  --dificultades novicio,vigia,verdugo,corona \
  --json /tmp/qa_campanas_final2.json   # 536,4 s QA, exit 1
                                        # (Verdugo/Corona sin cerrar)
python3 -u tools/qa_fase6_sistemas.py campana \
  --dificultades vigia --json /tmp/qa_vigia35.json
                                        # cadena Vigía completa
python3 -u tools/qa_fase6_sistemas.py fuzz \
  --partidas 240 --ticks 1800 --json /tmp/qa_fuzz_final.json
cd tests/reference && python3 -m unittest test_fase6_sistemas -v
~/workspace/tools/godot-4.2.2/Godot_v4.2.2-stable_linux.x86_64 \
  --headless --path . --import
~/workspace/tools/godot-4.2.2/Godot_v4.2.2-stable_linux.x86_64 \
  --headless --path . --quit-after 180
```

Godot headless: importación exit 0 (avisos de cursor
personalizado y Blend sin ruta); arranque de 180 frames
exit 0, sin errores de script GDScript; solo errores del
render dummy headless (`mesh_get_surface_count`, 17 veces),
mouse no soportado y recursos en uso al salir.
