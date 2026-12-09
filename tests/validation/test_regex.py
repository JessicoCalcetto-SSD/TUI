import re

import pytest
from typeguard import TypeCheckError
from valid8 import ValidationError, validate

from validation.regex import pattern


def test_pattern_matches_entire_string():
    pred = pattern(r"[A-Z]{2}[0-9]{3}")
    assert pred("AB123") is True
    assert pred("AB1234") is False
    assert pred("xAB123") is False


def test_pattern_prevents_trailing_newline_bypass():
    pred = pattern(r"^[a-z]+$")
    assert pred("ciao") is True
    assert pred("ciao\n") is False
    assert pred("ciao\nmondo") is False


def test_pattern_sets_readable_function_name():
    pred = pattern(r"[0-9]+")
    assert pred.__name__ == r"pattern([0-9]+)"


def test_pattern_integrates_with_valid8():
    validate("code", "CA220", custom=pattern(r"[A-Z]{2}[0-9]{3}"))
    with pytest.raises(ValidationError):
        validate("code", "ca220", custom=pattern(r"[A-Z]{2}[0-9]{3}"))


def test_pattern_enforces_str_types_and_valid_regex():
    with pytest.raises(TypeCheckError):
        pattern(123)  # type: ignore[arg-type]

    pred = pattern(r"[a-z]+")
    with pytest.raises(TypeCheckError):
        pred(123)  # type: ignore[arg-type]

    with pytest.raises(re.error):
        pattern("[unclosed")
