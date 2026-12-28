#!/usr/bin/env python3
"""Validación estructural de la Fase 0 de VELO DE CENIZA.

Comprueba, solo con la biblioteca estándar de Python:
  1. Estructura completa de módulos src/ y assets/.
  2. README de contrato presente y no vacío en cada módulo.
  3. Documentos docs/00..05 presentes y no vacíos, con la estructura de
     campaña fijada (4 episodios x 5 niveles = 20 + secretos) en visión,
     diseño y fases.
  4. project.godot parseable con claves y acciones de entrada FPS.
  5. export_presets.cfg con los 4 presets objetivo.
  6. Sin referencias res:// a archivos inexistentes en la configuración.
  7. README raíz y .gitignore presentes.

NO valida importación en Godot ni parseo GDScript en motor: en esta
máquina no hay binario de Godot (limitación documentada).

Uso:  python3 tools/validate_fase0.py   (sale 0 si todo pasa, 1 si falla)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MODULES = [
    "core", "world", "render", "player", "weapons", "enemies", "bosses",
    "combat", "levels", "progression", "ui", "audio", "save_system",
]
ASSET_DIRS = ["sprites", "textures", "audio", "fonts", "ui", "levels"]
DOCS = [
    "00-vision-y-alcance.md", "01-diseno-juego.md", "02-arquitectura.md",
    "03-plan-de-pruebas.md", "04-fases-y-entregables.md",
    "05-direccion-artistica.md",
]
EXPECTED_PROJECT_KEYS = [
    ("application", "config/name"),
    ("application", "config/version"),
    ("display", "window/size/viewport_width"),
    ("display", "window/size/viewport_height"),
    ("display", "window/stretch/mode"),
    ("rendering", "renderer/rendering_method"),
    ("autoload", "EventBus"),
]
EXPECTED_ACTIONS = [
    "move_forward", "move_back", "move_left", "move_right", "jump",
    "use", "fire", "weapon_1", "weapon_6", "weapon_next", "weapon_prev",
    "walk_slow", "automap", "pause_game",
]
EXPECTED_PRESETS = ["Windows Desktop", "Linux", "macOS", "Android"]
CAMPAIGN_DOCS = ["00-vision-y-alcance.md", "01-diseno-juego.md",
                 "04-fases-y-entregables.md"]

failures: list[str] = []
checks = 0


def check(ok: bool, label: str) -> None:
    global checks
    checks += 1
    print(f"[{'OK ' if ok else 'FAIL'}] {label}")
    if not ok:
        failures.append(label)


def parse_godot_ini(path: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = ""
    sections[current] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            current = m.group(1)
            sections.setdefault(current, {})
            continue
        m = re.match(r"^([A-Za-z0-9_/.\-]+)=(.*)$", line)
        if m:
            sections[current][m.group(1)] = m.group(2)
    return sections


def main() -> int:
    for mod in MODULES:
        d = ROOT / "src" / mod
        check(d.is_dir(), f"módulo src/{mod} existe")
        readme = d / "README.md"
        check(readme.is_file() and readme.stat().st_size > 200,
              f"contrato src/{mod}/README.md presente y no vacío")
    for asset in ASSET_DIRS:
        check((ROOT / "assets" / asset).is_dir(), f"assets/{asset} existe")
    for doc in DOCS:
        p = ROOT / "docs" / doc
        check(p.is_file() and p.stat().st_size > 500,
              f"docs/{doc} presente y no vacío")
    for doc in CAMPAIGN_DOCS:
        text = (ROOT / "docs" / doc).read_text(encoding="utf-8")
        check("4 episodios" in text and "20" in text,
              f"docs/{doc} fija campaña 4 episodios / 20 niveles")
        check("secreto" in text.lower(),
              f"docs/{doc} contempla niveles secretos aparte")

    project = ROOT / "project.godot"
    check(project.is_file(), "project.godot existe")
    cfg = parse_godot_ini(project)
    for section, key in EXPECTED_PROJECT_KEYS:
        check(key in cfg.get(section, {}),
              f"project.godot [{section}] {key}")
    for action in EXPECTED_ACTIONS:
        check(action in cfg.get("input", {}),
              f"project.godot acción de entrada {action}")
    check(cfg.get("", {}).get("config_version") == "5",
          "project.godot config_version=5 (Godot 4)")

    presets = ROOT / "export_presets.cfg"
    check(presets.is_file(), "export_presets.cfg existe")
    ptext = presets.read_text(encoding="utf-8")
    for name in EXPECTED_PRESETS:
        check(f'name="{name}"' in ptext, f"preset de exportación {name}")
    check("NO se ha ejecutado ninguna exportación" in ptext,
          "presets documentan que no se exportó nada")

    for cfg_file in (project, presets):
        for ref in re.findall(r"res://([A-Za-z0-9_./\-]+)", cfg_file.read_text(encoding="utf-8")):
            check((ROOT / ref).is_file(),
                  f"referencia res://{ref} en {cfg_file.name} existe")

    check((ROOT / "src/core/event_bus.gd").is_file(),
          "esqueleto src/core/event_bus.gd existe")
    check((ROOT / "README.md").stat().st_size > 500, "README raíz presente")
    check((ROOT / ".gitignore").is_file(), ".gitignore presente")
    check((ROOT / "tests/README.md").is_file(), "tests/README.md presente")

    print(f"\nComprobaciones: {checks} · Fallos: {len(failures)}")
    if failures:
        print("RESULTADO: FALLO")
        return 1
    print("RESULTADO: OK — Fase 0 estructuralmente válida")
    print("Limitación: sin Godot instalado no se validó importación, "
          "parseo/ejecución GDScript en motor ni exportación.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
