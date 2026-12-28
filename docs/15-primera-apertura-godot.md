# 15 — Primera apertura en Godot con ventana real

Lista exacta para verificar VELO DE CENIZA v1.0.0 en tu pantalla.
Lo ya probado aquí: lógica en espejo Python, Godot 4.2.2 headless
(importación + 180 frames, 0 errores de script) y capturas reales
por render de software (Xvfb + Mesa llvmpipe OpenGL3). Lo que solo
tu ventana/dispositivo puede confirmar está en esta lista.

## Antes de abrir

- [ ] Godot **4.2.2** instalado (otra 4.x puede importar, pero la
      validación se hizo en 4.2.2).
- [ ] Descomprime `velo-de-ceniza_v1.0.zip` en una carpeta tuya.
- [ ] Godot → **Importar** → `project.godot` → **Importar y editar**.
      La primera importación tarda: genera `.godot/` y texturas.
- [ ] Si el editor marca errores al importar, copia el texto exacto
      completo (panel Salida/Depurador) y envíalo tal cual.

## Título y menús (2 minutos)

- [ ] Pantalla de título: arte de catedral bajo ceniza, emblema,
      «VELO DE CENIZA» en serif dorada, ceniza/brasas animadas y
      «Pulsa una tecla o haz clic…» con pulso. Nada genérico, sin
      halo de puntos tras los botones.
- [ ] Clic/tecla entra al menú principal sobre el arte, botones de
      piedra/latón con hover/foco en brasa (ratón y flechas+Enter).
- [ ] Campaña, Cargar, Opciones y Créditos abren y vuelven con
      Volver y con Esc, sin quedarse un panel encima del juego.
- [ ] Opciones: mueve un volumen y la sensibilidad, sal y vuelve a
      entrar: deben persistir y aplicarse.
- [ ] Corona aparece bloqueada hasta completar en Verdugo.

## E1M1 jugando (5 minutos)

- [ ] F5 → Campaña → Vigía → E1M1. Naces mirando al pasillo con un
      acólito y la puerta a la vista, no contra una pared.
- [ ] Arquitectura, suelo y techo distinguibles en clave dark
      (ni negro puro ni lavado). Antorchas con resplandor.
- [ ] Clic captura el ratón; WASD + ratón suaves, sin tirones ni
      giro brusco al nacer. Esc pausa y libera el ratón; reanudar
      lo recaptura.
- [ ] HUD: vida/armadura abajo a la izquierda, arma abajo a la
      derecha a tamaño razonable (no tapa media pantalla), título
      de nivel sin solapes y sin texto de depuración.
- [ ] Dispara la escopeta: fogonazo, retroceso, sonido y enemigos
      de la sala despiertan; tras puerta cerrada, la sala vecina
      sigue dormida. La daga no despierta a nadie.
- [ ] Cambia armas 1–6 y con rueda: las 6 se ven bien ancladas.
- [ ] Tab: automapa-pergamino solo con lo visitado. Con la reliquia
      Campana de vigía deben verse marcadores de enemigos dormidos.
- [ ] Puerta, sigilo de brasa, ascensor y salida funcionan; la
      pantalla de fin muestra estadísticas y elección de carta.

## Guardado (2 minutos)

- [ ] En mitad de nivel: Esc → Guardar en ranura 1 → sigue jugando
      un minuto → Cargar ranura 1: vuelves al estado guardado.
- [ ] Cierra el juego y reabre: **Continuar** retoma el autoguardado.
- [ ] Borrar una ranura pide confirmación y no borra las demás.

## Rendimiento y audio

- [ ] FPS estables en tu GPU (objetivo 60) en E1M1 y en un nivel
      tardío (E4M1 desde el selector si está desbloqueado en tu
      perfil; si no, la arena). Sin tirones al abrir puertas.
- [ ] Música de exploración sube a combate al despertar enemigos y
      a tema de jefe en un M5; SFX de armas/puertas/recogidas sin
      clipping ni silencios raros. Ambiente por episodio audible.
- [ ] En Android (si exportas): joystick, mirada táctil y botones
      responden sin doble disparo; FPS y calor razonables.

## Errores probables y qué enviar

- **Error de script al importar/arrancar:** texto exacto + qué
  hiciste justo antes. No lo resumas.
- **`mesh_get_surface_count: Parameter "m" is null`:** artefacto
  conocido del renderer dummy en headless. Si aparece **con ventana
  real**, anótalo con el nivel y el momento: hay que confirmarlo o
  descartarlo en GPU real.
- **Cursor personalizado / Blend sin ruta (avisos de importación):**
  conocidos y benignos en 4.2.2 headless; si en ventana se ven
  mal el cursor o algún material, captura y mensaje.
- **Glifos 🔒☠⚔✓✕▲ como cuadros:** la fuente propia no los trae y
  dependen del fallback del sistema. Si se ven como tofu, dilo:
  se sustituyen por iconos.
- **Arma/enemigo con escala rara en tu resolución:** captura con
  resolución y escala UI usadas.

## Exportaciones (cuando quieras publicar)

Requisitos exactos en `README-TECNICO.md`. Resumen: plantillas
4.2.2 para todo; Windows sin firma avisa SmartScreen; macOS exige
Developer ID + notarización para distribuir; Android exige SDK +
JDK 17 + keystore propio respaldado. Ninguna exportación está
verificada todavía: la primera de cada plataforma se prueba en
máquina/dispositivo limpio antes de publicar.

## Criterio de «terminado» tras esta verificación

VELO DE CENIZA se declara terminado v1.0 cuando, en ventana real:

1. Importa y arranca sin errores de script.
2. Título y menús se ven espectaculares y sin defectos (halo,
   solapes, botones muertos, foco roto).
3. E1M1 se juega de principio a fin con ratón capturado, HUD y
   armas correctos, sonido y FPS estables.
4. Guardar/cargar/autoguardado funcionan tras reiniciar el juego.
5. Ningún defecto bloqueante de la lista de errores probables.

Si algo falla, el mensaje exacto o la captura bastan para corregirlo
sobre esta base y reempaquetar. MINES & KINGDOMS tiene defectos de
menú conocidos (título ausente, texto cortado) que quedaron fuera
del alcance de esta fase y no se tocaron aquí.
