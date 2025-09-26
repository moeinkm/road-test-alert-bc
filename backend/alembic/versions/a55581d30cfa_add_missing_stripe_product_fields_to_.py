"""Add missing Stripe product fields to packages and payments

Revision ID: a55581d30cfa
Revises: 9cd5c4370255
Create Date: 2025-09-22 18:54:35.720220

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a55581d30cfa'
down_revision: Union[str, None] = '9cd5c4370255'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add missing fields to packages table
    op.add_column('packages', sa.Column('stripe_product_id', sa.String(length=255), nullable=True))
    op.add_column('packages', sa.Column('tax_inclusive', sa.Boolean(), nullable=True))
    op.add_column('packages', sa.Column('tax_behavior', sa.String(length=20), nullable=True))
    op.add_column('packages', sa.Column('last_synced_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('packages', sa.Column('sync_status', sa.String(length=20), nullable=True))
    
    # Add missing fields to payments table
    op.add_column('payments', sa.Column('base_amount', sa.Numeric(10, 2), nullable=True))
    op.add_column('payments', sa.Column('tax_amount', sa.Numeric(10, 2), nullable=True))
    
    # Add indexes for packages
    op.create_index(op.f('ix_packages_stripe_product_id'), 'packages', ['stripe_product_id'], unique=True)


def downgrade() -> None:
    # Remove indexes
    op.drop_index(op.f('ix_packages_stripe_product_id'), table_name='packages')
    
    # Remove columns from packages table
    op.drop_column('packages', 'sync_status')
    op.drop_column('packages', 'last_synced_at')
    op.drop_column('packages', 'tax_behavior')
    op.drop_column('packages', 'tax_inclusive')
    op.drop_column('packages', 'stripe_product_id')
    
    # Remove columns from payments table
    op.drop_column('payments', 'tax_amount')
    op.drop_column('payments', 'base_amount')
