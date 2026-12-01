"""Pseudônimo da usuária para o rastreio nos agentes: nem o id nem o e-mail saem do backend."""

import hashlib
import hmac
import uuid

# Separa o uso: a chave do pseudônimo não é a que assina o token, mesmo vindo do mesmo segredo.
_CONTEXTO = b"artemis:rastreio:v1"


def referencia_para_rastreio(usuaria_id: uuid.UUID, segredo: str) -> str:
    """64 hexadecimais, estáveis para a mesma usuária enquanto o segredo não mudar."""
    chave = hmac.new(segredo.encode(), _CONTEXTO, hashlib.sha256).digest()
    return hmac.new(chave, usuaria_id.bytes, hashlib.sha256).hexdigest()
