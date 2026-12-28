# 01 — Diseño del juego

Números exactos donde importa. Todo lo marcado *provisional* se afina con
balance medido en simulación y, después, jugando; ningún número provisional
se presenta como final.

## 1. Modelo de mundo por sectores

El mapa es 2D con alturas (2.5D), como el modelo estudiado, compilado a
mallas 3D para GPU (ver `02-arquitectura.md`). Unidades: **1 unidad = 1 m**.

- **Vértice**: punto (x, y) en el plano del mapa.
- **Linedef**: línea entre dos vértices. Banderas: `solida`,
  `dos_lados`, `bloquea_enemigos`, `bloquea_proyectiles`,
  `secreta` (se dibuja como pared normal en el automapa hasta abrirse),
  `no_visible_automapa`. Campos: `especial` (acción al usar/cruzar/
  disparar) y `tag` (sector destino).
- **Sidedef**: cara visual de una linedef: textura superior, media e
  inferior con desplazamiento (offset) y sector al que pertenece. Una
  linedef de dos lados tiene dos sidedefs; una sólida, uno.
- **Sector**: zona cerrada por linedefs con `altura_suelo`,
  `altura_techo`, textura de suelo/techo, `nivel_luz` (0–255), `especial`
  (daño, secreto, luz parpadeante, fin de nivel) y `tag`. El sector es la
  unidad de luz, daño y movimiento: puertas, ascensores y plataformas
  mueven el suelo o el techo de un sector.
- **Cosa**: entidad colocada en el mapa (jugador inicio, enemigo, arma,
  munición, sigilo, decoración, fuente de luz) con tipo, posición, ángulo
  y banderas por dificultad.
- **Especiales de linedef** (catálogo cerrado, cada uno probado):
  puerta (usar), puerta de sigilo (usar con sigilo), puerta que se cierra
  tras cruzar, ascensor (suelo que baja/sube), plataforma, techo que baja
  (trampa), teletransporte a sector marcado, interruptor (mueve sector con
  tag), pared secreta (usar), salida de nivel, salida secreta.
- **Especiales de sector**: daño 5/10/20 por segundo (lava de ceniza,
  suelo consagrado), secreto (cuenta al entrar), luz parpadeante, luz
  pulsante, oscuridad que hiere si no hay luz de antorcha cercana
  (*provisional*, solo episodio 3).

Reglas duras: sin salas sobre salas, paredes verticales, suelos planos
por sector. La verticalidad viene de diferencias de altura entre sectores
(escaleras como sectores escalonados de 0,25 m).

## 2. Simulación y tick

- **Tick fijo de 60 Hz** de lógica, desacoplado del render con
  interpolación visual. (Doom usaba 35 Hz; 60 da respuesta de FPS moderna
  manteniendo determinismo. Decisión registrada, no accidente.)
- Entrada por tick: vector de movimiento, giro, botones. Misma semilla +
  mismas entradas = misma partida, verificable en espejo.
- Aleatoriedad solo por RNG con semilla de la partida; nada de azar global
  en la lógica.
- Colisión en el plano 2D contra linedefs y entidades (círculos), con
  altura: se puede subir un escalón de ≤ 0,55 m sin saltar; caída con daño
  solo desde > 6 m (*provisional*).

## 3. Jugador

- Radio 0,35 m, altura 1,8 m, ojo a 1,62 m.
- Velocidad máxima 7,5 m/s al frente, 5,5 lateral/atrás; aceleración con
  fricción (sensación de peso, no patinaje). Sin sprint separado: la
  velocidad base ya es la fantasía de poder. Salto pequeño (0,9 m) para
  plataformas y esquivar, con coste de precisión al disparar en el aire.
- Vida 100, armadura 0–100 con absorción: armadura de cuero absorbe 1/3
  del daño, de placas 1/2. Sobrecuración hasta 200 solo con reliquia.
- Bobbing de cámara y balanceo de arma; desactivables en accesibilidad.
- Inventario: sigilos (brasa, velo, ceniza), municiones por tipo, cartas
  activas y reliquias (sección 8).

## 4. Armas originales

