"""Store the optional organization on consultation requests."""
from alembic import op
import sqlalchemy as sa

revision = 'b0215b1e1ee2'
down_revision = '3a86b4a0a10a'
branch_labels = None
depends_on = None


def upgrade():
    columns = sa.inspect(op.get_bind()).get_columns('message')
    if not any(column['name'] == 'organization' for column in columns):
        op.add_column('message', sa.Column('organization', sa.String(200), nullable=True))


def downgrade():
    with op.batch_alter_table('message') as batch:
        batch.drop_column('organization')
