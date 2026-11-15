from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = '92be853f3d71'
down_revision: Union[str, Sequence[str], None] = '9f053b36d81d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('ocorrencias', sa.Column('atualizada_em', sa.DateTime(), nullable=True))
    op.execute("UPDATE ocorrencias SET atualizada_em = data_abertura")
    op.alter_column('ocorrencias', 'atualizada_em', existing_type=sa.DateTime(), nullable=False)


def downgrade() -> None:
    op.drop_column('ocorrencias', 'atualizada_em')
