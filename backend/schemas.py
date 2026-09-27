from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints, field_validator

from models import CategoriaFalha, PerfilUsuario, StatusOcorrencia, TipoEvidencia


TextoObrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class MotorCreate(BaseModel):
    numero_serie: TextoObrigatorio
    codigo_interno_famac: TextoObrigatorio
    codigo_sap_weg: str | None = None
    modelo: str
    fabricante: str
    potencia_cv: float

    @field_validator("codigo_sap_weg")
    @classmethod
    def sap_vazio_vira_none(cls, valor: str | None) -> str | None:
        # "" violaria o unique no segundo motor sem código SAP.
        if valor is None:
            return None
        return valor.strip() or None


# Não herda de MotorCreate: motores legados têm os códigos nulos no banco.
class MotorRead(BaseModel):
    id: int
    numero_serie: str
    codigo_interno_famac: str | None
    codigo_sap_weg: str | None
    modelo: str
    fabricante: str
    potencia_cv: float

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
