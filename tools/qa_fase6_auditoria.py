#!/usr/bin/env python3
"""Auditoría QA Fase 6 de VELO DE CENIZA (solo lectura salvo --json).

Comprueba de forma reproducible, sin ejecutar el motor:
  * referencias res:// literales y dinámicas expandidas desde catálogos
    (texturas, sprites de armas/enemigos/jefes, iconos carta/reliquia,
    niveles eXmY/secreto, audio por tablas y plantillas);
  * señales declaradas/emitidas/conectadas con aridad (EventBus, Hud,
    SaveManager y señales builtin conectadas en la UI);
  * llamadas entre módulos contra definiciones reales: ClassName.metodo,
    ClassName.CONSTANTE, variables con tipo conocido (declaración tipada,
    asignación ClassName.new()/load de script conocido, autoloads) y
    llamadas desnudas contra funciones del propio archivo + builtins;
  * botones/controles creados y conexiones pressed/button_down/button_up/
    toggled/value_changed/item_selected, focus_mode y mouse_filter;
  * TODO/FIXME/print/debug, funciones/constantes sin referencias;
  * imágenes PNG (dimensiones, modo, alfa, esquinas, halo verde, caja de
    contenido, costura de texturas) y uso/no uso;
  * audio OGG decodificado con ffmpeg (duración, canales, pico, RMS,
    clipping, silencio inicial/final, salto de loop) contra manifiesto.

Uso: python3 tools/qa_fase6_auditoria.py [--json /tmp/qa.json]
     [--sin-audio] [--sin-imagenes]
Salida 0 si no hay errores duros (referencia rota, aridad, método
inexistente en tipo conocido); 1 en caso contrario. Los avisos
(código muerto, assets sin uso, señales sin oyente) no fallan.
"""
import argparse
import json
import math
import os
import re
import struct
import subprocess
import sys
from collections import defaultdict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- utilidades

def leer(ruta):
    with open(os.path.join(RAIZ, ruta), encoding="utf-8") as f:
        return f.read()


def sin_comentarios(texto):
    """Quita comentarios # respetando cadenas; conserva saltos de línea."""
    salida = []
    i, n = 0, len(texto)
    en_cadena = None
    while i < n:
        c = texto[i]
        if en_cadena:
            salida.append(c)
            if c == "\\" and i + 1 < n:
                salida.append(texto[i + 1])
                i += 2
                continue
            if c == en_cadena:
                en_cadena = None
            i += 1
        elif c in "\"'":
            en_cadena = c
            salida.append(c)
            i += 1
        elif c == "#":
            while i < n and texto[i] != "\n":
                i += 1
        else:
            salida.append(c)
            i += 1
    return "".join(salida)


def sin_cadenas(texto):
    """Sustituye el contenido de cadenas por espacios (misma longitud)."""
    salida = []
    i, n = 0, len(texto)
    en_cadena = None
    while i < n:
        c = texto[i]
        if en_cadena:
            if c == "\\" and i + 1 < n:
                salida.append("  "); i += 2; continue
            salida.append(c if c in "\"'\n" else " ")
            if c == en_cadena:
                en_cadena = None
            i += 1
        elif c in "\"'":
            en_cadena = c; salida.append(c); i += 1
        else:
            salida.append(c); i += 1
    return "".join(salida)


def linea_de(texto, pos):
    return texto.count("\n", 0, pos) + 1


def dividir_args(s):
    """Divide por comas de nivel superior; '' -> []."""
    if not s.strip():
        return []
    partes, prof, en_cadena, actual = [], 0, None, []
    i = 0
    while i < len(s):
        c = s[i]
        if en_cadena:
            actual.append(c)
            if c == "\\" and i + 1 < len(s):
                actual.append(s[i + 1]); i += 2; continue
            if c == en_cadena:
                en_cadena = None
        elif c in "\"'":
            en_cadena = c; actual.append(c)
        elif c in "([{":
            prof += 1; actual.append(c)
        elif c in ")]}":
            prof -= 1; actual.append(c)
        elif c == "," and prof == 0:
            partes.append("".join(actual)); actual = []
        else:
            actual.append(c)
        i += 1
    if "".join(actual).strip():
        partes.append("".join(actual))
    return partes


def extraer_parentesis(texto, pos):
    """pos apunta a '('. Devuelve (contenido, pos_cierre)."""
    prof, en_cadena, i = 0, None, pos
    while i < len(texto):
        c = texto[i]
        if en_cadena:
            if c == "\\":
                i += 2; continue
            if c == en_cadena:
                en_cadena = None
        elif c in "\"'":
            en_cadena = c
        elif c == "(":
            prof += 1
        elif c == ")":
            prof -= 1
            if prof == 0:
                return texto[pos + 1:i], i
        i += 1
    return texto[pos + 1:], len(texto) - 1


def aridad_params(params):
    """(min, max) de una lista de parámetros GDScript; max None = varargs."""
    args = dividir_args(params)
    minimo = 0
    for a in args:
        a = a.strip()
        if a.startswith("..."):
            return minimo, None
        if "=" not in a:
            minimo += 1
    return minimo, len(args)


# ---------------------------------------------------------------- modelo GD

class ArchivoGD:
    def __init__(self, ruta):
        self.ruta = ruta
        self.texto = leer(ruta)
        self.codigo = sin_comentarios(self.texto)
        self.clase = None
        m = re.search(r"^class_name\s+(\w+)", self.codigo, re.M)
        if m:
            self.clase = m.group(1)
        m = re.search(r"^extends\s+([\w.]+)", self.codigo, re.M)
        self.extiende = m.group(1) if m else ""
        self.senales = {}      # nombre -> aridad
        self.funciones = {}    # nombre -> (min, max, linea, estatica)
        self.constantes = set()
        self.variables = set()  # miembros var de nivel superior
        self._parsear()

    def _parsear(self):
        cod = self.codigo
        for m in re.finditer(r"^signal\s+(\w+)\s*(\(([^)]*)\))?", cod, re.M):
            params = m.group(3) or ""
            # señales multilínea: si el paréntesis no cierra en la línea
            if m.group(2) and cod[m.start():].split("\n")[0].count("(") > \
                    cod[m.start():].split("\n")[0].count(")"):
                contenido, _ = extraer_parentesis(cod, cod.index("(", m.start()))
                params = contenido
            self.senales[m.group(1)] = len(dividir_args(params))
        for m in re.finditer(r"^(static\s+)?func\s+(\w+)\s*\(", cod, re.M):
            contenido, _ = extraer_parentesis(cod, m.end() - 1)
            mn, mx = aridad_params(contenido)
            self.funciones[m.group(2)] = (mn, mx, linea_de(cod, m.start()),
                                           bool(m.group(1)))
        for m in re.finditer(r"^const\s+(\w+)", cod, re.M):
            self.constantes.add(m.group(1))
        for m in re.finditer(r"^(?:@\w+(?:\([^)]*\))?\s+)?var\s+(\w+)", cod, re.M):
            self.variables.add(m.group(1))
        for m in re.finditer(r"^enum\s+(\w+)?\s*\{([^}]*)\}", cod, re.M | re.S):
            if m.group(1):
                self.constantes.add(m.group(1))
            for nombre in re.findall(r"(\w+)\s*(?:=|,|$)", m.group(2)):
                self.constantes.add(nombre)

    def miembros(self):
        return set(self.funciones) | self.constantes | self.variables | set(self.senales)


