import json
import logging
import re
import shutil
import threading
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import models
from config import settings
from database import get_db
from ml import inferencia
from schemas import (
    EvidenciaRead,
    ExclusaoResposta,
    FonteFoto,
    FonteTexto,
    LaudoCreate,
    LaudoRead,
    LoginRequest,
    MotorCreate,
    MotorHistorico,
    MotorRead,
    OcorrenciaCreate,
    OcorrenciaDetalhe,
    OcorrenciaRead,
    OcorrenciaResumo,
    PreDiagnosticoResposta,
    SugestaoRead,
    TipoFalhaRead,
    TipoFalhaResumo,
    TokenResponse,
    UsuarioCreate,
    UsuarioRead,
    UsuarioResumo,
    normalizar_codigo_produto,
    normalizar_numero_op,
)
from security import (
    criar_access_token,
    exigir_admin,
    exigir_perfil,
    get_usuario_atual,
    hash_senha,
    verify_senha,
)

logger = logging.getLogger(__name__)


def _precarregar_ia() -> None:
    try:
        inferencia.carregar()
        logger.info("Modelos de IA pré-carregados.")
    except Exception:  # não derruba o servidor
        logger.exception("Falha ao pré-carregar os modelos de IA.")


@asynccontextmanager
async def _ciclo_de_vida(_app: FastAPI):
    if settings.precarregar_ia:
        threading.Thread(target=_precarregar_ia, name="precarregar-ia", daemon=True).start()
    yield


app = FastAPI(lifespan=_ciclo_de_vida)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
TAMANHO_MAXIMO_EVIDENCIA = 10 * 1024 * 1024
TIPOS_IMAGEM_ACEITOS = {"image/jpeg", "image/png", "image/webp"}
EXTENSAO_VALIDA = re.compile(r"\.[a-z0-9]{1,10}")

app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")

exigir_analista_ou_admin = exigir_perfil(
    models.PerfilUsuario.analista, models.PerfilUsuario.admin
)


@app.get("/")
def status():
    return {"status": "ok"}


CONSTRAINT_PAR_MOTOR = "uq_motores_codigo_produto_numero_op"

CAMPOS_UNICOS_MOTOR = {
    "motores_numero_serie_key": ("numero_serie", "número de série"),
    "motores_codigo_interno_famac_key": ("codigo_interno_famac", "código interno FAMAC"),
    "motores_codigo_sap_weg_key": ("codigo_sap_weg", "código SAP WEG"),
}


