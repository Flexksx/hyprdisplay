from dataclasses import replace

import pytest

from core_model.display import (
    Display,
    DisplaySetup,
    Position,
    disable_display,
    display_set_from_displays,
)
from core_model.layout import (
    ApplySettings,
    CustomLayoutKey,
    DefaultLayoutKey,
    DisplayRemoved,
    capture_layout,
    decide_layout_after_setup_change,
    find_layout,
)


def test_default_layout_for_uses_connected_identities_not_live_settings(
    display: Display, other_display: Display
) -> None:
    single = capture_layout(DefaultLayoutKey.KEY, (display,))
    dual = capture_layout(DefaultLayoutKey.KEY, (display, other_display))
    current = display_set_from_displays(
        (
            disable_display(other_display),
            replace(
                display,
                connector="DP-3",
                settings=replace(display.settings, position=Position(100, 0)),
            ),
        )
    )

    assert find_layout(DefaultLayoutKey.KEY, current, (single, dual)) is dual


def test_disconnect_restores_the_default_for_the_remaining_display(
    display: Display, other_display: Display
) -> None:
    dual = capture_layout(DefaultLayoutKey.KEY, (display, other_display))
    remembered = replace(display, settings=replace(display.settings, position=Position(100, 0)))
    single = capture_layout(DefaultLayoutKey.KEY, (remembered,))
    setup = DisplaySetup((display,))

    assert decide_layout_after_setup_change(setup, (dual, single), DisplayRemoved()) == (
        ApplySettings((remembered,))
    )


@pytest.mark.parametrize("saved_default", ["subset", "superset", "different_identity"])
def test_default_layout_for_rejects_nonmatching_display_sets(
    display: Display, other_display: Display, saved_default: str
) -> None:
    third = replace(other_display, key=replace(other_display.key, serial="third"))
    configurations = {
        "subset": (display,),
        "superset": (display, other_display, third),
        "different_identity": (display, third),
    }
    saved = capture_layout(DefaultLayoutKey.KEY, configurations[saved_default])
    current = display_set_from_displays((display, other_display))

    assert find_layout(DefaultLayoutKey.KEY, current, (saved,)) is None


def test_default_layout_for_does_not_select_a_named_profile(display: Display) -> None:
    current = display_set_from_displays((display,))
    gaming = capture_layout(CustomLayoutKey("default"), (display,))

    assert find_layout(DefaultLayoutKey.KEY, current, (gaming,)) is None
