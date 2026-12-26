"""Agent-owned prediction explanations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.mysql import DATETIME

revision = "0001_analyses"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "race_analyses",
        sa.Column("analysis_id", sa.String(64), primary_key=True),
        sa.Column("prediction_id", sa.String(64), nullable=False),
        sa.Column("version_key", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("payload", sa.JSON()),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(64)),
        sa.Column("lease_until_utc", sa.DateTime().with_variant(DATETIME(fsp=6), "mysql")),
        sa.Column("worker_token", sa.String(64)),
        sa.Column("published_at_utc", sa.DateTime().with_variant(DATETIME(fsp=6), "mysql")),
        sa.Column("updated_at_utc", sa.DateTime().with_variant(DATETIME(fsp=6), "mysql")),
        sa.UniqueConstraint("prediction_id", "version_key", name="uq_race_analyses_pred_ver"),
        mysql_charset="utf8mb4",
        mysql_collate="utf8mb4_bin",
    )
    op.create_index("ix_race_analyses_prediction_id", "race_analyses", ["prediction_id"])


def downgrade():
    op.drop_table("race_analyses")
