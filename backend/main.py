from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

import models
from database import get_db
from schemas import (
    LoginRequest,
    MotorCreate,
    MotorRead,
    OcorrenciaCreate,
    OcorrenciaRead,
    TokenResponse,
    UsuarioCreate,
    UsuarioRead,
)
from security import criar_access_token, exigir_admin, hash_senha, verify_senha

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


@app.get("/")
def status():
    return {"status": "ok"}


@app.post("/motores", response_model=MotorRead)
def criar_motor(motor: MotorCreate, db: Session = Depends(get_db)):
    novo_motor = models.Motor(**motor.model_dump())
    db.add(novo_motor)
    db.commit()
    db.refresh(novo_motor)
    return novo_motor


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
def criar_ocorrencia(ocorrencia: OcorrenciaCreate, db: Session = Depends(get_db)):
    motor = db.get(models.Motor, ocorrencia.motor_id)
    if motor is None:
        raise HTTPException(status_code=404, detail="Motor não encontrado")

    tecnico = db.get(models.Usuario, ocorrencia.tecnico_id)
    if tecnico is None:
        raise HTTPException(status_code=404, detail="Técnico não encontrado")

    nova_ocorrencia = models.Ocorrencia(**ocorrencia.model_dump())
    db.add(nova_ocorrencia)
    db.commit()
    db.refresh(nova_ocorrencia)
    return nova_ocorrencia


@app.get("/ocorrencias/{ocorrencia_id}", response_model=OcorrenciaRead)
def obter_ocorrencia(ocorrencia_id: int, db: Session = Depends(get_db)):
    ocorrencia = db.get(models.Ocorrencia, ocorrencia_id)
    if ocorrencia is None:
        raise HTTPException(status_code=404, detail="Ocorrência não encontrada")
    return ocorrencia


@app.get("/ocorrencias", response_model=list[OcorrenciaRead])
def listar_ocorrencias(db: Session = Depends(get_db)):
    return (
        db.query(models.Ocorrencia)
        .order_by(models.Ocorrencia.data_abertura.desc())
        .all()
    )