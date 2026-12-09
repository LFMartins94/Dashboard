"""Configuração explícita, sem carregar credenciais na importação do módulo."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, SecretStr, model_validator
from sqlalchemy.engine import make_url


class ConfiguracaoBanco(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ambiente: Literal["producao", "staging", "teste"]
    database_url: SecretStr

    @model_validator(mode="after")
    def validar_banco(self):
        try:
            url_bruta = self.database_url.get_secret_value()
            if url_bruta.startswith("postgres://"):
                url_bruta = "postgresql://" + url_bruta[len("postgres://"):]
            url = make_url(url_bruta)
        except Exception:
            raise ValueError("Configuração do banco inválida.") from None
        if self.ambiente in {"producao", "staging"} and url.get_backend_name() != "postgresql":
            raise ValueError("Produção e staging exigem PostgreSQL.")
        if self.ambiente == "teste" and not (
            url.get_backend_name() == "sqlite" and url.database in (None, "", ":memory:")
        ):
            raise ValueError("Testes isolados exigem SQLite em memória.")
        return self
