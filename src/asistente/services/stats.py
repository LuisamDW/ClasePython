"""Sesión 3: estadísticas del índice.

En el punto de partida de la sesión 3 este archivo trae tres errores sembrados a propósito
(un import sin usar, una función sin anotar y un None sin manejar) que se encuentran con
`ruff check` y `mypy src`, no a ojo. Esta es la versión corregida.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from asistente.domain.models import Chunk, Document


def resumen_indice(docs: Sequence[Document], chunks: Sequence[Chunk]) -> dict[str, int]:
    """Cuántos documentos y fragmentos hay, y cuántos documentos quedaron sin fragmentos."""
    por_documento = Counter(c.document_id for c in chunks)
    return {
        "documentos": len(docs),
        "fragmentos": len(chunks),
        "sin_fragmentos": sum(1 for d in docs if por_documento[d.id] == 0),
    }


def promedio_caracteres(chunks: Sequence[Chunk]) -> float:
    """Largo promedio de los fragmentos; 0.0 si no hay ninguno."""
    return sum(len(c.text) for c in chunks) / len(chunks) if chunks else 0.0


def titulo_mas_largo(docs: Sequence[Document]) -> str | None:
    return max((d.title for d in docs), key=len, default=None)


def titulo_destacado(docs: Sequence[Document]) -> str:
    """El título más largo en mayúsculas, para un encabezado; vacío si no hay documentos."""
    titulo = titulo_mas_largo(docs)
    return titulo.upper() if titulo is not None else ""
