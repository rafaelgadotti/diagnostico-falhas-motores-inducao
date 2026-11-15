from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = '298677cadf42'
down_revision: Union[str, Sequence[str], None] = '92be853f3d71'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint('logs_auditoria_ocorrencia_id_fkey', 'logs_auditoria', type_='foreignkey')
    op.alter_column('logs_auditoria', 'ocorrencia_id', existing_type=sa.Integer(), nullable=True)
    op.create_foreign_key(
        'fk_logs_auditoria_ocorrencia_id_ocorrencias',
        'logs_auditoria', 'ocorrencias', ['ocorrencia_id'], ['id'], ondelete='SET NULL',
    )


def downgrade() -> None:
    op.execute("DELETE FROM logs_auditoria WHERE ocorrencia_id IS NULL")
    op.drop_constraint('fk_logs_auditoria_ocorrencia_id_ocorrencias', 'logs_auditoria', type_='foreignkey')
    op.alter_column('logs_auditoria', 'ocorrencia_id', existing_type=sa.Integer(), nullable=False)
    op.create_foreign_key(
        'logs_auditoria_ocorrencia_id_fkey', 'logs_auditoria', 'ocorrencias', ['ocorrencia_id'], ['id']
    )
