from artemis_backend.domain.curriculo import LeituraDeCurriculo, TrechoPessoal


class LeitorFake:
    def __init__(self) -> None:
        self.chamadas: list[tuple[bytes, str]] = []
        self.leitura = LeituraDeCurriculo(
            texto="Beatriz Ficticia\nbia@example.com\nPython e SQL",
            origem="pdf_texto",
            modelo="pymupdf",
            trechos=(TrechoPessoal("nome", "Beatriz Ficticia"),),
        )
        self.erro: Exception | None = None

    async def ler(self, conteudo: bytes, tipo: str) -> LeituraDeCurriculo:
        self.chamadas.append((conteudo, tipo))
        if self.erro:
            raise self.erro
        return self.leitura
