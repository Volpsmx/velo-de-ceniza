# 05 — Dirección artística

Identidad dark/grimdark propia, la misma del reino de MINES & KINGDOMS,
trasladada a primera persona. Dark como estilo, no como iluminación baja:
oscuro no significa ilegible.

## Paleta y materiales

- Piedra gris oscura desgastada, madera envejecida, pizarra y teja rojo
  sangre apagada, verdes musgosos profundos, agua oscura azul verdosa.
- Acentos que brillan contra la oscuridad: rojo sangre, dorado viejo,
  luz cálida de antorchas y ventanas, cristal morado del Velo, brasa de
  sigilo.
- Texturas de pared/suelo/techo en alta resolución pictórica (no pixel art
  de 1993), repetibles sin costura visible, con variación por sector
  (musgo, grietas, estandartes, cadenas, gárgolas) para que ningún pasillo
  se lea genérico.
- Iluminación: luz de sector como base (barata, con parpadeo y fundido
  como lenguaje de nivel) + luces dinámicas puntuales con presupuesto por
  calidad (antorchas, disparos, cristal). Niebla de ceniza y partículas
  ambientales por zona.

## Enemigos y armas

- Siluetas inconfundibles a distancia y en penumbra: cada enemigo se
  reconoce por forma y color de acento antes que por detalle.
- Sprites en primera persona con rotaciones según ángulo (objetivo 8;
  mínimo viable documentado por enemigo si el arte no llega), animación
  por estados (dormir, caminar, atacar, dolor, morir) coherente con la
  máquina de estados de datos.
- Armas en primera persona con manos/guanteletes del Vigía, destello,
  retroceso y recarga legibles; cada arma con silueta y sonido propios.
- Jefes a escala mayor que cualquier enemigo común, con telegrafiado
  visual claro de sus golpes de área.

## UI

- HUD de piedra/hierro/latón oscuro con dorado viejo, tipografía con
  carácter y licencia libre incluida, iconos de sigilo/munición legibles.
- Automapa como pergamino del Vigía: tinta sobre fondo oscuro, secretos
  que aparecen solo al abrirse.
- Menús con fondo original de la catedral-fortaleza bajo ceniza; nada de
  plantilla genérica.

## Producción y estándar de revisión

- Arte generado pieza a pieza en la clave dark del set ya producido para
  MINES & KINGDOMS, con **revisión visual antes de aceptar**: deformado,
  genérico o fuera de paleta se regenera; rechazos documentados.
- Texturas: repetibilidad verificada por código (costura medida) y en
  composición de prueba.
- Sprites: transparencia real, tamaños normalizados, manifiesto con
  pivotes y rotaciones por enemigo en `docs/` al producirse.
- Audio original sintetizado, sin material con copyright, verificado
  (niveles, loops, sin clipping) como en la Fase 6 anterior.
