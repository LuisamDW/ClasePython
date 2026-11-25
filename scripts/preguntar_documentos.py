"""Clase 3 (sesiones 10 y 11): el asistente completo sobre SUS documentos.

    uv run --env-file .env python scripts/preguntar_documentos.py mis_documentos/
    uv run --env-file .env python scripts/preguntar_documentos.py mis_documentos/ "¿pregunta?"

Lee la carpeta (PDF, PNG, JPG, TXT, MD), indexa todo en memoria y responde con citas. Sin
preguntas en la línea de comandos, pregunta en un ciclo hasta recibir una línea vacía.
Usa LLM_PROVIDER, EMBEDDING_PROVIDER y CHUNKING del .env. Nada sale de su equipo con Ollama.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path

from asistente.adapters.embeddings.providers import build_embedder
from asistente.adapters.llm.providers import build_llm
from asistente.adapters.llm.resilience import RetryingLLM
from asistente.adapters.persistence.memory import InMemoryStore, InMemoryUnitOfWork
from asistente.documents.extractors import default_extractors, load
from asistente.domain.errors import UnsupportedFormatError
from asistente.services.indexing import Chunking
from asistente.services.rag import RagService


async def indexar(carpeta: Path, rag: RagService) -> int:
    extractores = default_extractors()  # sin modelo de visión: OCR con Tesseract si lo hay
    documentos = 0
    for ruta in sorted(p for p in carpeta.rglob("*") if p.is_file() and not p.name.startswith(".")):
        inicio = time.perf_counter()
        try:
            doc = await load(ruta, extractores)
            fragmentos = rag.index(doc)
        except UnsupportedFormatError:
            print(f"  · {ruta.name}: formato no soportado, se omite")
            continue
        except Exception as e:  # noqa: BLE001 (un archivo malo no detiene a los demás)
            print(f"  ✗ {ruta.name}: {type(e).__name__}: {e}"[:160])
            continue
        documentos += 1
        print(f"  ✓ {ruta.name}: {fragmentos} fragmento(s) ({time.perf_counter() - inicio:.1f} s)")
    return documentos


async def responder(rag: RagService, pregunta: str) -> None:
    inicio = time.perf_counter()
    r = await rag.answer(pregunta)
    print(f"\n{r.respuesta}")
    for cita in r.citas:
        print(f"  [{cita.fuente}] «{cita.extracto}»")
    humano = " · requiere una persona" if r.requiere_humano else ""
    print(f"  confianza {r.confianza:.2f}{humano} · {time.perf_counter() - inicio:.1f} s\n")


async def main() -> None:
    if len(sys.argv) < 2 or not Path(sys.argv[1]).is_dir():
        raise SystemExit("Uso: preguntar_documentos.py <carpeta> [pregunta ...]")
    chunking: Chunking = "chars" if os.getenv("CHUNKING") == "chars" else "paragraphs"
    store = InMemoryStore()
    rag = RagService(
        lambda: InMemoryUnitOfWork(store),
        build_embedder(),
        RetryingLLM(build_llm()),
        chunking=chunking,
    )
    print(f"Modelo: {rag.llm.name} · embeddings: {rag.embedder.dimensions} dimensiones")
    print(f"Fragmentación: {chunking}\nIndexando {sys.argv[1]}…")
    if not await indexar(Path(sys.argv[1]), rag):
        raise SystemExit("No se indexó ningún documento.")
    preguntas = sys.argv[2:]
    if preguntas:
        for pregunta in preguntas:
            print(f"\n» {pregunta}")
            await responder(rag, pregunta)
        return
    while pregunta := input("Pregunta (Enter para salir): ").strip():
        await responder(rag, pregunta)


if __name__ == "__main__":
    asyncio.run(main())
