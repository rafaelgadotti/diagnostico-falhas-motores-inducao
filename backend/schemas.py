import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints, field_validator, model_validator

from models import (
    CategoriaFalha,
    Desfecho,
    PerfilUsuario,
    StatusOcorrencia,
    TipoEvidencia,
)

TextoObrigatorio = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


_CODIGO_BOMBA = re.compile(r"(\d{4})\.?(\d{4})")
_NUMERO_OP = re.compile(r"[0-9]{6}")

MSG_CODIGO_BOMBA = "O código da motobomba tem 8 dígitos, ex.: 4121.1006."
MSG_NUMERO_OP = "A OP deve ter só números, ex.: 123456."
MSG_NUMERO_OP_TAMANHO = "A OP tem 6 dígitos, ex.: 123456."
MSG_NUMERO_RAT = "O número da RAT aceita só números (3 a 7 dígitos)."
_NUMERO_RAT = re.compile(r"\d{3,7}")


def normalizar_codigo_produto(valor: str) -> str:
    achado = _CODIGO_BOMBA.fullmatch(str(valor).strip())
    if achado is None:
        raise ValueError(MSG_CODIGO_BOMBA)
    return f"{achado.group(1)}.{achado.group(2)}"


def normalizar_numero_op(valor: str) -> str:
    limpo = str(valor).strip()
    if limpo != "" and re.fullmatch(r"[0-9]+", limpo) is None:
        raise ValueError(MSG_NUMERO_OP)
    if _NUMERO_OP.fullmatch(limpo) is None:
        raise ValueError(MSG_NUMERO_OP_TAMANHO)
    return limpo


def normalizar_numero_rat(valor: str | None) -> str | None:
    if valor is None:
        return None
    limpo = str(valor).strip()
    if limpo == "":
        return None
    if _NUMERO_RAT.fullmatch(limpo) is None:
        raise ValueError(MSG_NUMERO_RAT)
    sem_zeros = limpo.lstrip("0")
    if sem_zeros == "":
        raise ValueError(MSG_NUMERO_RAT)
    return sem_zeros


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
        if isinstance(valor, str):
            return valor.strip() or None
        return valor

    @field_validator("potencia_cv", mode="before")
    @classmethod
    def _potencia_vazia_vira_none(cls, valor):
        if isinstance(valor, str) and not valor.strip():
            return None
        return valor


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


SENHA_MINIMO = 8
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def normalizar_email(valor: str) -> str:
    return str(valor).strip().lower()


class UsuarioCreate(BaseModel):
    nome: str
    email: str
    senha: str
    perfil: PerfilUsuario

    @field_validator("nome")
    @classmethod
    def _valida_nome(cls, valor: str) -> str:
        limpo = valor.strip()
        if not limpo:
            raise ValueError("Informe o nome.")
        if len(limpo) > 120:
            raise ValueError("O nome aceita até 120 caracteres.")
        return limpo

    @field_validator("email")
    @classmethod
    def _valida_email(cls, valor: str) -> str:
        limpo = normalizar_email(valor)
        if len(limpo) > 120 or _EMAIL.fullmatch(limpo) is None:
            raise ValueError("Informe um e-mail válido.")
        return limpo

    @field_validator("senha")
    @classmethod
    def _valida_senha(cls, valor: str) -> str:
        if len(valor) < SENHA_MINIMO:
            raise ValueError(f"A senha precisa ter pelo menos {SENHA_MINIMO} caracteres.")
        if len(valor.encode("utf-8")) > 72:
            raise ValueError("A senha aceita até 72 bytes.")
        return valor

    @field_validator("perfil")
    @classmethod
    def _valida_perfil(cls, valor: PerfilUsuario) -> PerfilUsuario:
        if valor not in (PerfilUsuario.admin, PerfilUsuario.analista):
            raise ValueError("Perfil deve ser admin ou analista.")
        return valor


class UsuarioAtivoUpdate(BaseModel):
    ativo: bool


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
    numero_rat: str | None = None

    @field_validator("numero_rat")
    @classmethod
    def _valida_numero_rat(cls, valor: str | None) -> str | None:
        return normalizar_numero_rat(valor)


class OcorrenciaRead(BaseModel):
    id: int
    motor: MotorRead
    tecnico: UsuarioRead
    cliente_nome: str
    numero_rat: str | None = None
    status: StatusOcorrencia
    relato_tecnico: str
    data_abertura: datetime
    data_conclusao: datetime | None
    atualizada_em: datetime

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


AVISO_PRE_DIAGNOSTICO = (
    "Sugestão automática. O analista confirma ou corrige. "
    "Cobre apenas Bobinagem/Estator e Rolamento."
)


class CasoParecido(BaseModel):
    rat: str
    bobinagem_estator: bool
    rolamento: bool
    similaridade: float
    lote: int


class FonteTexto(BaseModel):
    disponivel: bool
    motivo: str | None = None
    scores: dict[str, float] | None = None
    casos_parecidos: list[CasoParecido] = []


class FonteFoto(BaseModel):
    disponivel: bool
    motivo: str | None = None
    n_fotos: int | None = None
    scores: dict[str, float] | None = None


