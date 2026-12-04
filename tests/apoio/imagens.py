"""Imagens de teste geradas em memória: nada de foto de verdade no repositório."""

import io
import os
import struct
import zlib

from PIL import Image

ORIENTACAO = 0x0112
GPS = 0x8825


def imagem(formato: str, largura: int = 40, altura: int = 20) -> bytes:
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), (120, 60, 200)).save(saida, format=formato)
    return saida.getvalue()


def jpeg_com_gps_e_orientacao_6(largura: int = 40, altura: int = 20) -> bytes:
    exif = Image.Exif()
    exif[ORIENTACAO] = 6
    exif[GPS] = {1: "S", 2: (12.0, 58.0, 0.0), 3: "W", 4: (38.0, 30.0, 0.0)}
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), (10, 200, 90)).save(saida, format="JPEG", exif=exif)
    return saida.getvalue()


def png_que_diz_ter(largura: int, altura: int) -> bytes:
    """Só o cabeçalho de um PNG enorme: abrir não pode decodificar nada."""

    def bloco(tipo: bytes, dados: bytes) -> bytes:
        corpo = tipo + dados
        return struct.pack(">I", len(dados)) + corpo + struct.pack(">I", zlib.crc32(corpo))

    ihdr = struct.pack(">IIBBBBB", largura, altura, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", ihdr) + bloco(b"IEND", b"")


def svg_disfarcado() -> bytes:
    return b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def bytes_aleatorios(tamanho: int = 2048) -> bytes:
    return os.urandom(tamanho)
