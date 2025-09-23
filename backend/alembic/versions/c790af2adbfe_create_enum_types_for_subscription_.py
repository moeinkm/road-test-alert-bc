"""Create enum types for subscription models

Revision ID: c790af2adbfe
Revises: 15b489211645
Create Date: 2025-09-10 18:59:18.043312

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c790af2adbfe'
down_revision: Union[str, None] = '15b489211645'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE subscriptionstatus AS ENUM ('INCOMPLETE', 'INCOMPLETE_EXPIRED', 'TRIALING', 'ACTIVE', 'PAST_DUE', 'UNPAID', 'CANCELED', 'PAUSED')")
    op.execute("CREATE TYPE paymentstatus AS ENUM ('SUCCEEDED', 'FAILED', 'PENDING', 'CANCELED', 'REQUIRES_PAYMENT_METHOD', 'REQUIRES_ACTION', 'PROCESSING', 'REQUIRES_CONFIRMATION')")
    op.execute("CREATE TYPE webhookeventtype AS ENUM ('CUSTOMER_SUBSCRIPTION_CREATED', 'CUSTOMER_SUBSCRIPTION_UPDATED', 'CUSTOMER_SUBSCRIPTION_DELETED', 'INVOICE_PAYMENT_SUCCEEDED', 'INVOICE_PAYMENT_FAILED', 'PAYMENT_INTENT_SUCCEEDED', 'PAYMENT_INTENT_PAYMENT_FAILED', 'CUSTOMER_CREATED', 'CUSTOMER_UPDATED', 'CUSTOMER_DELETED')")


def downgrade() -> None:
    # Drop enum types
    op.execute("DROP TYPE IF EXISTS subscriptionstatus CASCADE")
    op.execute("DROP TYPE IF EXISTS paymentstatus CASCADE")
    op.execute("DROP TYPE IF EXISTS webhookeventtype CASCADE")
