# 08 — Arte: manifiesto del set Fase 1

Set profesional y coherente de VELO DE CENIZA, producido pieza a pieza según
`05-direccion-artistica.md` y el catálogo de `01-diseno-juego.md`. Todo el arte
es original; sin material de ninguna franquicia.

## Identidad aplicada

Dark/grimdark legible: piedra gris oscura desgastada, madera envejecida,
pizarra, rojo sangre apagado, dorado viejo/latón, luz cálida de antorcha
(contraluz cálido desde la izquierda en sprites), cristal morado del Velo y
brasa naranja de sigilo como acentos que brillan contra la oscuridad. Misma
luz y paleta en texturas, armas, enemigos, jefes y UI.

## Método

1. Generación pieza a pieza con la herramienta de imágenes (1024×1024;
   fondo de menú 1920×1080; marco HUD 1024×512). Sprites e iconos sobre fondo
   croma verde uniforme `#00FF00`, color ausente de las piezas.
2. Revisión visual de cada pieza antes de aceptarla (deformación, texto,
   paleta, recortabilidad). Rechazos documentados abajo.
3. Procesado Python/PIL: chroma key por dominancia verde con alfa suave,
   despill (verde limitado a `max(R,B)+14`), erosión de alfa contra halos,
   recorte al contenido y recolocación con margen uniforme:
   - Armas: ancladas abajo, centradas con desplazamiento a la derecha.
   - Enemigos/jefes: centrados, pies en la base (margen inferior 20 px).
   - Iconos: centrados en 256×256.
4. Texturas: generadas a 1024, reducidas a 512×512 y hechas tileables por
   código con crossfade toroidal (mezcla con la copia desplazada media
   textura, máscara gaussiana centrada), salvo `puerta_piedra`, donde ese
   método partía el motivo de la puerta: ahí se usó mezcla espejo de bordes
   (banda 72 px) que conserva la puerta intacta y deja bordes opuestos
   idénticos. Costura medida por código (diferencia media absoluta entre
   bordes opuestos, escala 0–255) y comparada con la diferencia media entre
   píxeles adyacentes internos: ratio ≈1 significa que la costura es
   indistinguible del grano interno. Verificación visual adicional en
   mosaico 2×2 de las 12 texturas.
5. Verificación final por código de todo el set: tamaños exactos, alfa 0 en
   las cuatro esquinas de cada sprite/icono, 0 píxeles de halo verde
   (alfa>200 con dominancia verde>45) en todas las piezas recortadas.
6. Originales sin procesar en `assets/sprites/originales/`,
   `assets/textures/originales/` y `assets/ui/originales/` (`*_raw.webp`),
   incluidos los rechazados, para reprocesar.

## Texturas de mundo — `assets/textures/<id>.png`, 512×512, tileables

| Archivo | Uso | Costura LR / TB | Ratio vs grano interno | Intentos |
|---|---|---|---|---|
| `piedra_catedral.png` | Muros principales catedral | 5,88 / 11,46 | 1,46 | 1 |
| `muro_oscuro.png` | Muros mazmorra/soot | 7,18 / 6,59 | 0,97 | 1 |
| `suelo_losa.png` | Suelo de losas | 5,21 / 5,86 | 1,12 | 1 |
| `techo_boveda.png` | Techo abovedado con nervios | 6,69 / 8,64 | 1,07 | 1 |
| `madera_oscura.png` | Tablones, puertas de madera | 10,51 / 8,33 | 0,98 | 1 |
| `hierro_herrajes.png` | Placas de hierro/latón | 10,15 / 12,59 | 1,69 | 1 |
| `puerta_piedra.png` | Puerta de piedra (motivo completo) | 0,00 / 0,00 | 0,00 | 1 (método corregido, ver rechazos) |
| `vitral_luz.png` | Vitral luminoso | 14,11 / 8,46 | 1,20 | 1 |
| `suelo_ceniza.png` | Suelo de ceniza/brasa | 10,00 / 10,58 | 1,06 | 1 |
| `marmol_agrietado.png` | Suelo de mármol oscuro | 5,39 / 6,02 | 1,09 | 1 |
| `runas_sigilo.png` | Muro con runas de sigilo | 9,35 / 16,26 | 1,15 | 1 |
| `cristal_morado.png` | Cristal del Velo en roca | 11,50 / 12,01 | 1,06 | 1 |

