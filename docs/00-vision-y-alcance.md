# 00 — Visión y alcance

## Qué es VELO DE CENIZA

FPS dark/grimdark en primera persona para Godot 4, código y arte 100 %
originales. Eres el último Vigía de una catedral-fortaleza hundida bajo la
ceniza: avanzas por pasillos de piedra oscura, antorchas y cristales
morados, despiertas criaturas del Velo con el ruido de tus disparos,
encuentras secretos tras paredes falsas, recoges sigilos que abren puertas
selladas y cierras cada episodio contra un jefe enorme en una arena con
pilares.

La inspiración técnica viene del estudio del código fuente liberado de
Doom (id Software, GPL, en `~/workspace/estudio-doom/`): modelo de mundo
por sectores, tick determinista, enemigos y armas como máquinas de estados
dirigidas por datos, alerta por sonido, iluminación por sectores y
separación total lógica/render. **No se copia código, nombres, monstruos,
armas, niveles ni assets de Doom.** El juego debe ser publicable sin
heredar la GPL del fuente estudiado.

## Fantasía y pilares

1. **Velocidad con peso.** Te mueves rápido, la escopeta truena en pasillos
   estrechos y cada sala es una decisión de posicionamiento, no un pasillo
   de tiro al blanco.
2. **El ruido tiene consecuencias.** Disparar despierta lo que hay tras la
   siguiente puerta. El sigilo no es un sistema aparte: es no disparar
   todavía.
3. **El nivel es un lugar, no un corredor.** Secretos, atajos, puertas de
   sigilo, ascensores, luces que parpadean y arenas que se cierran. El
   automapa-pergamino premia explorar.
4. **Dark como identidad, no como iluminación baja.** Piedra desgastada,
   madera oscura, pizarra, rojo sangre, dorado viejo y luz cálida de
   antorcha contra la oscuridad. Oscuro no significa ilegible.
5. **Sistemas reales y probados.** Nada decorativo: cada arma, carta,
   reliquia y especial de nivel hace exactamente lo que declara, probado
   en espejo Python antes de afirmar que funciona.

## Relación con MINES & KINGDOMS

Mismo universo (Vigilia, Velo, Ceniza), mismo bestiario de origen
(Brumol, Sombraúlla, araña de Velo, Vharok) reinterpretado en primera
persona, y cartas/reliquias como mejoras entre niveles. **Sin dependencia
técnica ni de guardado**: VELO DE CENIZA se juega y se entiende solo; no
importa código del otro proyecto, solo disciplina de trabajo (fases con
compuerta, lógica pura probada en espejo, entregas descargables,
limitaciones honestas).

## Qué es y qué no es

Es: FPS de episodios con niveles por sectores, secretos, sigilos, jefes,
progresión ligera entre niveles, guardado versionado, PC y Android.

No es: clon de Doom, shooter militar moderno, juego de sigilo, roguelike
de generación infinita, multijugador (fuera de alcance v1; el tick
determinista lo dejaría posible, pero no se promete), ni mundo abierto.

## Alcance v1

- **4 episodios × 5 niveles = 20 niveles** (el quinto de cada episodio es
  arena de jefe), **más 1 nivel secreto escondido por episodio** (4 en
  total, fuera de la cuenta de 20; se accede por salida secreta y no
  bloquea la campaña).
- 6 armas originales, 8 enemigos comunes, 4 jefes de episodio.
- 3 sigilos, secretos contados por nivel, automapa-pergamino.
- Cartas y reliquias entre niveles (elección 1 de 3, efectos reales).
- 4 dificultades, guardado versionado con autosave, menús completos,
  música adaptativa y efectos originales.
- Plataformas objetivo: Windows, Linux, macOS y Android (exportación
  documentada; ninguna afirmada sin ejecutarla).

## Estándar de trabajo

Fases 0–6 con compuerta de aprobación del usuario (ver
`04-fases-y-entregables.md`). Cada fase entrega proyecto descargable,
pruebas reales con números, errores encontrados/corregidos y limitaciones
honestas. Sin Godot en la máquina de desarrollo: la lógica se prueba en
espejo Python; render, captura de ratón y sensaciones se verifican en la
primera apertura del usuario en Godot 4.
