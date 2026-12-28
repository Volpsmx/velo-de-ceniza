# src/ui — Interfaz

**Estado:** v1.0.0 (Fase 6): `hud.gd` (combate, barra de jefe con nombre/fase,
indicador de veneno, cartas/reliquias activas con magnitudes de
`sim.modificadores`, mensajes de eventos Fase 4, pantalla inicial con
selector de dificultad, pausa con cambio de dificultad, elección 1 de 3
de carta/reliquia con icono/nombre/descripción/rareza, fin de nivel,
muerte, fin de episodio, táctil) y `automap_view.gd`
(automapa-pergamino).

## Responsabilidad
HUD, automapa-pergamino, menús, pantallas de elección y de fin de
nivel/episodio. Solo presentación: lee `CombatSim` de forma defensiva
(`.get` ante `jefe_actual`, veneno y campos del contrato Fase 4) y emite
intenciones por señales (`dificultad_elegida`, `eleccion`, `reanudar`,
`reiniciar`, `arena`, `volver_episodio`, `reiniciar_episodio`,
`menu_principal`, `reintentar_carga`, `salir`). El flujo lo decide
`src/main.gd`.

## Contrato
Botones de pantalla ≥48 px y enfocables (foco inicial al abrir, flechas +
Enter, teclas 1-3 en la elección); Esc no salta elección ni fin. Iconos
`res://assets/ui/carta_<id>.png` / `reliquia_<id>.png` si existen; si
faltan, marco del HUD, sin romper. Controles táctiles solo en juego.

## Qué NO debe hacer
Modificar la simulación directamente.