BUILTINS_DESNUDOS = {
    "abs", "absf", "absi", "acos", "asin", "atan", "atan2", "ceil", "ceilf",
    "clamp", "clampf", "clampi", "cos", "deg_to_rad", "exp", "floor",
    "floorf", "fmod", "fposmod", "hash", "is_equal_approx", "is_finite",
    "is_inf", "is_nan", "lerp", "lerpf", "linear_to_db", "db_to_linear",
    "log", "max", "maxf", "maxi", "min", "minf", "mini", "move_toward",
    "pow", "rad_to_deg", "randf", "randf_range", "randi", "randi_range",
    "round", "roundf", "sign", "signf", "sin", "snapped", "sqrt", "tan",
    "wrapf", "wrapi", "print", "printerr", "push_error", "push_warning",
    "len", "range", "str", "type_string", "typeof", "is_instance_valid",
    "weakref", "load", "preload", "convert", "var_to_str", "str_to_var",
    # Node / Object / CanvasItem / Control / Node3D heredados frecuentes
    "add_child", "add_sibling", "remove_child", "get_child", "get_children",
    "get_child_count", "get_node", "get_node_or_null", "get_parent",
    "get_tree", "get_viewport", "get_window", "is_inside_tree", "queue_free",
    "free", "set_process", "set_physics_process", "set_process_input",
    "set_process_unhandled_input", "create_tween", "get_global_mouse_position",
    "get_local_mouse_position", "get_rect", "get_global_rect",
    "has_method", "has_signal", "call", "call_deferred", "emit_signal",
    "connect", "disconnect", "is_connected", "set", "get", "set_meta",
    "get_meta", "has_meta", "duplicate", "hide", "show", "grab_focus",
    "release_focus", "has_focus", "queue_redraw", "update_minimum_size",
    "reset_size", "set_anchors_preset", "set_anchors_and_offsets_preset",
    "get_theme_font", "get_theme_font_size", "add_theme_font_size_override",
    "add_theme_color_override", "add_theme_stylebox_override",
    "add_theme_constant_override", "get_theme_stylebox",
    "look_at", "look_at_from_position", "rotate_x", "rotate_y", "rotate_z",
    "translate", "get_world_3d", "get_camera_3d", "to_global", "to_local",
    "get_path", "get_name", "set_name", "find_child", "find_children",
    "owner", "get_multiplayer_authority", "rpc", "tr", "get_class",
    "is_class", "get_instance_id", "get_script", "set_script",
    "notification", "propagate_notification", "get_property_list",
    "get_method_list", "get_signal_list", "get_signal_connection_list",
    "is_queued_for_deletion", "request_ready", "is_node_ready",
    "get_groups", "add_to_group", "remove_from_group", "is_in_group",
    "get_first_node_in_group", "set_deferred", "call_group",
    "get_tree_string", "print_tree", "get_index", "move_child",
    "reparent", "replace_by", "set_owner", "get_owner", "set_scene_file_path",
    "get_scene_file_path", "get_unique_id", "create_instance",
    "get_global_transform", "get_transform", "set_transform",
    "global_transform", "transform", "get_basis", "get_position",
    "set_position", "get_rotation", "set_rotation", "get_scale",
    "set_scale", "get_global_position", "set_global_position",
    "get_global_rotation", "set_global_rotation", "get_global_scale",
    "set_global_scale", "is_visible_in_tree", "set_visible", "is_visible",
    "draw_line", "draw_rect", "draw_circle", "draw_colored_polygon",
    "draw_polyline", "draw_set_transform", "draw_texture", "draw_string",
    "draw_arc", "draw_primitive", "draw_mesh", "draw_multiline",
    "get_canvas_transform", "get_global_transform_with_canvas",
    "get_screen_transform", "make_canvas_position_local",
    "get_local_transform", "get_final_transform", "get_viewport_rect",
    "get_viewport_transform", "get_parent_area_size", "get_combined_minimum_size",
    "get_minimum_size", "set_custom_minimum_size", "get_custom_minimum_size",
    "get_size", "set_size", "get_global_position", "get_position",
    "set_position", "get_end", "set_end", "get_anchor", "set_anchor",
    "get_offset", "set_offset", "get_begin", "set_begin",
    "set_h_size_flags", "set_v_size_flags", "set_stretch_ratio",
    "set_focus_mode", "get_focus_mode", "set_mouse_filter", "get_mouse_filter",
    "set_modulate", "get_modulate", "set_self_modulate", "get_self_modulate",
    "get_theme_color", "get_theme_constant", "get_theme_icon",
    "begin_bulk_theme_override", "end_bulk_theme_override",
    "get_focus_neighbor", "set_focus_neighbor", "get_focus_next",
    "set_focus_next", "get_focus_previous", "set_focus_previous",
    "find_valid_focus_neighbor", "find_next_valid_focus",
    "find_prev_valid_focus", "get_tooltip", "set_tooltip_text",
    "get_cursor_shape", "set_default_cursor_shape", "warp_mouse",
    "accept_event", "get_drag_data", "set_drag_forwarding",
    "force_drag", "set_drag_preview", "can_drop_data", "drop_data",
    "get_tooltip_at", "set_auto_translate_mode", "get_auto_translate_mode",
    "set_layout_direction", "get_layout_direction",
    "get_text_direction", "set_text_direction",
    "get_structured_text_bidi_override", "set_structured_text_bidi_override",
    "get_structured_text_bidi_override_options",
    "set_structured_text_bidi_override_options",
    "get_language", "set_language", "get_theme_type_variation",
    "set_theme_type_variation", "get_theme", "set_theme",
    "get_theme_owner", "get_theme_item", "has_theme_color",
    "has_theme_constant", "has_theme_font", "has_theme_font_size",
    "has_theme_icon", "has_theme_stylebox",
    "remove_theme_color_override", "remove_theme_constant_override",
    "remove_theme_font_override", "remove_theme_font_size_override",
    "remove_theme_icon_override", "remove_theme_stylebox_override",
    "add_theme_font_override", "add_theme_icon_override",
    "set_clip_contents", "is_clipping_contents", "set_shortcut_context",
    "get_shortcut_context", "set_focus_neighbor", "get_focus_neighbor",
    "update", "get_process_delta_time", "get_physics_process_delta_time",
    "get_process_priority", "set_process_priority",
    "get_physics_process_priority", "set_physics_process_priority",
    "get_process_thread_group", "set_process_thread_group",
    "get_process_thread_messages", "set_process_thread_messages",
    "get_process_thread_group_order", "set_process_thread_group_order",
    "is_processing", "is_physics_processing", "is_processing_input",
    "is_processing_unhandled_input", "is_processing_unhandled_key_input",
    "is_processing_shortcut_input", "set_process_shortcut_input",
    "set_process_unhandled_key_input", "get_last_exclusive_window",
    "get_viewport", "get_window", "get_tree", "get_parent",
    "get_node_and_resource", "get_index", "get_path_to",
    "get_world_2d", "get_canvas_layer_node", "get_canvas",
    "get_canvas_item", "get_rid", "get_layer", "set_layer",
    "get_follow_viewport_enabled", "set_follow_viewport_enabled",
    "get_follow_viewport_scale", "set_follow_viewport_scale",
    "get_custom_viewport", "set_custom_viewport",
    "get_offset", "set_offset", "get_rotation_degrees",
    "set_rotation_degrees", "get_scale", "set_scale",
    "get_skew", "set_skew", "get_transform", "set_transform",
    "get_global_transform", "set_global_transform",
    "get_global_position", "set_global_position",
    "get_global_rotation", "set_global_rotation",
    "get_global_rotation_degrees", "set_global_rotation_degrees",
    "get_global_scale", "set_global_scale", "get_global_skew",
    "set_global_skew", "to_global", "to_local", "get_angle_to",
    "look_at", "rotate", "move_local_x", "move_local_y",
    "apply_scale", "get_relative_transform_to_parent",
    "get_screen_transform", "get_canvas_transform",
    "get_viewport_transform", "get_viewport_rect",
    "get_global_mouse_position", "get_local_mouse_position",
    "get_rect", "is_visible_in_tree", "show", "hide",
    "set_visible", "is_visible", "set_modulate", "get_modulate",
    "set_self_modulate", "get_self_modulate", "set_as_top_level",
    "is_set_as_top_level", "get_texture_filter", "set_texture_filter",
    "get_texture_repeat", "set_texture_repeat", "get_material",
    "set_material", "get_use_parent_material", "set_use_parent_material",
    "get_light_mask", "set_light_mask", "get_visibility_layer",
    "set_visibility_layer", "queue_redraw", "draw_line",
    "draw_dashed_line", "draw_rect", "draw_circle", "draw_texture",
    "draw_texture_rect", "draw_texture_rect_region", "draw_string",
    "draw_string_outline", "draw_char", "draw_char_outline",
    "draw_arc", "draw_polyline", "draw_colored_polygon",
    "draw_primitive", "draw_mesh", "draw_multiline",
    "draw_multiline_string", "draw_multiline_string_outline",
    "draw_lcd_texture_rect_region", "draw_set_transform",
    "draw_set_transform_matrix", "draw_animation_slice",
    "get_canvas_item", "get_rid",
}

