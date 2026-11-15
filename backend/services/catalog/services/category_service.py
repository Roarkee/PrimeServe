from uuid import UUID
from sqlmodel import Session, select
from ..models import Category
from ..schemas.management_schema import CategoryCreate, CategoryUpdate

class CategoryService:
    @staticmethod
    def create_category(
        session: Session,
        restaurant_id: UUID,
        category_data: CategoryCreate,
        branch_id: UUID | None = None,
    ) -> Category:
        resolved_branch_id = category_data.branch_id or branch_id
        data_dict = category_data.model_dump(exclude={"branch_id"})
        category = Category(
            **data_dict,
            restaurant_id=restaurant_id,
            branch_id=resolved_branch_id,
        )
        session.add(category)
        session.commit()
        session.refresh(category)
        return category

    @staticmethod
    def get_category(
        pk: UUID,
        session: Session,
        restaurant_id: UUID,
        branch_id: UUID | None = None,
    ) -> Category:
        query = select(Category).where(
            Category.id == pk,
            Category.restaurant_id == restaurant_id,
        )
        if branch_id is not None:
            query = query.where(Category.branch_id == branch_id)
        category = session.exec(query).first()
        if category is None:
            raise ValueError("no such category exists")
        return category

    @staticmethod
    def get_categories(
        session: Session,
        restaurant_id: UUID,
        branch_id: UUID | None = None,
    ) -> list[Category]:
        query = select(Category).where(Category.restaurant_id == restaurant_id)
        if branch_id is not None:
            query = query.where(Category.branch_id == branch_id)
        categories = session.exec(query).all()
        return list(categories)

    @staticmethod
    def update_category(
        pk: UUID,
        data: CategoryUpdate,
        session: Session,
        restaurant_id: UUID,
        branch_id: UUID | None = None,
    ) -> Category:
        query = select(Category).where(
            Category.id == pk,
            Category.restaurant_id == restaurant_id,
        )
        if branch_id is not None:
            query = query.where(Category.branch_id == branch_id)
        category = session.exec(query).first()

        if category is None:
            raise ValueError("no category exists")

        updates = data.model_dump(exclude_unset=True)
        for field, value in updates.items():
            setattr(category, field, value)

        session.add(category)
        session.commit()
        session.refresh(category)
        return category

    @staticmethod
    def delete_category(
        pk: UUID,
        session: Session,
        restaurant_id: UUID,
        branch_id: UUID | None = None,
    ) -> None:
        query = select(Category).where(
            Category.id == pk,
            Category.restaurant_id == restaurant_id,
        )
        if branch_id is not None:
            query = query.where(Category.branch_id == branch_id)
        category = session.exec(query).first()

        if category is None:
            raise ValueError("No such category exists")

        session.delete(category)
        session.commit()
