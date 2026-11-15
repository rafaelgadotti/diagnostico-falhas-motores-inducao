"""Fixtures de teste.

BANCO SEPARADO: os testes rodam SOMENTE no banco indicado por DATABASE_URL_TESTE (ex.:
diagnostico_motores_teste), nunca no banco de desenvolvimento. O bloco logo abaixo recusa rodar se
a variável não existir, se apontar para o mesmo banco de DATABASE_URL ou se o nome do banco não
terminar em "_teste". Depois de validar, ele troca a URL do sistema pela do banco de teste ANTES de
qualquer outro módulo ser carregado: assim, nenhum trecho de código dos testes consegue abrir
conexão com o banco real. As tabelas do banco de teste são criadas pelas migrações (alembic).

Cada teste roda dentro de uma transação externa que é desfeita no fim. A Session usa
join_transaction_mode="create_savepoint": o commit() dos endpoints só libera um savepoint e nada
chega a ser gravado de verdade. UPLOADS_DIR aponta para uma pasta temporária.
Os testes não carregam os modelos de IA; as linhas de pre_diagnosticos são inseridas direto.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError

from config import settings

SUFIXO_BANCO_TESTE = "_teste"
_HOSTS_LOCAIS = {None, "", "localhost", "127.0.0.1", "::1"}


def _recusar(motivo: str) -> None:
    """Recusa rodar ao carregar este arquivo: mostra só a mensagem (sem traceback e sem senha)."""
    sys.exit(f"\nTESTES RECUSADOS: {motivo}\n")


def _recusar_na_execucao(motivo: str) -> None:
    """Igual a _recusar, mas para fixtures (onde sys.exit viraria apenas um erro de teste)."""
    pytest.exit(f"\n\nTESTES RECUSADOS: {motivo}\n", returncode=2)


def _servidor(url) -> tuple:
    """(host, porta) normalizados: localhost, 127.0.0.1 e ::1 contam como o mesmo servidor."""
    host = "local" if url.host in _HOSTS_LOCAIS else url.host.lower()
    return host, url.port or 5432


def _usar_somente_o_banco_de_teste() -> None:
    """Valida DATABASE_URL_TESTE e faz o sistema inteiro usar o banco de teste neste processo."""
    bruta = (settings.database_url_teste or "").strip()
    if not bruta:
        _recusar(
            "a variável DATABASE_URL_TESTE não está definida.\n"
            "Os testes não rodam no banco de desenvolvimento. Crie o banco de teste e adicione ao "
            "backend/.env uma linha como a do backend/.env.example (mesma de DATABASE_URL, trocando "
            "só o nome do banco por diagnostico_motores_teste). Veja a seção Testes do README."
        )
    try:
        teste, real = make_url(bruta), make_url(settings.database_url)
    except Exception:
        _recusar("DATABASE_URL_TESTE não é uma URL de banco válida (veja o backend/.env.example).")
    if not teste.database:
        _recusar("DATABASE_URL_TESTE não informa o nome do banco no final da URL.")
    if (_servidor(teste), teste.database) == (_servidor(real), real.database):
        _recusar(
            f"DATABASE_URL_TESTE aponta para o MESMO banco de DATABASE_URL ('{real.database}').\n"
            "Use um banco separado só para os testes, ex.: diagnostico_motores_teste."
        )
    if not teste.database.endswith(SUFIXO_BANCO_TESTE):
        _recusar(
            f"o banco de teste se chama '{teste.database}', mas o nome precisa terminar em "
            f"'{SUFIXO_BANCO_TESTE}' (ex.: diagnostico_motores_teste). Trava de segurança para "
            "nunca rodar os testes num banco com dados de verdade."
        )
    # A partir daqui, "o banco do sistema" é o de teste: database.py, alembic e os testes usam este.
    settings.database_url = bruta


_usar_somente_o_banco_de_teste()

# Só depois da troca da URL (acima) os demais módulos do projeto podem ser importados.
import uuid  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

import main  # noqa: E402
import models  # noqa: E402
from database import engine, get_db  # noqa: E402
from datas import agora_utc  # noqa: E402
from security import criar_access_token  # noqa: E402


def _ocultar_senha(texto_: str) -> str:
    senha = make_url(settings.database_url).password
    return texto_.replace(senha, "***") if senha else texto_


@pytest.fixture(scope="session", autouse=True)
def _banco_de_teste():
    """Confirma que a conexão é mesmo com o banco de teste e deixa o esquema em dia (migrações)."""
    nome = make_url(settings.database_url).database
    como_criar = f'psql -U postgres -h localhost -c "CREATE DATABASE {nome};"'
    try:
        with engine.connect() as conexao:
            atual = conexao.execute(text("select current_database()")).scalar()
    except OperationalError:
        _recusar_na_execucao(
            f"não consegui conectar ao banco de teste '{nome}'. Ele existe? Para criar (pede a "
            f"senha do postgres):\n    {como_criar}"
        )
    if not atual.endswith(SUFIXO_BANCO_TESTE):
        _recusar_na_execucao(f"conectado a '{atual}', que não termina em '{SUFIXO_BANCO_TESTE}'. Nada foi executado.")
    # As migrações rodam num processo à parte, com DATABASE_URL apontando para o banco de teste.
    resultado = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "DATABASE_URL": settings.database_url},
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        _recusar_na_execucao(
            f"as migrações falharam no banco de teste '{nome}':\n"
            + _ocultar_senha((resultado.stderr or resultado.stdout)[-800:])
        )
    yield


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
        agora = agora_utc()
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
