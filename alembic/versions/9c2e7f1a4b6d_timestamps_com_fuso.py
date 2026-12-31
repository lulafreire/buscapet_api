"""timestamps com fuso (timestamptz no PostgreSQL)

Revision ID: 9c2e7f1a4b6d
Revises: 8f84133f15c5
Create Date: 2026-12-31 12:00:00.000000

No PostgreSQL, as colunas `created_at` passam de `timestamp` (sem fuso) para
`timestamptz`: os valores UTC gerados por `utc_now()` ficam armazenados de
forma inequívoca, independentemente do fuso da sessão/servidor. Os valores
existentes são interpretados como UTC.

No SQLite (dev/testes) a migração é um no-op: o armazenamento textual não
muda e o SQLite não implementa alteração de tipo via ALTER TABLE.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '9c2e7f1a4b6d'
down_revision: Union[str, Sequence[str], None] = '8f84133f15c5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = [
    'users',
    'pets',
    'interactions',
    'notifications',
    'articles',
    'moments',
    'moment_likes',
]


def upgrade() -> None:
    """Upgrade schema."""
    if op.get_bind().dialect.name != 'postgresql':
        return
    for table in TABLES:
        op.alter_column(
            table,
            'created_at',
            existing_type=sa.DateTime(),
            type_=postgresql.TIMESTAMP(timezone=True),
            existing_nullable=True,
            postgresql_using="created_at AT TIME ZONE 'UTC'",
        )


def downgrade() -> None:
    """Downgrade schema."""
    if op.get_bind().dialect.name != 'postgresql':
        return
    for table in TABLES:
        op.alter_column(
            table,
            'created_at',
            existing_type=postgresql.TIMESTAMP(timezone=True),
            type_=sa.DateTime(),
            existing_nullable=True,
            postgresql_using="created_at AT TIME ZONE 'UTC'",
        )