@app.post("/motores", response_model=MotorRead)
def criar_motor(
    motor: MotorCreate,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    novo_motor = models.Motor(**motor.model_dump())
    db.add(novo_motor)
    try:
        db.commit()
    except IntegrityError as erro:
        db.rollback()
        constraint = getattr(getattr(erro.orig, "diag", None), "constraint_name", None)
        if constraint == CONSTRAINT_PAR_MOTOR:
            raise HTTPException(
                status_code=409,
                detail={
                    "campo": "numero_op",
                    "mensagem": "Já existe um motor com este código da motobomba e esta OP.",
                },
            )
        if constraint not in CAMPOS_UNICOS_MOTOR:
            raise
        campo, rotulo = CAMPOS_UNICOS_MOTOR[constraint]
        valor = getattr(motor, campo)
        raise HTTPException(
            status_code=409,
            detail={
                "campo": campo,
                "mensagem": f"Já existe um motor cadastrado com o {rotulo} '{valor}'.",
            },
        )
    db.refresh(novo_motor)
    return novo_motor


@app.get("/motores", response_model=list[MotorRead])
def listar_motores(
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    return db.scalars(select(models.Motor).order_by(models.Motor.criado_em.desc())).all()


@app.get("/motores/buscar", response_model=MotorRead)
def buscar_motor(
    codigo_produto_famac: str,
    numero_op: str,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    try:
        codigo = normalizar_codigo_produto(codigo_produto_famac)
        op = normalizar_numero_op(numero_op)
    except ValueError as erro:
        raise HTTPException(status_code=422, detail=str(erro))

    motor = db.scalar(
        select(models.Motor).where(
            models.Motor.codigo_produto_famac == codigo,
            models.Motor.numero_op == op,
        )
    )
    if motor is None:
        raise HTTPException(status_code=404, detail="Motor não encontrado")
    return motor


@app.post("/usuarios", response_model=UsuarioRead)
def criar_usuario(
    usuario: UsuarioCreate,
    db: Session = Depends(get_db),
    _admin: models.Usuario = Depends(exigir_admin),
):
    dados_usuario = usuario.model_dump(exclude={"senha"})
    novo_usuario = models.Usuario(**dados_usuario, senha_hash=hash_senha(usuario.senha))
    db.add(novo_usuario)
    db.commit()
    db.refresh(novo_usuario)
    return novo_usuario


@app.post("/login", response_model=TokenResponse)
def login(dados: LoginRequest, db: Session = Depends(get_db)):
    usuario = db.query(models.Usuario).filter(models.Usuario.email == dados.email).first()
    if usuario is None or not verify_senha(dados.senha, usuario.senha_hash):
        raise HTTPException(status_code=401, detail="Email ou senha incorretos")

    if not usuario.ativo:
        raise HTTPException(
            status_code=401,
            detail="Usuário inativo",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = criar_access_token({"sub": str(usuario.id)})
    return TokenResponse(access_token=token, usuario=usuario)


@app.post("/ocorrencias", response_model=OcorrenciaRead)
def criar_ocorrencia(
    ocorrencia: OcorrenciaCreate,
    db: Session = Depends(get_db),
    usuario_atual: models.Usuario = Depends(exigir_analista_ou_admin),
):
    motor = db.get(models.Motor, ocorrencia.motor_id)
    if motor is None:
        raise HTTPException(status_code=404, detail="Motor não encontrado")

    # O técnico responsável é sempre quem está autenticado, nunca o corpo da requisição.
    agora = datetime.utcnow()
    nova_ocorrencia = models.Ocorrencia(
        **ocorrencia.model_dump(),
        tecnico_id=usuario_atual.id,
        data_abertura=agora,
        atualizada_em=agora,
    )
    db.add(nova_ocorrencia)
    db.flush()
    registrar_auditoria(
        db, usuario_atual.id, "ocorrencia_criada", nova_ocorrencia.id, {"motor_id": ocorrencia.motor_id}
    )
    db.commit()
    db.refresh(nova_ocorrencia)
    return nova_ocorrencia


@app.get("/ocorrencias/{ocorrencia_id}", response_model=OcorrenciaDetalhe)
def obter_ocorrencia(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    ocorrencia = db.scalar(
        select(models.Ocorrencia)
        .options(selectinload(models.Ocorrencia.evidencias))
        .where(models.Ocorrencia.id == ocorrencia_id)
    )
    if ocorrencia is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return ocorrencia


@app.post(
    "/ocorrencias/{ocorrencia_id}/evidencias",
    response_model=EvidenciaRead,
    status_code=201,
)
def enviar_evidencia(
    ocorrencia_id: int,
    arquivo: UploadFile = File(...),
    tipo: models.TipoEvidencia = Form(...),
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    if db.get(models.Ocorrencia, ocorrencia_id) is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")

    # Vale para todos os tipos por enquanto: vídeo/áudio/documento ainda não têm uso.
    if arquivo.content_type not in TIPOS_IMAGEM_ACEITOS:
        raise HTTPException(
            status_code=415,
            detail="Apenas imagens são aceitas (JPEG, PNG ou WebP).",
        )

    extensao = Path(arquivo.filename or "").suffix.lower()
    if not EXTENSAO_VALIDA.fullmatch(extensao):
        extensao = ""
    pasta = UPLOADS_DIR / str(ocorrencia_id)
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{uuid4().hex}{extensao}"

    # Copia em blocos e conta os bytes de verdade, sem confiar no Content-Length.
    tamanho = 0
    try:
        with destino.open("wb") as saida:
            while bloco := arquivo.file.read(1024 * 1024):
                tamanho += len(bloco)
                if tamanho > TAMANHO_MAXIMO_EVIDENCIA:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Arquivo muito grande: o limite é de "
                        f"{TAMANHO_MAXIMO_EVIDENCIA // (1024 * 1024)} MB.",
                    )
                saida.write(bloco)

        evidencia = models.Evidencia(
            ocorrencia_id=ocorrencia_id,
            tipo=tipo,
            caminho_arquivo=destino.relative_to(BASE_DIR).as_posix(),
        )
        db.add(evidencia)
        db.commit()
    except BaseException:
        destino.unlink(missing_ok=True)
        raise

    db.refresh(evidencia)
    return evidencia


@app.get("/ocorrencias", response_model=list[OcorrenciaRead])
def listar_ocorrencias(
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    return (
        db.query(models.Ocorrencia)
        .order_by(models.Ocorrencia.data_abertura.desc())
        .all()
    )


@app.get("/tipos_falha", response_model=list[TipoFalhaRead])
def listar_tipos_falha(
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    return (
        db.query(models.TipoFalha)
        .order_by(models.TipoFalha.categoria, models.TipoFalha.nome)
        .all()
    )


# --- Pré-diagnóstico por IA (texto + fotos de avaria) ---------------------------------------

VERSAO_SUGESTAO = "sugestao-v2"


def _caminho_de_upload(caminho_arquivo: str) -> Path | None:
    """Resolve o caminho gravado na evidência (relativo a BASE_DIR) e recusa o que escapa de uploads/."""
    try:
        candidato = (BASE_DIR / caminho_arquivo).resolve()
    except (OSError, ValueError):
        return None
    if not candidato.is_relative_to(UPLOADS_DIR.resolve()) or not candidato.is_file():
        return None
    return candidato


def _montar_resposta(
    ocorrencia_id: int,
    gerado_em: datetime,
    texto: dict,
    foto: dict,
    sugestao: SugestaoRead | None,
) -> PreDiagnosticoResposta:
    return PreDiagnosticoResposta(
        ocorrencia_id=ocorrencia_id,
        gerado_em=gerado_em,
        texto=FonteTexto(**texto),
        foto=FonteFoto(**foto),
        sugestao=sugestao,
    )


@app.post(
    "/ocorrencias/{ocorrencia_id}/pre-diagnostico",
    response_model=PreDiagnosticoResposta,
)
def gerar_pre_diagnostico(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    usuario_atual: models.Usuario = Depends(exigir_analista_ou_admin),
):
    # "def" (não "async def"): a inferência bloqueia e roda no pool de threads do FastAPI.
    ocorrencia = db.get(models.Ocorrencia, ocorrencia_id)
    if ocorrencia is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")

    # Só fotos de avaria: a etiqueta (etiqueta_motor) nunca entra na IA.
    evidencias = db.scalars(
        select(models.Evidencia)
        .where(
            models.Evidencia.ocorrencia_id == ocorrencia_id,
            models.Evidencia.tipo == models.TipoEvidencia.foto,
        )
        .order_by(models.Evidencia.id)
    ).all()
    caminhos = [c for e in evidencias if (c := _caminho_de_upload(e.caminho_arquivo)) is not None]
    relato_ok = len((ocorrencia.relato_tecnico or "").strip()) >= inferencia.MIN_CARACTERES_RELATO
    if not relato_ok and not caminhos:
        raise HTTPException(
            status_code=422,
            detail="A ocorrência não tem relato utilizável nem fotos de avaria para analisar.",
        )

    nomes = list(inferencia.NOME_TIPO_FALHA.values())
    tipos = {
        t.nome: t for t in db.scalars(select(models.TipoFalha).where(models.TipoFalha.nome.in_(nomes)))
    }
    ausentes = [n for n in nomes if n not in tipos]
    if ausentes:
        raise HTTPException(
            status_code=503,
            detail=f"Tipos de falha esperados não cadastrados: {', '.join(ausentes)}.",
        )

    try:
        texto = inferencia.analisar_texto(ocorrencia.relato_tecnico)
        foto = inferencia.analisar_fotos(caminhos)
        versao_texto, versao_foto = inferencia.versoes()
    except inferencia.ModelosIndisponiveis as erro:
        raise HTTPException(status_code=503, detail=f"IA indisponível: {erro}")
    sugerido = inferencia.combinar_fontes(texto, foto)

    agora = datetime.utcnow()
    novas: list[models.PreDiagnostico] = []

    def linha(rotulo: str, versao: str, confianca: float) -> models.PreDiagnostico:
        return models.PreDiagnostico(
            ocorrencia_id=ocorrencia_id,
            tipo_falha_id=tipos[inferencia.NOME_TIPO_FALHA[rotulo]].id,
            confianca=confianca,
            modelo_versao=versao,
            gerado_em=agora,
        )

    for fonte, versao in ((texto, versao_texto), (foto, versao_foto)):
        if fonte["disponivel"]:
            novas += [linha(r, versao, fonte["scores"][r]) for r in inferencia.ROTULOS]
    sugestao = None
    if sugerido is not None:
        novas.append(linha(sugerido["rotulo"], VERSAO_SUGESTAO, sugerido["confianca"]))
        sugestao = SugestaoRead(
            tipo_falha_id=tipos[sugerido["nome"]].id, nome=sugerido["nome"], confianca=sugerido["confianca"]
        )

    # Uma transação só: substitui tudo o que existia desta ocorrência.
    try:
        db.execute(
            delete(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id == ocorrencia_id)
        )
        db.add_all(novas)
        registrar_auditoria(
            db,
            usuario_atual.id,
            "ia_analise_solicitada",
            ocorrencia_id,
            {"tipo_sugerido": sugestao.nome if sugestao else "sem_sugestao"},
        )
        db.commit()
    except BaseException:
        db.rollback()
        raise

    foto_resposta = {k: foto[k] for k in ("disponivel", "motivo", "n_fotos", "scores")}
    return _montar_resposta(ocorrencia_id, agora, texto, foto_resposta, sugestao)


@app.get(
    "/ocorrencias/{ocorrencia_id}/pre-diagnostico",
    response_model=PreDiagnosticoResposta,
)
def obter_pre_diagnostico(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    linhas = db.scalars(
        select(models.PreDiagnostico)
        .where(models.PreDiagnostico.ocorrencia_id == ocorrencia_id)
        .options(selectinload(models.PreDiagnostico.tipo_falha))
        .order_by(models.PreDiagnostico.id)
    ).all()
    if not linhas:
        raise HTTPException(status_code=404, detail="Esta ocorrência ainda não tem pré-diagnóstico")

    por_nome = {nome: rotulo for rotulo, nome in inferencia.NOME_TIPO_FALHA.items()}
    scores: dict[str, dict[str, float]] = {"texto": {}, "foto": {}}
    sugestao = None
    for l in linhas:
        if l.modelo_versao.startswith("sugestao"):
            sugestao = SugestaoRead(
                tipo_falha_id=l.tipo_falha_id, nome=l.tipo_falha.nome, confianca=l.confianca
            )
        elif l.modelo_versao.startswith("texto") and l.tipo_falha.nome in por_nome:
            scores["texto"][por_nome[l.tipo_falha.nome]] = l.confianca
        elif l.modelo_versao.startswith("foto") and l.tipo_falha.nome in por_nome:
            scores["foto"][por_nome[l.tipo_falha.nome]] = l.confianca

    sem_resultado = "Sem resultado gravado para esta fonte."
    texto = {
        "disponivel": bool(scores["texto"]),
        "motivo": None if scores["texto"] else sem_resultado,
        "scores": scores["texto"] or None,
        "casos_parecidos": [],  # não são gravados
    }
    foto = {
        "disponivel": bool(scores["foto"]),
        "motivo": None if scores["foto"] else sem_resultado,
        "n_fotos": None,  # não é gravado
        "scores": scores["foto"] or None,
    }
    return _montar_resposta(ocorrencia_id, max(l.gerado_em for l in linhas), texto, foto, sugestao)


@app.get("/motores/{motor_id}/ocorrencias", response_model=MotorHistorico)
def historico_do_motor(
    motor_id: int,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    """Total e as 10 ocorrências mais recentes do motor (sem relato nem fotos)."""
    if db.get(models.Motor, motor_id) is None:
        raise HTTPException(status_code=404, detail="Motor não encontrado")

    total = db.scalar(
        select(func.count()).select_from(models.Ocorrencia).where(models.Ocorrencia.motor_id == motor_id)
    )
    recentes = db.scalars(
        select(models.Ocorrencia)
        .where(models.Ocorrencia.motor_id == motor_id)
        .order_by(models.Ocorrencia.data_abertura.desc(), models.Ocorrencia.id.desc())
        .limit(10)
    ).all()
    com_laudo = set(
        db.scalars(
            select(models.Laudo.ocorrencia_id).where(
                models.Laudo.ocorrencia_id.in_([o.id for o in recentes])
            )
        )
    )
    return MotorHistorico(
        total=total or 0,
        ocorrencias=[
            OcorrenciaResumo(
                id=o.id,
                cliente_nome=o.cliente_nome,
                status=o.status,
                data_abertura=o.data_abertura,
                numero_rat=o.numero_rat,
                tem_laudo=o.id in com_laudo,
            )
            for o in recentes
        ],
    )


# --- Auditoria, painel do analista (status, laudo) e exclusão -------------------------------


def registrar_auditoria(
    db: Session,
    usuario_id: int,
    acao: str,
    ocorrencia_id: int | None,
    detalhes: dict | None = None,
) -> None:
    """Adiciona o log à transação em andamento (quem chama faz o commit). Nunca grave nome de cliente nem relato."""
    db.add(
        models.LogAuditoria(
            ocorrencia_id=ocorrencia_id,
            usuario_id=usuario_id,
            acao=acao,
            detalhes=json.dumps(detalhes, ensure_ascii=False) if detalhes is not None else None,
        )
    )


def _ocorrencia_travada(db: Session, ocorrencia_id: int) -> models.Ocorrencia:
    ocorrencia = db.scalar(
        select(models.Ocorrencia)
        .where(models.Ocorrencia.id == ocorrencia_id)
        .with_for_update()
    )
    if ocorrencia is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return ocorrencia


def _mudar_status(
    db: Session,
    ocorrencia: models.Ocorrencia,
    usuario: models.Usuario,
    novo: models.StatusOcorrencia,
    acao: str,
) -> models.Ocorrencia:
    ocorrencia.status = novo
    ocorrencia.atualizada_em = datetime.utcnow()
    registrar_auditoria(db, usuario.id, acao, ocorrencia.id, {"status": novo.value})
    db.commit()
    db.refresh(ocorrencia)
    return ocorrencia


@app.post("/ocorrencias/{ocorrencia_id}/assumir", response_model=OcorrenciaRead)
def assumir_analise(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    ocorrencia = _ocorrencia_travada(db, ocorrencia_id)
    S = models.StatusOcorrencia
    if ocorrencia.status == S.em_analise:
        return ocorrencia
    if ocorrencia.status == S.aguardando_info:
        raise HTTPException(status_code=409, detail="Use 'Retomar análise'.")
    if ocorrencia.status == S.concluida:
        raise HTTPException(status_code=409, detail="A ocorrência já está concluída.")
    return _mudar_status(db, ocorrencia, usuario, S.em_analise, "analise_assumida")


@app.post("/ocorrencias/{ocorrencia_id}/aguardar-informacao", response_model=OcorrenciaRead)
def aguardar_informacao(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    ocorrencia = _ocorrencia_travada(db, ocorrencia_id)
    S = models.StatusOcorrencia
    if ocorrencia.status == S.aguardando_info:
        return ocorrencia
    if ocorrencia.status == S.concluida:
        raise HTTPException(status_code=409, detail="A ocorrência já está concluída.")
    return _mudar_status(db, ocorrencia, usuario, S.aguardando_info, "aguardando_informacao")


@app.post("/ocorrencias/{ocorrencia_id}/retomar", response_model=OcorrenciaRead)
def retomar_analise(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    ocorrencia = _ocorrencia_travada(db, ocorrencia_id)
    S = models.StatusOcorrencia
    if ocorrencia.status != S.aguardando_info:
        raise HTTPException(status_code=409, detail="A ocorrência não está aguardando informação.")
    return _mudar_status(db, ocorrencia, usuario, S.em_analise, "analise_retomada")


def _concordancia_com_ia(db: Session, ocorrencia_id: int, tipo_escolhido_id: int) -> tuple[str, int | None]:
    """Compara a escolha do analista com a sugestão gravada em pre_diagnosticos (no momento da emissão)."""
    linhas = db.scalars(
        select(models.PreDiagnostico)
        .where(models.PreDiagnostico.ocorrencia_id == ocorrencia_id)
        .order_by(models.PreDiagnostico.id)
    ).all()
    if not linhas:
        return "ia_nao_usada", None
    sugestoes = [l for l in linhas if l.modelo_versao.startswith("sugestao")]
    if not sugestoes:
        return "ia_sem_sugestao", None
    sugerido = sugestoes[-1].tipo_falha_id
    return ("ia_concordou" if sugerido == tipo_escolhido_id else "ia_discordou"), sugerido


def _proximo_numero_laudo(db: Session, ano: int) -> str:
    prefixo = f"LD-{ano}-"
    ultimo = db.scalar(
        select(models.Laudo.numero_laudo)
        .where(models.Laudo.numero_laudo.like(prefixo + "%"))
        .order_by(func.length(models.Laudo.numero_laudo).desc(), models.Laudo.numero_laudo.desc())
        .limit(1)
    )
    sequencia = int(ultimo.removeprefix(prefixo)) + 1 if ultimo else 1
    return f"{prefixo}{sequencia:04d}"


def _laudo_read(laudo: models.Laudo, ia: str | None) -> LaudoRead:
    return LaudoRead(
        id=laudo.id,
        ocorrencia_id=laudo.ocorrencia_id,
        numero_laudo=laudo.numero_laudo,
        data_emissao=laudo.data_emissao,
        analista=UsuarioResumo(id=laudo.analista.id, nome=laudo.analista.nome),
        tipo_falha=TipoFalhaResumo(
            id=laudo.tipo_falha_confirmado.id, nome=laudo.tipo_falha_confirmado.nome
        ),
        garantia_procedente=laudo.garantia_procedente,
        desfecho=laudo.desfecho,
        detalhes_desfecho=laudo.detalhes_desfecho,
        arquivo_pdf=laudo.arquivo_pdf,
        # O PDF só será gerado quando a garantia NÃO for procedente.
        gera_pdf=not laudo.garantia_procedente,
        ia=ia,
    )


@app.post("/ocorrencias/{ocorrencia_id}/laudo", response_model=LaudoRead, status_code=201)
def registrar_laudo(
    ocorrencia_id: int,
    corpo: LaudoCreate,
    db: Session = Depends(get_db),
    usuario: models.Usuario = Depends(exigir_analista_ou_admin),
):
    ocorrencia = _ocorrencia_travada(db, ocorrencia_id)
    ja_tem_laudo = db.scalar(
        select(models.Laudo.id).where(models.Laudo.ocorrencia_id == ocorrencia_id).limit(1)
    )
    if ja_tem_laudo is not None or ocorrencia.status == models.StatusOcorrencia.concluida:
        raise HTTPException(
            status_code=409, detail="Esta ocorrência já tem laudo ou decisão registrada."
        )
    tipo = db.get(models.TipoFalha, corpo.tipo_falha_id)
    if tipo is None:
        raise HTTPException(status_code=422, detail="Tipo de falha inexistente.")

    agora = datetime.utcnow()
    ia, tipo_sugerido = _concordancia_com_ia(db, ocorrencia_id, tipo.id)

    laudo = None
    for tentativa in range(3):
        try:
            # Savepoint: se o número colidir (emissões concorrentes), refaz só esta parte.
            with db.begin_nested():
                laudo = models.Laudo(
                    ocorrencia_id=ocorrencia_id,
                    analista_id=usuario.id,
                    tipo_falha_confirmado_id=tipo.id,
                    garantia_procedente=corpo.garantia_procedente,
                    desfecho=corpo.desfecho,
                    detalhes_desfecho=corpo.detalhes_desfecho,
                    numero_laudo=_proximo_numero_laudo(db, agora.year),
                    data_emissao=agora,
                    arquivo_pdf=None,
                )
                db.add(laudo)
                db.flush()
            break
        except IntegrityError as erro:
            constraint = getattr(getattr(erro.orig, "diag", None), "constraint_name", None)
            if constraint != "laudos_numero_laudo_key":
                raise
            laudo = None
    if laudo is None:
        raise HTTPException(
            status_code=409, detail="Não foi possível gerar o número do laudo. Tente novamente."
        )

    ocorrencia.status = models.StatusOcorrencia.concluida
    ocorrencia.data_conclusao = agora
    ocorrencia.atualizada_em = agora
    registrar_auditoria(
        db,
        usuario.id,
        "decisao_registrada" if corpo.garantia_procedente else "laudo_emitido",
        ocorrencia_id,
        {
            "numero_laudo": laudo.numero_laudo,
            "tipo_falha_id": tipo.id,
            "garantia_procedente": corpo.garantia_procedente,
            "ia": ia,
            "tipo_sugerido": tipo_sugerido,
        },
    )
    db.commit()
    db.refresh(laudo)
    return _laudo_read(laudo, ia)


@app.get("/ocorrencias/{ocorrencia_id}/laudo", response_model=LaudoRead)
def obter_laudo(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    _usuario: models.Usuario = Depends(get_usuario_atual),
):
    laudo = db.scalar(
        select(models.Laudo)
        .where(models.Laudo.ocorrencia_id == ocorrencia_id)
        .order_by(models.Laudo.id.desc())
        .limit(1)
    )
    if laudo is None:
        raise HTTPException(status_code=404, detail="Esta ocorrência não tem laudo ou decisão registrada.")
    return _laudo_read(laudo, None)


@app.delete("/ocorrencias/{ocorrencia_id}", response_model=ExclusaoResposta)
def excluir_ocorrencia(
    ocorrencia_id: int,
    db: Session = Depends(get_db),
    admin: models.Usuario = Depends(exigir_admin),
):
    ocorrencia = _ocorrencia_travada(db, ocorrencia_id)
    tem_laudo = db.scalar(
        select(models.Laudo.id).where(models.Laudo.ocorrencia_id == ocorrencia_id).limit(1)
    )
    if tem_laudo is not None or ocorrencia.status == models.StatusOcorrencia.concluida:
        raise HTTPException(
            status_code=409,
            detail="Ocorrência com laudo ou decisão registrada não pode ser excluída.",
        )

    motor = ocorrencia.motor
    quantidade_evidencias = db.scalar(
        select(func.count()).select_from(models.Evidencia).where(models.Evidencia.ocorrencia_id == ocorrencia_id)
    )
    # Sem nome de cliente nem relato.
    detalhes = {
        "codigo": f"OC-{ocorrencia_id:04d}",
        "numero_rat": ocorrencia.numero_rat,
        "codigo_motobomba": motor.codigo_produto_famac,
        "numero_op": motor.numero_op,
        "status": ocorrencia.status.value,
        "evidencias": quantidade_evidencias,
        "admin_id": admin.id,
    }

    # DELETE em massa: o ORM não tenta anular filhos; os logs antigos viram ocorrencia_id NULL (SET NULL no banco).
    db.execute(delete(models.PreDiagnostico).where(models.PreDiagnostico.ocorrencia_id == ocorrencia_id))
    db.execute(delete(models.Evidencia).where(models.Evidencia.ocorrencia_id == ocorrencia_id))
    db.execute(delete(models.Ocorrencia).where(models.Ocorrencia.id == ocorrencia_id))
    registrar_auditoria(db, admin.id, "ocorrencia_excluida", None, detalhes)
    db.commit()

    # Depois do commit: se a remoção dos arquivos falhar, a exclusão no banco permanece.
    arquivos_removidos = True
    pasta = (UPLOADS_DIR / str(ocorrencia_id)).resolve()
    raiz = UPLOADS_DIR.resolve()
    if pasta.is_relative_to(raiz) and pasta != raiz:
        try:
            if pasta.exists():
                shutil.rmtree(pasta)
        except OSError:
            logger.exception("Não foi possível remover %s", pasta)
            arquivos_removidos = False
    else:
        logger.error("Pasta fora de uploads recusada: %s", pasta)
        arquivos_removidos = False
    return ExclusaoResposta(excluida=True, ocorrencia_id=ocorrencia_id, arquivos_removidos=arquivos_removidos)
