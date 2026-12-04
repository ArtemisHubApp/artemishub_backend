import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from artemis_backend.domain.conversa import (
    Conversa,
    ConversaComMensagens,
    Mensagem,
    NovaResposta,
    PerguntaIniciada,
    PosicaoNaLista,
    Troca,
)
from artemis_backend.domain.curriculo import Curriculo, LeituraDeCurriculo, Origem, TipoDeArquivo
from artemis_backend.domain.impacto import DadosDeImpacto
from artemis_backend.domain.perfil import Perfil
from artemis_backend.domain.plano import EtapaGuardada
from artemis_backend.domain.rede import Comentario, Curtidas, ImagemPronta, Publicacao


class AgentesIndisponiveis(Exception):
    """Os agentes não responderam a tempo ou responderam fora do contrato."""


@dataclass(frozen=True)
class RespostaAgentes:
    resposta: str
    aprovada: bool
    bloqueada: bool
    fora_de_escopo: bool
    lembranca: dict[str, Any] | None
    trace_id: str | None


class Agentes(Protocol):
    async def responder(
        self,
        pergunta: str,
        sessao: str,
        historico: list[Troca],
        lembranca: dict[str, Any] | None,
        usuaria_ref: str,
        curriculo: str | None = None,
    ) -> RespostaAgentes:
        """Levanta AgentesIndisponiveis. Nunca recebe e-mail nem id da usuária, só o pseudônimo.

        `curriculo` é o texto já mascarado, e só vem nas conversas que o usam.
        """


class RepositorioConversas(Protocol):
    """Toda consulta recebe `usuaria_id`: conversa de outra usuária é como se não existisse."""

    async def criar(self, usuaria_id: uuid.UUID, conversa_id: uuid.UUID) -> Conversa: ...

    async def listar(
        self, usuaria_id: uuid.UUID, limite: int, depois_de: PosicaoNaLista | None
    ) -> list[Conversa]:
        """Até `limite` conversas da mais recente para a mais antiga, com desempate fixo.

        Nenhuma se repete; uma atualizada entre duas páginas sobe para o topo e falta nas seguintes.
        """

    async def obter(
        self, usuaria_id: uuid.UUID, conversa_id: uuid.UUID
    ) -> ConversaComMensagens | None:
        """Mensagens em ordem cronológica, a pergunta antes da resposta nos empates."""

    async def usar_curriculo(
        self, usuaria_id: uuid.UUID, conversa_id: uuid.UUID, usar: bool
    ) -> Conversa | None:
        """None se a conversa não existe. Levanta SemCurriculo ao ligar sem currículo guardado."""

    async def apagar(self, usuaria_id: uuid.UUID, conversa_id: uuid.UUID) -> bool:
        """Apaga a conversa e as mensagens; False se não existe (ou já foi apagada)."""

    async def apagar_todas(self, usuaria_id: uuid.UUID) -> None:
        """Apaga, de uma vez, as conversas e mensagens da usuária; nenhuma também vale."""


class RepositorioPerguntas(Protocol):
    """A pergunta e a trava da conversa, sempre filtradas por `usuaria_id`."""

    async def iniciar_pergunta(
        self,
        usuaria_id: uuid.UUID,
        conversa_id: uuid.UUID,
        pergunta_id: uuid.UUID,
        texto: str,
        titulo: str,
    ) -> PerguntaIniciada:
        """Pega a trava e grava a pergunta, tudo ou nada; o título só vale se ainda não há um.

        Levanta ConversaInexistente ou, se outra pergunta está em andamento, ConversaOcupada.
        """

    async def concluir_pergunta(
        self,
        usuaria_id: uuid.UUID,
        conversa_id: uuid.UUID,
        respondendo_desde: datetime,
        resposta: NovaResposta,
        lembranca: dict[str, Any] | None,
    ) -> Mensagem:
        """Grava a resposta e solta a trava, tudo ou nada; `lembranca` None mantém a atual.

        Sem a trava obtida em `respondendo_desde`, não grava nada: ConversaInexistente se a
        conversa sumiu, RespostaExpirada se a trava expirou e passou para outra pergunta.
        """

    async def liberar_trava(
        self, usuaria_id: uuid.UUID, conversa_id: uuid.UUID, respondendo_desde: datetime
    ) -> None:
        """Solta a trava só se ela ainda é a obtida em `respondendo_desde`."""


class LeitorIndisponivel(Exception):
    """O leitor não respondeu a tempo, está ocupado ou respondeu fora do contrato."""


