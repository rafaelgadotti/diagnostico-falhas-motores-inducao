"""adiciona etiqueta_motor ao enum tipoevidencia

Revision ID: 44b731f41505
Revises: c91aa219f945
Create Date: 2026-09-27 14:48:22.384126

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = '44b731f41505'
down_revision: Union[str, Sequence[str], None] = 'c91aa219f945'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Enum nativo do Postgres: o autogenerate não detecta valores novos, então a
# migração é manual.


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("ALTER TYPE tipoevidencia ADD VALUE IF NOT EXISTS 'etiqueta_motor'")


def downgrade() -> None:
    """Downgrade schema."""
    # O Postgres não remove valores de enum: recria o tipo sem 'etiqueta_motor'.
    # Falha de propósito se alguma evidência ainda usar o valor.
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM evidencias WHERE tipo = 'etiqueta_motor') THEN
                RAISE EXCEPTION 'Existem evidencias com tipo etiqueta_motor; remova-as ou altere o tipo antes do downgrade.';
            END IF;
        END $$;
        """
    )
    op.execute("ALTER TYPE tipoevidencia RENAME TO tipoevidencia_old")
    op.execute("CREATE TYPE tipoevidencia AS ENUM ('foto', 'video', 'audio', 'documento')")
    op.execute(
        "ALTER TABLE evidencias ALTER COLUMN tipo TYPE tipoevidencia "
        "USING tipo::text::tipoevidencia"
    )
    op.execute("DROP TYPE tipoevidencia_old")
