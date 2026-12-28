# 11 — Autoría de niveles (flujo decidido en Fase 3)

Decisión de la Fase 3 (arquitectura §Autoría): **autoría en texto
asistida por validador**, sin editor propio todavía. Los niveles son
datos JSON versionables; se escriben con el constructor de sectores
(`tools/nivel_builder.py`) y **ningún nivel entra al juego sin pasar
`tools/validar_nivel.py` sin avisos**. Si producir 20 niveles +
4 secretos así se vuelve lento, el editor 2D se replantea en la
Fase 5 con este mismo formato como salida.

## Flujo de trabajo

```bash
# 1. partir de la plantilla (o copiar la autoría de E1M1)
python3 tools/plantilla_nivel.py assets/levels/e1m2.json
# 2. editar sectores/cosas en un script de autoría propio
#    (ver tools/autoria_e1m1.py como ejemplo completo)
python3 tools/autoria_e1m2.py
# 3. validar antes de jugar: errores con código y detalle legible
python3 tools/validar_nivel.py assets/levels/e1m2.json
```

## Cómo se declara un nivel

Cada sector es un polígono CCW (interior a la izquierda). Una arista
compartida por dos sectores se convierte en linedef de dos lados;
una sin pareja, en sólida. Los especiales se asignan por regla de
pareja de sectores o por arista concreta. Las cosas son tuplas
`(tipo, [x, y], ángulo_grados)`.

Sector: `nombre, poli, suelo, techo, tex_suelo, tex_techo, luz,
tex_pared, especial, tag` y, si se mueve, `suelo_min/suelo_max`
(ascensor/plataforma) o `techo_min` (techo trampa).

## Catálogo de especiales (semántica exacta)

| Especial | Dónde | Semántica |
|---|---|---|
| `puerta` | linedef + sector `puerta` | Usar (E) abre el sector puerta; cierra sola a los 4 s sin nadie dentro |
| `puerta_sigilo` | linedef tag 1/2/3 + sector `puerta` | Como puerta, pero exige sigilo brasa/velo/ceniza; sin él avisa «Sellado. Necesitas el sigilo de…» |
| `puerta_cierre` | linedef + sector `puerta` | Abre al usar y cierra en cuanto cruzas, o a los 1,2 s |
| `pared_secreta` | linedef dos_lados, bandera `secreta` | Panel que se abre al usar (2 s); en el automapa parece pared normal hasta abrirse |
| `ascensor` | linedef tag=T, sector tag=T con rango de suelo | Usar alterna el suelo entre `suelo_min` y `suelo_max` a 1 m/s; arrastra a quien pisa |
| `plataforma` | linedef tag=T, sector tag=T con rango | Ciclo continuo entre extremos a 0,8 m/s con pausa de 1 s |
| `techo_trampa` | linedef dos_lados tag=T, sector tag=T con `techo_min` | Al **entrar** cruzando la linedef, el techo baja a 2,5 m/s, pausa 1 s y sube a 0,8 m/s; aplasta a 20/s a quien quede bajo |
| `interruptor` | linedef tag=T | Usar alterna puertas/móviles con ese tag; una puerta abierta por interruptor **no vuelve a cerrar** |
| `teletransporte` | linedef dos_lados tag=T | Al cruzar, lleva a la cosa `destino_teletransporte` cuyo sector tiene tag=T, con su ángulo |
| `salida` / `salida_secreta` | linedef (normalmente sólida) | Usar termina el nivel y muestra estadísticas |
| `dano_5/10/20` | especial de sector | Daño por segundo al jugador que pisa el suelo |
| `secreto` | especial de sector | Cuenta al entrar por primera vez |
| `luz_parpadeante` | especial de sector | La luz cae al 25 % en bloques pseudoaleatorios de 0,1 s, determinista por sector y tick |
| `luz_pulsante` | especial de sector | Pulso senoidal entre 45 % y 100 %, periodo 2,4 s |
| `bloquea_paso` | bandera de linedef | Dos lados que se ven pero no se cruzan ni dejan pasar vista/sonido (bordes de cámara de sigilo) |

## Qué valida el compilador

Formato y rangos, cierre de sectores, sidedefs huérfanos, cosas
dentro de un sector, especiales con destino real
(`especial_sin_destino`, `puerta_sin_sector`, `sigilo_invalido`,
`movil_sin_rango`), alcanzabilidad desde el inicio con sigilos
progresivos y teletransportes (un ascensor conecta ambos pisos),
salida alcanzable, sigilo antes que su puerta, y avisos de sectores
o secretos inalcanzables. Un nivel de campaña debe validar **sin
avisos**; la sala de prueba de la Fase 1 tiene un aviso esperado
(repisa alta inalcanzable caminando, es un banco de pruebas).