Máquinas de estados por datos (subir, bajar, disparar, recargar, destello),
como el modelo estudiado. Daño por impacto antes de armadura enemiga.

| Arma | Daño | Cadencia | Munición | Rol |
|---|---|---|---|---|
| Daga de ceniza | 12–20 cuerpo a cuerpo | 2,2/s | — | Silenciosa: no alerta por sonido |
| Escopeta de trinchera | 7 perdigones × 6–12 | 0,9/s, recarga 1,6 s | Cartuchos | Reina del pasillo estrecho |
| Ballesta de repetición | 18–26 hitscan preciso | 3,5/s, cargador 12 | Virotes | Precisión y distancia |
| Cetro de cristal | Proyectil 40 + área r=2 m | 1,4/s | Cristales | Control de grupos, lento |
| Incensario de guerra | Chorro de fuego 25/s, alcance 6 m | continuo | Aceite | Quemar enjambres, ilumina |
| Cañón de asedio portátil | Proyectil 120 + área r=4 m | 0,5/s | Núcleos | Arma pesada, daño propio si estás cerca |

Reglas: hitscan con dispersión declarada por arma; proyectiles son
entidades con colisión real; el ruido de cada arma tiene radio de alerta
(daga 0, ballesta 8 m, escopeta 25 m, cañón 40 m; *provisional*).
Cambiar de arma tarda 0,35 s. Sin apuntado con mira telescópica: precisión
por posicionamiento.

## 5. Bestiario original e IA por estados

Enemigos como máquina de estados dirigida por datos: dormir, despertar,
perseguir, atacar, dolor, morir. Despiertan por **vista** (línea de vista
+ cono 180°) o por **sonido propagado por sectores** conectados: disparar
alerta los sectores alcanzables por puertas abiertas hasta el radio del
arma. Navegación con pathfinding sobre rejilla del mapa (mejora sobre la
persecución voraz de 1993: no se atascan en esquinas).

| Enemigo | Vida | Velocidad | Ataque | Rol |
|---|---|---|---|---|
| Acólito de ceniza | 40 | 3,2 m/s | Proyectil lento 10 | Presión a distancia |
| Brumol corrupto | 90 | 4,5 m/s | Carga y embestida 18 | Cierra distancia |
| Sombraúlla | 70 | 5,5 m/s | Mordida 14, salta | Flanquea, rápida |
| Araña de Velo | 60 | 3,8 m/s | Veneno 6/s × 4 s | Control, techos |
| Centinela de piedra | 220 | 2,2 m/s | Golpe área 30 | Tanque, bloquea pasillos |
| Cantor del Velo | 80 | 3,0 m/s | Resucita caídos cercanos | Prioridad de objetivo |
| Cuervo de guerra | 35 | 6,5 m/s vuelo | Picado 12 | Aéreo, molesto |
| Verdugo | 160 | 3,6 m/s | Hacha 30, armadura 30 % | Miniélite |

Reacción al dolor con probabilidad por tipo; al morir dejan botín según
tabla (munición/vida) con probabilidad declarada. En dificultades altas
aumentan conteo y agresividad, no solo vida (sección 9).

## 6. Jefes por episodio

- **Ep. 1 — El Portero de la Vigilia**: centinela gigante, golpe de área
  telegrafiado y llamada de acólitos al 60 % y 30 %.
- **Ep. 2 — La Madre de Arañas del Velo**: techos, veneno en área, pone
  huevos que eclosionan si no los destruyes.
- **Ep. 3 — El Cantor Mayor del Velo**: resucita caídos de la arena,
  escudo de cristales que hay que romper por fases y enjambres de cuervos.
- **Ep. 4 — Vharok menor, Heraldo de la Corona**: vuelo y aterrizaje,
  aliento telegrafiado, furia final. (El Vharok completo es el clímax de
  MINES & KINGDOMS; aquí es su heraldo, coherente sin depender de él.)

Cada jefe: barra de vida, fases con telegrafiado claro, arena diseñada con
pilares/coberturas y munición/vida suficientes verificados por simulación
de completable.

## 7. Sigilos, secretos y niveles

- **Sigilos** (llaves con identidad): brasa (rojo), velo (morado), ceniza
  (gris dorado). Puertas selladas muestran el sigilo que piden; el HUD
  muestra los que llevas.
