"""adiciona cortesia ao enum desfecho

Revision ID: b7c4e2a91d03
Revises: 298677cadf42
Create Date: 2026-11-07 10:30:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b7c4e2a91d03'
down_revision: Union[str, Sequence[str], None] = '298677cadf42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum nativo do Postgres: o autogenerate não detecta valores novos, então a
# migração é manual. "cortesia" entra antes de "outro" (ordem das opções na tela).


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE desfecho ADD VALUE IF NOT EXISTS 'cortesia' BEFORE 'outro'")


def downgrade() -> None:
    """Downgrade schema."""
    # O Postgres não remove valores de enum: recria o tipo sem 'cortesia'.
    # Falha de propósito se algum laudo ainda usar o valor.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM laudos WHERE desfecho = 'cortesia') THEN
                RAISE EXCEPTION 'Existem laudos com desfecho cortesia; altere-os antes do downgrade.';
            END IF;
        END $$;
        """
    )
    op.execute("ALTER TYPE desfecho RENAME TO desfecho_old")
    op.execute(
        "CREATE TYPE desfecho AS ENUM "
        "('devolucao', 'reembolso', 'conserto_interno', 'encaminhado_fabricante', 'outro')"
    )
    op.execute(
        "ALTER TABLE laudos ALTER COLUMN desfecho TYPE desfecho USING desfecho::text::desfecho"
    )
    op.execute("DROP TYPE desfecho_old")