class Leitor(Protocol):
    async def ler(self, conteudo: bytes, tipo: TipoDeArquivo) -> LeituraDeCurriculo:
        """Levanta LeitorIndisponivel ou ArquivoRecusado("tipo") se o arquivo é ilegível."""


class RepositorioCurriculos(Protocol):
    async def obter(self, usuaria_id: uuid.UUID) -> Curriculo | None: ...

    async def salvar(
        self, usuaria_id: uuid.UUID, texto: str, origem: Origem, modelo: str
    ) -> Curriculo:
        """Substitui o currículo anterior."""

    async def apagar(self, usuaria_id: uuid.UUID) -> bool: ...


class RepositorioPerfis(Protocol):
    """Um perfil por usuária; toda consulta filtra por `usuaria_id`."""

    async def obter(self, usuaria_id: uuid.UUID) -> Perfil | None: ...

    async def salvar(self, usuaria_id: uuid.UUID, perfil: Perfil) -> Perfil:
        """Substitui as respostas; o `onboarding` guardado só avança. Levanta TokenInvalido."""

    async def apagar_respostas(self, usuaria_id: uuid.UUID) -> None:
        """Zera as respostas e marca o onboarding como concluído, para ele não voltar."""


class RepositorioPlanos(Protocol):
    """Estado das etapas do alvo; toda consulta filtra por `usuaria_id`."""

    async def listar(self, usuaria_id: uuid.UUID) -> list[EtapaGuardada]:
        """Só as etapas com linha, por alvo e na ordem de `domain.plano.ETAPAS`."""

    async def gravar(
        self, usuaria_id: uuid.UUID, alvo: str, etapa: str, estado: str
    ) -> EtapaGuardada:
        """Upsert em (usuária, alvo, etapa). Levanta TokenInvalido se a conta sumiu."""


class RepositorioDadosDeImpacto(Protocol):
    """Fora do perfil; nunca lido por quem fala com os agents."""

    async def obter(self, usuaria_id: uuid.UUID) -> DadosDeImpacto | None: ...

    async def salvar(
        self,
        usuaria_id: uuid.UUID,
        faixa_idade: str | None,
        cor_raca: str | None,
        genero: str | None,
        versao: str,
    ) -> DadosDeImpacto:
        """Levanta TokenInvalido se a conta sumiu no meio."""

    async def apagar(self, usuaria_id: uuid.UUID) -> None: ...


class MercadoIndisponivel(Exception):
    """Os agents não responderam à consulta salarial ou responderam fora do contrato."""


class Mercado(Protocol):
    """Faixa salarial da RAIS, nos agents (contratos/mercado.v1.schema.json). Sem dado pessoal."""

    async def ocupacoes(self, termo: str) -> Any: ...

    async def faixa(self, cbo_familia: str, uf: str) -> Any: ...


class RepositorioRede(Protocol):
    """Rede Artemis. `minha`, `curtida` e `salva` são do ponto de vista de `usuaria_id`.

    None (ou False) quando a publicação não existe, ou quando é de outra e só a dona pode mexer.
    """

    async def listar(
        self,
        usuaria_id: uuid.UUID,
        tema: str | None,
        salvas: bool,
        limite: int,
        depois_de: PosicaoNaLista | None,
        busca: str | None = None,
    ) -> list[Publicacao]:
        """Mais recentes primeiro, com desempate pelo id. `busca` procura no texto, sem curingas."""

    async def criar(
        self,
        usuaria_id: uuid.UUID,
        publicacao_id: uuid.UUID,
        tema: str,
        texto: str,
        imagem: ImagemPronta | None,
        descricao: str | None,
    ) -> Publicacao:
        """Levanta TokenInvalido se a conta sumiu no meio."""

    async def excluir(self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID) -> bool: ...

    async def curtir(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool
    ) -> Curtidas | None: ...

    async def salvar(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, ligar: bool
    ) -> bool | None: ...

    async def comentarios(
        self, usuaria_id: uuid.UUID, publicacao_id: uuid.UUID, limite: int
    ) -> list[Comentario] | None:
        """Mais antigos primeiro."""

    async def comentar(
        self,
        usuaria_id: uuid.UUID,
        publicacao_id: uuid.UUID,
        comentario_id: uuid.UUID,
        texto: str,
        limite: int,
    ) -> Comentario | None:
        """Levanta LimiteDeComentarios quando a publicação já tem `limite`."""

    async def excluir_comentario(self, usuaria_id: uuid.UUID, comentario_id: uuid.UUID) -> bool: ...

    async def imagem(self, publicacao_id: uuid.UUID) -> bytes | None: ...
