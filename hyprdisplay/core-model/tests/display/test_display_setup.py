from collections.abc import Hashable
from dataclasses import replace

import pytest

from core_model.display import Display, DisplaySetup, disable_display


def test_display_setup_reports_a_missing_key(display: Display, other_display: Display) -> None:
    setup: DisplaySetup = DisplaySetup((display,))

    assert setup.get(other_display.key) is None
    with pytest.raises(KeyError):
        setup[other_display.key]


def test_display_setup_rejects_duplicate_keys(display: Display) -> None:
    duplicate = replace(display, connector="DP-3")

    with pytest.raises(ValueError, match="Duplicate display key"):
        DisplaySetup((display, duplicate))


def test_setup_includes_disabled_monitors(display: Display, other_display: Display) -> None:
    disabled = disable_display(other_display)
    setup = DisplaySetup((display, disabled))

    assert tuple(setup.values()) == (display, disabled)
    assert tuple(setup) == (display.key, disabled.key)
    assert disabled.key in setup.display_set
    assert len(setup) == 2
    assert setup[disabled.key] == disabled
    assert setup == {display.key: display, disabled.key: disabled}
    assert not isinstance(setup, Hashable)