Entrada en sistema: Fase 1 (sala de prueba usa como mínimo
`piedra_catedral`, `suelo_losa`, `techo_boveda`, `puerta_piedra`); el resto
queda listo para sectores/variación por zona en fases de niveles.

Nota honesta: `puerta_piedra`, `vitral_luz` y `runas_sigilo` son texturas de
motivo: al repetirlas se repite el motivo (puerta/vitral/círculo rúnico).
Están pensadas como panel único por cara; el tileable garantiza que no haya
línea de costura si se repiten, no que el motivo desaparezca.
`hierro_herrajes` y `piedra_catedral` tienen el ratio de costura más alto
(1,69 y 1,46); en mosaico 2×2 no se aprecia línea, pero son las primeras
candidatas a regenerar si en motor se nota repetición.

## Armas en primera persona — `assets/sprites/arma_<id>.png`, 1024×1024 RGBA

Pose única de reposo por arma, guanteletes oscuros del Vigía, arma abajo
centrada/ligeramente a la derecha. Pivote sugerido: centro inferior
(512, 1000). Sin poses de disparo/recarga (ver limitaciones).

| Archivo | Arma (diseño §4) | Intentos |
|---|---|---|
| `arma_daga_ceniza.png` | Daga de ceniza, runas brasa | 1 |
| `arma_escopeta_trinchera.png` | Escopeta de trinchera | 2 (v1 rechazada) |
| `arma_ballesta_repeticion.png` | Ballesta de repetición | 1 |
| `arma_cetro_cristal.png` | Cetro de cristal morado | 1 |
| `arma_incensario_guerra.png` | Incensario de guerra con brasas | 1 |
| `arma_canon_asedio.png` | Cañón de asedio portátil, núcleo brasa | 2 (v1 rechazada) |

Entrada en sistema: catálogo completo producido ya en Fase 1 de arte; cada
arma entra cuando su sistema de combate se implemente.

## Enemigos billboard — `assets/sprites/enemigo_<id>.png`, 1024×1024 RGBA

Cuerpo completo de frente, silueta y color de acento propios, pies en la
base. Pivote sugerido: centro inferior (512, 1004); la escala en mundo la
fija el código por tipo (el lienzo es común, no la altura real).

| Archivo | Enemigo (diseño §5) | Acento | Intentos |
|---|---|---|---|
| `enemigo_acolito_ceniza.png` | Acólito de ceniza | Máscara pálida, orbe brasa | 1 |
| `enemigo_brumol_corrupto.png` | Brumol corrupto | Cristales morados, colmillos | 1 |
| `enemigo_sombraulla.png` | Sombraúlla | Ojos rojos, humo | 1 |
| `enemigo_arana_velo.png` | Araña de Velo | Abdomen cristal morado | 1 |
| `enemigo_centinela_piedra.png` | Centinela de piedra | Núcleo brasa en pecho | 1 |
| `enemigo_cantor_velo.png` | Cantor del Velo | Máscara alargada, morado | 1 |
| `enemigo_cuervo_guerra.png` | Cuervo de guerra | Alas abiertas, ojos rojos | 1 |
| `enemigo_verdugo.png` | Verdugo | Capucha roja, hacha | 1 |

## Jefes — `assets/sprites/jefe_<id>.png`, 1024×1024 RGBA

Mismo formato que enemigos; la escala imponente la da el código (lienzo
común de 1024, figura ocupando casi todo el lienzo).

