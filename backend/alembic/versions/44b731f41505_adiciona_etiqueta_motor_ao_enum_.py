from typing import Sequence, Union

from alembic import op

revision: str = '44b731f41505'
down_revision: Union[str, Sequence[str], None] = 'c91aa219f945'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE tipoevidencia ADD VALUE IF NOT EXISTS 'etiqueta_motor'")


def downgrade() -> None:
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
