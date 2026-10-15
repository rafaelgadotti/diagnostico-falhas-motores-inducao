import re
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

import models
from database import get_db
from schemas import (
    EvidenciaRead,
    LoginRequest,
    MotorCreate,
    MotorRead,
    OcorrenciaCreate,
    OcorrenciaDetalhe,
    OcorrenciaRead,
    TipoFalhaRead,
    TokenResponse,
    UsuarioCreate,
    UsuarioRead,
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

app = FastAPI()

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
                    "mensagem": "Já existe um motor com este código de bomba e esta OP.",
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
    nova_ocorrencia = models.Ocorrencia(**ocorrencia.model_dump(), tecnico_id=usuario_atual.id)
    db.add(nova_ocorrencia)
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