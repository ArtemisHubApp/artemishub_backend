"""Validação do pedido, igual a `pedido` em contratos/responder.v1.schema.json."""

import math
import re
from typing import Any

_PERGUNTA_MAXIMA = 1000
_SESSAO_MAXIMA = 200
_NOME_MAXIMO = 80
_REFERENCIA = re.compile(r"[0-9a-f]{64}")
_OPCIONAIS = {"nome", "usuaria_ref", "curriculo"}
_CURRICULO_MAXIMO = 30_000
_OBJETIVO_MAXIMO = 300
_TROCAS_MAXIMAS = 3
_CAMPOS = {"pergunta", "sessao", "historico", "lembranca"}
_CAMPOS_DA_TROCA = {"pergunta", "resposta"}
_BOOLEANOS_DA_LEMBRANCA = ("salario", "direitos")
_TEXTOS_DA_LEMBRANCA = {"cbo_familia": 20, "cbo_familia_nome": 200, "ocupacao": 200, "uf": 2}
_PENDENCIAS = ("cargo", "uf", "cargo_uf")
_CBO = re.compile(r"[0-9]{6}")
_ESCOLARIDADES = (
    "analfabeto",
    "fundamental_i_incompleto",
    "fundamental_i_completo",
    "fundamental_ii_incompleto",
    "fundamental_completo",
    "medio_incompleto",
    "medio_completo",
    "superior_incompleto",
    "superior_completo",
    "mestrado",
    "doutorado",
)
# perfil do modelo salarial (#53): faixa aceita de cada número
_NUMEROS_DO_PERFIL = {"horas_semanais": (1, 80), "experiencia_anos": (0, 60)}
_OPCIONAIS_DA_LEMBRANCA = {
    "pergunta_pendente",
    "salario_informado",
    "cbo",
    "escolaridade",
    *_NUMEROS_DO_PERFIL,
}


def pedido_valido(valor: Any) -> bool:
    return (
        isinstance(valor, dict)
        and _CAMPOS <= set(valor) <= _CAMPOS | _OPCIONAIS
        and (valor.get("nome") is None or _texto(valor["nome"], maximo=_NOME_MAXIMO))
        and (valor.get("usuaria_ref") is None or _referencia(valor["usuaria_ref"]))
        and (valor.get("curriculo") is None or _curriculo(valor["curriculo"]))
        and _texto(valor["pergunta"], minimo=1, maximo=_PERGUNTA_MAXIMA)
        and _texto(valor["sessao"], minimo=1, maximo=_SESSAO_MAXIMA)
        and isinstance(valor["historico"], list)
        and len(valor["historico"]) <= _TROCAS_MAXIMAS
        and all(_troca(troca) for troca in valor["historico"])
        and (valor["lembranca"] is None or _lembranca(valor["lembranca"]))
    )


def _tem_so(valor: Any, campos: set[str]) -> bool:
    return isinstance(valor, dict) and set(valor) == campos


def _texto(valor: Any, minimo: int = 0, maximo: int | None = None) -> bool:
    return (
        isinstance(valor, str)
        and len(valor) >= minimo
        and (maximo is None or len(valor) <= maximo)
        and not any(c == "\x00" or "\ud800" <= c <= "\udfff" for c in valor)
    )


def _referencia(valor: Any) -> bool:
    return isinstance(valor, str) and _REFERENCIA.fullmatch(valor) is not None


def _curriculo(valor: Any) -> bool:
    return (
        _tem_so(valor, {"texto", "objetivo"})
        and _texto(valor["texto"], minimo=1, maximo=_CURRICULO_MAXIMO)
        and (valor["objetivo"] is None or _texto(valor["objetivo"], maximo=_OBJETIVO_MAXIMO))
    )


def _troca(valor: Any) -> bool:
    return _tem_so(valor, _CAMPOS_DA_TROCA) and all(_texto(texto) for texto in valor.values())


def _salario(valor: Any) -> bool:
    return (
        isinstance(valor, int | float)
        and not isinstance(valor, bool)
        and math.isfinite(valor)
        and valor > 0
    )


def _numero_entre(valor: Any, minimo: float, maximo: float) -> bool:
    return (
        isinstance(valor, int | float)
        and not isinstance(valor, bool)
        and math.isfinite(valor)
        and minimo <= valor <= maximo
    )


def _perfil(valor: dict) -> bool:
    cbo, escolaridade = valor.get("cbo"), valor.get("escolaridade")
    return (
        (cbo is None or (isinstance(cbo, str) and _CBO.fullmatch(cbo) is not None))
        and (escolaridade is None or escolaridade in _ESCOLARIDADES)
        and all(
            valor.get(campo) is None or _numero_entre(valor[campo], *limites)
            for campo, limites in _NUMEROS_DO_PERFIL.items()
        )
    )


def _lembranca(valor: Any) -> bool:
    obrigatorios = {*_BOOLEANOS_DA_LEMBRANCA, *_TEXTOS_DA_LEMBRANCA}
    return (
        isinstance(valor, dict)
        and obrigatorios <= set(valor) <= obrigatorios | _OPCIONAIS_DA_LEMBRANCA
        and (valor.get("pergunta_pendente") is None or valor["pergunta_pendente"] in _PENDENCIAS)
        and (valor.get("salario_informado") is None or _salario(valor["salario_informado"]))
        and _perfil(valor)
        and all(isinstance(valor[campo], bool) for campo in _BOOLEANOS_DA_LEMBRANCA)
        and all(
            valor[campo] is None or _texto(valor[campo], maximo=maximo)
            for campo, maximo in _TEXTOS_DA_LEMBRANCA.items()
        )
    )
