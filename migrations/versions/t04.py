from pathlib import Path

from alembic import op

revision = "t04"
down_revision = None


def upgrade() -> None:
    sql = Path(__file__).parents[2] / "infrastructure/intake.sql"
    op.get_bind().exec_driver_sql(sql.read_text())


def downgrade() -> None:
    raise RuntimeError(
        "Restore the pre-migration backup instead of deleting intake records"
    )
