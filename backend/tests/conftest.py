"""Fixtures de teste: tudo roda dentro de uma transação externa que é desfeita no fim de cada teste.

A Session usa join_transaction_mode="create_savepoint": o commit() dos endpoints só libera um
savepoint e nada chega a ser gravado de verdade. UPLOADS_DIR aponta para uma pasta temporária.
Os testes não carregam os modelos de IA; as linhas de pre_diagnosticos são inseridas direto.
"""

import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

import main
import models
from database import engine, get_db
from security import criar_access_token


@pytest.fixture()
def db():
    conexao = engine.connect()
    transacao = conexao.begin()
    sessao = Session(bind=conexao, join_transaction_mode="create_savepoint")
    try:
        yield sessao
    finally:
        sessao.close()
        transacao.rollback()
        conexao.close()


@pytest.fixture()
def uploads(tmp_path, monkeypatch):
    pasta = tmp_path / "uploads"
    pasta.mkdir()
    monkeypatch.setattr(main, "BASE_DIR", tmp_path)
    monkeypatch.setattr(main, "UPLOADS_DIR", pasta)
    return pasta


@pytest.fixture()
def client(db, uploads):
    def _get_db():
        yield db

    main.app.dependency_overrides[get_db] = _get_db
    try:
        yield TestClient(main.app)
    finally:
        main.app.dependency_overrides.clear()


def _usuario(db, perfil):
    u = models.Usuario(
        nome=f"Teste {perfil.value}",
        email=f"{perfil.value}-{uuid.uuid4().hex}@teste.local",
        senha_hash="x",
        perfil=perfil,
        ativo=True,
    )
    db.add(u)
    db.flush()
    return u


def _auth(usuario):
    return {"Authorization": f"Bearer {criar_access_token({'sub': str(usuario.id)})}"}


@pytest.fixture()
def admin(db):
    return _usuario(db, models.PerfilUsuario.admin)


@pytest.fixture()
def analista(db):
    return _usuario(db, models.PerfilUsuario.analista)


@pytest.fixture()
def tecnico(db):
    return _usuario(db, models.PerfilUsuario.tecnico)


@pytest.fixture()
def h_admin(admin):
    return _auth(admin)


@pytest.fixture()
def h_analista(analista):
    return _auth(analista)


@pytest.fixture()
def h_tecnico(tecnico):
    return _auth(tecnico)


@pytest.fixture()
def motor(db):
    sufixo = uuid.uuid4().int % 10**6
    m = models.Motor(codigo_produto_famac="9000.0001", numero_op=f"{sufixo:06d}")
    db.add(m)
    db.flush()
    return m


@pytest.fixture()
def nova_ocorrencia(db, motor, tecnico):
    def criar(status=models.StatusOcorrencia.aberta):
        agora = datetime.utcnow()
        o = models.Ocorrencia(
            motor_id=motor.id,
            tecnico_id=tecnico.id,
            cliente_nome="Cliente Ficticio Ltda",
            status=status,
            relato_tecnico="Relato ficticio de teste sobre o motor.",
            data_abertura=agora,
            atualizada_em=agora,
        )
        db.add(o)
        db.flush()
        return o

    return criar


@pytest.fixture()
def tipos(db):
    """Tipos de falha existentes (criados dentro da transação se ainda não existirem)."""
    saida = {}
    for nome, categoria in (
        ("Bobinagem/Estator", models.CategoriaFalha.eletrica),
        ("Rolamento", models.CategoriaFalha.mecanica),
    ):
        t = db.scalar(select(models.TipoFalha).where(models.TipoFalha.nome == nome))
        if t is None:
            t = models.TipoFalha(nome=nome, categoria=categoria, descricao="teste")
            db.add(t)
            db.flush()
        saida[nome] = t
    return saida
