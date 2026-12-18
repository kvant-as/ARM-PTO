"""Store filenames and MIME types alongside document content."""
from alembic import op
import sqlalchemy as sa

revision = "0fbc396d925a"
down_revision = "57a79d526a6e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("documents", sa.Column("filename", sa.String(255), nullable=True))
    op.add_column("documents", sa.Column("mime_type", sa.String(255), nullable=True))


def downgrade():
    op.drop_column("documents", "mime_type")
    op.drop_column("documents", "filename")