# Tipos builtin cuyo constructor/llamada desnuda es válida.
TIPOS_BUILTIN = {
    "Vector2", "Vector2i", "Vector3", "Vector3i", "Vector4", "Color",
    "Rect2", "Rect2i", "Transform2D", "Transform3D", "Basis", "Quaternion",
    "Plane", "AABB", "RID", "Callable", "Signal", "String", "StringName",
    "NodePath", "Array", "Dictionary", "PackedByteArray", "PackedInt32Array",
    "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
    "PackedStringArray", "PackedVector2Array", "PackedVector3Array",
    "PackedColorArray", "PackedVector4Array", "int", "float", "bool",
    "Vector2", "Vector3", "Color", "Rect2", "Transform3D",
}

VIRTUALES = {
    "_init", "_ready", "_process", "_physics_process", "_input",
    "_unhandled_input", "_unhandled_key_input", "_shortcut_input",
    "_enter_tree", "_exit_tree", "_notification", "_draw", "_gui_input",
    "_get_minimum_size", "_has_point", "_make_custom_tooltip",
    "_get_drag_data", "_can_drop_data", "_drop_data", "_to_string",
    "_get", "_set", "_get_property_list", "_property_can_revert",
    "_property_get_revert", "_validate_property", "_static_init",
    "_iter_init", "_iter_next", "_iter_get",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    ap.add_argument("--sin-audio", action="store_true")
    ap.add_argument("--sin-imagenes", action="store_true")
    args = ap.parse_args()

    errores, avisos = [], []
    conteos = defaultdict(int)
    detalle = {}

    rutas_gd = []
    for base, _dirs, ficheros in os.walk(os.path.join(RAIZ, "src")):
        for f in sorted(ficheros):
            if f.endswith(".gd"):
                rutas_gd.append(os.path.relpath(os.path.join(base, f), RAIZ))
    rutas_gd.sort()
    archivos = {r: ArchivoGD(r) for r in rutas_gd}
    por_clase = {a.clase: a for a in archivos.values() if a.clase}
    # Autoloads sin class_name
    proyecto = leer("project.godot")
    autoloads = {}
    for nombre, ruta in re.findall(r'^(\w+)="\*res://([^"]+)"', proyecto, re.M):
        if ruta in archivos:
            autoloads[nombre] = archivos[ruta]
    conteos["archivos_gd"] = len(rutas_gd)
    conteos["lineas_gd"] = sum(a.texto.count("\n") + 1 for a in archivos.values())
    conteos["clases_globales"] = len(por_clase)
    conteos["funciones_definidas"] = sum(len(a.funciones) for a in archivos.values())
    conteos["senales_declaradas"] = sum(len(a.senales) for a in archivos.values())

    # ------------------------------------------------ referencias res://
    refs = []  # (ruta_res, origen)
    fuentes_ref = list(rutas_gd) + ["project.godot", "src/main.tscn",
                                    "export_presets.cfg"]
    for ruta in fuentes_ref:
        texto = leer(ruta)
        for m in re.finditer(r'res://([A-Za-z0-9_./%-]+)', texto):
            destino = m.group(1)
            if "%" in destino:
                continue  # plantilla: se expande abajo
            refs.append((destino, "%s:%d" % (ruta, linea_de(texto, m.start()))))
    # Expansión dinámica desde catálogos reales
    def ids_sprite(ruta_gd):
        return re.findall(r'"sprite":\s*"([^"]+)"', leer(ruta_gd))

    dinamicas = []
    constantes = leer("src/core/constants.gd")
    bloque_tex = re.search(r'const TEXTURAS[^=]*=\s*\[(.*?)\]', constantes, re.S)
    for tex in re.findall(r'"([^"]+)"', bloque_tex.group(1)):
        dinamicas.append(("assets/textures/%s.png" % tex, "TEXTURAS"))
    for ruta_gd in ("src/weapons/weapon_catalog.gd",
                    "src/enemies/enemy_catalog.gd",
                    "src/bosses/boss_catalog.gd"):
        for spr in ids_sprite(ruta_gd):
            dinamicas.append(("assets/sprites/%s.png" % spr, ruta_gd))
    prog = leer("src/progression/progression_catalog.gd")
    for tipo, bloque in (("carta", "CARTAS"), ("reliquia", "RELIQUIAS")):
        m = re.search(r'const %s[^=]*=\s*\{(.*?)\n\}' % bloque, prog, re.S)
        if m:
            for id_ in re.findall(r'^\t"(\w+)":\s*\{', m.group(1), re.M):
                dinamicas.append(("assets/ui/%s_%s.png" % (tipo, id_),
                                  "progression_catalog"))
    for e in range(1, 5):
        for n in range(1, 6):
            dinamicas.append(("assets/levels/e%dm%d.json" % (e, n), "main campaña"))
        dinamicas.append(("assets/levels/e%dsecreto.json" % e, "main campaña"))
    # Texturas usadas por los JSON de nivel
    tex_niveles = set()
    dir_niveles = os.path.join(RAIZ, "assets/levels")
    for f in sorted(os.listdir(dir_niveles)):
        if f.endswith(".json"):
            datos = json.load(open(os.path.join(dir_niveles, f), encoding="utf-8"))
            for sec in datos.get("sectores", []):
                for clave in ("tex_suelo", "tex_techo"):
                    if sec.get(clave):
                        tex_niveles.add(sec[clave])
            for lado in datos.get("sidedefs", []):
                for clave in ("tex_superior", "tex_media", "tex_inferior"):
                    if lado.get(clave):
                        tex_niveles.add(lado[clave])
    for tex in sorted(tex_niveles):
        dinamicas.append(("assets/textures/%s.png" % tex, "JSON niveles"))
    detalle["texturas_en_niveles"] = sorted(tex_niveles)
    # Iconos UI literales pasados a la plantilla res://assets/ui/%s.png
    hud = archivos["src/ui/hud.gd"].codigo
    iconos = set(re.findall(r'_icono\("((?:icono|sigilo)_\w+)"', hud))
    for sigilo in ("brasa", "velo", "ceniza"):
        iconos.add("sigilo_" + sigilo)
    combat_r = leer("src/render/combat_renderer.gd")
    m_iconos = re.search(r'const ICONOS_RECOGIDA[^=]*=\s*\{(.*?)\n\}',
                         combat_r, re.S)
    if m_iconos:
        iconos.update(re.findall(r':\s*"((?:icono|sigilo)_\w+)"',
                                 m_iconos.group(1)))
    for icono in sorted(iconos):
        dinamicas.append(("assets/ui/%s.png" % icono, "hud iconos"))
    detalle["iconos_hud"] = sorted(iconos)
    # Audio: tablas + literales sfx/ui/iniciar_bucle + plantillas
    audio_gd = archivos["src/audio/audio_manager.gd"].codigo
    nombres_audio = set()
    for bloque in ("MUSICA_POR_ESTADO", "AMBIENTE_POR_NOMBRE", "SFX_POR_EVENTO"):
        m = re.search(r'const %s[^=]*=\s*\{(.*?)\n\}' % bloque, audio_gd, re.S)
        if m:
            nombres_audio.update(re.findall(r':\s*"([^"]+)"', m.group(1)))
    nombres_audio.update(re.findall(
        r'\b(?:sfx|ui|iniciar_bucle|detener_bucle|bucle_activo|_stream)\("([^"]+)"',
        audio_gd))
    # precarga: lista literal de nombres
    m = re.search(r'for nombre in \[(.*?)\]:\s*\n\t\t_stream\(nombre\)',
                  audio_gd, re.S)
    if m:
        nombres_audio.update(re.findall(r'"([^"]+)"', m.group(1)))
    for familia in ("humanoide", "bestia", "arana", "cuervo", "piedra"):
        for accion in ("despertar", "dolor", "muerte"):
            nombres_audio.add("enemigo_%s_%s" % (familia, accion))
    armas = re.search(r'const ORDEN[^=]*=\s*\[(.*?)\]',
                      leer("src/weapons/weapon_catalog.gd"), re.S)
    for arma in re.findall(r'"([^"]+)"', armas.group(1)):
        if arma != "incensario":  # usa incensario_loop
            nombres_audio.add("disparo_" + arma)
    nombres_audio = {n for n in nombres_audio
                     if "%" not in n and not n.endswith("_")
                     and n.startswith(
        ("musica_", "ambiente_", "disparo_", "enemigo_", "recogida_",
         "ui_", "jefe_", "sigilo_")) or n in {
        "carta", "reliquia", "explosion", "interruptor", "teletransporte",
        "trampa", "secreto", "secreto_cercano", "nivel_completado",
        "jugador_danado", "jugador_muerte", "escudo_absorbe",
        "segundo_aliento", "veneno", "ascensor_llega", "ascensor_loop",
        "incensario_loop", "sin_municion", "cambio_arma", "recarga",
        "impacto_pared", "impacto_enemigo", "impacto_aire",
        "enemigo_dispara", "cantor_canto", "enemigo_resucita",
        "puerta_piedra"}}
    for nombre in sorted(nombres_audio):
        dinamicas.append(("assets/audio/%s.ogg" % nombre, "audio_manager"))
    detalle["nombres_audio_referenciados"] = sorted(nombres_audio)

    todas_refs = refs + dinamicas
    conteos["refs_res_literales"] = len(refs)
    conteos["refs_res_dinamicas_expandidas"] = len(dinamicas)
    conteos["refs_res_total"] = len(todas_refs)
    conteos["refs_res_destinos_unicos"] = len({r for r, _ in todas_refs})
    rotas = []
    for destino, origen in todas_refs:
        if not os.path.exists(os.path.join(RAIZ, destino)):
            rotas.append("%s <- %s" % (destino, origen))
    for r in sorted(set(rotas)):
        errores.append("referencia res:// rota: " + r)
    detalle["refs_rotas"] = sorted(set(rotas))

    # ------------------------------------------------ señales
    # Mapa señal -> (archivo, aridad)
    senales_por_archivo = {r: a.senales for r, a in archivos.items()}
    emitidas = defaultdict(list)    # (ruta_def, señal) -> [origen]
    conectadas = defaultdict(list)
    conteos_emision = 0
    for ruta, arch in archivos.items():
        cod = arch.codigo
        # emisiones desnudas de señales propias: nombre.emit(...)
        for nombre, aridad in arch.senales.items():
            for m in re.finditer(r'(?<![\w.])%s\.emit\s*\(' % nombre, cod):
                contenido, _ = extraer_parentesis(cod, m.end() - 1)
                nargs = len(dividir_args(contenido))
                conteos_emision += 1
                emitidas[(ruta, nombre)].append("%s:%d" % (ruta, linea_de(cod, m.start())))
                if nargs != aridad:
                    errores.append("emisión %s.%s con %d args, declarada %d (%s:%d)"
                                   % (ruta, nombre, nargs, aridad, ruta,
                                      linea_de(cod, m.start())))
        # EventBus.senal.emit / _hud.senal.connect se resuelven abajo
    # Conexiones y emisiones con receptor conocido
    receptores = {}  # nombre variable global -> archivo (autoloads)
    for nombre, arch in autoloads.items():
        receptores[nombre] = arch
    # _hud en main: var _hud: Hud / Hud.new()
    tipos_por_archivo = {}
    for ruta, arch in archivos.items():
        tipos = {}
        for m in re.finditer(r'\b(?:var|@onready var)\s+(\w+)\s*:\s*(\w+)', arch.codigo):
            if m.group(2) in por_clase:
                tipos[m.group(1)] = por_clase[m.group(2)]
        for m in re.finditer(r'\b(\w+)\s*=\s*(\w+)\.new\s*\(', arch.codigo):
            if m.group(2) in por_clase:
                tipos[m.group(1)] = por_clase[m.group(2)]
        for m in re.finditer(r'\bfunc\s+\w+\s*\(([^)]*)\)', arch.codigo):
            for param in dividir_args(m.group(1)):
                pm = re.match(r'\s*(\w+)\s*:\s*(\w+)', param)
                if pm and pm.group(2) in por_clase:
                    tipos[pm.group(1)] = por_clase[pm.group(2)]
        tipos_por_archivo[ruta] = tipos

    conexiones_builtin = 0
    for ruta, arch in archivos.items():
        cod = arch.codigo
        tipos = dict(tipos_por_archivo[ruta])
        tipos.update(receptores)
        for var, destino in tipos.items():
            for nombre, aridad in destino.senales.items():
                for m in re.finditer(r'\b%s\.%s\.emit\s*\(' % (var, nombre), cod):
                    contenido, _ = extraer_parentesis(cod, m.end() - 1)
                    nargs = len(dividir_args(contenido))
                    conteos_emision += 1
                    emitidas[(destino.ruta, nombre)].append(
                        "%s:%d" % (ruta, linea_de(cod, m.start())))
                    if nargs != aridad:
                        errores.append("emisión %s.%s con %d args, declarada %d (%s:%d)"
                                       % (var, nombre, nargs, aridad, ruta,
                                          linea_de(cod, m.start())))
                for m in re.finditer(r'\b%s\.%s\.connect\s*\(' % (var, nombre), cod):
                    contenido, _ = extraer_parentesis(cod, m.end() - 1)
                    conectadas[(destino.ruta, nombre)].append(
                        "%s:%d" % (ruta, linea_de(cod, m.start())))
                    _comprobar_handler(contenido, aridad, arch, ruta,
                                       linea_de(cod, m.start()), errores,
                                       conteos)
        # Conexiones por nombre (bus.connect("senal", handler)) en audio
        for m in re.finditer(r'\.connect\(\s*"(\w+)"\s*,\s*(\w+)\s*\)', cod):
            nombre, handler = m.group(1), m.group(2)
            for destino in autoloads.values():
                if nombre in destino.senales:
                    conectadas[(destino.ruta, nombre)].append(
                        "%s:%d" % (ruta, linea_de(cod, m.start())))
                    if handler in arch.funciones:
                        mn, mx, _, _ = arch.funciones[handler]
                        aridad = destino.senales[nombre]
                        conteos["handlers_comprobados"] += 1
                        if not (mn <= aridad and (mx is None or aridad <= mx)):
                            errores.append("handler %s aridad %d-%s para señal "
                                           "%s de %d args (%s:%d)"
                                           % (handler, mn, mx, nombre, aridad,
                                              ruta, linea_de(cod, m.start())))
        # Conexiones builtin de UI
        for m in re.finditer(
                r'\.(pressed|button_down|button_up|toggled|value_changed|'
                r'item_selected|text_changed|text_submitted|focus_entered|'
                r'focus_exited|mouse_entered|mouse_exited|gui_input|'
                r'drag_started|drag_ended|scrolling|tab_changed|'
                r'node_selected|item_activated|confirmed|canceled|timeout|'
                r'finished|animation_finished|body_entered|body_exited|'
                r'area_entered|area_exited|input_event)\.connect\s*\(', cod):
            conexiones_builtin += 1
            contenido, _ = extraer_parentesis(cod, m.end() - 1)
            aridad_builtin = {"pressed": 0, "button_down": 0, "button_up": 0,
                              "toggled": 1, "value_changed": 1,
                              "item_selected": 1}.get(m.group(1))
            if aridad_builtin is not None:
                _comprobar_handler(contenido, aridad_builtin, arch, ruta,
                                   linea_de(cod, m.start()), errores, conteos)
    conteos["emisiones_senal_comprobadas"] = conteos_emision
    conteos["conexiones_senal_propia"] = sum(len(v) for v in conectadas.values())
    conteos["conexiones_builtin_ui"] = conexiones_builtin
    sin_emitir, sin_oyente = [], []
    for ruta, arch in archivos.items():
        for nombre in arch.senales:
            if (ruta, nombre) not in emitidas:
                sin_emitir.append("%s:%s" % (ruta, nombre))
            if (ruta, nombre) not in conectadas:
                sin_oyente.append("%s:%s" % (ruta, nombre))
    detalle["senales_sin_emitir"] = sin_emitir
    detalle["senales_sin_oyente"] = sin_oyente
    for s in sin_emitir:
        avisos.append("señal declarada nunca emitida: " + s)
    for s in sin_oyente:
        avisos.append("señal emitida sin oyente conectado: " + s)

    # ------------------------------------------------ llamadas entre módulos
    llamadas_clase = 0
    accesos_const = 0
    llamadas_tipadas = 0
    llamadas_desnudas = 0
    for ruta, arch in archivos.items():
        cod = arch.codigo
        # ClassName.metodo( / ClassName.CONSTANTE
        for clase, destino in por_clase.items():
            if clase not in cod:
                continue
            for m in re.finditer(r'\b%s\.(\w+)\s*\(' % clase, cod):
                metodo = m.group(1)
                if metodo == "new":
                    continue
                llamadas_clase += 1
                if metodo not in destino.funciones:
                    errores.append("%s.%s() no existe (%s:%d)"
                                   % (clase, metodo, ruta, linea_de(cod, m.start())))
                else:
                    contenido, _ = extraer_parentesis(cod, m.end() - 1)
                    nargs = len(dividir_args(contenido))
                    mn, mx, _, _ = destino.funciones[metodo]
                    if not (mn <= nargs and (mx is None or nargs <= mx)):
                        errores.append("%s.%s() con %d args, definida %d-%s (%s:%d)"
                                       % (clase, metodo, nargs, mn, mx, ruta,
                                          linea_de(cod, m.start())))
            for m in re.finditer(r'\b%s\.([A-Z][A-Z0-9_]*)\b(?!\s*\()' % clase, cod):
                accesos_const += 1
                if m.group(1) not in destino.constantes:
                    errores.append("%s.%s no es constante definida (%s:%d)"
                                   % (clase, m.group(1), ruta,
                                      linea_de(cod, m.start())))
        # Variables con tipo conocido + autoloads: var.metodo( / var.prop
        tipos = dict(tipos_por_archivo[ruta])
        tipos.update(receptores)
        for var, destino in tipos.items():
            if var in por_clase or var not in cod:
                continue
            for m in re.finditer(r'\b%s\.(\w+)\s*\(' % re.escape(var), cod):
                metodo = m.group(1)
                if metodo in destino.senales:
                    continue
                llamadas_tipadas += 1
                if metodo not in destino.funciones and \
                        metodo not in BUILTINS_DESNUDOS:
                    errores.append("%s.%s() no existe en %s (%s:%d)"
                                   % (var, metodo, destino.ruta, ruta,
                                      linea_de(cod, m.start())))
                elif metodo in destino.funciones:
                    contenido, _ = extraer_parentesis(cod, m.end() - 1)
                    nargs = len(dividir_args(contenido))
                    mn, mx, _, _ = destino.funciones[metodo]
                    if not (mn <= nargs and (mx is None or nargs <= mx)):
                        errores.append("%s.%s() con %d args, definida %d-%s (%s:%d)"
                                       % (var, metodo, nargs, mn, mx, ruta,
                                          linea_de(cod, m.start())))
        # Llamadas desnudas: nombre( no precedido de . ni definición
        cod_sin_cadenas = sin_cadenas(cod)
        for m in re.finditer(r'(?<![\w.])([a-z_]\w*)\s*\(',
                             cod_sin_cadenas):
            nombre = m.group(1)
            antes = cod_sin_cadenas[max(0, m.start() - 12):m.start()]
            if re.search(r'\bfunc\s+$', antes) or \
                    re.search(r'\bsignal\s+$', antes):
                continue
            if nombre in ("if", "elif", "else", "while", "for", "match",
                          "return", "and", "or", "not", "in", "is", "as",
                          "await", "func", "super", "pass", "break",
                          "continue", "var", "const", "enum", "signal",
                          "extends", "class_name", "static", "void",
                          "when", "yield", "self", "true", "false",
                          "null", "PI", "TAU", "INF", "NAN"):
                continue
            llamadas_desnudas += 1
            if nombre in arch.funciones:
                contenido, _ = extraer_parentesis(cod, m.end() - 1)
                nargs = len(dividir_args(contenido))
                mn, mx, _, _ = arch.funciones[nombre]
                if not (mn <= nargs and (mx is None or nargs <= mx)):
                    errores.append("llamada desnuda %s() con %d args, "
                                   "definida %d-%s (%s:%d)"
                                   % (nombre, nargs, mn, mx, ruta,
                                      linea_de(cod, m.start())))
            elif nombre not in BUILTINS_DESNUDOS and nombre not in TIPOS_BUILTIN \
                    and nombre not in por_clase:
                errores.append("llamada desnuda desconocida %s() (%s:%d)"
                               % (nombre, ruta, linea_de(cod, m.start())))
    conteos["llamadas_clase_comprobadas"] = llamadas_clase
    conteos["accesos_constante_clase"] = accesos_const
    conteos["llamadas_variable_tipada"] = llamadas_tipadas
    conteos["llamadas_desnudas_comprobadas"] = llamadas_desnudas

    # ------------------------------------------------ botones / controles
    botones = []
    for ruta, arch in archivos.items():
        cod = arch.codigo
        for m in re.finditer(r'(\w+)\s*(?::=|=)\s*Button\.new\(\)', cod):
            var = m.group(1)
            # buscar conexión y texto en el mismo archivo
            conectado = bool(re.search(
                r'\b%s\.(pressed|button_down|button_up|toggled)\.connect' % var,
                cod))
            texto_m = re.search(r'\b%s\.text\s*=\s*("[^"]*"|\w+)' % var, cod)
            tam_m = re.search(
                r'\b%s\.custom_minimum_size\s*=\s*Vector2\(([^)]*)\)' % var, cod)
            botones.append({"archivo": ruta, "var": var,
                            "linea": linea_de(cod, m.start()),
                            "conectado_directo": conectado,
                            "texto": texto_m.group(1) if texto_m else "",
                            "min_size": tam_m.group(1) if tam_m else ""})
    conteos["botones_creados_en_codigo"] = len(botones)
    conteos["botones_factoria_hud"] = len(re.findall(
        r'(?<![\w.])_boton\(', archivos["src/ui/hud.gd"].codigo)) - 1
    for tipo_control in ("HSlider", "CheckBox", "OptionButton",
                         "ProgressBar", "TextureRect", "Label",
                         "PanelContainer", "ColorRect"):
        conteos["controles_" + tipo_control] = sum(
            a.codigo.count(tipo_control + ".new()")
            for a in archivos.values())
    detalle["botones"] = botones
    conteos["controles_focus_none"] = sum(
        a.codigo.count("FOCUS_NONE") for a in archivos.values())
    conteos["controles_focus_all"] = sum(
        a.codigo.count("FOCUS_ALL") for a in archivos.values())
    conteos["mouse_filter_stop"] = sum(
        a.codigo.count("MOUSE_FILTER_STOP") for a in archivos.values())
    conteos["mouse_filter_ignore"] = sum(
        a.codigo.count("MOUSE_FILTER_IGNORE") for a in archivos.values())
    conteos["mouse_filter_pass"] = sum(
        a.codigo.count("MOUSE_FILTER_PASS") for a in archivos.values())
    conteos["custom_minimum_size"] = sum(
        a.codigo.count("custom_minimum_size") for a in archivos.values())
    for patron, clave in ((r'\bTODO\b', "todo"), (r'\bFIXME\b', "fixme"),
                          (r'\bXXX\b', "xxx"), (r'\bHACK\b', "hack"),
                          (r'(?<![\w.])print\s*\(', "print"),
                          (r'(?<![\w.])prints\s*\(', "prints"),
                          (r'(?<![\w.])printerr\s*\(', "printerr"),
                          (r'\bbreakpoint\b', "breakpoint"),
                          (r'(?<![\w.])assert\s*\(', "assert")):
        conteos[clave] = sum(len(re.findall(patron, a.texto))
                             for a in archivos.values())
    conteos["push_warning"] = sum(a.codigo.count("push_warning(")
                                  for a in archivos.values())
    conteos["push_error"] = sum(a.codigo.count("push_error(")
                                for a in archivos.values())

    # ------------------------------------------------ código muerto
    todo_codigo = "\n".join(a.codigo for a in archivos.values())
    from collections import Counter
    conteo_palabras = Counter(re.findall(r'[A-Za-z_]\w*', todo_codigo))
    muertas = []
    for ruta, arch in archivos.items():
        for nombre, (mn, mx, linea, _e) in arch.funciones.items():
            if nombre in VIRTUALES:
                continue
            usos = conteo_palabras.get(nombre, 0)
            if usos <= 1:
                muertas.append("%s:%d %s()" % (ruta, linea, nombre))
    detalle["funciones_sin_referencias"] = muertas
    for f in muertas:
        avisos.append("función sin referencias: " + f)
    const_muertas = []
    for ruta, arch in archivos.items():
        for nombre in sorted(arch.constantes):
            usos = conteo_palabras.get(nombre, 0)
            if usos <= 1:
                const_muertas.append("%s %s" % (ruta, nombre))
    detalle["constantes_sin_referencias"] = const_muertas
    for c in const_muertas:
        avisos.append("constante sin referencias: " + c)


    # ------------------------------------------------ eventos de la sim
    emitidos_evento = set()
    for arch in archivos.values():
        emitidos_evento.update(re.findall(r'_evento\("([a-z_]+)"', arch.codigo))
        emitidos_evento.update(re.findall(
            r'else\s+"([a-z_]+)"\s*,?\s*\n\s*\{"id"', arch.codigo))
    detalle["eventos_sim_emitidos"] = sorted(emitidos_evento)
    conteos["eventos_sim_emitidos"] = len(emitidos_evento)
    for nombre, ruta in (("audio", "src/audio/audio_manager.gd"),
                         ("hud", "src/ui/hud.gd"),
                         ("main", "src/main.gd"),
                         ("combat_renderer",
                          "src/render/combat_renderer.gd")):
        texto = archivos[ruta].codigo
        # SFX_POR_EVENTO cuenta como manejado en audio (claves del dict)
        manejados = {e for e in emitidos_evento if '"%s"' % e in texto}
        conteos["eventos_manejados_" + nombre] = len(manejados)
        detalle["eventos_sin_manejar_" + nombre] = sorted(
            emitidos_evento - manejados)
    # Contraste estático de pares texto/fondo declarados en hud
    def luminancia(rgb):
        def canal(v):
            return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        r, g, b = (canal(v) for v in rgb)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    pares = {
        "boton_texto_sobre_normal": ((0.90, 0.82, 0.64), (0.10, 0.09, 0.11)),
        "boton_texto_sobre_hover": ((1.0, 0.92, 0.72), (0.16, 0.12, 0.10)),
        "titulo_sobre_panel": ((0.92, 0.80, 0.55), (0.05, 0.045, 0.06)),
        "texto_sobre_panel": ((0.82, 0.79, 0.72), (0.05, 0.045, 0.06)),
        "ayuda_sobre_oscuro": ((0.55, 0.52, 0.50), (0.02, 0.02, 0.03)),
        "estado_sobre_oscuro": ((0.65, 0.62, 0.60), (0.02, 0.02, 0.03)),
        "automapa_titulo_sobre_pergamino_claro":
            ((0.30, 0.22, 0.12), (0.85, 0.75, 0.55)),
    }
    detalle["contraste"] = {}
    for nombre, (fg, bg) in pares.items():
        l1, l2 = luminancia(fg), luminancia(bg)
        ratio = (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)
        detalle["contraste"][nombre] = round(ratio, 2)
    # Paneles centrados de tamaño fijo (layout a escala_ui máxima)
    paneles = re.findall(r'_centrar\(panel, ([0-9.]+), ([0-9.]+)\)',
                         archivos["src/ui/hud.gd"].codigo)
    detalle["paneles_centrados"] = [
        [float(a), float(b)] for a, b in paneles]
    conteos["paneles_centrados"] = len(paneles)
    if paneles:
        conteos["panel_max_ancho"] = max(float(a) for a, _ in paneles)
        conteos["panel_max_alto"] = max(float(b) for _, b in paneles)
    # Regresiones QA Fase 6 (errores duros):
    # 1) todo telegrafiado de jefe emitido debe sonar en audio.
    texto_audio = archivos["src/audio/audio_manager.gd"].codigo
    for e in sorted(emitidos_evento):
        if e.startswith("jefe_prepara_") and '"%s"' % e not in texto_audio:
            errores.append("telegrafiado de jefe sin sonido: " + e)
    # 2) ramas match del HUD para eventos que la sim no emite (aviso:
    #    contrato defensivo o nombre equivocado, como veneno).
    texto_hud = archivos["src/ui/hud.gd"].codigo
    etiquetas_hud = set()
    for m in re.finditer(r'^\t{3}((?:"[a-z_]+"(?:,\s*)?)+):',
                         texto_hud, re.M):
        etiquetas_hud.update(re.findall(r'"([a-z_]+)"', m.group(1)))
    detalle["eventos_hud_sin_emisor"] = sorted(
        etiquetas_hud - emitidos_evento)
    for e in detalle["eventos_hud_sin_emisor"]:
        avisos.append("HUD maneja evento que la sim no emite: " + e)
    # 3) paneles fijos deben caber a escala_ui máxima (1,5 ->
    #    853x480) o existir reajuste en el HUD.
    conteos["paneles_reajustables"] = int(
        "reajustar_paneles" in texto_hud)
    if paneles and not conteos["paneles_reajustables"] and (
            conteos["panel_max_ancho"] > 1280 / 1.5 - 24
            or conteos["panel_max_alto"] > 720 / 1.5 - 24):
        errores.append("panel fijo desborda a escala_ui 1,5 sin reajuste")
    # 4) textos de jugador sin jerga interna ni jefe equivocado.
    texto_main = archivos["src/main.gd"].codigo
    texto_prog = archivos[
        "src/progression/progression_catalog.gd"].codigo
    if "El Portero ha caído" in texto_main:
        errores.append("main anuncia siempre al Portero al caer un jefe")
    if "Snapshot incompatible" in texto_main:
        errores.append("texto UI con anglicismo: Snapshot incompatible")
    for marca in ("(evento ", "sim.enemigos", "hitscan", "redondeado a ticks"):
        if marca in texto_prog:
            errores.append("jerga interna en descripción de progresión: "
                           + marca)

    # ------------------------------------------------ imágenes
    if not args.sin_imagenes:
        detalle["imagenes"] = auditar_imagenes(conteos, avisos, errores,
                                               todas_refs)
    # ------------------------------------------------ audio
    if not args.sin_audio:
        detalle["audio"] = auditar_audio(conteos, avisos, errores,
                                         nombres_audio)

    resultado = {"conteos": dict(sorted(conteos.items())),
                 "errores": errores, "avisos": avisos, "detalle": detalle}
    print(json.dumps({"conteos": resultado["conteos"],
                      "errores": errores, "avisos": avisos},
                     ensure_ascii=False, indent=1))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=1)
    return 1 if errores else 0


