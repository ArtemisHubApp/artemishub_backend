"""Imagem da Rede: conferida pelos bytes e recodificada em WebP sem metadados (backend#47).

O arquivo enviado nunca é guardado; só a imagem recodificada, sem EXIF (GPS, câmera, data).
"""

import io
import warnings
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

LIMITE_DE_BYTES = 5 * 1024 * 1024
LIMITE_DE_PIXELS = 25_000_000
LADO_MAXIMO = 2000
QUALIDADE = 82

# Conferido pelos primeiros bytes, antes do Pillow abrir: a extensão e o tipo enviados não valem.
_ASSINATURAS = {
    "PNG": (b"\x89PNG\r\n\x1a\n",),
    "JPEG": (b"\xff\xd8\xff",),
}

Motivo = Literal["tamanho", "formato", "dimensoes"]


class ImagemRecusada(ValueError):
    def __init__(self, motivo: Motivo) -> None:
        super().__init__(motivo)
        self.motivo: Motivo = motivo


@dataclass(frozen=True)
class ImagemPronta:
    conteudo: bytes
    largura: int
    altura: int


def _formato(dados: bytes) -> str | None:
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "WEBP"
    return next(
        (f for f, assinaturas in _ASSINATURAS.items() if dados.startswith(assinaturas)), None
    )


def recodificar(dados: bytes) -> ImagemPronta:
    if len(dados) > LIMITE_DE_BYTES:
        raise ImagemRecusada("tamanho")
    formato = _formato(dados)
    if formato is None:
        raise ImagemRecusada("formato")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            original = Image.open(io.BytesIO(dados), formats=[formato])
            # MAX_IMAGE_PIXELS só avisa abaixo do dobro: a conta é feita aqui, antes do load().
            if original.width * original.height > LIMITE_DE_PIXELS:
                raise ImagemRecusada("dimensoes")
            original.load()
            imagem = ImageOps.exif_transpose(original)
    except ImagemRecusada:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as erro:
        raise ImagemRecusada("dimensoes") from erro
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as erro:
        raise ImagemRecusada("formato") from erro
    if imagem.mode not in ("RGB", "RGBA"):
        imagem = imagem.convert("RGBA" if "A" in imagem.getbands() else "RGB")
    imagem.thumbnail((LADO_MAXIMO, LADO_MAXIMO), Image.Resampling.LANCZOS)
    saida = io.BytesIO()
    # Sem exif=, icc_profile= nem xmp=: o WebP sai sem metadados.
    imagem.save(saida, format="WEBP", quality=QUALIDADE)
    return ImagemPronta(saida.getvalue(), imagem.width, imagem.height)
