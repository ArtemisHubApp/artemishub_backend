import uuid
from datetime import UTC, datetime

import pytest

from artemis_backend.application.rede import ServicoRede
from artemis_backend.domain.rede import (
    Autora,
    ImagemPronta,
    NaoEncontrada,
    Publicacao,
    TemaInvalido,
    TextoInvalido,
)

ANA = uuid.uuid4()
BIA = uuid.uuid4()


class RepositorioFalso:
    def __init__(self) -> None:
        self.criadas: list[tuple] = []
        self.dona: dict[uuid.UUID, uuid.UUID] = {}

    async def criar(self, usuaria_id, publicacao_id, tema, texto, imagem, descricao):
        self.criadas.append((usuaria_id, tema, texto, imagem, descricao))
        self.dona[publicacao_id] = usuaria_id
        return Publicacao(
            publicacao_id,
            Autora("Ana", None),
            tema,
            texto,
            imagem is not None,
            descricao,
            datetime.now(UTC),
            0,
            False,
            False,
            0,
            True,
        )

    async def excluir(self, usuaria_id, publicacao_id):
        if self.dona.get(publicacao_id) != usuaria_id:
            return False
        del self.dona[publicacao_id]
        return True


def recodificar_falso(dados: bytes) -> ImagemPronta:
    return ImagemPronta(b"webp:" + dados, 10, 5)


def servico() -> tuple[ServicoRede, RepositorioFalso]:
    repositorio = RepositorioFalso()
    return ServicoRede(repositorio, recodificar_falso), repositorio


async def test_tema_fora_da_lista_nao_grava():
    rede, repositorio = servico()
    with pytest.raises(TemaInvalido):
        await rede.publicar(ANA, "oi", "vagas", None, None)
    assert repositorio.criadas == []


async def test_texto_vazio_nao_grava():
    rede, repositorio = servico()
    with pytest.raises(TextoInvalido):
        await rede.publicar(ANA, "   ", "carreira", None, None)
    assert repositorio.criadas == []


async def test_imagem_e_recodificada_antes_de_gravar():
    rede, repositorio = servico()
    publicacao = await rede.publicar(ANA, "  oi ", "trocas", b"png", "  ")
    assert repositorio.criadas == [(ANA, "trocas", "oi", ImagemPronta(b"webp:png", 10, 5), None)]
    assert publicacao.tem_imagem


async def test_descricao_sem_imagem_e_ignorada():
    rede, repositorio = servico()
    await rede.publicar(ANA, "oi", "trocas", None, "um gráfico")
    assert repositorio.criadas[0][4] is None


async def test_excluir_de_outra_e_nao_encontrada():
    rede, _ = servico()
    publicacao = await rede.publicar(ANA, "oi", "carreira", None, None)
    with pytest.raises(NaoEncontrada):
        await rede.excluir(BIA, publicacao.id)
    await rede.excluir(ANA, publicacao.id)