def _comprobar_handler(contenido, aridad_senal, arch, ruta, linea,
                       errores, conteos):
    """Handler: nombre_funcion[.bind(...)], lambda func(...):, Callable."""
    texto = contenido.strip()
    bind_extra = 0
    m_bind = re.search(r'\.bind\s*\(', texto)
    if m_bind:
        interior, _ = extraer_parentesis(texto, m_bind.end() - 1)
        bind_extra = len(dividir_args(interior))
    m_lambda = re.match(r'func\s*\(([^)]*)\)', texto)
    if m_lambda:
        mn, mx = aridad_params(m_lambda.group(1))
        conteos["handlers_comprobados"] += 1
        total = aridad_senal + bind_extra
        if not (mn <= total and (mx is None or total <= mx)):
            errores.append("lambda handler aridad %d-%s para %d args (%s:%d)"
                           % (mn, mx, total, ruta, linea))
        return
    m_nombre = re.match(r'([a-z_]\w*)\b', texto)
    if m_nombre and m_nombre.group(1) in arch.funciones:
        mn, mx, _, _ = arch.funciones[m_nombre.group(1)]
        conteos["handlers_comprobados"] += 1
        total = aridad_senal + bind_extra
        if not (mn <= total and (mx is None or total <= mx)):
            errores.append("handler %s aridad %d-%s para señal de %d args "
                           "(+bind %d) (%s:%d)"
                           % (m_nombre.group(1), mn, mx, aridad_senal,
                              bind_extra, ruta, linea))


