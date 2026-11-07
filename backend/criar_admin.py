"""Cria um usuário administrador pelo terminal (uso: python criar_admin.py, dentro de backend/).

Pede nome, e-mail e senha (a senha é digitada sem eco). Nada de senha no código, em arquivo ou
em log: só o hash bcrypt vai para o banco. Usa as mesmas validações da API (schemas.UsuarioCreate).
"""

import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import func, select

import models
from database import SessionLocal
from schemas import UsuarioCreate
from security import hash_senha


def _perguntar(rotulo: str) -> str:
    valor = input(f"{rotulo}: ").strip()
    if not valor:
        sys.exit(f"{rotulo} é obrigatório.")
    return valor


def main() -> None:
    print("Criar usuário administrador")
    nome = _perguntar("Nome")
    email = _perguntar("E-mail")
    senha = getpass.getpass("Senha: ")
    if senha != getpass.getpass("Confirme a senha: "):
        sys.exit("As senhas não conferem. Nada foi criado.")

    try:
        dados = UsuarioCreate(nome=nome, email=email, senha=senha, perfil=models.PerfilUsuario.admin)
    except ValidationError as erro:
        mensagens = "; ".join(e["msg"].removeprefix("Value error, ") for e in erro.errors())
        sys.exit(f"Dados inválidos: {mensagens}")
    finally:
        del senha

    with SessionLocal() as db:
        if db.scalar(select(models.Usuario.id).where(func.lower(models.Usuario.email) == dados.email)):
            sys.exit("Já existe um usuário com este e-mail. Nada foi criado.")
        usuario = models.Usuario(
            nome=dados.nome,
            email=dados.email,
            senha_hash=hash_senha(dados.senha),
            perfil=models.PerfilUsuario.admin,
            ativo=True,
        )
        db.add(usuario)
        db.commit()
        print(f"Administrador criado (id {usuario.id}).")


if __name__ == "__main__":
    main()
