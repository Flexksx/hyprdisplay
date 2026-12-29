import pytest
from pydantic import ValidationError

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    DisplayMode,
    DisplayModes,
    DisplayScale,
    DisplaySettings,
    NoDisplayModes,
    Position,
    RefreshRate,
    Resolution,
    Rotation,
)
from protocol import (
    REQUEST,
    Action,
    ApplyRequest,
    DisplayPreview,
    DisplayState,
    Failure,
    FailureCode,
    MonitorPlacementPayload,
    StateReply,
    decode_display,
    decode_preview,
    encode_request,
    parse_reply,
)


def mode(width: int, height: int, hertz: float) -> DisplayMode:
    return DisplayMode(
        Resolution(DisplayDimensionSize(width), DisplayDimensionSize(height)), RefreshRate(hertz)
    )


def _modes(modes: tuple[DisplayMode, ...]) -> DisplayModes | NoDisplayModes:
    if not modes:
        return NoDisplayModes()
    return DisplayModes((modes[0], *modes[1:]))


def display(modes: tuple[DisplayMode, ...], settings_mode: DisplayMode) -> Display:
    return Display(
        key=DisplayKey("Acme", "Panel", "serial"),
        settings=DisplaySettings(
            settings_mode,
            Position(10, -20),
            DisplayScale(1.5),
            Rotation.CLOCKWISE_90,
            enabled=False,
        ),
        available_modes=_modes(modes),
        connector="DP-1",
    )


def test_request_round_trip_preserves_monitor_placement() -> None:
    settings = DisplaySettings(
        mode(1920, 1080, 60),
        Position(10, -20),
        DisplayScale(1.5),
        Rotation.CLOCKWISE_90,
        enabled=False,
    )
    request = ApplyRequest(
        action=Action.APPLY,
        displays=[
            MonitorPlacementPayload.from_settings(DisplayKey("Acme", "Panel", "serial"), settings)
        ],
    )

    parsed = REQUEST.validate_json(encode_request(request))

    assert parsed == request


def test_failure_round_trip_preserves_code() -> None:
    failure = Failure(
        code=FailureCode.CONNECTED_DISPLAYS_CHANGED,
        error="Connected displays have changed; refresh and try again",
    )

    parsed = parse_reply(failure.model_dump_json().encode(), StateReply)

    assert parsed == failure


def test_parse_reply_validates_expected_reply() -> None:
    reply = StateReply.model_validate_json(
        '{"result": {"displays": [], "layouts": [], "active_layout": null}}'
    )

    assert parse_reply(reply.model_dump_json().encode(), StateReply) == reply
    with pytest.raises(ValidationError):
        parse_reply(b'{"result": []}', StateReply)
    with pytest.raises(ValueError):
        parse_reply(b"[]", StateReply)


def test_display_state_round_trip_preserves_identity_settings_and_modes() -> None:
    low = mode(1920, 1080, 60)
    high = mode(2560, 1440, 120)
    original = display((low, high), high)

    decoded = decode_display(DisplayState.from_display(original))

    assert decoded.key == original.key
    assert decoded.connector == original.connector
    assert decoded.settings == original.settings
    assert isinstance(decoded.available_modes, DisplayModes)
    assert decoded.available_modes.modes == (high, low)


def test_display_state_round_trip_keeps_unadvertised_live_mode() -> None:
    advertised = mode(2560, 1440, 120)
    live = mode(1920, 1080, 60)
    original = display((advertised,), live)

    decoded = decode_display(DisplayState.from_display(original))

    assert decoded.settings.mode == live
    assert isinstance(decoded.available_modes, DisplayModes)
    assert decoded.available_modes.modes == (advertised,)


def test_display_state_round_trip_keeps_missing_mode_list() -> None:
    original = display((), mode(1920, 1080, 60))

    decoded = decode_display(DisplayState.from_display(original))

    assert isinstance(decoded.available_modes, NoDisplayModes)


def test_preview_round_trip_preserves_key_and_settings() -> None:
    original = display((mode(1920, 1080, 60),), mode(1920, 1080, 60))

    key, settings = decode_preview(DisplayPreview.from_display(original))

    assert key == original.key
    assert settings == original.settings


def test_request_rejects_unknown_action() -> None:
    with pytest.raises(ValidationError):
        REQUEST.validate_json('{"action": "restore"}')


def test_request_rejects_empty_layout_name() -> None:
    with pytest.raises(ValidationError):
        REQUEST.validate_json('{"action": "save", "name": "   ", "displays": []}')