def auditar_imagenes(conteos, avisos, errores, todas_refs):
    from PIL import Image
    usados = {r for r, _ in todas_refs}
    # referencias literales de nombre en código/docs también cuentan como uso
    # documental, pero el uso en juego es el de arriba.
    imagenes = []
    for base, _dirs, ficheros in os.walk(os.path.join(RAIZ, "assets")):
        for f in sorted(ficheros):
            if not f.lower().endswith(".png"):
                continue
            ruta_abs = os.path.join(base, f)
            ruta = os.path.relpath(ruta_abs, RAIZ)
            with Image.open(ruta_abs) as im:
                im.load()
                ancho, alto = im.size
                modo = im.mode
                info = {"ruta": ruta, "ancho": ancho, "alto": alto,
                        "modo": modo, "bytes": os.path.getsize(ruta_abs),
                        "usada_en_juego": ruta in usados,
                        "import": os.path.isfile(ruta_abs + ".import")}
                if "A" in im.getbands():
                    alfa = im.getchannel("A")
                    hist = alfa.histogram()
                    total = ancho * alto
                    info["alfa_min"] = next(i for i, c in enumerate(hist) if c)
                    info["alfa_max"] = 255 - next(
                        i for i, c in enumerate(reversed(hist)) if c)
                    info["pct_transparente"] = round(
                        100.0 * hist[0] / total, 2)
                    info["pct_opaco"] = round(100.0 * hist[255] / total, 2)
                    px = alfa.load()
                    info["esquinas_alfa"] = [px[0, 0], px[ancho - 1, 0],
                                             px[0, alto - 1],
                                             px[ancho - 1, alto - 1]]
                    caja = alfa.getbbox()
                    info["caja_contenido"] = list(caja) if caja else None
                    # Halo verde real: píxel opaco con dominancia
                    # verde >45 ADYACENTE a transparencia (el verde
                    # interior, p. ej. el líquido del frasco, no es
                    # halo de recorte).
                    import numpy as np
                    arr = np.asarray(im.convert("RGBA")).astype(int)
                    verde = (arr[:, :, 3] > 200) & (
                        arr[:, :, 1] - np.maximum(
                            arr[:, :, 0], arr[:, :, 2]) > 45)
                    info["pixeles_verdes_opacos"] = int(verde.sum())
                    transp = arr[:, :, 3] < 200
                    junto = np.zeros_like(transp)
                    junto[1:, :] |= transp[:-1, :]
                    junto[:-1, :] |= transp[1:, :]
                    junto[:, 1:] |= transp[:, :-1]
                    junto[:, :-1] |= transp[:, 1:]
                    info["pixeles_halo_verde"] = int(
                        (verde & junto).sum())
                if ruta.startswith("assets/textures/") and \
                        "/originales/" not in ruta:
                    import numpy as np
                    arr = np.asarray(im.convert("RGB")).astype(int)
                    dif_lr = float(np.abs(arr[:, 0, :] -
                                          arr[:, -1, :]).mean())
                    dif_tb = float(np.abs(arr[0, :, :] -
                                          arr[-1, :, :]).mean())
                    info["costura_lr"] = round(dif_lr, 2)
                    info["costura_tb"] = round(dif_tb, 2)
                imagenes.append(info)
    conteos["imagenes_png"] = len(imagenes)
    conteos["imagenes_usadas_en_juego"] = sum(
        1 for i in imagenes if i["usada_en_juego"])
    conteos["imagenes_sin_uso_en_juego"] = sum(
        1 for i in imagenes if not i["usada_en_juego"])
    conteos["imagenes_sin_import"] = sum(
        1 for i in imagenes if not i["import"])
    for i in imagenes:
        if not i["import"]:
            avisos.append("PNG sin .import: " + i["ruta"])
        if i.get("pixeles_halo_verde", 0) > 0:
            avisos.append("halo verde %d px en %s"
                          % (i["pixeles_halo_verde"], i["ruta"]))
        if not i["usada_en_juego"]:
            avisos.append("PNG no referenciado en juego: " + i["ruta"])
    return imagenes


