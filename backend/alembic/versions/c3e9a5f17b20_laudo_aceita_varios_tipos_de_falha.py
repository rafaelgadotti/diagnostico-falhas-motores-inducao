"""laudo aceita vários tipos de falha (tabela laudo_tipos_adicionais)

Revision ID: c3e9a5f17b20
Revises: b7c4e2a91d03
Create Date: 2026-11-08 12:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = 'c3e9a5f17b20'
down_revision: Union[str, Sequence[str], None] = 'b7c4e2a91d03'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# O tipo principal continua em laudos.tipo_falha_confirmado_id; esta tabela guarda só os
# tipos ADICIONAIS. Nenhum laudo existente é alterado (eles simplesmente não têm adicionais).


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "laudo_tipos_adicionais",
        sa.Column("laudo_id", sa.Integer(), nullable=False),
        sa.Column("tipo_falha_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["laudo_id"], ["laudos.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tipo_falha_id"], ["tipos_falha.id"]),
        sa.PrimaryKeyConstraint("laudo_id", "tipo_falha_id"),
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Falha de propósito se algum laudo já tiver tipo adicional (não apaga dado em silêncio).
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM laudo_tipos_adicionais) THEN
                RAISE EXCEPTION 'Existem laudos com tipos de falha adicionais; remova-os antes do downgrade.';
            END IF;
        END $$;
        """
    )
    op.drop_table("laudo_tipos_adicionais")
