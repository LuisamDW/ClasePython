"""Práctica para casa de la clase 3: un almacén de vectores de verdad, con PostgreSQL y pgvector.

El asistente guarda los vectores en memoria (src/asistente/adapters/persistence/memory.py): sirve
para aprender y para las pruebas, pero todo se pierde al cerrar el programa. Aquí va otro
adaptador para los mismos tres puertos (UnitOfWork, DocumentRepository y VectorStore), ahora sobre
PostgreSQL con la extensión pgvector. RagService no cambia ni una línea: solo cambia lo que se le
enchufa en la raíz de composición.

Ya están hechos, para leer: el esquema, el repositorio de documentos y la unidad de trabajo.
Usted escribe las tres partes marcadas con "Ejercicio".

Preparación, una sola vez (necesita Docker):
    docker compose --profile pg up -d db             # PostgreSQL 17 + pgvector en localhost:5433
    uv sync --extra llm --extra docs --extra pg

Pruebas:
    uv run pytest almacen_vectores -v

Sin la base de datos corriendo, las pruebas que la necesitan se omiten (skipped).
Al terminar: docker compose --profile pg down    (los datos quedan en un volumen; -v los borra).
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from types import TracebackType
from typing import Any, Self
from uuid import UUID

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from asistente.domain.models import Chunk, Document

# Usuario y clave de demostración, iguales a los de docker-compose.yml (perfil pg).
# El puerto solo escucha en este equipo (127.0.0.1). En producción, la URL va en el .env.
PG_URL = os.getenv("PG_URL", "postgresql://asistente:asistente@localhost:5433/asistente")


# --------------------------------------------------------------------- esquema (ya hecho)
def crear_esquema(conn: psycopg.Connection[Any], dimensiones: int) -> None:
    """Crea la extensión, las dos tablas y el índice, si no existen.

    `dimensiones` la fija el modelo de embeddings: 512 con HashingEmbedding, 1024 con
    qwen3-embedding:0.6b. Si cambia de modelo, borre las tablas: los vectores no son comparables.
    """
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id       uuid PRIMARY KEY,
            title    text NOT NULL,
            content  text NOT NULL,
            source   text NOT NULL,
            metadata jsonb NOT NULL DEFAULT '{}',
            groups   text[] NOT NULL
        )
        """
    )
    # sql.Literal: el número va como dato, nunca pegado al texto del SQL (sesión 7)
    conn.execute(
        sql.SQL(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                id          bigserial PRIMARY KEY,
                document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                position    int NOT NULL,
                text        text NOT NULL,
                groups      text[] NOT NULL,
                embedding   vector({}) NOT NULL
            )
            """
        ).format(sql.Literal(dimensiones))
    )
    # HNSW: búsqueda aproximada muy rápida aunque haya millones de fragmentos
    conn.execute(
        "CREATE INDEX IF NOT EXISTS chunks_embedding ON chunks "
        "USING hnsw (embedding vector_cosine_ops)"
    )
    conn.commit()


def texto_a_vector(texto: str) -> list[float]:
    """Lo contrario del ejercicio 1: '[0.1,0.2]' → [0.1, 0.2], como lo devuelve PostgreSQL."""
    return [float(x) for x in texto.strip("[]").split(",")] if texto.strip("[]") else []


# ---------------------------------------------------------------------------- ejercicios
def vector_a_texto(vector: Sequence[float]) -> str:
    """Ejercicio 1: el vector en el formato de texto de pgvector.

    [0.1, 0.2, 3.0] → '[0.1,0.2,3.0]'   (corchetes, comas, sin espacios)
    """
    raise NotImplementedError


class PgVectorStore:
    """Adaptador del puerto VectorStore sobre la tabla chunks."""

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def add(self, chunks: Sequence[Chunk]) -> None:
        """Ejercicio 2: guarda los fragmentos en la tabla chunks, dentro de la transacción abierta.

        - Si algún fragmento no tiene embedding: ValueError, igual que el almacén en memoria.
        - Un INSERT con parámetros (%s), nunca con f-strings: los textos vienen de documentos.
        - El vector va como texto con vector_a_texto y se convierte en el SQL: %s::vector
        - Los grupos van como lista: list(chunk.groups)
        - No haga commit: eso le toca a la unidad de trabajo (todo o nada).
        """
        raise NotImplementedError

    def search(
        self, vector: Sequence[float], k: int = 4, *, groups: frozenset[str]
    ) -> list[tuple[Chunk, float]]:
        """Ejercicio 3: los k fragmentos más parecidos que pueden ver `groups`, con su similitud.

        - Filtro de permisos en el WHERE, antes de ordenar: groups && %s::text[]
          (&& es "tienen algún elemento en común")
        - <=> es la distancia coseno de pgvector: 0 = idénticos. Similitud = 1 - distancia.
        - ORDER BY la distancia, LIMIT k.
        - Devuelva lo mismo que InMemoryVectorStore.search: [(Chunk, similitud), ...], de la más
          parecida a la menos. El embedding llega como texto: use texto_a_vector.
        """
        raise NotImplementedError


# ------------------------------------------------- repositorio y unidad de trabajo (ya hechos)
class PgDocumentRepository:
    """Adaptador del puerto DocumentRepository sobre la tabla documents."""

    _COLUMNAS = "id, title, content, source, metadata, groups"

    def __init__(self, conn: psycopg.Connection[Any]) -> None:
        self._conn = conn

    def add(self, doc: Document) -> None:
        self._conn.execute(
            "INSERT INTO documents (id, title, content, source, metadata, groups) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (doc.id, doc.title, doc.content, doc.source, Jsonb(doc.metadata), list(doc.groups)),
        )

    def get(self, doc_id: UUID) -> Document | None:
        fila = self._conn.execute(
            f"SELECT {self._COLUMNAS} FROM documents WHERE id = %s",  # noqa: S608 (constante)
            (doc_id,),
        ).fetchone()
        return self._a_documento(fila) if fila else None

    def list(self) -> list[Document]:
        filas = self._conn.execute(
            f"SELECT {self._COLUMNAS} FROM documents ORDER BY title"  # noqa: S608 (constante)
        ).fetchall()
        return [self._a_documento(f) for f in filas]

    @staticmethod
    def _a_documento(fila: tuple[Any, ...]) -> Document:
        doc_id, title, content, source, metadata, groups = fila
        return Document(
            title=title,
            content=content,
            source=source,
            metadata=dict(metadata),
            groups=frozenset(groups),
            id=doc_id,
        )


class PgUnitOfWork:
    """Adaptador del puerto UnitOfWork: una conexión y una transacción por bloque `with`.

    Aquí el "todo o nada" lo garantiza PostgreSQL: lo que no se confirma con commit, se descarta.
    """

    def __init__(self, url: str = PG_URL) -> None:
        self.url = url

    def __enter__(self) -> Self:
        self.conn = psycopg.connect(self.url)
        self.documents = PgDocumentRepository(self.conn)
        self.chunks = PgVectorStore(self.conn)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.rollback()
        self.conn.close()

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()
