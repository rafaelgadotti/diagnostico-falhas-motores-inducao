"""Seed de desenvolvimento: tipos de falha e evidencias de teste.

Idempotente: cada tabela so recebe dados se estiver vazia.
Uso: python seed_dev.py (com o venv ativado, dentro de backend/)
"""

from sqlalchemy import func, select

import models
from database import SessionLocal

TIPOS_FALHA = [
    (
        "Bobinagem",
        models.CategoriaFalha.eletrica,
        "Dano na bobinagem do estator, geralmente por curto-circuito ou sobrecarga elétrica.",
    ),
    (
        "Estator",
        models.CategoriaFalha.eletrica,
        "Dano estrutural no núcleo do estator, não relacionado à bobinagem.",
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
    return db.scalar(select(func.count()).select_from(modelo)) == 0


def main():
    db = SessionLocal()
    inseridos_tipos = 0
    inseridas_evidencias = 0
    try:
        if tabela_vazia(db, models.TipoFalha):
            for nome, categoria, descricao in TIPOS_FALHA:
                db.add(models.TipoFalha(nome=nome, categoria=categoria, descricao=descricao))
            inseridos_tipos = len(TIPOS_FALHA)

        if tabela_vazia(db, models.Evidencia):
            for ocorrencia_id, caminho in EVIDENCIAS:
                db.add(
                    models.Evidencia(
                        ocorrencia_id=ocorrencia_id,
                        tipo=models.TipoEvidencia.foto,
                        caminho_arquivo=caminho,
                    )
                )
            inseridas_evidencias = len(EVIDENCIAS)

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
