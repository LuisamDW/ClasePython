"""Clase 2 (sesión 8): la tabla de aciertos de tres prompts con el modelo de su .env.

    uv run --env-file .env python scripts/evaluar_prompts.py

Usa `evaluar` y los casos de `src/asistente/services/classification.py`: cambie el prompt o
agregue casos allá y vuelva a correr. Con LLM_PROVIDER=fake no hay modelo que evaluar.
"""

from __future__ import annotations

import asyncio
import os

from asistente.adapters.llm.providers import build_llm
from asistente.services.classification import (
    CASOS,
    EJEMPLOS,
    PROMPT_DETALLADO,
    PROMPT_SIMPLE,
    evaluar,
)
from asistente.services.structured import StructuredOutputError

VARIANTES = [
    ("simple", PROMPT_SIMPLE, ()),
    ("detallado", PROMPT_DETALLADO, ()),
    ("detallado + ejemplos", PROMPT_DETALLADO, EJEMPLOS),
]


async def main() -> None:
    llm = build_llm()
    if llm.name == "fake":
        raise SystemExit("LLM_PROVIDER=fake: corra con --env-file .env y un modelo real")
    modelo = os.getenv("OLLAMA_MODEL", "") if llm.name == "ollama" else ""
    print(f"Proveedor: {llm.name} {modelo} · {len(CASOS)} casos\n")
    print(f"{'Prompt':<22}{'Aciertos':>10}{'s/caso':>9}")
    for nombre, prompt, ejemplos in VARIANTES:
        try:
            r = await evaluar(llm, prompt, CASOS, ejemplos=ejemplos)
        except StructuredOutputError:
            print(f"{nombre:<22}{'JSON inválido tras reintentos':>30}")
            continue
        print(f"{nombre:<22}{r.aciertos:>10.0%}{r.segundos_promedio:>9.1f}")


if __name__ == "__main__":
    asyncio.run(main())
