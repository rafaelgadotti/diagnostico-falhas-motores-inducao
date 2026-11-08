import enum
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class PerfilUsuario(str, enum.Enum):
    tecnico = "tecnico"
    analista = "analista"
    admin = "admin"


class StatusOcorrencia(str, enum.Enum):
    aberta = "aberta"
    em_analise = "em_analise"
    aguardando_info = "aguardando_info"
    concluida = "concluida"


class TipoEvidencia(str, enum.Enum):
    foto = "foto"
    video = "video"
    audio = "audio"
    documento = "documento"
    etiqueta_motor = "etiqueta_motor"


class CategoriaFalha(str, enum.Enum):
    eletrica = "eletrica"
    mecanica = "mecanica"


class Desfecho(str, enum.Enum):
    devolucao = "devolucao"
    reembolso = "reembolso"
    conserto_interno = "conserto_interno"
    encaminhado_fabricante = "encaminhado_fabricante"
    cortesia = "cortesia"
    outro = "outro"


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    senha_hash: Mapped[str] = mapped_column(String(255))
    perfil: Mapped[PerfilUsuario] = mapped_column(Enum(PerfilUsuario))
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Motor(Base):
    __tablename__ = "motores"
    __table_args__ = (
        # Linhas com um dos dois nulos (motores antigos) não conflitam no Postgres.
        UniqueConstraint(
            "codigo_produto_famac",
            "numero_op",
            name="uq_motores_codigo_produto_numero_op",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # Identificação atual: código da bomba (NNNN.NNNN) + número da OP.
    codigo_produto_famac: Mapped[str | None] = mapped_column(String(9), nullable=True)
    numero_op: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # Campos legados: nullable porque deixaram de ser obrigatórios.
    numero_serie: Mapped[str | None] = mapped_column(
        String(80), unique=True, nullable=True
    )
    codigo_interno_famac: Mapped[str | None] = mapped_column(
        String(80), unique=True, nullable=True
    )
    codigo_sap_weg: Mapped[str | None] = mapped_column(
        String(80), unique=True, nullable=True
    )
    modelo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    fabricante: Mapped[str | None] = mapped_column(String(120), nullable=True)
    potencia_cv: Mapped[float | None] = mapped_column(Float, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


def _igual_a_data_abertura(contexto):
    """Default de atualizada_em: a própria data_abertura da linha que está sendo inserida."""
    return contexto.get_current_parameters()["data_abertura"]


class Ocorrencia(Base):
    __tablename__ = "ocorrencias"
    # Sem unicidade: o mesmo número de RAT pode aparecer em mais de uma ocorrência.
    __table_args__ = (Index("ix_ocorrencias_numero_rat", "numero_rat"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    motor_id: Mapped[int] = mapped_column(ForeignKey("motores.id"))
    tecnico_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    cliente_nome: Mapped[str] = mapped_column(String(150))
    numero_rat: Mapped[str | None] = mapped_column(String(10), nullable=True)
    status: Mapped[StatusOcorrencia] = mapped_column(
        Enum(StatusOcorrencia), default=StatusOcorrencia.aberta
    )
    relato_tecnico: Mapped[str] = mapped_column(Text)
    data_abertura: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    data_conclusao: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    atualizada_em: Mapped[datetime] = mapped_column(DateTime, default=_igual_a_data_abertura)

    motor: Mapped["Motor"] = relationship()
    tecnico: Mapped["Usuario"] = relationship()
    evidencias: Mapped[list["Evidencia"]] = relationship(back_populates="ocorrencia")


class Evidencia(Base):
    __tablename__ = "evidencias"

    id: Mapped[int] = mapped_column(primary_key=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("ocorrencias.id"))
    tipo: Mapped[TipoEvidencia] = mapped_column(Enum(TipoEvidencia))
    caminho_arquivo: Mapped[str] = mapped_column(String(255))
    enviado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    ocorrencia: Mapped["Ocorrencia"] = relationship(back_populates="evidencias")


class TipoFalha(Base):
    __tablename__ = "tipos_falha"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100))
    categoria: Mapped[CategoriaFalha] = mapped_column(Enum(CategoriaFalha))
    descricao: Mapped[str | None] = mapped_column(Text, nullable=True)


class PreDiagnostico(Base):
    __tablename__ = "pre_diagnosticos"

    id: Mapped[int] = mapped_column(primary_key=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("ocorrencias.id"))
    tipo_falha_id: Mapped[int] = mapped_column(ForeignKey("tipos_falha.id"))
    confianca: Mapped[float] = mapped_column(Float)
    modelo_versao: Mapped[str] = mapped_column(String(50))
    gerado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    ocorrencia: Mapped["Ocorrencia"] = relationship()
    tipo_falha: Mapped["TipoFalha"] = relationship()


# Tipos de falha ADICIONAIS do laudo (o principal fica em laudos.tipo_falha_confirmado_id).
# Uma motobomba pode ter mais de uma falha, ex.: Bobinagem/Estator + Rolamento.
laudo_tipos_adicionais = Table(
    "laudo_tipos_adicionais",
    Base.metadata,
    Column("laudo_id", ForeignKey("laudos.id", ondelete="CASCADE"), primary_key=True),
    Column("tipo_falha_id", ForeignKey("tipos_falha.id"), primary_key=True),
)


class Laudo(Base):
    __tablename__ = "laudos"

    id: Mapped[int] = mapped_column(primary_key=True)
    ocorrencia_id: Mapped[int] = mapped_column(ForeignKey("ocorrencias.id"))
    analista_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    tipo_falha_confirmado_id: Mapped[int] = mapped_column(ForeignKey("tipos_falha.id"))
    garantia_procedente: Mapped[bool] = mapped_column(Boolean)
    desfecho: Mapped[Desfecho] = mapped_column(Enum(Desfecho))
    detalhes_desfecho: Mapped[str | None] = mapped_column(Text, nullable=True)
    numero_laudo: Mapped[str] = mapped_column(String(30), unique=True)
    data_emissao: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    arquivo_pdf: Mapped[str | None] = mapped_column(String(255), nullable=True)

    ocorrencia: Mapped["Ocorrencia"] = relationship()
    analista: Mapped["Usuario"] = relationship()
    tipo_falha_confirmado: Mapped["TipoFalha"] = relationship()
    tipos_adicionais: Mapped[list["TipoFalha"]] = relationship(
        secondary=laudo_tipos_adicionais, order_by="TipoFalha.nome"
    )

    @property
    def tipos_falha(self) -> list["TipoFalha"]:
        """Principal primeiro, depois os adicionais."""
        return [self.tipo_falha_confirmado, *self.tipos_adicionais]


class CasoHistorico(Base):
    __tablename__ = "casos_historicos"

    id: Mapped[int] = mapped_column(primary_key=True)
    laudo_id: Mapped[int] = mapped_column(ForeignKey("laudos.id"))
    tipo_falha_id: Mapped[int] = mapped_column(ForeignKey("tipos_falha.id"))
    usado_para_treino: Mapped[bool] = mapped_column(Boolean, default=False)

    laudo: Mapped["Laudo"] = relationship()
    tipo_falha: Mapped["TipoFalha"] = relationship()


class LogAuditoria(Base):
    __tablename__ = "logs_auditoria"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Nulo quando a ocorrência foi excluída (os logs antigos sobrevivem: ondelete SET NULL).
    ocorrencia_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "ocorrencias.id",
            ondelete="SET NULL",
            name="fk_logs_auditoria_ocorrencia_id_ocorrencias",
        ),
        nullable=True,
    )
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"))
    acao: Mapped[str] = mapped_column(String(100))
    detalhes: Mapped[str | None] = mapped_column(Text, nullable=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
