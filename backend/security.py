from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

import models
from config import settings
from database import get_db

# auto_error=False: sem o header, o HTTPBearer responderia 403; a checagem
# fica em get_usuario_atual para padronizar 401.
bearer_scheme = HTTPBearer(auto_error=False)


def hash_senha(senha: str) -> str:
    """Gera o hash bcrypt da senha (a senha em si nunca é guardada)."""
    return bcrypt.hashpw(senha.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_senha(senha_plana: str, senha_hash: str) -> bool:
    """Confere uma senha com o hash guardado."""
    return bcrypt.checkpw(senha_plana.encode("utf-8"), senha_hash.encode("utf-8"))


def criar_access_token(dados: dict) -> str:
    """Gera o token JWT com validade de settings.access_token_expire_minutes."""
    expira_em = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_expire_minutes
    )
    payload = {**dados, "exp": expira_em}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def get_usuario_atual(
    credenciais: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> models.Usuario:
    """Dependência das rotas: lê o token, confere a validade e devolve o usuário ativo (401 se não)."""
    if credenciais is None:
        raise HTTPException(
            status_code=401,
            detail="Não autenticado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    erro_credenciais = HTTPException(
        status_code=401,
        detail="Token inválido ou expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = jwt.decode(
            credenciais.credentials,
            settings.secret_key,
            algorithms=[settings.algorithm],
        )
        usuario_id = int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise erro_credenciais

    usuario = db.get(models.Usuario, usuario_id)
    if usuario is None:
        raise erro_credenciais
    if not usuario.ativo:
        raise HTTPException(
            status_code=401,
            detail="Usuário inativo",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return usuario


def exigir_perfil(
    *perfis: models.PerfilUsuario, detalhe: str | None = None
) -> Callable[..., models.Usuario]:
    """Dependency que exige um dos perfis informados (403 caso contrário)."""
    mensagem = detalhe or (
        "Ação permitida apenas para os perfis: "
        + ", ".join(p.value for p in perfis)
    )

    def dependencia(
        usuario: models.Usuario = Depends(get_usuario_atual),
    ) -> models.Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(status_code=403, detail=mensagem)
        return usuario

    return dependencia


exigir_admin = exigir_perfil(
    models.PerfilUsuario.admin,
    detalhe="Apenas administradores podem realizar esta ação",
)
