"""adiciona atualizada_em em ocorrencias

Revision ID: 92be853f3d71
Revises: 9f053b36d81d
Create Date: 2026-10-20 21:21:07.207823

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '92be853f3d71'
down_revision: Union[str, Sequence[str], None] = '9f053b36d81d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # nullable -> preenche com data_abertura -> NOT NULL
    op.add_column('ocorrencias', sa.Column('atualizada_em', sa.DateTime(), nullable=True))
    op.execute("UPDATE ocorrencias SET atualizada_em = data_abertura")
    op.alter_column('ocorrencias', 'atualizada_em', existing_type=sa.DateTime(), nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('ocorrencias', 'atualizada_em')
