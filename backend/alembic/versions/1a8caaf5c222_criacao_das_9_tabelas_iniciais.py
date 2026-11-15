from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = '1a8caaf5c222'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('motores',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('numero_serie', sa.String(length=80), nullable=False),
    sa.Column('modelo', sa.String(length=120), nullable=False),
    sa.Column('fabricante', sa.String(length=120), nullable=False),
    sa.Column('potencia_cv', sa.Float(), nullable=False),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('numero_serie')
    )
    op.create_table('tipos_falha',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nome', sa.String(length=100), nullable=False),
    sa.Column('categoria', sa.Enum('eletrica', 'mecanica', name='categoriafalha'), nullable=False),
    sa.Column('descricao', sa.Text(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('usuarios',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nome', sa.String(length=120), nullable=False),
    sa.Column('email', sa.String(length=120), nullable=False),
    sa.Column('senha_hash', sa.String(length=255), nullable=False),
    sa.Column('perfil', sa.Enum('tecnico', 'analista', 'admin', name='perfilusuario'), nullable=False),
    sa.Column('ativo', sa.Boolean(), nullable=False),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('email')
    )
    op.create_table('ocorrencias',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('motor_id', sa.Integer(), nullable=False),
    sa.Column('tecnico_id', sa.Integer(), nullable=False),
    sa.Column('cliente_nome', sa.String(length=150), nullable=False),
    sa.Column('status', sa.Enum('aberta', 'em_analise', 'aguardando_info', 'concluida', name='statusocorrencia'), nullable=False),
    sa.Column('relato_tecnico', sa.Text(), nullable=False),
    sa.Column('data_abertura', sa.DateTime(), nullable=False),
    sa.Column('data_conclusao', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['motor_id'], ['motores.id'], ),
    sa.ForeignKeyConstraint(['tecnico_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('evidencias',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ocorrencia_id', sa.Integer(), nullable=False),
    sa.Column('tipo', sa.Enum('foto', 'video', 'audio', 'documento', name='tipoevidencia'), nullable=False),
    sa.Column('caminho_arquivo', sa.String(length=255), nullable=False),
    sa.Column('enviado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['ocorrencia_id'], ['ocorrencias.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('laudos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ocorrencia_id', sa.Integer(), nullable=False),
    sa.Column('analista_id', sa.Integer(), nullable=False),
    sa.Column('tipo_falha_confirmado_id', sa.Integer(), nullable=False),
    sa.Column('garantia_procedente', sa.Boolean(), nullable=False),
    sa.Column('desfecho', sa.Enum('devolucao', 'reembolso', 'conserto_interno', 'encaminhado_fabricante', 'outro', name='desfecho'), nullable=False),
    sa.Column('detalhes_desfecho', sa.Text(), nullable=True),
    sa.Column('numero_laudo', sa.String(length=30), nullable=False),
    sa.Column('data_emissao', sa.DateTime(), nullable=False),
    sa.Column('arquivo_pdf', sa.String(length=255), nullable=True),
    sa.ForeignKeyConstraint(['analista_id'], ['usuarios.id'], ),
    sa.ForeignKeyConstraint(['ocorrencia_id'], ['ocorrencias.id'], ),
    sa.ForeignKeyConstraint(['tipo_falha_confirmado_id'], ['tipos_falha.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('numero_laudo')
    )
    op.create_table('logs_auditoria',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ocorrencia_id', sa.Integer(), nullable=False),
    sa.Column('usuario_id', sa.Integer(), nullable=False),
    sa.Column('acao', sa.String(length=100), nullable=False),
    sa.Column('detalhes', sa.Text(), nullable=True),
    sa.Column('criado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['ocorrencia_id'], ['ocorrencias.id'], ),
    sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('pre_diagnosticos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('ocorrencia_id', sa.Integer(), nullable=False),
    sa.Column('tipo_falha_id', sa.Integer(), nullable=False),
    sa.Column('confianca', sa.Float(), nullable=False),
    sa.Column('modelo_versao', sa.String(length=50), nullable=False),
    sa.Column('gerado_em', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['ocorrencia_id'], ['ocorrencias.id'], ),
    sa.ForeignKeyConstraint(['tipo_falha_id'], ['tipos_falha.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('casos_historicos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('laudo_id', sa.Integer(), nullable=False),
    sa.Column('tipo_falha_id', sa.Integer(), nullable=False),
    sa.Column('usado_para_treino', sa.Boolean(), nullable=False),
    sa.ForeignKeyConstraint(['laudo_id'], ['laudos.id'], ),
    sa.ForeignKeyConstraint(['tipo_falha_id'], ['tipos_falha.id'], ),
    sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('casos_historicos')
    op.drop_table('pre_diagnosticos')
    op.drop_table('logs_auditoria')
    op.drop_table('laudos')
    op.drop_table('evidencias')
    op.drop_table('ocorrencias')
    op.drop_table('usuarios')
    op.drop_table('tipos_falha')
    op.drop_table('motores')
