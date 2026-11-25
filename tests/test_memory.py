"""Sesión 9: compactar la conversación con un resumen."""

from asistente.adapters.llm.providers import FakeLLM
from asistente.domain.models import Conversation, Role
from asistente.services.memory import compactar


# taller: s09
async def test_compacta_solo_los_antiguos_y_recuerda_el_dato():
    conv = Conversation(system_prompt="S")
    conv.add(Role.USER, "Soy del área de Medellín")
    for i in range(24):
        conv.add(Role.USER if i % 2 else Role.ASSISTANT, f"turno {i}")
    llm = FakeLLM(["- El usuario es del área de Medellín"])
    assert await compactar(conv, llm, conservar=6, umbral=20)
    assert len(conv.messages) == 6 and conv.messages[-1].content == "turno 23"
    assert "Medellín" in conv.window()[0].content
    assert "Soy del área de Medellín" in llm.calls[0][-1].content  # se resumió lo antiguo
    assert "turno 23" not in llm.calls[0][-1].content  # y no lo reciente
    assert not await compactar(conv, llm)  # por debajo del umbral no hace nada
