# tests — Pruebas

La lógica pura se prueba en espejo Python (`tests/reference/`, desde la
Fase 1) con suite ejecutada de verdad; la estructura se valida con
`tools/validate_faseN.py` por fase. Sin Godot en la máquina de desarrollo:
render, controles y rendimiento se verifican en la primera apertura del
usuario en Godot 4. Ver `docs/03-plan-de-pruebas.md`.

`tests/godot/` sí ejecuta el juego real: `prueba_niveles.tscn`
(arranque, niveles, menús, catálogo) y `huella.gd` (la simulación se
comporta igual antes y después de un cambio de código).
