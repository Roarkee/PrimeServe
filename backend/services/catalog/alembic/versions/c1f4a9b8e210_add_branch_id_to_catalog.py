"""add_branch_id_to_catalog

Revision ID: c1f4a9b8e210
Revises: 57914da446ad
Create Date: 2026-11-14 16:20:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c1f4a9b8e210'
down_revision: Union[str, Sequence[str], None] = '57914da446ad'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEFAULT_BRANCH_ID = '04dd3033-11be-40fa-b1c9-754fb17c97b0'

def upgrade() -> None:
    # 1. Categories
    op.add_column(
        'categories',
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        schema='prime_catalog'
    )
    op.execute(
        f"UPDATE prime_catalog.categories SET branch_id = '{DEFAULT_BRANCH_ID}' WHERE branch_id IS NULL"
    )
    op.alter_column(
        'categories',
        'branch_id',
        nullable=False,
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_categories_branch_id',
        'categories',
        ['branch_id'],
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_categories_restaurant_id',
        'categories',
        ['restaurant_id'],
        schema='prime_catalog'
    )

    # 2. Menu Items
    op.add_column(
        'menu_items',
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        schema='prime_catalog'
    )
    op.execute(
        f"UPDATE prime_catalog.menu_items SET branch_id = '{DEFAULT_BRANCH_ID}' WHERE branch_id IS NULL"
    )
    op.alter_column(
        'menu_items',
        'branch_id',
        nullable=False,
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_menu_items_branch_id',
        'menu_items',
        ['branch_id'],
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_menu_items_restaurant_id',
        'menu_items',
        ['restaurant_id'],
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_menu_items_category_id',
        'menu_items',
        ['category_id'],
        schema='prime_catalog'
    )

    # 3. Option Groups
    op.add_column(
        'option_groups',
        sa.Column('branch_id', sa.Uuid(), nullable=True),
        schema='prime_catalog'
    )
    op.execute(
        f"UPDATE prime_catalog.option_groups SET branch_id = '{DEFAULT_BRANCH_ID}' WHERE branch_id IS NULL"
    )
    op.alter_column(
        'option_groups',
        'branch_id',
        nullable=False,
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_option_groups_branch_id',
        'option_groups',
        ['branch_id'],
        schema='prime_catalog'
    )
    op.create_index(
        'ix_prime_catalog_option_groups_restaurant_id',
        'option_groups',
        ['restaurant_id'],
        schema='prime_catalog'
    )

    # 4. Options index
    op.create_index(
        'ix_prime_catalog_options_option_group_id',
        'options',
        ['option_group_id'],
        schema='prime_catalog'
    )


def downgrade() -> None:
    op.drop_index('ix_prime_catalog_options_option_group_id', table_name='options', schema='prime_catalog')

    op.drop_index('ix_prime_catalog_option_groups_restaurant_id', table_name='option_groups', schema='prime_catalog')
    op.drop_index('ix_prime_catalog_option_groups_branch_id', table_name='option_groups', schema='prime_catalog')
    op.drop_column('option_groups', 'branch_id', schema='prime_catalog')

    op.drop_index('ix_prime_catalog_menu_items_category_id', table_name='menu_items', schema='prime_catalog')
    op.drop_index('ix_prime_catalog_menu_items_restaurant_id', table_name='menu_items', schema='prime_catalog')
    op.drop_index('ix_prime_catalog_menu_items_branch_id', table_name='menu_items', schema='prime_catalog')
    op.drop_column('menu_items', 'branch_id', schema='prime_catalog')

    op.drop_index('ix_prime_catalog_categories_restaurant_id', table_name='categories', schema='prime_catalog')
    op.drop_index('ix_prime_catalog_categories_branch_id', table_name='categories', schema='prime_catalog')
    op.drop_column('categories', 'branch_id', schema='prime_catalog')
