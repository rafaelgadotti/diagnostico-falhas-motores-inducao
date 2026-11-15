from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = '9f053b36d81d'
down_revision: Union[str, Sequence[str], None] = 'e3eb21be5e78'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('ocorrencias', sa.Column('numero_rat', sa.String(length=10), nullable=True))
    op.create_index('ix_ocorrencias_numero_rat', 'ocorrencias', ['numero_rat'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_ocorrencias_numero_rat', table_name='ocorrencias')
    op.drop_column('ocorrencias', 'numero_rat')
