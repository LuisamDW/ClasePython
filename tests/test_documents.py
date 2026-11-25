"""Sesión 11: archivos subidos, extractores y facturas."""

import json
from decimal import Decimal

import pytest

from asistente.adapters.llm.providers import FakeLLM
from asistente.documents.extractors import PlainTextExtractor, default_extractors, load
from asistente.documents.invoices import Factura, extraer_factura
from asistente.documents.uploads import MAX_BYTES, detectar_tipo
from asistente.domain.errors import FileTooLargeError, UnsupportedFormatError
from asistente.services.structured import StructuredOutputError

FACTURA = {
    "nit_emisor": "900123456-7",
    "numero": "FE-1001",
    "fecha": "2026-11-18",
    "subtotal": "100000",
    "iva": "19000",
    "total": "119000",
}


# taller: s11
def test_el_tipo_se_decide_por_el_contenido_no_por_el_nombre():
    assert detectar_tipo(b"%PDF-1.7 ...", "factura.png") == ".pdf"
    assert detectar_tipo(b"\x89PNG\r\n\x1a\n...", "x") == ".png"
    assert detectar_tipo("Política de vacaciones".encode(), "politica.md") == ".txt"
    with pytest.raises(UnsupportedFormatError):
        detectar_tipo(b"MZ\x90\x00 ejecutable", "factura.pdf")
    with pytest.raises(UnsupportedFormatError):
        detectar_tipo(b"\xff\xfe no es utf-8", "notas.txt")
    with pytest.raises(FileTooLargeError):
        detectar_tipo(b"%PDF-" + b"0" * MAX_BYTES, "grande.pdf")


# taller: s11
async def test_cadena_de_extractores(tmp_path):
    texto = tmp_path / "politica.md"
    texto.write_text("Quince días hábiles", encoding="utf-8")
    doc = await load(texto, [PlainTextExtractor()])
    assert doc.content == "Quince días hábiles" and doc.title == "politica"
    with pytest.raises(UnsupportedFormatError):
        await load(tmp_path / "hoja.xlsx", default_extractors())


# taller: s11
def test_factura_que_no_cuadra_es_invalida():
    assert Factura.model_validate(FACTURA).total == Decimal("119000")
    with pytest.raises(ValueError, match="no coincide"):
        Factura.model_validate(FACTURA | {"total": "120000"})
    with pytest.raises(ValueError):
        Factura.model_validate(FACTURA | {"nit_emisor": "900123456"})


# taller: s11
async def test_extraer_factura_corrige_con_el_error():
    mala = json.dumps(FACTURA | {"total": "999"})
    vision = FakeLLM([f"Aquí está: {mala}", json.dumps(FACTURA)])
    factura = await extraer_factura(vision, b"imagen", "image/jpeg")
    assert factura.numero == "FE-1001"
    assert "no coincide" in vision.calls[1][0].content  # el reintento explica el error
    with pytest.raises(StructuredOutputError):
        await extraer_factura(FakeLLM(["no es json"]), b"imagen", "image/jpeg")
