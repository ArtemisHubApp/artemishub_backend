"""Rede Artemis (backend#47). Nada daqui vai aos agents, ao Langfuse nem aos logs."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError

from artemis_backend.adapters.arquivo_enviado import (
    ArquivoGrandeDemais,
    PedidoSemArquivo,
    ler_formulario,
)
from artemis_backend.adapters.autenticacao import Usuaria, token_invalido
from artemis_backend.adapters.cursor import escrever_cursor, posicao_do_cursor
from artemis_backend.adapters.esquemas_de_erro import erros
from artemis_backend.adapters.esquemas_rede import (
    ComentarioSaida,
    ComentariosSaida,
    CurtidaSaida,
    PaginaDePublicacoesSaida,
    PedidoComentario,
    PublicacaoSaida,
    SalvaSaida,
    Tema,
)
from artemis_backend.adapters.imagem_da_rede import LIMITE_DE_BYTES, ImagemRecusada
from artemis_backend.application.rede import ServicoRede
from artemis_backend.domain.conversa import PosicaoNaLista
from artemis_backend.domain.rede import (
    TAMANHO_DA_BUSCA,
    LimiteDeComentarios,
    NaoEncontrada,
    TemaInvalido,
    TextoInvalido,
)
from artemis_backend.domain.usuaria import TokenInvalido

roteador = APIRouter(prefix="/v1/rede", tags=["rede"])

CAMPO_DA_IMAGEM = "imagem"
_CAMPOS_DE_TEXTO = ("texto", "tema", "descricao_da_imagem")
# O corpo é lido à mão (ver arquivo_enviado), então o OpenAPI é descrito aqui.
_CORPO_DA_PUBLICACAO = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["texto", "tema"],
                    "properties": {
                        "texto": {"type": "string", "minLength": 1, "maxLength": 1000},
                        "tema": {"type": "string", "enum": ["carreira", "trocas", "mentoria"]},
                        CAMPO_DA_IMAGEM: {
                            "type": "string",
                            "format": "binary",
                            "description": "PNG, JPEG ou WebP até 5 MB. Opcional.",
                        },
                        "descricao_da_imagem": {
                            "type": "string",
                            "maxLength": 300,
                            "description": "Opcional; vazia vira nula.",
                        },
                    },
                }
            }
        },
    }
}


def _servico(request: Request) -> ServicoRede:
    return request.app.state.rede


Rede = Annotated[ServicoRede, Depends(_servico)]
Posicao = Annotated[PosicaoNaLista | None, Depends(posicao_do_cursor)]


def _invalido(
    local: str, campo: str, mensagem: str, tipo: str = "invalido"
) -> RequestValidationError:
    return RequestValidationError([{"loc": (local, campo), "msg": mensagem, "type": tipo}])


def _nao_encontrada() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Publicação não encontrada")


@roteador.get(
    "/publicacoes", response_model=PaginaDePublicacoesSaida, responses=erros(401, 422, 503)
)
async def listar(
    usuaria_id: Usuaria,
    rede: Rede,
    depois_de: Posicao,
    tema: Tema | None = None,
    salvas: Annotated[bool, Query()] = False,
    busca: Annotated[str | None, Query(max_length=TAMANHO_DA_BUSCA)] = None,
) -> PaginaDePublicacoesSaida:
    """20 por página, mais recentes primeiro. `salvas` traz só as salvas por ela; sem `tema`.

    `busca` procura no texto, sem diferenciar maiúsculas, e combina com `tema` ou `salvas`.
    """
    if tema is not None and salvas:
        raise _invalido("query", "salvas", "use tema ou salvas, não os dois")
    try:
        pagina = await rede.listar(usuaria_id, tema, salvas, depois_de, busca)
    except TextoInvalido as erro:
        raise _invalido("query", "busca", f"busca: {erro}") from None
    return PaginaDePublicacoesSaida(
        publicacoes=[PublicacaoSaida.de(p) for p in pagina.publicacoes],
        proximo=escrever_cursor(pagina.proxima) if pagina.proxima else None,
    )


@roteador.post(
    "/publicacoes",
    response_model=PublicacaoSaida,
    status_code=status.HTTP_201_CREATED,
    responses=erros(401, 403, 422, 503),
    openapi_extra=_CORPO_DA_PUBLICACAO,
)
async def publicar(request: Request, usuaria_id: Usuaria, rede: Rede) -> PublicacaoSaida:
    """Texto, tema e uma imagem opcional, guardada só recodificada em WebP sem metadados."""
    try:
        formulario = await ler_formulario(
            request, LIMITE_DE_BYTES, CAMPO_DA_IMAGEM, campos=len(_CAMPOS_DE_TEXTO)
        )
    except PedidoSemArquivo:
        raise _invalido("body", "texto", "envie um multipart/form-data") from None
    except ArquivoGrandeDemais:
        raise _invalido("body", CAMPO_DA_IMAGEM, "imagem: tamanho", "imagem_tamanho") from None
    campos = formulario.campos
    for campo in ("texto", "tema"):
        if campo not in campos:
            raise _invalido("body", campo, f"{campo}: obrigatório")
    try:
        publicacao = await rede.publicar(
            usuaria_id,
            campos["texto"],
            campos["tema"],
            formulario.arquivo,
            campos.get("descricao_da_imagem"),
        )
    except TextoInvalido as erro:
        raise _invalido("body", "texto", f"texto: {erro}") from None
    except TemaInvalido:
        raise _invalido("body", "tema", "tema: fora da lista") from None
    except ImagemRecusada as erro:
        mensagem, tipo = f"imagem: {erro.motivo}", f"imagem_{erro.motivo}"
        raise _invalido("body", CAMPO_DA_IMAGEM, mensagem, tipo) from None
    except TokenInvalido:
        raise token_invalido() from None
    return PublicacaoSaida.de(publicacao)


@roteador.delete(
    "/publicacoes/{publicacao_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=erros(401, 403, 404, 422, 503),
)
async def excluir(publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> Response:
    """Só a dona exclui; a de outra responde 404, igual a não existir."""
    try:
        await rede.excluir(usuaria_id, publicacao_id)
    except NaoEncontrada:
        raise _nao_encontrada() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _curtir(rede: ServicoRede, usuaria_id, publicacao_id, ligar: bool) -> CurtidaSaida:
    try:
        curtidas = await rede.curtir(usuaria_id, publicacao_id, ligar)
    except NaoEncontrada:
        raise _nao_encontrada() from None
    return CurtidaSaida(curtidas=curtidas.total, curtida=curtidas.curtida)


async def _salvar(rede: ServicoRede, usuaria_id, publicacao_id, ligar: bool) -> SalvaSaida:
    try:
        return SalvaSaida(salva=await rede.salvar(usuaria_id, publicacao_id, ligar))
    except NaoEncontrada:
        raise _nao_encontrada() from None


_MARCA = {"responses": erros(401, 403, 404, 422, 503)}


@roteador.put("/publicacoes/{publicacao_id}/curtida", response_model=CurtidaSaida, **_MARCA)
async def curtir(publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> CurtidaSaida:
    """Curtir de novo não conta duas vezes."""
    return await _curtir(rede, usuaria_id, publicacao_id, ligar=True)


@roteador.delete("/publicacoes/{publicacao_id}/curtida", response_model=CurtidaSaida, **_MARCA)
async def descurtir(publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> CurtidaSaida:
    return await _curtir(rede, usuaria_id, publicacao_id, ligar=False)


@roteador.put("/publicacoes/{publicacao_id}/salva", response_model=SalvaSaida, **_MARCA)
async def salvar(publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> SalvaSaida:
    return await _salvar(rede, usuaria_id, publicacao_id, ligar=True)


@roteador.delete("/publicacoes/{publicacao_id}/salva", response_model=SalvaSaida, **_MARCA)
async def tirar_das_salvas(publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> SalvaSaida:
    return await _salvar(rede, usuaria_id, publicacao_id, ligar=False)


@roteador.get(
    "/publicacoes/{publicacao_id}/comentarios",
    response_model=ComentariosSaida,
    responses=erros(401, 404, 422, 503),
)
async def comentarios(
    publicacao_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede
) -> ComentariosSaida:
    """Mais antigos primeiro, até 200."""
    try:
        lista = await rede.comentarios(usuaria_id, publicacao_id)
        return ComentariosSaida(comentarios=[ComentarioSaida.de(c) for c in lista])
    except NaoEncontrada:
        raise _nao_encontrada() from None


@roteador.post(
    "/publicacoes/{publicacao_id}/comentarios",
    response_model=ComentarioSaida,
    status_code=status.HTTP_201_CREATED,
    responses=erros(401, 403, 404, 422, 503),
)
async def comentar(
    publicacao_id: uuid.UUID, pedido: PedidoComentario, usuaria_id: Usuaria, rede: Rede
) -> ComentarioSaida:
    try:
        return ComentarioSaida.de(await rede.comentar(usuaria_id, publicacao_id, pedido.texto))
    except TextoInvalido as erro:
        raise _invalido("body", "texto", f"texto: {erro}") from None
    except LimiteDeComentarios:
        raise _invalido(
            "body", "texto", "a publicação já tem o máximo de comentários", "limite_de_comentarios"
        ) from None
    except NaoEncontrada:
        raise _nao_encontrada() from None


@roteador.delete(
    "/comentarios/{comentario_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=erros(401, 403, 404, 422, 503),
)
async def excluir_comentario(comentario_id: uuid.UUID, usuaria_id: Usuaria, rede: Rede) -> Response:
    """Só a autora exclui; o de outra responde 404."""
    try:
        await rede.excluir_comentario(usuaria_id, comentario_id)
    except NaoEncontrada:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comentário não encontrado") from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@roteador.get(
    "/imagens/{publicacao_id}",
    response_class=Response,
    responses={
        200: {"content": {"image/webp": {"schema": {"type": "string", "format": "binary"}}}},
        **erros(401, 404, 422, 503),
    },
)
async def imagem(publicacao_id: uuid.UUID, _: Usuaria, rede: Rede) -> Response:
    """Sempre WebP recodificado, servido como imagem e nunca como página."""
    try:
        conteudo = await rede.imagem(publicacao_id)
    except NaoEncontrada:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Imagem não encontrada") from None
    return Response(
        conteudo,
        media_type="image/webp",
        headers={"X-Content-Type-Options": "nosniff", "Content-Disposition": "inline"},
    )
