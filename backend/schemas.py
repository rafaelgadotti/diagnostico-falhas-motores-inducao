from datetime import datetime

from pydantic import BaseModel

from models import PerfilUsuario, StatusOcorrencia


class MotorCreate(BaseModel):
    numero_serie: str
    modelo: str
    fabricante: str
    potencia_cv: float


class MotorRead(MotorCreate):
    id: int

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
    tecnico_id: int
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