| Archivo | Jefe (diseño §6) | Intentos |
|---|---|---|
| `jefe_portero_vigilia.png` | Ep. 1 — Portero de la Vigilia (escudo-puerta y maza) | 1 |
| `jefe_madre_aranas.png` | Ep. 2 — Madre de Arañas del Velo (sacos de huevos) | 1 |
| `jefe_cantor_mayor.png` | Ep. 3 — Cantor Mayor (4 brazos, halo de cristales, órgano) | 1 |
| `jefe_vharok_heraldo.png` | Ep. 4 — Vharok menor, Heraldo (alas, pecho brasa) | 1 |

## UI — `assets/ui/`

| Archivo | Tamaño | Uso | Intentos |
|---|---|---|---|
| `marco_hud.png` | 1024×512 RGBA | Panel HUD piedra/hierro/latón, centro vacío | 1 |
| `icono_vida.png` | 256×256 RGBA | Corazón de piedra con núcleo brasa | 1 |
| `icono_armadura.png` | 256×256 RGBA | Peto de hierro oscuro | 1 |
| `icono_municion.png` | 256×256 RGBA | Virotes y cartuchos | 1 |
| `sigilo_brasa.png` | 256×256 RGBA | Sigilo brasa (rojo/naranja) | 1 |
| `sigilo_velo.png` | 256×256 RGBA | Sigilo velo (morado) | 1 |
| `sigilo_ceniza.png` | 256×256 RGBA | Sigilo ceniza (gris dorado) | 1 |
| `mira.png` | 256×256 RGBA | Crosshair dorado con punto brasa y contorno oscuro (procedural PIL, no generado) | — |
| `automapa_pergamino.png` | 1024×1024 RGB | Fondo pergamino oscuro del automapa | 1 |
| `fondo_menu.png` | 1920×1080 RGB | Catedral-fortaleza bajo ceniza, sin texto | 1 |

## Rechazos y regeneraciones

- `arma_canon_asedio` v1: la boca del cañón apuntaba al jugador.
  Regenerado de espaldas al cañón, cañón alejándose. Rechazado conservado
  como `originales/arma_canon_asedio_rechazado1.webp`.
- `arma_escopeta_trinchera` v1: manga/guantelete izquierdo hueco y flotante,
  anatomía deformada. Regenerada con un solo guantelete
  (`originales/arma_escopeta_trinchera_v2_raw.webp`, la entregada); la v1
  queda en `originales/arma_escopeta_trinchera_raw.webp`. La v2 es limpia
  pero la pose es más vertical (arma alzada en reposo) que apuntando al
  frente: documentado como limitación, no disimulado.
- `puerta_piedra` con crossfade toroidal: el motivo de la puerta quedaba
  partido entre los bordes (costura LR 28,59). Método rechazado para esta
  textura y sustituido por mezcla espejo de bordes (costura 0,00, puerta
  intacta, verificado en mosaico 2×2).
- Composición de prueba: dos iteraciones rechazadas por deformación de
  perspectiva de muros (bandas) y lavado de luz; la entregada usa homografía
  proyectiva por superficie.

Sin rechazos por texto incrustado ni fuera de paleta: ninguna pieza aceptada
contiene texto legible (las runas son glifos abstractos originales).

## Hoja de contacto y composición de prueba

- `assets/sprites/hoja_contacto_arte_fase1.png` (1800×2766): las 40 piezas
  del catálogo sobre fondo oscuro, etiquetadas por archivo. Revisada
  visualmente: paleta y luz coherentes en todo el set.
- `assets/sprites/composicion_fps_prueba.png` (1920×1080): vista FPS
  compuesta con `piedra_catedral`/`suelo_losa`/`techo_boveda`/`muro_oscuro`/
  `puerta_piedra`/`vitral_luz` en perspectiva, acólito y cuervo enfrente,
  escopeta en primer plano y HUD mínimo (`marco_hud`, iconos, sigilos,
  `mira`). Es una composición de juicio de cohesión, no una captura del
  motor. Revisada visualmente: enemigos legibles en penumbra, arma y HUD
  coherentes con el mundo.

