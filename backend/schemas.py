import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints, field_validator

from models import CategoriaFalha, PerfilUsuario, StatusOcorrencia, TipoEvidencia


TextoObrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


_CODIGO_BOMBA = re.compile(r"(\d{4})\.?(\d{4})")
_NUMERO_OP = re.compile(r"\d{1,10}")

MSG_CODIGO_BOMBA = "O código da bomba tem 8 dígitos, ex.: 4121.1006."
MSG_NUMERO_OP = "A OP deve ter só números, ex.: 142295."


def normalizar_codigo_produto(valor: str) -> str:
    """Aceita 41211006 ou 4121.1006 e devolve 'NNNN.NNNN'; ValueError caso contrário."""
    achado = _CODIGO_BOMBA.fullmatch(str(valor).strip())
    if achado is None:
        raise ValueError(MSG_CODIGO_BOMBA)
    return f"{achado.group(1)}.{achado.group(2)}"


def normalizar_numero_op(valor: str) -> str:
    """Tira espaços das pontas e exige 1 a 10 dígitos; ValueError caso contrário."""
    limpo = str(valor).strip()
    if _NUMERO_OP.fullmatch(limpo) is None:
        raise ValueError(MSG_NUMERO_OP)
    return limpo


class MotorCreate(BaseModel):
    codigo_produto_famac: str
    numero_op: str
    numero_serie: str | None = None
    codigo_interno_famac: str | None = None
    codigo_sap_weg: str | None = None
    modelo: str | None = None
    fabricante: str | None = None
    potencia_cv: float | None = None

    @field_validator("codigo_produto_famac")
    @classmethod
    def _valida_codigo_produto(cls, valor: str) -> str:
        return normalizar_codigo_produto(valor)

    @field_validator("numero_op")
    @classmethod
    def _valida_numero_op(cls, valor: str) -> str:
        return normalizar_numero_op(valor)

    @field_validator(
        "numero_serie",
        "codigo_interno_famac",
        "codigo_sap_weg",
        "modelo",
        "fabricante",
        mode="before",
    )
    @classmethod
    def _vazio_vira_none(cls, valor):
        # "" violaria os unique no segundo motor sem o campo.
        if isinstance(valor, str):
            return valor.strip() or None
        return valor

    @field_validator("potencia_cv", mode="before")
    @classmethod
    def _potencia_vazia_vira_none(cls, valor):
        if isinstance(valor, str) and not valor.strip():
            return None
        return valor


# Não herda de MotorCreate: motores antigos têm vários campos nulos no banco.
class MotorRead(BaseModel):
    id: int
    codigo_produto_famac: str | None
    numero_op: str | None
    numero_serie: str | None
    codigo_interno_famac: str | None
    codigo_sap_weg: str | None
    modelo: str | None
    fabricante: str | None
    potencia_cv: float | None

    class Config:
        from_attributes = True


class UsuarioCreate(BaseModel):
    nome: str
    email: str
    senha: str
    perfil: PerfilUsuario


class UsuarioRead(BaseModel):
    id: int
    nome: str
    email: str
    perfil: PerfilUsuario
    ativo: bool

    class Config:
        from_attributes = True


class LoginRequest(BaseModel):
    email: str
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioRead


class OcorrenciaCreate(BaseModel):
    motor_id: int
    cliente_nome: str
    relato_tecnico: str


class OcorrenciaRead(BaseModel):
    id: int
    motor: MotorRead
    tecnico: UsuarioRead
    cliente_nome: str
    status: StatusOcorrencia
    relato_tecnico: str
    data_abertura: datetime
    data_conclusao: datetime | None

    class Config:
        from_attributes = True


class EvidenciaRead(BaseModel):
    id: int
    tipo: TipoEvidencia
    caminho_arquivo: str
    enviado_em: datetime

    class Config:
        from_attributes = True


class OcorrenciaDetalhe(OcorrenciaRead):
    evidencias: list[EvidenciaRead]


class TipoFalhaRead(BaseModel):
    id: int
    nome: str
    categoria: CategoriaFalha
    descricao: str | None

    class Config:
        from_attributes = True
