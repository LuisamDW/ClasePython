"""Sesiones 6, 9 y 13: reglas del servicio RAG."""

import asyncio
import json

import pytest
from conftest import POLITICA, respuesta_json

from asistente.adapters.embeddings.providers import HashingEmbedding
from asistente.adapters.llm.providers import FakeLLM
from asistente.adapters.persistence.memory import InMemoryStore, InMemoryUnitOfWork
from asistente.domain.errors import ProviderUnavailableError
from asistente.domain.models import Document
from asistente.services.rag import RagService


def servicio(llm, store=None, **kwargs):
    store = store or InMemoryStore()
    return RagService(lambda: InMemoryUnitOfWork(store), HashingEmbedding(), llm, **kwargs)


# taller: s09
async def test_sin_citas_validas_baja_la_confianza_y_escala():
    sin_citas = json.dumps({"respuesta": "15 días", "citas": [], "confianza": 0.95})
    rag = servicio(FakeLLM([sin_citas]))
    rag.index(Document("vacaciones", POLITICA))
    r = await rag.answer("¿Cuántos días de vacaciones?")
    assert r.confianza == 0.5 and r.requiere_humano


# taller: s06
async def test_el_modelo_tiene_tiempo_maximo():
    async def lento(_):
        await asyncio.sleep(1)
        return respuesta_json()

    class Lento:
        name = "lento"

        async def complete(self, messages, *, temperature=0.2):
            return await lento(messages)

    rag = servicio(Lento(), llm_timeout=0.05)
    rag.index(Document("vacaciones", POLITICA))
    with pytest.raises(ProviderUnavailableError):
        await rag.answer("¿Cuántos días de vacaciones?")
