"""
Luz y aire
==========
Un solo sombreador para todo el mundo: sol de lado, claridad del cielo y la
bruma que aclara lo que está lejos. Se calcula por vértice, así que no le
cuesta nada a un portátil sin tarjeta gráfica.

Sustituye a la luz con sombras de ursina, que dibujaba la escena entera dos
veces por cuadro aunque los materiales no la usaran.
"""
from __future__ import annotations

import math

from ursina import Vec3
from ursina.shader import Shader

from world.palette import HORIZON

_s = (0.55, 0.74, -0.42)
_l = math.sqrt(sum(c * c for c in _s))

# Hacia dónde está el sol. Lo usan también las sombras del suelo.
SUN = tuple(c / _l for c in _s)

air_shader = Shader(
    name="air_shader", language=Shader.GLSL,
    vertex="""#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ModelMatrix;
uniform vec4 p3d_ColorScale;
uniform vec3 sun;
uniform vec3 haze;
uniform float haze_from;
uniform float haze_to;
uniform float haze_max;

in vec4 p3d_Vertex;
in vec3 p3d_Normal;
in vec4 p3d_Color;
out vec4 tint;

void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;

    vec3 n = normalize(mat3(p3d_ModelMatrix) * p3d_Normal);
    vec3 light = mix(vec3(0.58, 0.60, 0.68), vec3(0.65, 0.68, 0.72), 0.5 + 0.5 * n.y)
               + max(dot(n, sun), 0.0) * vec3(0.44, 0.40, 0.31);

    float away = length((p3d_ModelViewMatrix * p3d_Vertex).xyz);
    float h = haze_max * smoothstep(haze_from, haze_to, away);

    vec4 c = p3d_Color * p3d_ColorScale;
    tint = vec4(mix(min(c.rgb * light, vec3(1.0)), haze, h), c.a);
}
""",
    fragment="""#version 130
in vec4 tint;
out vec4 fragColor;
void main() { fragColor = tint; }
""",
    default_input={
        "sun": Vec3(*SUN),
        "haze": Vec3(*(c / 255.0 for c in HORIZON)),
        "haze_from": 200.0,
        "haze_to": 2300.0,
        "haze_max": 0.72,
    },
)

# Para el cielo y las sombras: color tal cual, sin luz ni bruma.
flat_shader = Shader(
    name="flat_shader", language=Shader.GLSL,
    vertex="""#version 130
uniform mat4 p3d_ModelViewProjectionMatrix;
uniform vec4 p3d_ColorScale;
in vec4 p3d_Vertex;
in vec4 p3d_Color;
out vec4 tint;
void main() {
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
    tint = p3d_Color * p3d_ColorScale;
}
""",
    fragment="""#version 130
in vec4 tint;
out vec4 fragColor;
void main() { fragColor = tint; }
""",
)
