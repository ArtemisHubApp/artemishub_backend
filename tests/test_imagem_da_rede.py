import io

import pytest
from PIL import Image

from artemis_backend.adapters.imagem_da_rede import (
    LIMITE_DE_BYTES,
    ImagemRecusada,
    recodificar,
)
from tests.apoio.imagens import (
    GPS,
    bytes_aleatorios,
    imagem,
    jpeg_com_gps_e_orientacao_6,
    png_que_diz_ter,
    svg_disfarcado,
)


def abrir(dados: bytes) -> Image.Image:
    return Image.open(io.BytesIO(dados))


@pytest.mark.parametrize("formato", ["PNG", "JPEG", "WEBP"])
def test_formatos_aceitos_saem_em_webp(formato):
    pronta = recodificar(imagem(formato))
    assert abrir(pronta.conteudo).format == "WEBP"
    assert (pronta.largura, pronta.altura) == (40, 20)


def test_jpeg_sai_sem_exif_e_na_posicao_certa():
    pronta = recodificar(jpeg_com_gps_e_orientacao_6(40, 20))
    saida = abrir(pronta.conteudo)
    assert not saida.getexif()
    assert GPS not in saida.getexif()
    assert b"Exif" not in pronta.conteudo
    assert saida.size == (20, 40)
    assert (pronta.largura, pronta.altura) == (20, 40)


def test_reduz_o_lado_maior_para_2000():
    pronta = recodificar(imagem("PNG", 3000, 1000))
    assert (pronta.largura, pronta.altura) == (2000, 667)
    assert abrir(pronta.conteudo).size == (2000, 667)


@pytest.mark.parametrize(
    "dados", [imagem("GIF"), imagem("BMP"), svg_disfarcado(), bytes_aleatorios(), b""]
)
def test_outros_formatos_sao_recusados(dados):
    with pytest.raises(ImagemRecusada) as erro:
        recodificar(dados)
    assert erro.value.motivo == "formato"


def test_acima_de_5_mb_e_recusada():
    assert LIMITE_DE_BYTES == 5 * 1024 * 1024
    dados = imagem("PNG") + b"\0" * LIMITE_DE_BYTES
    with pytest.raises(ImagemRecusada) as erro:
        recodificar(dados)
    assert erro.value.motivo == "tamanho"


def test_cabecalho_gigante_e_recusado_sem_decodificar():
    with pytest.raises(ImagemRecusada) as erro:
        recodificar(png_que_diz_ter(30000, 30000))
    assert erro.value.motivo == "dimensoes"


def test_png_truncado_e_formato():
    with pytest.raises(ImagemRecusada) as erro:
        recodificar(png_que_diz_ter(40, 20))
    assert erro.value.motivo == "formato"


def test_acima_de_25_milhoes_de_pixels_abaixo_do_aviso_do_pillow_e_recusada():
    with pytest.raises(ImagemRecusada) as erro:
        recodificar(png_que_diz_ter(6000, 5000))
    assert erro.value.motivo == "dimensoes"
