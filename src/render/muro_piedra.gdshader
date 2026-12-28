// Material de la arquitectura: textura * luz de sector, con sombra
// de contacto en la base y el remate de los muros y una variación
// amplia que rompe la repetición de la textura.
// UV2 = (metros hasta la base del muro, metros hasta el remate).
// Suelos y techos usan un valor grande: sin sombra de contacto.
shader_type spatial;
render_mode cull_disabled;

uniform sampler2D textura : hint_default_white,
		filter_linear_mipmap, repeat_enable;
uniform vec4 tinte = vec4(1.0);
uniform float brillo_base = 0.20;
uniform float luz_ambar = 0.55;
uniform float fuerza_contacto = 0.45;

varying vec3 pos_mundo;

float azar(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float ruido(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(azar(i), azar(i + vec2(1.0, 0.0)), f.x),
			mix(azar(i + vec2(0.0, 1.0)), azar(i + vec2(1.0)), f.x), f.y);
}

void vertex() {
	pos_mundo = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 base = texture(textura, UV).rgb * tinte.rgb;
	float contacto = smoothstep(0.0, 1.1, UV2.x)
			* mix(0.6, 1.0, smoothstep(0.0, 1.4, UV2.y));
	float sombra = mix(1.0 - fuerza_contacto, 1.0, contacto);
	float mancha = mix(0.80, 1.20, ruido(
			pos_mundo.xz * 0.33 + vec2(pos_mundo.y * 0.21)));
	ALBEDO = base * COLOR.rgb * sombra * mancha;
	// suelo de luz para que el dark siga siendo legible
	EMISSION = (base + vec3(luz_ambar)) * COLOR.rgb * brillo_base
			* sombra * mancha;
	ROUGHNESS = 0.95;
}
