"""Contratos mínimos para preservar origem e evitar arredondamentos implícitos."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class OrigemLinha(BaseModel):
    """Identificação da linha na origem, sem pressupor classificação."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    arquivo: str = Field(min_length=1, max_length=255)
    aba: str = Field(min_length=1, max_length=255)
    numero_linha: int = Field(gt=0, strict=True)


class Lancamento(BaseModel):
    """Movimento revisado; valores são representados por centavos inteiros."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    origem: OrigemLinha
    data: date
    conta_contabil: str = Field(min_length=1, max_length=50)
    valor_centavos: int = Field(ge=0, strict=True)
    tipo: Literal["C", "D"]
    historico: str = ""
    filial: str = ""
    dados_originais: dict = Field(default_factory=dict)

    @field_validator("tipo", mode="before")
    @classmethod
    def normalizar_tipo(cls, valor):
        return valor.strip().upper() if isinstance(valor, str) else valor
