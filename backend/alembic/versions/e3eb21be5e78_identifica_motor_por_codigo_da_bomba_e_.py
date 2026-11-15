from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = 'e3eb21be5e78'
down_revision: Union[str, Sequence[str], None] = '44b731f41505'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('motores', sa.Column('codigo_produto_famac', sa.String(length=9), nullable=True))
    op.add_column('motores', sa.Column('numero_op', sa.String(length=20), nullable=True))
    op.alter_column('motores', 'numero_serie',
               existing_type=sa.VARCHAR(length=80),
               nullable=True)
    op.alter_column('motores', 'modelo',
               existing_type=sa.VARCHAR(length=120),
               nullable=True)
    op.alter_column('motores', 'fabricante',
               existing_type=sa.VARCHAR(length=120),
               nullable=True)
    op.alter_column('motores', 'potencia_cv',
               existing_type=sa.DOUBLE_PRECISION(precision=53),
               nullable=True)
    op.create_unique_constraint('uq_motores_codigo_produto_numero_op', 'motores', ['codigo_produto_famac', 'numero_op'])


def downgrade() -> None:
    op.drop_constraint('uq_motores_codigo_produto_numero_op', 'motores', type_='unique')
    op.alter_column('motores', 'potencia_cv',
               existing_type=sa.DOUBLE_PRECISION(precision=53),
               nullable=False)
    op.alter_column('motores', 'fabricante',
               existing_type=sa.VARCHAR(length=120),
               nullable=False)
    op.alter_column('motores', 'modelo',
               existing_type=sa.VARCHAR(length=120),
               nullable=False)
    op.alter_column('motores', 'numero_serie',
               existing_type=sa.VARCHAR(length=80),
               nullable=False)
    op.drop_column('motores', 'numero_op')
    op.drop_column('motores', 'codigo_produto_famac')
