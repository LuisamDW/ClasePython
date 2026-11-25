"""Sesión 8: la tarea del curso (clasificar correos) tratada como código."""

import json

from asistente.adapters.llm.providers import FakeLLM
from asistente.domain.models import Role
from asistente.services.classification import (
    CASOS,
    EJEMPLOS,
    PROMPT_DETALLADO,
    construir_mensajes,
    evaluar,
)


# taller: s08
def test_mensajes_con_ejemplos_y_correo_delimitado():
    mensajes = construir_mensajes(PROMPT_DETALLADO, "Hola", ejemplos=EJEMPLOS)
    assert mensajes[0].role is Role.SYSTEM
    assert [m.role for m in mensajes[1:5]] == [Role.USER, Role.ASSISTANT] * 2
    assert mensajes[-1].content == "<correo>Hola</correo>"


# taller: s08
async def test_evaluar_cuenta_aciertos():
    def responder(mensajes):
        correo = mensajes[-2].content  # el último es la instrucción del esquema
        for texto, categoria, urgencia in CASOS:
            if texto in correo:
                cat = categoria if "prima" not in texto else "otro"  # un error a propósito
                return json.dumps({"categoria": cat, "urgencia": urgencia, "motivo": "x"})
        raise AssertionError(correo)

    r = await evaluar(FakeLLM(responder), PROMPT_DETALLADO)
    assert r.aciertos == (len(CASOS) - 1) / len(CASOS)
