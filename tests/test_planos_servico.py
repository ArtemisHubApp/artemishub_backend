import uuid
from datetime import UTC, datetime

import pytest

from artemis_backend.application.planos import ServicoPlanos
from artemis_backend.domain.plano import EtapaGuardada, EtapaInvalida


class RepositorioFalso:
    def __init__(self) -> None:
        self.gravadas: list[tuple] = []

    async def listar(self, usuaria_id):
        return []

    async def gravar(self, usuaria_id, alvo, etapa, estado):
        self.gravadas.append((alvo, etapa, estado))
        return EtapaGuardada(alvo, etapa, estado, datetime.now(UTC))


@pytest.mark.parametrize(
    ("alvo", "etapa", "estado"),
    [("valor", "bolsas", "concluida"), ("x", "faixa", "concluida"), ("valor", "faixa", "feita")],
)
async def test_mudar_recusa_o_que_esta_fora_das_listas(alvo, etapa, estado):
    repositorio = RepositorioFalso()
    with pytest.raises(EtapaInvalida):
        await ServicoPlanos(repositorio).mudar(uuid.uuid4(), alvo, etapa, estado)
    assert repositorio.gravadas == []


async def test_mudar_grava_etapa_valida():
    repositorio = RepositorioFalso()
    await ServicoPlanos(repositorio).mudar(uuid.uuid4(), "valor", "faixa", "em_andamento")
    assert repositorio.gravadas == [("valor", "faixa", "em_andamento")]
