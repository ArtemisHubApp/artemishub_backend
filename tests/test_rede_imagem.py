import io

from PIL import Image

from artemis_backend.adapters import tabelas
from tests.apoio.banco import contar
from tests.apoio.imagens import imagem, jpeg_com_gps_e_orientacao_6

ROTA = "/v1/rede/publicacoes"
DADOS = {"texto": "Meu primeiro dashboard", "tema": "trocas"}


def com_imagem(conteudo: bytes, nome="foto.png", tipo="image/png"):
    return {"imagem": (nome, conteudo, tipo)}


async def test_publicar_com_foto_e_baixar_sem_exif(cliente, ana):
    r = await cliente.post(
        ROTA,
        headers=ana,
        data={**DADOS, "descricao_da_imagem": "Gráfico de barras"},
        files=com_imagem(jpeg_com_gps_e_orientacao_6(40, 20), "foto.jpg", "image/jpeg"),
    )
    assert r.status_code == 201, r.text
    criada = r.json()
    assert criada["imagem"] == {
        "url": f"/v1/rede/imagens/{criada['id']}",
        "descricao": "Gráfico de barras",
    }

    baixada = await cliente.get(criada["imagem"]["url"], headers=ana)
    assert baixada.status_code == 200
    assert baixada.headers["content-type"] == "image/webp"
    assert baixada.headers["x-content-type-options"] == "nosniff"
    assert baixada.headers["content-disposition"] == "inline"
    aberta = Image.open(io.BytesIO(baixada.content))
    assert aberta.format == "WEBP"
    assert not aberta.getexif()
    assert aberta.size == (20, 40)


async def test_sem_descricao_a_descricao_e_nula(cliente, ana):
    r = await cliente.post(ROTA, headers=ana, data=DADOS, files=com_imagem(imagem("PNG")))
    assert r.status_code == 201
    assert r.json()["imagem"]["descricao"] is None


async def test_gif_renomeado_e_422(cliente, ana, sessao):
    r = await cliente.post(ROTA, headers=ana, data=DADOS, files=com_imagem(imagem("GIF")))
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "imagem: formato"
    assert r.json()["detail"][0]["type"] == "imagem_formato"
    assert await contar(sessao, tabelas.Publicacao) == 0


async def test_acima_de_5_mb_e_422(cliente, ana, sessao):
    grande = imagem("PNG") + b"\0" * (5 * 1024 * 1024)
    r = await cliente.post(ROTA, headers=ana, data=DADOS, files=com_imagem(grande))
    assert r.status_code == 422
    assert r.json()["detail"][0]["msg"] == "imagem: tamanho"
    assert r.json()["detail"][0]["type"] == "imagem_tamanho"
    assert await contar(sessao, tabelas.Publicacao) == 0


async def test_imagem_inexistente_e_404(cliente, ana):
    r = await cliente.get("/v1/rede/imagens/00000000-0000-0000-0000-000000000000", headers=ana)
    assert r.status_code == 404


async def test_imagem_exige_sessao(cliente, ana):
    r = await cliente.post(ROTA, headers=ana, data=DADOS, files=com_imagem(imagem("PNG")))
    assert (await cliente.get(r.json()["imagem"]["url"])).status_code == 401


async def test_imagem_valida_acima_de_1_mb_passa(cliente, ana):
    import os

    ruido = Image.frombytes("RGB", (900, 900), os.urandom(900 * 900 * 3))
    saida = io.BytesIO()
    ruido.save(saida, format="PNG")
    assert 1024 * 1024 < len(saida.getvalue()) < 5 * 1024 * 1024
    r = await cliente.post(ROTA, headers=ana, data=DADOS, files=com_imagem(saida.getvalue()))
    assert r.status_code == 201


async def test_multipart_do_navegador_com_quebra_de_linha_publica(cliente, ana):
    # O navegador converte \n em \r\n nos campos de texto do multipart.
    dados = {**DADOS, "texto": "primeira linha\r\nsegunda 👩‍💻"}
    r = await cliente.post(ROTA, headers=ana, data=dados, files=com_imagem(imagem("PNG")))
    assert r.status_code == 201, r.text
    assert r.json()["texto"] == "primeira linha\nsegunda 👩‍💻"
