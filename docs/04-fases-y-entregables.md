# 04 — Fases y entregables

Cada fase produce una versión ejecutable sobre la misma base, con entrega
descargable, pruebas reales con números, errores encontrados/corregidos,
limitaciones honestas y **compuerta de aprobación del usuario** antes de
seguir. No se avanza con errores críticos abiertos de la fase anterior.

Campaña fijada por el usuario: **4 episodios × 5 niveles = 20 niveles**,
cada episodio cierra con jefe en su quinto nivel, **más 1 nivel secreto
escondido por episodio** (4 en total, aparte de los 20).

## Fase 0 — Diseño y arquitectura (esta entrega)
Visión, diseño completo, arquitectura, plan de pruebas, fases y dirección
artística; estructura de módulos con contratos; `project.godot` y presets
base; validación estructural ejecutada y registrada en
`docs/06-validacion-fase0.md`.
Salida: validador en verde y aprobación del usuario.

## Fase 1 — Núcleo FPS
Formato de nivel v1 y compilador/validador, mapa de sectores compilado a
mallas 3D, movimiento con aceleración/fricción y colisiones, cámara con
ratón, sala de prueba jugable, tick determinista probado en espejo.
Salida: moverse por una sala de sectores con puertas básicas; pruebas de
colisión y determinismo en verde.

## Fase 2 — Combate
Armas originales por máquina de estados, enemigos por tabla de estados con
alerta por sonido/vista y navegación, daño/armadura, HUD básico.
Salida: arena de combate jugable y completable; IA sin atascos en
escenarios de prueba.

## Fase 3 — Niveles vivos
Especiales completos (puertas de sigilo, ascensores, trampas, secretos,
salida y salida secreta), automapa-pergamino, flujo de autoría decidido,
primer nivel completo (E1M1) con secretos.
Salida: nivel completo de principio a fin con pantalla de resultados.

## Fase 4 — Bestiario, jefes y progresión
Roster completo de 8 enemigos, jefes de episodio con fases, cartas y
reliquias entre niveles con efectos exactos.
Salida: episodio 1 completo (5 niveles + secreto) con su jefe.

## Fase 5 — Campaña completa
Episodios 2–4 (15 niveles + 3 secretos restantes), progresión y perfil,
guardado versionado con autosave, menús completos, audio adaptativo,
dificultades. Total entregado: **20 niveles + 4 secretos, 4 jefes**.
Salida: campaña entera jugable de principio a fin en simulación guionizada.

## Fase 6 — QA y entrega final
Campaña completa simulada, fuzzing de invariantes, auditoría completa,
balance antes/después, paquete v1.0 y lista exacta de primera apertura en
Godot con criterios de «terminado» tras esa verificación.
Salida: paquete final verificado archivo por archivo.
