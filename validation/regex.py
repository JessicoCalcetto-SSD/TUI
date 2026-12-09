import re
from collections.abc import Callable

from typeguard import typechecked


@typechecked
def pattern(regex: str) -> Callable[[str], bool]:
    """Return a predicate matching the entire string against `regex` via `re.fullmatch`."""
    compiled = re.compile(regex)

    @typechecked
    def validator(value: str) -> bool:
        return bool(compiled.fullmatch(value))

    validator.__name__ = f"pattern({regex})"
    return validator
