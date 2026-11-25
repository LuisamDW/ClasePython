"""Sesiones 3, 4 y 10: caso de uso "indexar un documento".

- Sesión 3: el servicio recibe el proveedor de embeddings por constructor (inversión de
  dependencias) y lanza errores del dominio, nunca de HTTP.
- Sesión 4: guarda documento y fragmentos en una sola unidad de trabajo (todo o nada).
- Sesión 10: fragmentación por párrafos con el título del documento.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from asistente.domain.errors import EmptyDocumentError
from asistente.domain.models import Chunk, Document
from asistente.domain.ports import EmbeddingProvider, UnitOfWork

from asistente.domain.errors import EmptyDocumentError

Chunking = Literal["chars", "paragraphs"]


@dataclass
class IndexingService:
    embedder: EmbeddingProvider
    uow_factory: Callable[[], UnitOfWork] | None = None
    chunking: Chunking = "chars"

    # taller: s03
    def vectorize(self, doc: Document) -> list[Chunk]:
        """Parte el documento y le asigna a cada fragmento su vector, en una sola llamada.

        Lanza EmptyDocumentError si el documento no tiene texto.
        """
        if doc.is_empty:
<<<<<<< HEAD
            raise EmptyDocumentError(f"El documentov {doc.title} esta vacio")
        chunks = doc.split()
        vectos = self.embedder.embed([c.text for c in chunks])
        for chunk, vector in zip(chunks,vector, strict=True):
            chunk.embedding = vector
        return chunks     

=======
            raise EmptyDocumentError(f"El documento {doc.title!r} está vacío")
        chunks = doc.split_paragraphs() if self.chunking == "paragraphs" else doc.split()
        vectors = self.embedder.embed([c.text for c in chunks])
        # strict=True: si el proveedor devuelve menos vectores, falla aquí y no en silencio
        for chunk, vector in zip(chunks, vectors, strict=True):
            chunk.embedding = vector
        return chunks
>>>>>>> s09-c2

    # taller: s04
    def index(self, doc: Document) -> int:
        """Vectoriza y guarda el documento con sus fragmentos; devuelve cuántos son."""
        if self.uow_factory is None:
<<<<<<< HEAD
            raise RuntimeError("Es necearua una uow_factory para guardar")
        chunks = self.vectorize(doc)
=======
            raise RuntimeError("IndexingService necesita uow_factory para guardar")
        chunks = self.vectorize(doc)  # fuera del with: la transacción dura lo mínimo
>>>>>>> s09-c2
        with self.uow_factory() as uow:
            uow.documents.add(doc)
            uow.chunks.add(chunks)
            uow.commit()
        return len(chunks)
<<<<<<< HEAD

=======
>>>>>>> s09-c2
