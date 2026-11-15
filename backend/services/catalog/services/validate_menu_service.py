from uuid import UUID
from collections import defaultdict
from sqlmodel import Session, select
from ..models import (
    MenuItem,
    MenuItemOptionGroup,
    OptionGroup,
    Option,
    MenuItemStatus,
)
from ..schemas.management_schema import (
    MenuValidationRequest,
    MenuValidationResponse,
    ValidatedMenuItem,
    ValidatedOption,
)


def validate_menu(
    session: Session,
    restaurant_id: UUID,
    request: MenuValidationRequest,
) -> MenuValidationResponse:

    validated_items = []

    if not request.items:
        return MenuValidationResponse(items=[])
    menu_item_ids = list({
        item.menu_item_id for item in request.items
    })

    menu_items = session.exec(
        select(MenuItem).where(
            MenuItem.id.in_(menu_item_ids),
            MenuItem.restaurant_id == restaurant_id,
            MenuItem.status == MenuItemStatus.ACTIVE,
        )
    ).all()

    menu_items_by_id = {
        item.id: item for item in menu_items
    }

    for requested_item in request.items:
        if requested_item.menu_item_id not in menu_items_by_id:
            raise ValueError(
                f"Menu item {requested_item.menu_item_id} "
                "does not exist or is not available."
            )

        if requested_item.quantity <= 0:
            raise ValueError("Quantity must be greater than 0.")
    group_rows = session.exec(
        select(MenuItemOptionGroup.menu_item_id, OptionGroup)
        .join(
            OptionGroup,
            MenuItemOptionGroup.option_group_id == OptionGroup.id,
        )
        .where(
            MenuItemOptionGroup.menu_item_id.in_(menu_item_ids),
            OptionGroup.restaurant_id == restaurant_id,
            OptionGroup.is_active.is_(True),
        )
    ).all()

    groups_by_menu_item = defaultdict(list)
    group_ids = set()

    for menu_item_id, group in group_rows:
        groups_by_menu_item[menu_item_id].append(group)
        group_ids.add(group.id)

    options_by_group = defaultdict(dict)

    if group_ids:
        options = session.exec(
            select(Option).where(
                Option.option_group_id.in_(group_ids),
                Option.is_active.is_(True),
            )
        ).all()

        for option in options:
            options_by_group[option.option_group_id][option.id] = option

    for requested_item in request.items:

        menu_item = menu_items_by_id[requested_item.menu_item_id]

        option_groups = groups_by_menu_item.get(menu_item.id, [])

        selected_options = []

        for option_id in requested_item.option_ids:
            option = None
            for group in option_groups:
                option = options_by_group[group.id].get(option_id)
                if option:
                    break

            if not option:
                raise ValueError(
                    f"Option {option_id} is not valid for "
                    f"menu item {menu_item.name}."
                )

            selected_options.append(option)

        selected_by_group = defaultdict(list)

        for option in selected_options:
            selected_by_group[option.option_group_id].append(option)

        validated_options = []

        for group in option_groups:

            selected_in_group = selected_by_group.get(group.id, [])
            selection_count = len(selected_in_group)

            if group.is_required and selection_count == 0:
                raise ValueError(
                    f"{group.name} is required for {menu_item.name}."
                )

            if selection_count < group.min_selections:
                raise ValueError(
                    f"{group.name} requires at least "
                    f"{group.min_selections} selection(s)."
                )

            if selection_count > group.max_selections:
                raise ValueError(
                    f"{group.name} allows at most "
                    f"{group.max_selections} selection(s)."
                )

            for option in selected_in_group:
                validated_options.append(
                    ValidatedOption(
                        option_id=option.id,
                        name=option.name,
                        additional_price=option.additional_price,
                    )
                )

        validated_items.append(
            ValidatedMenuItem(
                menu_item_id=menu_item.id,
                name=menu_item.name,
                price=menu_item.price,
                quantity=requested_item.quantity,
                options=validated_options,
            )
        )

    return MenuValidationResponse(items=validated_items)