## Limitaciones honestas y pendientes

- **Pose única por arma** (reposo). Sin frames de disparo, recarga ni
  destello: generarlos con consistencia real exige una pasada específica
  por arma; mientras tanto el retroceso/destello deben resolverse por
  código (desplazamiento/escala/luz) o quedar pendientes.
- **Enemigos/jefes: una sola vista frontal**, sin rotaciones (objetivo 8
  según dirección artística) ni frames de estado (caminar/atacar/dolor/
  morir). Billboard frontal válido para Fase 1; rotaciones y animación son
  trabajo posterior por enemigo.
- La escopeta entregada va en pose alzada, no apuntando al frente como el
  resto; si en motor desentona, es la primera a regenerar.
- El morado del cristal es el acento más saturado del set (brumol, araña,
  madre, cetro); es la identidad del Velo, pero conviene juzgarlo en motor
  con la luz de sector antes de darlo por cerrado.
- `marco_hud.png` es un panel completo 1024×512, no un 9-slice: escalarlo a
  proporciones muy distintas deformará las esquinas ornamentales.
- `automapa_pergamino.png` trae un plano tenue horneado en el fondo; si el
  automapa dibuja encima, puede competir con las líneas reales. Pendiente
  de juzgar en uso; regenerable a pergamino liso si molesta.
- Sin variantes de textura por sector (musgo/estandartes/cadenas) todavía:
  una textura base por material, como pide el catálogo de esta fase.
- Nada de esto se ha probado dentro de Godot: escala en mundo, pivotes y
  legibilidad con luz de sector quedan por verificar en la sala de prueba.

## Fase 4 — Cartas y reliquias: 20 iconos `assets/ui/`, 512×512 RGBA

Iconos de elección/inventario para las 12 cartas y 8 reliquias de la Fase 4.
Emblemas originales, misma luz cálida desde la izquierda y paleta de la Fase 1
(piedra gris oscura, hierro negro, latón viejo, rojo sangre, brasa, cristal
morado del Velo). Cartas y reliquias se distinguen por forma y acento
consistentes, legibles antes que el detalle:

- **Cartas** (`carta_<id>.png`): placa vertical de piedra con arco superior,
  borde de latón con remaches y gema **brasa naranja** en la clave.
- **Reliquias** (`reliquia_<id>.png`): medallón **circular** de hierro negro
  con remaches y puntas de latón, disco de piedra agrietada y cristal
  **morado del Velo** en la clave.

### Método Fase 4

1. Generación en 3 hojas croma verde `#00FF00` con retícula estricta (celda
   512×512 por icono): `originales/hoja_cartas_a_raw.webp` (1536×1024, 6
   cartas), `originales/hoja_cartas_b_raw.webp` (1536×1024, 6 cartas) y
   `originales/hoja_reliquias_raw.webp` (2048×1024, 8 reliquias). Generar por
   hoja, y no icono a icono, mantiene marco, luz y escala idénticos dentro de
   cada familia.
2. Revisión visual pieza por pieza de las 3 hojas antes de procesar y de la
   hoja de contacto final después: sin deformaciones, sin texto, sin piezas
   genéricas ni fuera de paleta. **Regeneraciones: 0** (las 3 hojas se
   aceptaron a la primera; la hoja A se generó y revisó primero como muestra
   de retícula/marco antes de pedir las otras dos).
3. Procesado Python/PIL + scipy: recorte por celda expandida 30 px, chroma por
   **flood-fill desde el borde** (solo el verde conectado con el exterior es
   fondo; necesario porque el líquido verde de `frasco_antiveneno` se habría
   perforado con el chroma por dominancia global de la Fase 1), alfa suave en
   la franja de borde, despill (verde limitado a `max(R,B)+14` junto al alfa),
   erosión leve de alfa contra halo y selección por componentes conectados
   (componente mayor + partículas de ceniza cercanas; descarta las puntas del
   medallón vecino, que en la hoja casi se tocan).