class SugestaoRead(BaseModel):
    tipo_falha_id: int
    nome: str
    confianca: float


class PreDiagnosticoResposta(BaseModel):
    ocorrencia_id: int
    gerado_em: datetime
    texto: FonteTexto
    foto: FonteFoto
    sugestao: SugestaoRead | None
    sugestoes: list[SugestaoRead] = []
    aviso: str = AVISO_PRE_DIAGNOSTICO


class OcorrenciaResumo(BaseModel):
    id: int
    cliente_nome: str
    status: StatusOcorrencia
    data_abertura: datetime
    numero_rat: str | None = None
    tem_laudo: bool


class MotorHistorico(BaseModel):
    total: int
    ocorrencias: list[OcorrenciaResumo]


MAX_TIPOS_ADICIONAIS = 3


class LaudoCreate(BaseModel):
    tipo_falha_id: int
    tipos_adicionais_ids: list[int] = []
    garantia_procedente: bool
    desfecho: Desfecho
    detalhes_desfecho: str | None = None

    @field_validator("detalhes_desfecho")
    @classmethod
    def _valida_detalhes(cls, valor: str | None) -> str | None:
        if valor is None:
            return None
        limpo = valor.strip()
        if limpo == "":
            return None
        if len(limpo) > 2000:
            raise ValueError("Os detalhes aceitam até 2000 caracteres.")
        return limpo

    @model_validator(mode="after")
    def _valida_tipos(self) -> "LaudoCreate":
        adicionais = self.tipos_adicionais_ids
        if len(adicionais) != len(set(adicionais)):
            raise ValueError("Tipo de falha repetido.")
        if self.tipo_falha_id in adicionais:
            raise ValueError("O tipo principal não pode aparecer também entre os adicionais.")
        if len(adicionais) > MAX_TIPOS_ADICIONAIS:
            raise ValueError(f"No máximo {MAX_TIPOS_ADICIONAIS} tipos de falha adicionais.")
        return self


class UsuarioResumo(BaseModel):
    id: int
    nome: str


class TipoFalhaResumo(BaseModel):
    id: int
    nome: str


class LaudoRead(BaseModel):
    id: int
    ocorrencia_id: int
    numero_laudo: str
    data_emissao: datetime
    analista: UsuarioResumo
    tipo_falha: TipoFalhaResumo
    tipos_falha: list[TipoFalhaResumo]
    garantia_procedente: bool
    desfecho: Desfecho
    detalhes_desfecho: str | None
    arquivo_pdf: str | None
    gera_pdf: bool
    ia: str | None = None


class LaudoHistoricoItem(BaseModel):
    numero_laudo: str
    data_emissao: datetime
    ocorrencia_id: int
    codigo_produto_famac: str | None
    numero_op: str | None
    tipo_falha: str
    garantia_procedente: bool
    desfecho: Desfecho
    analista: str
    tem_pdf: bool


class ContagemTipoFalha(BaseModel):
    tipo_falha: str
    total: int


class MotobombaResumo(BaseModel):
    """Motobomba = CÓDIGO. Soma todas as OPs (unidades fabricadas) daquele código."""

    codigo_produto_famac: str
    total_ops: int
    total_ocorrencias: int
    total_laudos: int
    ultima_ocorrencia_em: datetime | None


class MotobombaRanking(BaseModel):
    codigo_produto_famac: str
    total_ops: int
    total_ocorrencias: int
    total_laudos: int


class VerificacaoMotobomba(BaseModel):
    """Resposta do botão "Verificar motobomba" (código + OP informados no cadastro)."""

    codigo_produto_famac: str
    numero_op: str
    par_existe: bool
    codigo_existe: bool
    motor: MotorRead | None
    ocorrencias_do_par: int
    ocorrencias_do_codigo: int
    ops_do_codigo: int


class OcorrenciaDaMotobomba(OcorrenciaResumo):
    numero_op: str | None


class MotobombaHistorico(BaseModel):
    """Ocorrências de TODAS as OPs de um código (as mais recentes, até "limite")."""

    codigo_produto_famac: str
    total_ops: int
    total_ocorrencias: int
    total_laudos: int
    ultima_ocorrencia_em: datetime | None
    limite: int
    ocorrencias: list[OcorrenciaDaMotobomba]


class ConcordanciaIA(BaseModel):
    ia_nao_usada: int
    ia_sem_sugestao: int
    ia_concordou: int
    ia_discordou: int
    taxa_concordancia: float | None


class DashboardResposta(BaseModel):
    total_ocorrencias: int
    por_status: dict[StatusOcorrencia, int]
    sem_atualizacao: int
    dias_sem_atualizacao: int
    total_laudos: int
    laudos_por_tipo_falha: list[ContagemTipoFalha]
    por_garantia: dict[str, int]
    por_desfecho: dict[Desfecho, int]
    ia: ConcordanciaIA
    total_motobombas: int
    motobombas_reincidentes: list[MotobombaRanking]


class ExclusaoResposta(BaseModel):
    excluida: bool
    ocorrencia_id: int
    arquivos_removidos: bool
