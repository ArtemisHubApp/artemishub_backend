"""Respostas marcadas como simuladas. Um trecho na pergunta escolhe o modo."""

from typing import Any

LENTO = "#lento"
ERRO = "#erro"
_BLOQUEADA = "#bloqueada"
_ESCOPO = "#escopo"
_LEMBRANCA = "#lembranca"
_LEMBRANCA_SIMULADA = {
    "salario": True,
    "direitos": False,
    "cbo_familia": None,
    "cbo_familia_nome": None,
    "ocupacao": None,
    "uf": None,
    "pergunta_pendente": "uf",
    "salario_informado": 1234.5,  # fictício
}

_TEXTO = (
    "[SIMULADO] Esta é uma resposta de teste, sem dados reais. Ela só mostra como a conversa "
    "aparece na tela [FONTE 1].\n\n"
    "Fontes:\n"
    "[FONTE 1] Fonte fictícia, só para teste: https://example.com/fonte-ficticia"
)
_TEXTO_BLOQUEADA = "[SIMULADO] Esta resposta de teste foi bloqueada."
_TEXTO_ESCOPO = "[SIMULADO] Esta pergunta de teste está fora do escopo da Artemis."


_AVISO_DO_CURRICULO = "[SIMULADO] Recebi o seu currículo (os agentes de verdade ainda não o leem)."


def responder(pergunta: str, com_curriculo: bool = False) -> dict[str, Any]:
    bloqueada = _BLOQUEADA in pergunta
    fora_de_escopo = _ESCOPO in pergunta
    if bloqueada:
        texto = _TEXTO_BLOQUEADA
    elif fora_de_escopo:
        texto = _TEXTO_ESCOPO
    else:
        texto = f"{_AVISO_DO_CURRICULO}\n\n{_TEXTO}" if com_curriculo else _TEXTO
    return {
        "resposta": texto,
        "aprovada": not (bloqueada or fora_de_escopo),
        "bloqueada": bloqueada,
        "fora_de_escopo": fora_de_escopo,
        "lembranca": dict(_LEMBRANCA_SIMULADA) if _LEMBRANCA in pergunta else None,
        "trace_id": "simulado",
        "passos": ["simulado"],
    }
