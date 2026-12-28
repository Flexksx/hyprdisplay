# hyprdisplay-daemon

The daemon loads connected monitors through `hyprctl -j monitors all`. It applies layouts through
`hyprctl eval` for Lua configurations or `hyprctl keyword monitor` for Hyprlang configurations. It rejects flipped transforms,
which the display domain cannot represent. Command failures and invalid monitor data are raised to the caller.

Run `just start daemon` inside a Hyprland session to listen for monitor connections.
At startup, the daemon discovers connected monitors and restores their saved layout, if one exists.
For a new set of monitors, it saves their current layout without changing it. Each set has one
automatically restored layout with no name. Applying changes replaces that layout. Optional named
layouts are separate snapshots for the same monitor set and are created only on request.
At INFO the daemon logs the target layout, the rule requested for each display, and the
enabled states Hyprland reports immediately afterward. A successful command response isn't
proof the monitor changed. A warning flags a missing display or an enabled-state mismatch.
Set `HYPRDISPLAY_LOG_LEVEL=DEBUG` to include the exact commands, Hyprland's responses, and
the reported mode, position, scale, and rotation.
On disconnect, the daemon restores the saved layout for the remaining monitors, or keeps
their current positions when no layout is saved. It exits if the event socket closes.

Set `HYPRDISPLAY_EVENT_SOCKET` to override the Hyprland event socket and
`HYPRDISPLAY_HYPRCTL` to override the `hyprctl` executable. Set `HYPRDISPLAY_LAYOUT_PATH`
to choose the layout file. Named layouts are stored in `named-layouts.json` beside it.
Set `HYPRDISPLAY_IPC_SOCKET` to override the GUI socket, which defaults to
`$XDG_RUNTIME_DIR/hyprdisplay.sock`. The daemon and GUI must use the same socket path.
The layout file defaults to `$XDG_CONFIG_HOME/hyprdisplay/layouts.json`,
or `~/.config/hyprdisplay/layouts.json` when `XDG_CONFIG_HOME` is unset. See
[mock-hyprland](../../tools/mock-hyprland/README.md) to run the daemon without Hyprland.

Import Linter checks the domain, application, and adapter boundaries as part of `just lint`.

Run the core unit tests with:

```sh
just test core
```
