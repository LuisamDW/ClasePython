"""Sesión 9: manejo de contexto. Resumir lo antiguo y conservar textual lo reciente."""

from __future__ import annotations

from asistente.domain.models import Conversation, Message, Role
from asistente.domain.ports import LLMProvider

RESUMIR = (
    "Resume en máximo 5 viñetas los datos de esta conversación que sigan siendo útiles: "
    "quién es el usuario, qué decidió, qué falta. No incluyas saludos ni repeticiones."
)


# taller: s09
async def compactar(
    conv: Conversation, llm: LLMProvider, *, conservar: int = 6, umbral: int = 20
) -> bool:
    """Si la conversación pasa de `umbral` mensajes, resume los antiguos con el modelo.

    Conserva textuales los últimos `conservar`. El resumen anterior entra en el nuevo, para no
    perder lo que ya se había resumido. Devuelve True si compactó.
    """
    mensajes = conv.messages
    if len(mensajes) <= umbral or len(mensajes) <= conservar:
        return False
    antiguos, recientes = mensajes[:-conservar], list(mensajes[-conservar:])
    previo = f"Resumen previo:\n{conv.summary}\n\n" if conv.summary else ""
    texto = previo + "\n".join(f"{m.role.value}: {m.content}" for m in antiguos)
    resumen = await llm.complete([Message(Role.SYSTEM, RESUMIR), Message(Role.USER, texto)])
    conv.replace_history(summary=resumen, recent=recientes)
    return True
