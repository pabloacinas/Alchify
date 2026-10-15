"""Restaurant-owned reservation confirmation policy.

Revision ID: f1b4c5d6e7a8
Revises: e0a3b4c5d6f7
"""
from alembic import op
import sqlalchemy as sa

revision = "f1b4c5d6e7a8"
down_revision = "e0a3b4c5d6f7"
branch_labels = depends_on = None


def upgrade():
    # NULL inherits the current service setting until explicitly edited.
    op.add_column("restaurantes", sa.Column("reservations_require_confirmation", sa.Boolean(), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT COUNT(*) FROM restaurantes WHERE reservations_require_confirmation IS NOT NULL")).scalar_one():
        raise RuntimeError("No se puede revertir: hay políticas de confirmación guardadas por restaurantes.")
    op.drop_column("restaurantes", "reservations_require_confirmation")