4. Normalización: lienzo 512×512, margen 20 px; cartas a caja de marco
   uniforme 364×472 (las placas de la hoja A salieron ~12 % más anchas que las
   de la B; corrección anamórfica ≤6 % por hoja, invisible en el emblema, para
   que las 12 ocupen igual en UI); reliquias a 466×472 aprox. conservando
   proporción.

### Piezas

| Archivo | Emblema | Lectura del efecto |
|---|---|---|
| `carta_escopeta_consagrada.png` | Escopeta de dos cañones en diagonal ante halo radiante de latón y llama brasa | Arma consagrada |
| `carta_pasos_silenciosos.png` | Dos huellas de bota en ceniza pálida con pluma flotando | Sigilo / movimiento silencioso |
| `carta_piel_piedra.png` | Antebrazo y puño de placas de roca agrietada con vetas de latón | Defensa / piel dura |
| `carta_ojo_vigia.png` | Ojo con párpados de piedra, iris de latón, pupila brasa y torre de vigía reflejada | Percepción / alerta |
| `carta_manos_rapidas.png` | Guantelete de hierro atrapando tres cartuchos con estelas brasa | Velocidad de manos / recarga |
| `carta_sangre_vigia.png` | Cáliz de latón con gota de sangre y torre en su interior | Vida / sacrificio del Vigía |
| `carta_bolsillos_hondos.png` | Bolsa de cuero rebosante de monedas, llave y cartuchos | Capacidad / botín |
| `carta_filo_largo.png` | Hoja larga en diagonal con filo brasa y empuñadura de latón | Alcance cuerpo a cuerpo |
| `carta_corazon_brasa.png` | Corazón de carbones con grietas brasa, corona de llama y costillas de latón | Vida / brasa interior |
| `carta_velo_ligero.png` | Velo encapuchado translúcido gris ceniza/morado ondeando con pluma | Ligereza / evasión |
| `carta_punteria_firme.png` | Mira circular de latón con virote clavado en el centro brasa | Precisión |
| `carta_segundo_aliento.png` | Fuelle de cuero/latón soplando espiral de viento que reaviva una llama | Recuperación / segundo impulso |
| `reliquia_corazon_piedra.png` | Corazón de piedra gris agrietado con núcleo de cristal morado (sin llama) | Vida pétrea |
| `reliquia_filo_ceniza.png` | Daga corta cubierta de ceniza, pomo de cristal morado, ceniza cayendo de la punta | Daño de ceniza |
| `reliquia_campana_vigia.png` | Campana de latón colgando de arco de torre, brillo morado en la boca y cuerda | Alerta / llamada |
| `reliquia_frasco_antiveneno.png` | Frasco redondo con corcho, bandas de latón, líquido verde musgo y hoja grabada | Antídoto |
| `reliquia_escudo_umbral.png` | Escudo-puerta de hierro/piedra con arco de umbral y clave de cristal morado | Defensa de umbral |
| `reliquia_moneda_cuervo.png` | Moneda grande de latón con cabeza de cuervo en relieve y ojo de cristal morado | Economía / suerte |
| `reliquia_manto_ceniza.png` | Manto encapuchado oscuro de pliegues pesados, broche de latón con cristal morado y ceniza en el bajo | Protección / ocultación |
| `reliquia_ojo_explorador.png` | Catalejo de latón con lente morada ante rosa de los vientos de latón | Exploración / secretos |

Uso: icono de la carta/reliquia en pantalla de elección, inventario y HUD de
reliquias; el lienzo común 512 con margen uniforme permite escalar a cualquier
tamaño de UI sin recortes por pieza. Pivote sugerido: centro (256, 256).

### Verificación Fase 4

