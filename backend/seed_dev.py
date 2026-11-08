"""Seed de desenvolvimento: tipos de falha e evidencias de teste.

Idempotente: cada tabela so recebe dados se estiver vazia.
Uso: python seed_dev.py (com o venv ativado, dentro de backend/)
"""

from sqlalchemy import func, select

import models
from database import SessionLocal

TIPOS_FALHA = [
    (
        "Bobinagem/Estator",
        models.CategoriaFalha.eletrica,
        "Dano na bobinagem ou no estator: bobina queimada, curto entre espiras, estator danificado.",
    ),
    (
        "Rotor",
        models.CategoriaFalha.mecanica,
        "Quebra ou dano nas barras do rotor (induzido).",
    ),
    (
        "Rolamento",
        models.CategoriaFalha.mecanica,
        "Falha ou desgaste em rolamentos do motor.",
    ),
    (
        "Carcaça",
        models.CategoriaFalha.mecanica,
        "Dano físico na carcaça do motor.",
    ),
]

EVIDENCIAS = [
    (1, "uploads/dev-placeholder-1.jpg"),
    (2, "uploads/dev-placeholder-2.jpg"),
]


def tabela_vazia(db, modelo) -> bool:
    """True se a tabela não tem nenhuma linha."""
    return db.scalar(select(func.count()).select_from(modelo)) == 0


def semear(db) -> tuple[int, int]:
    """Insere os dados de desenvolvimento na sessão (sem commit). Devolve (tipos, evidências).

    As evidências de exemplo só entram para ocorrências que existem: num banco novo (sem
    ocorrências) elas são puladas, em vez de falhar e desfazer também os tipos de falha.
    """
    inseridos_tipos = 0
    inseridas_evidencias = 0
    if tabela_vazia(db, models.TipoFalha):
        for nome, categoria, descricao in TIPOS_FALHA:
            db.add(models.TipoFalha(nome=nome, categoria=categoria, descricao=descricao))
        inseridos_tipos = len(TIPOS_FALHA)

    if tabela_vazia(db, models.Evidencia):
        for ocorrencia_id, caminho in EVIDENCIAS:
            if db.get(models.Ocorrencia, ocorrencia_id) is None:
                continue
            db.add(
                models.Evidencia(
                    ocorrencia_id=ocorrencia_id,
                    tipo=models.TipoEvidencia.foto,
                    caminho_arquivo=caminho,
                )
            )
            inseridas_evidencias += 1
    db.flush()
    return inseridos_tipos, inseridas_evidencias


def main():
    db = SessionLocal()
    try:
        inseridos_tipos, inseridas_evidencias = semear(db)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

    print(f"tipos_falha: {inseridos_tipos} registro(s) inserido(s)")
    print(f"evidencias: {inseridas_evidencias} registro(s) inserido(s)")


if __name__ == "__main__":
    main()
