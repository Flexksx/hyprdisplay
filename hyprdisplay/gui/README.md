# hyprdisplay-gui

The GUI displays and edits layouts through the daemon's local socket. The daemon owns display
rules, applying settings, and persistence.

The GUI reuses display domain types from the core package. The GUI is grouped by
user-facing capability:

- `outputs_canvas` draws monitors and handles selection and dragging.
- `output_settings` controls the selected monitor's mode, enabled state, scale, and rotation.
- `layout_settings` refreshes, applies, saves, loads, and deletes layouts.

The slices share `layout_editor`, which owns the editable draft and its selection state. `daemon_client.py` handles IPC,
and `main.py` connects the model, controllers, and window. The window composes the views and reports
errors. The canvas heading shows the layout you are editing. **Apply to Default** updates the
layout restored for the current set of connected monitors. **Apply to named layout** updates
only the selected profile. The set includes monitors a profile disables.
**Switch profile** opens the picker and lets you apply a saved arrangement without changing
Default. Use **Create** to save your first profile, or **Apply Default** to switch back.
Reconnects and daemon restarts restore Default for the connected set. Refresh replaces the
draft with the current daemon state.

The daemon also publishes a tray menu on sessions with a StatusNotifier host. The menu lists
**Open GUI** first, then **Apply default layout**, followed by the saved profiles for the connected
monitors.

The GUI uses the system's GTK 4 theme and symbolic icon theme. With GTK 4.20 or later it
also follows the desktop's light or dark preference.
GTK 4 reads user CSS from `$XDG_CONFIG_HOME/gtk-4.0/gtk.css` (or
`~/.config/gtk-4.0/gtk.css` if `XDG_CONFIG_HOME` is unset).

If Mesa logs Vulkan initialization warnings, try `GSK_RENDERER=gl just start gui` to
select GTK's OpenGL renderer for that launch.

GUI settings use the same `HYPRDISPLAY_IPC_SOCKET` override as the daemon. The default is
`$XDG_RUNTIME_DIR/hyprdisplay.sock`. Set `HYPRDISPLAY_GUI_TIMEOUT` to change the socket timeout
in seconds; it defaults to 5.

Run `just test gui` for the GUI tests. `just lint` runs import-linter contracts alongside
the other checks. The contracts keep GTK and IPC out of the shared model and controllers, keep IPC
out of views, and prevent feature slices from importing one another.

## Blueprint

The `.blp` files beside the Python views define widget layout, static properties, styles, and
signal bindings. GTK loads the compiled templates through PyGObject. Python supplies live data,
handles interactions and daemon requests, and draws the monitor arrangement.

The Nix development shell provides `blueprint-compiler`. `just start gui` and `just test gui`
recompile the templates before running. `just build gui` and `nix build .#hyprdisplay-gui` compile them into
the Python wheel. The installed GUI does not need the compiler. Edit the `.blp` sources, not the
generated `.ui` files. Run `xvfb-run -a env GDK_BACKEND=x11 just test gui` to exercise the GTK
interaction test without a graphical session.

## UI states

The features hold independent state. The editor uses `NotLoaded`, `Unselected`, and `Selected`;
the canvas uses `Idle` and `Dragging`.
Operation results use `Success` and `Failure`. The GUI does not use asynchronous loading states: requests run
synchronously, and a failed request leaves the previous draft and saved-layout list available.

- Display arrangement: no displays, or a draft for each connected display. A display is selected
  or no display is selected. Refresh replaces the drafts and clears the selection; the window then
  selects the first display if one exists.
- Dragging: idle, or dragging one selected display with its starting position and viewport. A
  refresh or loaded layout invalidates an in-progress drag.
- Output settings: no selection, or settings for the selected display. Enabled and disabled
  displays both retain editable settings. The mode must belong to that display, scale must be
  positive and finite, and rotation must be one of the four supported values when edited.
- Layout profiles: an empty list, or names for the connected monitor set. Switching applies
  the selected profile without editing Default. Saving a profile stores the current draft.
- Operations: success carries the result, including an empty result, and failure carries the
  exception. The message is presentation only. A failed operation displays an error without
  claiming success.

The daemon checks connected displays and hardware constraints again when applying or saving a
layout. A valid draft may become stale if the connected displays change after refresh.
