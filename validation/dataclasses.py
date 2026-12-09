import dataclasses
import typing
from typing import Any

import typeguard
from typeguard import check_type


def validate_dataclass(dataclass_instance: Any) -> None:
    """Runtime type-check every field of a dataclass instance (including all collection items)."""
    if not dataclasses.is_dataclass(dataclass_instance) or isinstance(dataclass_instance, type):
        raise TypeError("validate_dataclass expects a dataclass instance.")
    type_hints = typing.get_type_hints(type(dataclass_instance))
    for field in dataclasses.fields(dataclass_instance):
        expected_type = type_hints.get(field.name, field.type)
        check_type(
            getattr(dataclass_instance, field.name),
            expected_type,
            collection_check_strategy=typeguard.config.collection_check_strategy,
        )
