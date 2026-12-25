"""
El juego dice lo mismo en español, inglés y portugués
=====================================================
Lee los textos del código y de `content/data/`, sin abrir la ventana.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from content.loader import load_content
from core import idiomas
from core.idiomas import TEXTOS, t
from core.mathutils import money

RAIZ = Path(__file__).resolve().parent.parent
CARPETAS = ("content", "core", "domain", "scenes", "systems", "ui", "world")


@pytest.fixture(autouse=True)
def en_espanol():
    yield
    idiomas._archivo = None
    idiomas.poner("es")
    idiomas.faltan.clear()


def nodos():
    for carpeta in CARPETAS:
        for archivo in (RAIZ / carpeta).rglob("*.py"):
            if archivo.name != "idiomas.py":
                yield from ast.walk(ast.parse(archivo.read_text(encoding="utf-8")))


def del_contenido() -> set[str]:
    contenido = load_content()
    mejoras = contenido.upgrade_list()
    return ({c.name for c in contenido.cargo_list()} | {m.name for m in mejoras}
            | {m.description for m in mejoras})


def test_todo_lo_que_se_pide_esta_traducido():
    pedidos = {n.args[0].value for n in nodos()
               if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "t"
               and isinstance(n.args[0], ast.Constant)}
    assert len(pedidos) > 50
    assert pedidos | del_contenido() <= set(TEXTOS), (pedidos | del_contenido()) - set(TEXTOS)


def test_no_sobra_ninguna_traduccion():
    escritos = {n.value for n in nodos() if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert set(TEXTOS) <= escritos | del_contenido(), set(TEXTOS) - escritos - del_contenido()


def test_ningun_aviso_se_escribe_sin_traducir():
    """Lo que se manda al tablero pasa siempre por t(), salvo un error ya traducido."""
    for n in nodos():
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "emit":
            for dato in n.keywords:
                if dato.arg == "text":
                    assert isinstance(dato.value, ast.Call), ast.unparse(n)


def test_cada_archivo_que_traduce_importa_t():
    for carpeta in CARPETAS:
        for archivo in (RAIZ / carpeta).rglob("*.py"):
            texto = archivo.read_text(encoding="utf-8")
            if archivo.name != "idiomas.py" and re.search(r"\bt\(\"", texto):
                assert re.search(r"from core.idiomas import (\w+, )*t\b", texto), archivo


def test_las_versiones_usan_los_mismos_datos():
    def datos(texto):
        return sorted(re.findall(r"{\w+}", texto)), texto.count("\n")
    for texto, versiones in TEXTOS.items():
        assert len(versiones) == 2
        assert all(datos(v) == datos(texto) for v in versiones), texto


def test_la_plata_sigue_al_idioma():
    dichos = []
    for codigo in idiomas.IDIOMAS:
        idiomas.poner(codigo)
        dichos.append((t("Taller"), money(-2227), idiomas.decimal(3.14)))
    assert dichos == [("Taller", "-$2.227", "3,1"), ("Workshop", "-$2,227", "3.1"),
                      ("Oficina", "-$2.227", "3,1")]


def test_recuerda_el_idioma(tmp_path):
    (tmp_path / "idioma.txt").write_text("pt", encoding="utf-8")
    idiomas.recordar_en(tmp_path)
    assert idiomas.actual == "pt"
    idiomas.poner("en")
    assert (tmp_path / "idioma.txt").read_text(encoding="utf-8") == "en"


def test_la_primera_vez_usa_el_idioma_del_equipo(tmp_path, monkeypatch):
    for equipo, juego in (("es", "es"), ("pt", "pt"), ("en", "en"), ("fr", "en")):
        monkeypatch.setattr(idiomas, "del_equipo", lambda equipo=equipo: equipo)
        idiomas.recordar_en(tmp_path)
        assert idiomas.actual == juego
    assert not (tmp_path / "idioma.txt").exists()
