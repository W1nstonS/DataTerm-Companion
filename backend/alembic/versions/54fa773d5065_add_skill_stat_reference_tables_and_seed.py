"""add skill/stat reference tables and seed

Revision ID: 54fa773d5065
Revises: c0d224946135
Create Date: 2026-11-05 21:44:47.271168

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '54fa773d5065'
down_revision: Union[str, Sequence[str], None] = 'c0d224946135'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
