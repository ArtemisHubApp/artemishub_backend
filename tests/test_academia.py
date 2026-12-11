import httpx

from artemis_backend.adapters import academia


async def test_microsoft_learn_filtra_idioma_e_normaliza_url():
    url = "https://learn.microsoft.com/pt-br/training/paths/curso/"
    trilha = {"uid": "learn.curso", "title": "Curso", "url": url + "?ref=api", "locale": "pt-br"}
    resposta = {
        "learningPaths": [
            trilha,
            {**trilha, "uid": "en", "locale": "en-us"},
            {**trilha, "uid": "ruim", "url": url + "nome invalido"},
            {**trilha, "uid": "outro", "url": "https://example.org/curso/"},
        ]
    }
    transporte = httpx.MockTransport(lambda _: httpx.Response(200, json=resposta))
    async with httpx.AsyncClient(transport=transporte) as cliente:
        (curso,) = await academia.microsoft_learn(cliente)
    assert (curso.id_externo, curso.url, curso.gratuito) == ("learn.curso", url, True)


async def test_curso_em_video_descarta_vip_e_links_duplicados():
    html = """
    <a rel="bookmark" title="Git" href="/curso/git/?ref=menu">Git</a>
    <a rel="bookmark" title="Git" href="/curso/git/">Git</a>
    <a rel="bookmark" title="Curso [VIP]" href="/curso/vip/">VIP</a>
    <a rel="bookmark" title="Outro" href="https://example.org/curso/outro/">Outro</a>
    """
    transporte = httpx.MockTransport(lambda _: httpx.Response(200, text=html))
    async with httpx.AsyncClient(transport=transporte) as cliente:
        (curso,) = await academia.curso_em_video(cliente)
    assert (curso.id_externo, curso.formato, curso.gratuito) == ("git", "online", True)
