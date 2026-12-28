# 12 — Validación Fase 4: bestiario, jefes y progresión

Fase 4 sobre la Fase 3 aprobada: bestiario completo de 8, jefe del
episodio 1 jugable con fases, cartas/reliquias entre niveles,
dificultades aplicadas y episodio 1 completo (E1M1–E1M5 + nivel
secreto). Sin campaña de 20 niveles (Fase 5) y sin QA final (Fase 6).
Todo original; Doom solo como referencia de técnicas.

## Bestiario completo (8)

Los 4 de Fase 2 (acólito 40 HP, brumol 90, sombraúlla 70, centinela
220) más los 4 nuevos, con IA por estados, alerta por vista/sonido,
navegación A* y separación como los anteriores:

- **Araña de Velo**: 60 HP, 3,8 m/s. Mordida que aplica veneno
  6/s × 240 ticks = 24 exactos en trozos de 1 punto; ignora armadura
  pero no el escudo; refrescar conserva el mayor dps/duración.
  Botín: aceite 35 %. Terrestre, sin techos.
- **Cantor del Velo**: 80 HP, 3,0 m/s, mantiene 8 m. Busca caídos a
  ≤20 m y resucita a ≤10 m con línea de vista tras canto telegrafiado
  de 60 ticks interrumpible por dolor (prob. 0,55): resucita al 50 %
  de HP, una vez por enemigo, nunca a otro cantor ni a un jefe,
  enfriamiento 360 ticks. Sin ataque directo. Botín: vida 50 %.
- **Cuervo de guerra**: 35 HP, vuelo a 6,5 m/s y altura 2,2 m sobre
  el suelo. Picado telegrafiado de 18 ticks desde 2,5–9 m: vuela a
  10 m/s al punto donde estaba el jugador, desciende a 0,6 m y golpea
  12 si pasa a ≤1,0 m ya bajo; enfriamiento 72 ticks. La daga no lo
  alcanza si está a más de 1,6 m por encima.
- **Verdugo**: 160 HP, 3,6 m/s, hacha de 35 y armadura del 30 %
  (100 de daño → 70; veneno de daga y aplastamiento la ignoran).
  Botín: armadura de cuero 60 %.

## Jefes

Catálogo de 4 con números del diseño: Portero de la Vigilia 900 HP,
Madre de Arañas 750, Cantor Mayor 800, Vharok menor 1100. Solo el
Portero es jugable esta fase (cosa `jefe_portero` en E1M5); los otros
3 están definidos para sus episodios y sus cosas no aparecen en la
simulación: no se fingen niveles.

Portero: golpe de área telegrafiado de radio 3,8 m y llamada de
acólitos al 60 % (2) y al 30 % (3), una vez por umbral, en posiciones
deterministas validadas. Fases: 1 (>60 %) velocidad 2,4, preparación
54 ticks, enfriamiento 150, daño 40; 2 (60–30 %) 2,9/42/110/45;
3 (<30 %) 3,4/36/84/50. Barra de vida con nombre y fase en el HUD.
Botín: placas 100 %.

## Cartas, reliquias y dificultades

- 12 cartas (elección 1 de 3 al completar nivel, efecto el siguiente
  nivel y consumida al cerrarlo) y 8 reliquias permanentes
  (elección garantizada tras el jefe), con efectos exactos probados
  en la sim y magnitudes expuestas en `sim.modificadores` y en el
  HUD/pausa. Elección determinista por semilla+nivel, sin repetir
  reliquias y respetando topes de apilado; sin reliquias nuevas,
  recompensa sustituta Bendición de la Vigilia (+50 vida, +50
  armadura). Estado serializable
  `{"cartas_activas": [...], "reliquias": [...]}` y estado del
  jugador persistente entre niveles sin sigilos.
- Arte nuevo: 20 iconos 512×512 (12 cartas en placa de piedra con
  gema de brasa, 8 reliquias en medallón de hierro con cristal del
  Velo), revisados pieza a pieza, 0 regeneraciones, 0 píxeles de
  halo verde, esquinas transparentes; manifiesto en `docs/08-arte.md`
  y hoja de contacto `assets/ui/hoja_contacto_cartas_reliquias.png`.
- Dificultades Novicio/Vigía/Verdugo/Corona aplicadas de verdad:
  daño enemigo ×0,7/1/1,3/1,6 (incluye veneno y jefe), reacción
  27/18/12/9 ticks, velocidad de persecución ×0,9/1/1,08/1,15,
  enfriamiento ×1,25/1/0,85/0,75 y enemigos/recogidas por flags de
  cosa (más enemigos en Verdugo/Corona, recogidas extra en Novicio).
  Sin botones muertos: selector en pantalla inicial y en pausa.
  El desbloqueo persistente de Corona y la reaparición en arenas
  quedan para Fase 5/QA, documentado en la propia UI.

## Episodio 1 completo y balance medido

