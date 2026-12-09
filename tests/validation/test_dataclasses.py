from dataclasses import dataclass
from typing import Optional

import pytest
from typeguard import TypeCheckError

from validation.dataclasses import validate_dataclass


@dataclass(frozen=True)
class SampleItem:
    name: str
    count: int
    tags: list[str]
    scores: tuple[int, ...]
    note: Optional[str] = None

    def __post_init__(self) -> None:
        validate_dataclass(self)


def test_validate_dataclass_accepts_valid_scalar_and_collection_fields():
    item = SampleItem(name="calcetto", count=10, tags=["a", "b"], scores=(1, 2, 3), note="ok")
    assert item.name == "calcetto"
    assert item.count == 10

    item_no_note = SampleItem(name="campo", count=5, tags=[], scores=(), note=None)
    assert item_no_note.note is None


def test_validate_dataclass_rejects_wrong_scalar_type():
    with pytest.raises(TypeCheckError):
        SampleItem(name=123, count=10, tags=["a"], scores=(1,))  # type: ignore[arg-type]

    with pytest.raises(TypeCheckError):
        SampleItem(name="ok", count="10", tags=["a"], scores=(1,))  # type: ignore[arg-type]


def test_validate_dataclass_checks_all_collection_items():
    with pytest.raises(TypeCheckError):
        SampleItem(name="ok", count=1, tags=["a", "b", 99], scores=(1, 2))  # type: ignore[list-item]

    with pytest.raises(TypeCheckError):
        SampleItem(name="ok", count=1, tags=["a"], scores=(1, 2, "bad"))  # type: ignore[arg-type]


def test_validate_dataclass_rejects_none_on_non_optional_and_invalid_optional():
    with pytest.raises(TypeCheckError):
        SampleItem(name=None, count=1, tags=[], scores=())  # type: ignore[arg-type]

    with pytest.raises(TypeCheckError):
        SampleItem(name="ok", count=1, tags=[], scores=(), note=123)  # type: ignore[arg-type]


def test_validate_dataclass_requires_dataclass_instance():
    with pytest.raises(TypeError):
        validate_dataclass("not a dataclass")

    with pytest.raises(TypeError):
        validate_dataclass(SampleItem)
