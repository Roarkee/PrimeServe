"""add_indexes_for_tenant_and_foreign_keys

Revision ID: 34ee4810f81a
Revises: ad6dd933acd2
Create Date: 2026-11-07 09:43:58.734968

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '34ee4810f81a'
down_revision: Union[str, Sequence[str], None] = 'ad6dd933acd2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_index(
        op.f('ix_prime_auth_employee_invitations_employee_id'),
        'employee_invitations',
        ['employee_id'],
        unique=False,
        schema='prime_auth',
    )
    op.drop_constraint(op.f('employees_email_key'), 'employees', schema='prime_auth', type_='unique')
    op.create_index(
        op.f('ix_prime_auth_employees_email'),
        'employees',
        ['email'],
        unique=True,
        schema='prime_auth',
    )
    op.create_index(
        op.f('ix_prime_auth_employees_restaurant_id'),
        'employees',
        ['restaurant_id'],
        unique=False,
        schema='prime_auth',
    )
    op.create_index(
        op.f('ix_prime_auth_password_resets_employee_id'),
        'password_resets',
        ['employee_id'],
        unique=False,
        schema='prime_auth',
    )
    op.create_unique_constraint(
        'uq_prime_auth_roles_name',
        'roles',
        ['name'],
        schema='prime_auth',
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        'uq_prime_auth_roles_name',
        'roles',
        schema='prime_auth',
        type_='unique',
    )
    op.drop_index(
        op.f('ix_prime_auth_password_resets_employee_id'),
        table_name='password_resets',
        schema='prime_auth',
    )
    op.drop_index(
        op.f('ix_prime_auth_employees_restaurant_id'),
        table_name='employees',
        schema='prime_auth',
    )
    op.drop_index(
        op.f('ix_prime_auth_employees_email'),
        table_name='employees',
        schema='prime_auth',
    )
    op.create_unique_constraint(
        op.f('employees_email_key'),
        'employees',
        ['email'],
        schema='prime_auth',
    )
    op.drop_index(
        op.f('ix_prime_auth_employee_invitations_employee_id'),
        table_name='employee_invitations',
        schema='prime_auth',
    )
