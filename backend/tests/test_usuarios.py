import json
import uuid

import pytest
from sqlalchemy import select

import models

SENHA = "senha-ficticia-123"


def _email():
    return f"novo-{uuid.uuid4().hex}@teste.local"


def _criar(client, headers, **extra):
    corpo = {"nome": "Usuário Fictício", "email": _email(), "senha": SENHA, "perfil": "analista", **extra}
    return client.post("/usuarios", json=corpo, headers=headers)


@pytest.mark.parametrize("perfil", ["h_analista", "h_tecnico"])
def test_nao_admin_da_403(client, request, admin, perfil):
    h = request.getfixturevalue(perfil)
    assert client.get("/usuarios", headers=h).status_code == 403
    assert _criar(client, h).status_code == 403
    assert client.patch(f"/usuarios/{admin.id}", json={"ativo": False}, headers=h).status_code == 403


def test_sem_token_da_401(client, admin):
    assert client.get("/usuarios").status_code == 401
    assert client.patch(f"/usuarios/{admin.id}", json={"ativo": False}).status_code == 401


def test_admin_cria_e_lista(client, db, h_admin, admin):
    r = _criar(client, h_admin, email="  Novo.Usuario-" + uuid.uuid4().hex + "@Teste.Local ", nome="  Fulano  ")
    assert r.status_code == 200, r.text
    criado = r.json()
    assert criado["email"] == criado["email"].strip().lower() and criado["nome"] == "Fulano"
    assert criado["ativo"] is True and criado["perfil"] == "analista"
    assert "senha" not in criado and "senha_hash" not in criado

    lista = client.get("/usuarios", headers=h_admin).json()
    assert criado["id"] in {u["id"] for u in lista}
    assert all("senha_hash" not in u for u in lista)

    [log] = db.scalars(
        select(models.LogAuditoria).where(
            models.LogAuditoria.acao == "usuario_criado", models.LogAuditoria.usuario_id == admin.id
        )
    ).all()
    assert json.loads(log.detalhes) == {"usuario_id": criado["id"], "perfil": "analista"}
    assert SENHA not in log.detalhes and criado["email"] not in log.detalhes


def test_validacoes_da_criacao(client, h_admin):
    assert _criar(client, h_admin, senha="curta").status_code == 422
    assert _criar(client, h_admin, email="sem-arroba").status_code == 422
    assert _criar(client, h_admin, nome="   ").status_code == 422
    assert _criar(client, h_admin, perfil="tecnico").status_code == 422
    assert _criar(client, h_admin, perfil="admin").status_code == 200


def test_email_duplicado_da_409(client, h_admin):
    email = _email()
    assert _criar(client, h_admin, email=email).status_code == 200
    r = _criar(client, h_admin, email=email.upper())
    assert r.status_code == 409 and r.json()["detail"]["campo"] == "email"


def test_desativado_nao_loga(client, h_admin):
    email = _email()
    criado = _criar(client, h_admin, email=email).json()
    r = client.post("/login", json={"email": email.upper(), "senha": SENHA})  # e-mail sem diferenciar maiúsculas
    assert r.status_code == 200
    token = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/ocorrencias", headers=token).status_code == 200

    r = client.patch(f"/usuarios/{criado['id']}", json={"ativo": False}, headers=h_admin)
    assert r.status_code == 200 and r.json()["ativo"] is False

    r = client.post("/login", json={"email": email, "senha": SENHA})
    assert r.status_code == 403 and "desativado" in r.json()["detail"].lower()
    # Senha errada continua 401 (não revela que a conta existe e está desativada).
    assert client.post("/login", json={"email": email, "senha": "outra-senha-123"}).status_code == 401
    # O token que já tinha deixa de valer.
    assert client.get("/ocorrencias", headers=token).status_code == 401

    # Reativado, volta a entrar.
    assert client.patch(f"/usuarios/{criado['id']}", json={"ativo": True}, headers=h_admin).json()["ativo"] is True
    assert client.post("/login", json={"email": email, "senha": SENHA}).status_code == 200


def test_admin_nao_se_desativa(client, db, h_admin, admin):
    r = client.patch(f"/usuarios/{admin.id}", json={"ativo": False}, headers=h_admin)
    assert r.status_code == 400
    db.expire_all()
    assert db.get(models.Usuario, admin.id).ativo is True


def test_patch_usuario_inexistente_da_404(client, h_admin):
    assert client.patch("/usuarios/99999999", json={"ativo": False}, headers=h_admin).status_code == 404
