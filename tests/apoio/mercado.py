from artemis_backend.adapters.esquemas_mercado import FaixaSaida, OcupacoesSaida
from artemis_backend.application.portas import MercadoIndisponivel

RECORTE = {"n": 9802, "p25": 3900.0, "p50": 4800.0, "p75": 6200.0, "p50_tempo_integral": 4900.0}
OCUPACOES = {
    "ocupacoes": [
        {
            "cbo": "212405",
            "cbo_nome": "Analista de desenvolvimento de sistemas",
            "cbo_familia": "2124",
            "cbo_familia_nome": "Analistas de tecnologia da informação",
        }
    ]
}
FAIXA = {
    "cbo_familia": "2124",
    "cbo_familia_nome": "Analistas de tecnologia da informação",
    "uf_pedida": "BA",
    "uf_usada": "BA",
    "ano": 2025,
    "fonte": "RAIS Vínculos 2025 (MTE/PDET), setor privado, ocupações STEM",
    "suficiente": True,
    "por_sexo": {
        "todos": RECORTE,
        "feminino": {**RECORTE, "n": 1947, "p50": 4400.0},
        "masculino": {**RECORTE, "n": 7855, "p50": 4900.0},
    },
    "diferenca_bruta_mediana_pct": 10.2,
    "avisos": ["Valores são a remuneração média mensal de 2025, em reais nominais."],
}


class MercadoFake:
    """Guarda cada consulta; com `falhar = True`, levanta MercadoIndisponivel."""

    def __init__(self) -> None:
        self.consultas: list[tuple] = []
        self.falhar = False

    async def ocupacoes(self, termo: str) -> OcupacoesSaida:
        self._registrar("ocupacoes", termo)
        return OcupacoesSaida.model_validate(OCUPACOES)

    async def faixa(self, cbo_familia: str, uf: str) -> FaixaSaida:
        self._registrar("faixa", cbo_familia, uf)
        return FaixaSaida.model_validate(FAIXA)

    def _registrar(self, *consulta) -> None:
        self.consultas.append(consulta)
        if self.falhar:
            raise MercadoIndisponivel("simulada")
