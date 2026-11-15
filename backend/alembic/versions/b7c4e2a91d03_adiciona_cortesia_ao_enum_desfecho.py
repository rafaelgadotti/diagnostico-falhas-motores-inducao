from typing import Sequence, Union

from alembic import op

revision: str = 'b7c4e2a91d03'
down_revision: Union[str, Sequence[str], None] = '298677cadf42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TYPE desfecho ADD VALUE IF NOT EXISTS 'cortesia' BEFORE 'outro'")


def downgrade() -> None:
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
