"""add_restaurants_branches_devices

Revision ID: ff5bcea929c7
Revises: 34ee4810f81a
Create Date: 2026-11-07 10:25:44.793683

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'ff5bcea929c7'
down_revision: Union[str, Sequence[str], None] = '34ee4810f81a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()

    # Pre-create enum types safely if they do not exist
    restaurant_status_enum = postgresql.ENUM('ACTIVE', 'SUSPENDED', 'INACTIVE', name='restaurantstatus', create_type=False)
    branch_status_enum = postgresql.ENUM('ACTIVE', 'INACTIVE', name='branchstatus', create_type=False)
    device_type_enum = postgresql.ENUM('POS', 'KDS', 'CASHIER', 'MANAGER', 'OTHER', name='devicetype', create_type=False)
    device_status_enum = postgresql.ENUM('ACTIVE', 'INACTIVE', 'REVOKED', name='devicestatus', create_type=False)

    postgresql.ENUM('ACTIVE', 'SUSPENDED', 'INACTIVE', name='restaurantstatus').create(bind, checkfirst=True)
    postgresql.ENUM('ACTIVE', 'INACTIVE', name='branchstatus').create(bind, checkfirst=True)
    postgresql.ENUM('POS', 'KDS', 'CASHIER', 'MANAGER', 'OTHER', name='devicetype').create(bind, checkfirst=True)
    postgresql.ENUM('ACTIVE', 'INACTIVE', 'REVOKED', name='devicestatus').create(bind, checkfirst=True)

    op.create_table(
        'restaurants',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.Column('business_email', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('business_phone', sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column('business_address', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column('logo_url', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column('status', restaurant_status_enum, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        schema='prime_auth',
    )
    op.create_index(op.f('ix_prime_auth_restaurants_code'), 'restaurants', ['code'], unique=True, schema='prime_auth')

    # Seed default restaurant if existing employees reference it
    op.execute("""
        INSERT INTO prime_auth.restaurants (id, name, code, business_email, status, created_at, updated_at)
        VALUES ('550e8400-e29b-41d4-a716-446655440000', 'PrimeServe Flagship', 'PRIMESERVE_FLAGSHIP', 'admin@primeserve.local', 'ACTIVE', NOW(), NOW())
        ON CONFLICT (id) DO NOTHING;
    """)

    op.create_table(
        'branches',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('restaurant_id', sa.Uuid(), nullable=False),
        sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('code', sqlmodel.sql.sqltypes.AutoString(length=50), nullable=False),
        sa.Column('address', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=True),
        sa.Column('phone', sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column('status', branch_status_enum, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['restaurant_id'], ['prime_auth.restaurants.id'], name='fk_prime_auth_branches_restaurant_id'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('restaurant_id', 'code', name='uq_prime_auth_branches_restaurant_code'),
        schema='prime_auth',
    )
    op.create_index(op.f('ix_prime_auth_branches_restaurant_id'), 'branches', ['restaurant_id'], unique=False, schema='prime_auth')

    op.create_table(
        'devices',
        sa.Column('id', sa.Uuid(), nullable=False),
        sa.Column('restaurant_id', sa.Uuid(), nullable=False),
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        sa.Column('name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('device_type', device_type_enum, nullable=False),
        sa.Column('device_identifier', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column('api_key_hash', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
        sa.Column('status', device_status_enum, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('registered_by', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['branch_id'], ['prime_auth.branches.id'], name='fk_prime_auth_devices_branch_id'),
        sa.ForeignKeyConstraint(['registered_by'], ['prime_auth.employees.id'], name='fk_prime_auth_devices_registered_by'),
        sa.ForeignKeyConstraint(['restaurant_id'], ['prime_auth.restaurants.id'], name='fk_prime_auth_devices_restaurant_id'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('restaurant_id', 'device_identifier', name='uq_prime_auth_devices_restaurant_identifier'),
        schema='prime_auth',
    )
    op.create_index(op.f('ix_prime_auth_devices_branch_id'), 'devices', ['branch_id'], unique=False, schema='prime_auth')
    op.create_index(op.f('ix_prime_auth_devices_device_identifier'), 'devices', ['device_identifier'], unique=False, schema='prime_auth')
    op.create_index(op.f('ix_prime_auth_devices_restaurant_id'), 'devices', ['restaurant_id'], unique=False, schema='prime_auth')

    op.create_foreign_key(
        'fk_prime_auth_employee_branches_branch_id',
        'employee_branches',
        'branches',
        ['branch_id'],
        ['id'],
        source_schema='prime_auth',
        referent_schema='prime_auth',
    )
    op.add_column('employee_invitations', sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True), schema='prime_auth')
    op.create_foreign_key(
        'fk_prime_auth_employees_restaurant_id',
        'employees',
        'restaurants',
        ['restaurant_id'],
        ['id'],
        source_schema='prime_auth',
        referent_schema='prime_auth',
    )


def downgrade() -> None:
    """Downgrade schema."""
    bind = op.get_bind()

    op.drop_constraint('fk_prime_auth_employees_restaurant_id', 'employees', schema='prime_auth', type_='foreignkey')
    op.drop_column('employee_invitations', 'revoked_at', schema='prime_auth')
    op.drop_constraint('fk_prime_auth_employee_branches_branch_id', 'employee_branches', schema='prime_auth', type_='foreignkey')
    op.drop_index(op.f('ix_prime_auth_devices_restaurant_id'), table_name='devices', schema='prime_auth')
    op.drop_index(op.f('ix_prime_auth_devices_device_identifier'), table_name='devices', schema='prime_auth')
    op.drop_index(op.f('ix_prime_auth_devices_branch_id'), table_name='devices', schema='prime_auth')
    op.drop_table('devices', schema='prime_auth')
    op.drop_index(op.f('ix_prime_auth_branches_restaurant_id'), table_name='branches', schema='prime_auth')
    op.drop_table('branches', schema='prime_auth')
    op.drop_index(op.f('ix_prime_auth_restaurants_code'), table_name='restaurants', schema='prime_auth')
    op.drop_table('restaurants', schema='prime_auth')

    # Drop enums safely
    postgresql.ENUM('ACTIVE', 'INACTIVE', 'REVOKED', name='devicestatus').drop(bind, checkfirst=True)
    postgresql.ENUM('POS', 'KDS', 'CASHIER', 'MANAGER', 'OTHER', name='devicetype').drop(bind, checkfirst=True)
    postgresql.ENUM('ACTIVE', 'INACTIVE', name='branchstatus').drop(bind, checkfirst=True)
    postgresql.ENUM('ACTIVE', 'SUSPENDED', 'INACTIVE', name='restaurantstatus').drop(bind, checkfirst=True)
