"""Add burner models and measurement units

Revision ID: 9006d6816865
Revises: e502ade96d28
Create Date: 2026-12-17 13:03:56.924992

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9006d6816865'
down_revision = 'e502ade96d28'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'burner_models',
        sa.Column('id', sa.Integer(), sa.Identity(start=1, increment=1), primary_key=True),
        sa.Column('brand', sa.String(50), nullable=False),
        sa.Column('power', sa.Numeric(10, 3), nullable=False),
    )
    op.create_table(
        'measurement_units',
        sa.Column('id', sa.Integer(), sa.Identity(start=1, increment=1), primary_key=True),
        sa.Column('name', sa.String(50), nullable=False),
        sa.Column('year', sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        'fk_boiler_units_burner_id', 'boiler_units', 'burner_models', ['burner_id'], ['id'],
    )
    # Validate the existing power unit references after importing the legacy catalog.
    op.create_foreign_key(
        'fk_boiler_units_electrical_power_unit_id', 'boiler_units', 'measurement_units',
        ['electrical_power_unit_id'], ['id'], postgresql_not_valid=True,
    )
    op.create_foreign_key(
        'fk_boiler_units_thermal_power_unit_id', 'boiler_units', 'measurement_units',
        ['thermal_power_unit_id'], ['id'], postgresql_not_valid=True,
    )


def downgrade():
    op.drop_constraint('fk_boiler_units_burner_id', 'boiler_units', type_='foreignkey')
    op.drop_constraint('fk_boiler_units_thermal_power_unit_id', 'boiler_units', type_='foreignkey')
    op.drop_constraint('fk_boiler_units_electrical_power_unit_id', 'boiler_units', type_='foreignkey')
    op.drop_table('measurement_units')
    op.drop_table('burner_models')
