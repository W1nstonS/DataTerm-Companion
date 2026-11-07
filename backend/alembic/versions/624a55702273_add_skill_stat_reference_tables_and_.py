"""add skill/stat reference tables and seed 2

Revision ID: 624a55702273
Revises: 54fa773d5065
Create Date: 2026-11-05 21:53:21.094145

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '624a55702273'
down_revision: Union[str, Sequence[str], None] = '54fa773d5065'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
