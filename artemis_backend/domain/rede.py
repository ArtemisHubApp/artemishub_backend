"""Rede Artemis: publicações, comentários, curtidas e salvas (backend#47).

Os temas e os limites se repetem nos CHECK da migração 0008; mudou um, mude o outro.
"""

import unicodedata
import uuid
from dataclasses import dataclass
from datetime import datetime

TEMAS = ("carreira", "trocas", "mentoria")
TAMANHO_DA_PUBLICACAO = 1000
TAMANHO_DO_COMENTARIO = 500
TAMANHO_DA_DESCRICAO = 300
TAMANHO_DA_BUSCA = 100
POR_PAGINA = 20
MAXIMO_DE_COMENTARIOS = 200

# Cópia dos rótulos do onboarding (frontend, dominio/perfil.ts), para mostrar a área de quem
# publicou. "descobrindo" fica de fora: não é uma área para mostrar ao lado do nome.
ROTULOS_DAS_AREAS = {
    "software": "Desenvolvimento de software",
    "dados_ia": "Dados e IA",
    "infra_seguranca": "Infraestrutura e segurança",
    "produto_design": "Produto e design",
    "engenharias": "Engenharias",
    "ciencias": "Ciências exatas e da natureza",
    "saude_bio": "Saúde e biotecnologia",
}


def rotulo_da_area(areas: list[str] | tuple[str, ...]) -> str | None:
    """Rótulo da primeira área do perfil que tenha rótulo, ou None."""
    return next((ROTULOS_DAS_AREAS[a] for a in areas if a in ROTULOS_DAS_AREAS), None)


class TextoInvalido(ValueError):
    """Texto vazio, longo demais ou com caractere de controle."""


# Controles que aparecem em texto de verdade: quebra de linha e tabulação.
_CONTROLES_ACEITOS = frozenset("\n\t")
# Invisíveis que fazem parte de palavras e emojis: ZWNJ, ZWJ (👩‍💻), hífen opcional e as
# marcas das bandeiras regionais (🏴 + U+E0020 a U+E007F). Os outros Cf (direção do texto,
# espaço de largura zero, BOM) escondem ou embaralham o que a outra vê, e são recusados.
_INVISIVEIS_ACEITOS = frozenset("\u200c\u200d\u00ad") | frozenset(map(chr, range(0xE0020, 0xE0080)))


def _proibido(c: str) -> bool:
    categoria = unicodedata.category(c)
    if categoria == "Cc":
        return c not in _CONTROLES_ACEITOS
    return categoria == "Cf" and c not in _INVISIVEIS_ACEITOS


def normalizar_texto(texto: str, maximo: int) -> str:
    """Tira espaços em volta (as quebras internas ficam); recusa vazio, longo e controle.

    O multipart do navegador manda as quebras como \\r\\n: viram \\n antes de contar.
    """
    texto = texto.replace("\r\n", "\n").replace("\r", "\n")
    if any(_proibido(c) for c in texto):
        raise TextoInvalido("caractere de controle")
    limpo = texto.strip()
    if not limpo:
        raise TextoInvalido("vazio")
    if len(limpo) > maximo:
        raise TextoInvalido(f"mais de {maximo} caracteres")
    return limpo


def normalizar_descricao(texto: str | None) -> str | None:
    """Descrição da imagem é opcional: vazia vira None."""
    if texto is None or not texto.strip():
        return None
    return normalizar_texto(texto, TAMANHO_DA_DESCRICAO)


# Letras com acento e como ficam sem ele. O banco faz a mesma troca com translate(),
# então a busca acha "salario" em "salário" sem precisar de extensão.
COM_ACENTO = "áàâãäéèêëíìîïóòôõöúùûüçñÁÀÂÃÄÉÈÊËÍÌÎÏÓÒÔÕÖÚÙÛÜÇÑ"
SEM_ACENTO = "aaaaaeeeeiiiiooooouuuucnAAAAAEEEEIIIIOOOOOUUUUCN"
_TIRAR_ACENTO = str.maketrans(COM_ACENTO, SEM_ACENTO)


def sem_acento_e_caixa(texto: str) -> str:
    """Como a busca compara: sem acento e em minúsculas."""
    return texto.translate(_TIRAR_ACENTO).lower()


def normalizar_busca(texto: str | None) -> str | None:
    """Busca é opcional: só espaços vira None. Volta sem acento e em minúsculas.

    O tamanho é conferido na rota.

    Recusa caractere de controle: o Postgres não aceita o NUL num texto e responderia 500.
    """
    if texto is None or not texto.strip():
        return None
    if any(_proibido(c) for c in texto):
        raise TextoInvalido("caractere de controle")
    return sem_acento_e_caixa(texto.strip())


class LimiteDeComentarios(Exception):
    """A publicação já tem MAXIMO_DE_COMENTARIOS: os de cima não caberiam na lista."""


class TemaInvalido(ValueError):
    """Tema fora de TEMAS."""


class NaoEncontrada(LookupError):
    """Não existe, ou não é dela: as duas respondem igual (404)."""


@dataclass(frozen=True)
class Autora:
    apelido: str
    area: str | None


@dataclass(frozen=True)
class Publicacao:
    id: uuid.UUID
    autora: Autora
    tema: str
    texto: str
    tem_imagem: bool
    descricao_da_imagem: str | None
    criada_em: datetime
    curtidas: int
    curtida: bool
    salva: bool
    comentarios: int
    minha: bool


@dataclass(frozen=True)
class Comentario:
    id: uuid.UUID
    autora: Autora
    texto: str
    criado_em: datetime
    meu: bool


@dataclass(frozen=True)
class ImagemPronta:
    """Já recodificada em WebP, sem metadados."""

    conteudo: bytes
    largura: int
    altura: int


@dataclass(frozen=True)
class Curtidas:
    total: int
    curtida: bool
