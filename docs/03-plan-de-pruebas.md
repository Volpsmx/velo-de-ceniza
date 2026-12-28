# 03 — Plan de pruebas

Regla de la casa: no se afirma una prueba que no se ejecutó. Sin Godot en
la máquina de desarrollo, la lógica se prueba en espejo Python
(`tests/reference/`) y la estructura con validadores en `tools/`; render,
captura de ratón, layout y rendimiento en dispositivo se verifican en la
primera apertura del usuario en Godot 4, con lista exacta por fase.

## Por fase

- **Fase 0**: `tools/validate_fase0.py` — estructura de módulos y assets,
  contratos presentes, docs 00–05, `project.godot` parseable con claves y
  acciones de entrada esperadas, presets de exportación, sin referencias
  `res://` a archivos inexistentes, README y `.gitignore`.
- **Fase 1**: espejo de movimiento/colisión contra linedefs (deslizar por
  pared, escalón ≤ 0,55 m, caída), compilador de nivel de prueba
  (alcanzabilidad, fugas), determinismo de tick con entradas guionizadas.
- **Fase 2**: armas (daño/cadencia/dispersión exactos, radio de alerta),
  enemigos por estados (dormir/despertar por vista y por sonido propagado
  por sectores, perseguir sin atascarse, atacar, dolor, morir, botín),
  daño/armadura exactos, determinismo de combate guionizado.
- **Fase 3**: especiales de linedef/sector uno a uno (puerta, sigilo,
  ascensor, trampa, teletransporte, secreto, salida y salida secreta),
  automapa (solo visitado, secretas ocultas), primer nivel completo
  completable por jugador guionizado, validador de niveles en los niveles
  entregados.
- **Fase 4**: bestiario completo y jefes por fases con telegrafiado,
  cartas/reliquias con efecto exacto y rechazos con motivo, apilado con
  topes.
- **Fase 5**: campaña 4 episodios × 5 niveles + 4 secretos: desbloqueos,
  progresión entre niveles, guardado ida y vuelta exacta (también en
  mitad de nivel), migración de versión, dificultades aplicadas de verdad
  (conteos por banderas de cosa, multiplicadores).
- **Fase 6**: QA — campaña completa simulada con jugador guionizado hasta
  el jefe del episodio 4, fuzzing de invariantes (vida/munición nunca
  negativos, enemigos dentro de sectores, sin estados imposibles),
  auditoría GDScript (referencias, señales, botones con función), arte/
  audio verificados, balance antes/después medido, paquete final y lista
  de primera apertura.

## Invariantes siempre

- Misma semilla + mismas entradas = mismo estado, también tras
  guardar/cargar.
- Ningún recurso (vida, armadura, munición) fuera de rango.
- Ninguna entidad fuera de un sector válido ni atravesando linedef sólida.
- Todo nivel entregado pasa el compilador/validador (alcanzable, sin
  fugas, sigilos antes que sus puertas, salida secreta solo donde toca).
- Constantes espejadas GDScript ↔ Python idénticas, comprobadas por el
  validador de cada fase.