def auditar_audio(conteos, avisos, errores, nombres_referenciados):
    manifiesto = {}
    ruta_man = os.path.join(RAIZ, "assets/audio/manifest_audio.json")
    if os.path.isfile(ruta_man):
        manifiesto = json.load(open(ruta_man, encoding="utf-8"))
    dir_audio = os.path.join(RAIZ, "assets/audio")
    ficheros = sorted(f for f in os.listdir(dir_audio) if f.endswith(".ogg"))
    conteos["audio_ogg"] = len(ficheros)
    conteos["audio_en_manifiesto"] = len(manifiesto)
    resultados = []
    for f in ficheros:
        nombre = f[:-4]
        ruta_abs = os.path.join(dir_audio, f)
        sonda = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_name,channels,sample_rate:format=duration",
             "-of", "json", ruta_abs],
            capture_output=True, text=True)
        info = {"nombre": nombre, "bytes": os.path.getsize(ruta_abs),
                "import": os.path.isfile(ruta_abs + ".import"),
                "referenciado": nombre in nombres_referenciados,
                "en_manifiesto": nombre in manifiesto}
        if sonda.returncode != 0:
            errores.append("ffprobe no decodifica %s: %s"
                           % (f, sonda.stderr.strip()[:200]))
            resultados.append(info)
            continue
        datos = json.loads(sonda.stdout)
        stream = datos["streams"][0]
        info["codec"] = stream["codec_name"]
        info["canales"] = stream["channels"]
        info["sample_rate"] = int(stream["sample_rate"])
        info["duracion_s"] = round(float(datos["format"]["duration"]), 3)
        # Decodificar a s16le mono/estéreo entrelazado para niveles
        dec = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", ruta_abs, "-f", "s16le",
             "-acodec", "pcm_s16le", "-"],
            capture_output=True)
        if dec.returncode != 0:
            errores.append("ffmpeg no decodifica %s" % f)
            resultados.append(info)
            continue
        crudo = dec.stdout
        n = len(crudo) // 2
        muestras = struct.unpack("<%dh" % n, crudo[:n * 2])
        canales = info["canales"]
        frames = n // canales
        pico = max((abs(s) for s in muestras), default=0)
        info["pico_dbfs"] = round(20 * math.log10(pico / 32768.0), 2) \
            if pico else -999.0
        suma2 = sum(s * s for s in muestras)
        rms = math.sqrt(suma2 / max(n, 1))
        info["rms_dbfs"] = round(20 * math.log10(rms / 32768.0), 2) \
            if rms else -999.0
        info["muestras_clipping"] = sum(1 for s in muestras if abs(s) >= 32767)
        info["dc_offset"] = round(sum(muestras) / max(n, 1), 2)
        # silencio inicial/final (umbral -60 dBFS por frame)
        umbral = 32768 * 10 ** (-60 / 20)
        def frame_pico(i):
            return max(abs(muestras[i * canales + c]) for c in range(canales))
        ini = 0
        while ini < frames and frame_pico(ini) <= umbral:
            ini += 1
        fin = frames
        while fin > 0 and frame_pico(fin - 1) <= umbral:
            fin -= 1
        sr = info["sample_rate"]
        info["silencio_inicial_ms"] = round(1000.0 * ini / sr, 1)
        info["silencio_final_ms"] = round(1000.0 * (frames - fin) / sr, 1)
        entrada = manifiesto.get(nombre, {})
        info["loop_manifiesto"] = bool(entrada.get("loop"))
        if info["loop_manifiesto"] and frames > 2:
            # salto entre último y primer frame por canal
            saltos = [abs(muestras[(frames - 1) * canales + c]
                          - muestras[c]) for c in range(canales)]
            info["salto_loop_max"] = max(saltos)
            difs = sorted(abs(muestras[(i + 1) * canales] -
                              muestras[i * canales])
                          for i in range(frames - 1))
            info["dif_p99_canal0"] = difs[int(len(difs) * 0.99)] \
                if difs else 0
            info["dif_max_canal0"] = difs[-1] if difs else 0
        if entrada:
            info["duracion_manifiesto"] = entrada.get("duracion_s")
            info["pico_manifiesto"] = entrada.get("pico_dbfs")
            info["bytes_manifiesto"] = entrada.get("bytes")
        resultados.append(info)
        if info["muestras_clipping"]:
            avisos.append("clipping %d muestras en %s"
                          % (info["muestras_clipping"], f))
        if not info["import"]:
            avisos.append("OGG sin .import: " + f)
        if not info["referenciado"]:
            avisos.append("OGG no referenciado por audio_manager: " + f)
        if not info["en_manifiesto"]:
            avisos.append("OGG fuera del manifiesto: " + f)
    conteos["audio_referenciados"] = sum(1 for r in resultados if r["referenciado"])
    conteos["audio_sin_referencia"] = sum(
        1 for r in resultados if not r["referenciado"])
    conteos["audio_loops_manifiesto"] = sum(
        1 for r in resultados if r.get("loop_manifiesto"))
    conteos["audio_con_clipping"] = sum(
        1 for r in resultados if r.get("muestras_clipping"))
    if resultados:
        conteos["audio_pico_max_dbfs"] = max(
            r.get("pico_dbfs", -999) for r in resultados)
        conteos["audio_duracion_total_s"] = round(
            sum(r.get("duracion_s", 0) for r in resultados), 1)
    return resultados


if __name__ == "__main__":
    sys.exit(main())