- Por código, las 20 piezas: **512×512 RGBA exactos, alfa 0 en las cuatro
  esquinas, 0 píxeles de halo verde** (verde dominante >45 junto a zona
  transparente, alfa>200; la métrica excluye el interior, donde el verde del
  frasco es legítimo). Cobertura de alfa 55,5–58,4 %; caja de contenido
  uniforme por familia (cartas x 74–437 / y 20–491; reliquias x 22–488 /
  y 20–491).
- Visual: hoja de contacto `assets/ui/hoja_contacto_cartas_reliquias.png`
  (1800×1616, 20 piezas etiquetadas sobre fondo oscuro) revisada pieza por
  pieza: marcos íntegros (puntas de medallón y punta de la daga de ceniza sin
  recortar, sin restos del vecino), frasco verde intacto, sin halo.
- Legibilidad a tamaño pequeño comprobada reduciendo las 20 a 64×64: cada
  emblema sigue distinguiéndose y la familia (placa brasa vs medallón morado)
  se lee de un vistazo.
- Originales sin procesar en `assets/ui/originales/` (`hoja_cartas_a_raw.webp`,
  `hoja_cartas_b_raw.webp`, `hoja_reliquias_raw.webp`), para reprocesar.

Notas honestas: `carta_velo_ligero` y `reliquia_manto_ceniza` comparten motivo
encapuchado; se distinguen por marco/acento y por material (velo translúcido
ondeante con pluma frente a manto oscuro pesado con broche), pero son la pareja
más cercana del set si en UI se quiere más distancia. El verde del frasco es la
única excepción de paleta, deliberada para leer "antídoto". Nada de esto se ha
probado dentro de Godot todavía.

## Fase 6 — Pantalla de título y sistema visual de menús

Arte nuevo producido para la corrección visual de Fase 6 (pantalla de
inicio espectacular y menús con identidad, a petición del usuario),
misma paleta y luz que el set de la Fase 1:

| Archivo | Tamaño | Uso |
|---|---|---|
| `assets/ui/fondo_titulo.png` | 1920×1080 RGB | Fondo de título y menú principal: puerta de la catedral-fortaleza bajo ceniza, dos estatuas vigía con braseros, vitral rojo/morado, cuervos y brasas. Generado pieza a pieza con `fondo_menu.png` como referencia de coherencia; revisado visualmente (sin texto, sin deformaciones) y aceptado a la primera. Original en `assets/ui/originales/fondo_titulo_raw.webp`. |
| `assets/ui/emblema_velo.png` | 1024×1024 RGBA | Emblema del Velo: torre-catedral envuelta en velo rasgado, ojo-sigilo brasa, cristal morado, plumas de cuervo y anillo de latón remachado. Generado sobre croma verde `#00FF00`, procesado con PIL (alfa por dominancia verde, despill, erosión de alfa, recorte y margen uniforme): esquinas alfa 0, 0 píxeles de halo verde, cobertura 44,2 %. Original en `assets/ui/originales/emblema_velo_raw.webp`. |
| `assets/fonts/NotoSerifDisplay-ExtraBold.ttf` | — | Tipografía display de títulos y botones (Noto Serif Display ExtraBold, SIL OFL 1.1; licencia en `assets/fonts/NotoSerifDisplay-LICENCIA.txt`). El texto corrido sigue en la fuente por defecto por legibilidad. |

Sistema visual aplicado en `src/ui/hud.gd`: título con emblema y
tipografía display con contorno/sombra, menú principal sin panel
plano (columna de mando sobre el arte), paneles del resto de
pantallas con el marco forjado `marco_hud.png` como 9-slice,
botones de piedra oscura con filo de latón e icono, hover/foco en
brasa con leve crecimiento, ceniza cayendo y brasas subiendo
(partículas 2D), entrada con fundido y separadores de latón. Sin
botones grises de motor en ningún flujo (principal, campaña,
guardar/cargar, opciones, créditos, pausa, fin y elección).
