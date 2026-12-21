from math import inf, nan

import pytest

from hyprdisplay_core import DisplayScale


@pytest.mark.parametrize("value", [0, -1, inf, -inf, nan])
def test_display_scale_requires_finite_positive_value(value: float) -> None:
    with pytest.raises(ValueError, match="Scale must be finite and positive"):
        DisplayScale(value)
