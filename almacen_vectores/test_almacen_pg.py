"""Pruebas de la práctica para casa de la clase 3 (pgvector). Son la especificación: no las cambie.

    docker compose --profile pg up -d db
    uv sync --extra llm --extra docs --extra pg
    uv run pytest almacen_vectores -v

Usan su propio esquema, "pruebas", que borran y crean en cada prueba: no tocan sus datos.
"""

import importlib
import json
import os
from collections.abc import Iterator

import pytest

from asistente.adapters.embeddings.providers import HashingEmbedding
from asistente.adapters.llm.providers import FakeLLM
from asistente.domain.models import PUBLIC, Chunk, Document
from asistente.services.rag import RagService

psycopg = pytest.importorskip("psycopg", reason="falta el extra pg: uv sync --extra pg ...")
_m = importlib.import_module(os.getenv("PRACTICA", "") + "almacen_pg")

VACACIONES = (
    "Política de vacaciones. Los empleados tienen derecho a 15 días hábiles de vacaciones "
    "por cada año de servicio. Las vacaciones se solicitan con 30 días de anticipación."
)
VIATICOS = (
    "Política de viáticos. Los soportes se legalizan dentro de los 5 días siguientes al regreso."
)
NOMINA = "Escala salarial confidencial del área de nómina."


@pytest.fixture
def url() -> Iterator[str]:
    """Conexión al esquema 'pruebas', vacío y con las tablas recién creadas."""
    url = psycopg.conninfo.make_conninfo(_m.PG_URL, options="-c search_path=pruebas,public")
    try:
        conn = psycopg.connect(url, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL no responde: docker compose --profile pg up -d db")
    with conn:
        conn.execute("DROP SCHEMA IF EXISTS pruebas CASCADE")
        conn.execute("CREATE SCHEMA pruebas")
        _m.crear_esquema(conn, HashingEmbedding().dimensions)
    yield url


def _rag(url: str) -> RagService:
    respuesta = {
        "respuesta": "15 días hábiles [1]",
        "citas": [{"fuente": 1, "extracto": "15 días hábiles"}],
        "confianza": 0.9,
        "requiere_humano": False,
    }
    return RagService(
        lambda: _m.PgUnitOfWork(url), HashingEmbedding(), FakeLLM([json.dumps(respuesta)])
    )


# 1 ------------------------------------------------------------------------------------------
def test_vector_a_texto() -> None:
    assert _m.vector_a_texto([0.1, 0.2, 3]) == "[0.1,0.2,3.0]"
    assert _m.vector_a_texto([]) == "[]"
    assert _m.texto_a_vector(_m.vector_a_texto([0.5, -1.25])) == [0.5, -1.25]


# 2 ------------------------------------------------------------------------------------------
def test_add_guarda_y_search_encuentra(url: str) -> None:
    doc = Document("vacaciones", VACACIONES)
    chunk = Chunk(doc.id, VACACIONES, 0, HashingEmbedding().embed([VACACIONES])[0])
    with _m.PgUnitOfWork(url) as uow:
        uow.documents.add(doc)
        uow.chunks.add([chunk])
        uow.commit()
    with _m.PgUnitOfWork(url) as uow:
        [(encontrado, similitud)] = uow.chunks.search(chunk.embedding or [], 4, groups=PUBLIC)
    assert encontrado.text == VACACIONES
    assert encontrado.document_id == doc.id
    assert similitud == pytest.approx(1.0, abs=1e-4)


def test_add_sin_embedding_falla(url: str) -> None:
    with _m.PgUnitOfWork(url) as uow, pytest.raises(ValueError, match="embedding"):
        uow.chunks.add([Chunk(Document("x", "y").id, "sin vector", 0)])


# 3 ------------------------------------------------------------------------------------------
def test_search_ordena_de_mas_a_menos_parecido(url: str) -> None:
    rag = _rag(url)
    rag.index(Document("vacaciones", VACACIONES))
    rag.index(Document("viaticos", VIATICOS))
    pregunta = HashingEmbedding().embed(["¿Cuántos días de vacaciones tengo?"])[0]
    with _m.PgUnitOfWork(url) as uow:
        hits = uow.chunks.search(pregunta, 4, groups=PUBLIC)
    assert [c.text for c, _ in hits][0].startswith("Política de vacaciones")
    similitudes = [s for _, s in hits]
    assert similitudes == sorted(similitudes, reverse=True)


def test_search_respeta_k_y_permisos(url: str) -> None:
    rag = _rag(url)
    rag.index(Document("vacaciones", VACACIONES))
    rag.index(Document("viaticos", VIATICOS))
    rag.index(Document("nomina", NOMINA, groups=frozenset({"nomina"})))
    pregunta = HashingEmbedding().embed([NOMINA])[0]
    with _m.PgUnitOfWork(url) as uow:
        publicos = uow.chunks.search(pregunta, 10, groups=PUBLIC)
        de_nomina = uow.chunks.search(pregunta, 1, groups=frozenset({"nomina"}))
    assert all("confidencial" not in c.text for c, _ in publicos)
    assert len(publicos) == 2
    assert [c.text for c, _ in de_nomina] == [NOMINA]


# Lectura: estas ya pasan con lo que trae el archivo, salvo que dependan de sus ejercicios -------
def test_sin_commit_no_queda_nada(url: str) -> None:
    doc = Document("borrador", "Texto que nunca se confirma.")
    with _m.PgUnitOfWork(url) as uow:
        uow.documents.add(doc)  # sin commit: al salir del with se descarta
    with _m.PgUnitOfWork(url) as uow:
        assert uow.documents.get(doc.id) is None


async def test_el_rag_funciona_igual_sobre_postgres(url: str) -> None:
    """La promesa de la arquitectura: RagService no cambió ni una línea."""
    rag = _rag(url)
    rag.index(Document("vacaciones", VACACIONES))
    rag.index(Document("viaticos", VIATICOS))
    respuesta = await rag.answer("¿Cuántos días de vacaciones tengo?")
    assert respuesta.citas
    assert not respuesta.requiere_humano


def test_los_datos_sobreviven_al_programa(url: str) -> None:
    """Lo que el almacén en memoria no puede: otro servicio, otra conexión, los mismos datos."""
    _rag(url).index(Document("vacaciones", VACACIONES))
    otro = _rag(url)  # como si el programa se hubiera reiniciado
    hits = otro.retrieve("¿Con cuánta anticipación pido vacaciones?")
    assert hits
    assert hits[0][0].text.startswith("Política de vacaciones")
