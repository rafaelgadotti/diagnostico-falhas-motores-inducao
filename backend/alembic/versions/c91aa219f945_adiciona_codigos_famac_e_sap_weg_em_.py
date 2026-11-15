from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = 'c91aa219f945'
down_revision: Union[str, Sequence[str], None] = '1a8caaf5c222'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('motores', sa.Column('codigo_interno_famac', sa.String(length=80), nullable=True))
    op.add_column('motores', sa.Column('codigo_sap_weg', sa.String(length=80), nullable=True))
    op.create_unique_constraint('motores_codigo_sap_weg_key', 'motores', ['codigo_sap_weg'])
    op.create_unique_constraint('motores_codigo_interno_famac_key', 'motores', ['codigo_interno_famac'])


def downgrade() -> None:
    op.drop_constraint('motores_codigo_interno_famac_key', 'motores', type_='unique')
    op.drop_constraint('motores_codigo_sap_weg_key', 'motores', type_='unique')
    op.drop_column('motores', 'codigo_sap_weg')
    op.drop_column('motores', 'codigo_interno_famac')