- **Secretos**: sectores marcados; al entrar cuentan y suenan. Pantalla de
  fin de nivel: tiempo, enemigos eliminados %, secretos %, precisión.
- **Campaña: 4 episodios × 5 niveles = 20 niveles**, cada episodio cierra
  con su jefe en el quinto nivel. Episodio 1, la Catedral Hundida;
  episodio 2, las Galerías del Velo; episodio 3, el Coro Ahogado;
  episodio 4, la Corona Interior. Cada nivel: 6–12 min objetivo, 2–5
  secretos, 1–2 sigilos, al menos una arena de oleada y un atajo
  desbloqueable.
- **Niveles secretos: 1 por episodio (4 en total), aparte de los 20.** Se
  accede por una salida secreta escondida en un nivel del episodio, son
  más cortos y duros (4–8 min), con recompensa fuerte (arma adelantada,
  reliquia o carta épica) y al salir se regresa al nivel siguiente del que
  se entró. No son obligatorios para terminar la campaña ni bloquean
  desbloqueos; el perfil registra cuáles se han encontrado.
- **Automapa-pergamino**: dibuja linedefs de sectores visitados; las
  secretas no aparecen hasta abrirse; marcadores del jugador.

## 8. Cartas y reliquias entre niveles

Al cerrar nivel (y tras jefe): elección 1 de 3 cartas; reliquia garantizada
tras jefe. Efectos reales y exactos, sin decoración:

- Cartas (ejemplos del catálogo, 12 en v1): +25 % daño de escopeta el
  próximo nivel; pasos silenciosos (radio de alerta −50 %); piel de
  piedra (+50 armadura al empezar); ojo del Vigía (secretos cercanos
  suenan); manos rápidas (recarga −30 %).
- Reliquias permanentes de campaña (8): corazón de piedra (vida máx.
  125), filo de ceniza (daga envenena), campana de vigía (enemigos
  dormidos visibles en automapa), frasco antiveneno, etc.
- Apilado con topes declarados por efecto; todo visible en pantalla de
  personaje con su magnitud exacta.

## 9. Dificultad

4 niveles: **Novicio, Vigía, Verdugo, Corona** (esta última desbloqueable
al terminar en Verdugo). Cambian: conteo de enemigos por banderas de cosa,
daño enemigo ×0,7/1/1,3/1,6, munición y vida en el mapa, agresividad
(tiempo de reacción) y en Corona, enemigos que reaparecen en arenas
(*provisional*, a validar en QA). La dificultad no cambia la geometría ni
los secretos.

## 10. Controles

- **PC**: WASD + ratón (captura), clic disparar, clic derecho o E usar,
  1–6 y rueda cambiar arma, Shift caminar despacio/silencioso, Espacio
  saltar, Tab automapa, Esc pausa. Reasignables.
- **Android**: joystick izquierdo de movimiento, arrastre derecho para
  mirar, botones grandes de disparar/usar/saltar/arma, automapa y pausa.
  Objetivos táctiles ≥ 48 px. Sin emulación cruzada ratón/táctil.
- Accesibilidad: sensibilidad, invertir Y, bobbing y sacudida
  desactivables, escala de UI, contraste de HUD, daño flotante opcional.

## 11. Audio

Música dark adaptativa por estado (exploración, combate, jefe, menú) con
crossfade; efectos originales sintetizados: armas, impactos, puertas de
piedra, enemigos por tipo (despertar, dolor, muerte), sigilo, secreto,
carta/reliquia. Audio posicional para enemigos y puertas. Volúmenes
independientes música/efectos/ambiente/interfaz. Sin material con
copyright.

## 12. Guardado

Versionado con checksum y migración probada, como el patrón ya validado:
3 ranuras + autoguardado al entrar en nivel, tras jefe y cada 120 s;
guardar en mitad de nivel permitido con estado completo (jugador, enemigos,
sectores móviles, secretos, cartas/reliquias, tick y RNG). Prueba reina:
guardar/cargar/seguir = estado exacto. Perfil de campaña separado
(episodios desbloqueados, reliquias, dificultad Corona).