Cada nivel compila sin avisos y es completable por el jugador
guionizado en cadena en Vigía (`test_fase4_episodio.py`: ruta por
objetivos, puntería al centro, desvío a vida cercana, elección de
carta entre niveles y de reliquia al cerrar; el secreto se juega
desde el estado de salida de E1M1). Tiempos y daño son suelo con
ruta conocida, no tiempo humano; el objetivo de diseño de 6–12 min
por nivel se juzga jugando.

| Nivel | Sectores | Enemigos Vigía (HP) | Secretos | Bot: tiempo | Eliminados | Daño recibido | Vida/armadura al salir |
|---|---|---|---|---|---|---|---|
| E1M1 La Catedral Hundida | 23 | 16 (1140) | 2 | 83,9 s | 16/16 | 74,0 | 90 / 95 |
| E1 secreto La Bóveda Prohibida | 13 | 16 (1180) | 2 | 50,1 s | 15/16 | 27,8 | 100 / 100 |
| E1M2 Las Telarañas del Velo | 21 | 22 (1340) | 3 | 82,6 s | 19/22 | 118,4 | 89,6 / 12 |
| E1M3 El Coro de los Cuervos | 29 | 26 (1590) | 3 | 103,5 s | 21/26 | 48,5 | 100 / 50 |
| E1M4 El Claustro del Verdugo | 22 | 24 (1580) | 3 | 88,8 s | 19/24 | 197,1 | 84,7 / 95 |
| E1M5 El Portero de la Vigilia | 17 | 11 + jefe (620 + 900) | 2 | 53,8 s | 13/17 | 79,5 | 55,2 / 54,5 |

Identidad y progresión: E1M1 presenta sigilo de brasa y especiales;
el secreto adelanta el cañón tras un centinela; E1M2 presenta la
araña y el incensario con sigilo de velo; E1M3 presenta cuervo y
cantor, ballesta en ruta, verticalidad 0→3→6 y sigilo de ceniza;
E1M4 presenta el verdugo con dos sigilos en serie y cañón tardío;
E1M5 prepara en antesala/capilla (sigilo de ceniza + cañón) y cierra
con el Portero en arena de 24×24 con 6 pilares, salida tras puerta
remota que abre el interruptor tras el jefe. Flujo de episodio:
inicio con selector de dificultad, estadísticas + carta entre
niveles, salida secreta directa al secreto y vuelta a E1M2, muerte
con reintento desde el estado de entrada del nivel, fin de episodio
con totales y reliquia, arena de Fase 2 accesible sin perder el
punto del episodio.

## Pruebas reales

- Suite espejo Python ejecutada: Fase 1 (22) + Fase 2 (29) +
  Fase 3 (22) + Fase 4 (41) + episodio guionizado (1) = 115 tests OK.
- `tools/validate_fase4.py` (221 comprobaciones, 0 fallos): estructura, catálogos espejados
  GDScript↔Python, referencias `res://`, episodio compilado sin
  avisos con conteos por dificultad, arte verificado por código,
  parser GDScript externo limpio y suites ejecutadas.
- Constantes de catálogo generadas desde los datos Python y
  verificadas idénticas en GDScript.

## Errores encontrados y corregidos

- El compilador rechazaba los niveles nuevos: faltaban los tipos de
  cosa `enemigo_arana/cantor/cuervo/verdugo` y `jefe_portero` en las
  constantes GDScript y Python.
- La UI asumía un contrato de progresión distinto
  (`cartas`/`elegir_*`); reconciliada con el contrato real
  (`cartas_activas`, `ofrecer_cartas/ofrecer_reliquias`,
  `aplicar_eleccion`).
- Balance medido con el bot: segundo cantor de la capilla de E1M3 y
  acólito del balcón pasan a Verdugo/Corona; en E1M4 el cantor del
  ala este, un cuervo de la arena, una sombraúlla del ala este y el
  tercer verdugo de la cámara final pasan a Verdugo/Corona, con vida
  y armadura añadidas antes de la puerta de brasa.
- **Bug real de lógica**: pedir cambio de arma mientras la anterior
  subía dejaba el arma pendiente atascada y el cambio nunca ocurría
  (el jugador se quedaba con el incensario vacío). Corregido en
  GDScript y espejo Python con test de regresión.

## Limitaciones honestas

Sin Godot en la máquina de desarrollo: lógica probada en espejo
Python y GDScript parseado con parser externo, pero importación,
render, layout de pantallas de elección/barra de jefe, captura de
ratón, controles táctiles, rendimiento y exportaciones se verifican
en la primera apertura del usuario en Godot 4. Enemigos y jefes son
billboards frontales sin rotaciones ni frames de animación; armas de
una pose con animación procedural; sin audio todavía. La araña es
terrestre, el cantor no tiene ataque directo y el cuervo puede
quedar pegado a una puerta cerrada si despierta por sonido al otro
lado. Balance medido con bot de ruta conocida: E1M4 es el nivel más
duro del episodio (197 de daño recibido) y conviene juzgarlo
jugando antes de tocar más números.
