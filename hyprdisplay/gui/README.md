# hyprdisplay-gui

The GUI displays and edits layouts through the daemon's local socket. The daemon owns display
rules, applying settings, and persistence.

The GUI reuses display domain types from the core package and parses daemon messages from the
shared protocol package. The GUI is grouped by user-facing capability:

- `outputs_canvas` draws monitors and handles selection, dragging, and keyboard movement.
- `output_settings` controls the selected monitor's mode, enabled state, scale, and rotation.
- `layout_settings` refreshes, saves, activates, and deletes layouts.

The slices share `layout_editor`, which owns the immutable draft, editing target, selection, and
saved baseline. `daemon_client.py` handles IPC, and `main.py` connects the model, controllers, and
window. The window composes the views and reports errors. The heading shows the layout you are
editing. **Save to Default layout** updates the layout restored for the current set of connected
monitors. **Save to <name>** updates only the active named layout. The set includes monitors a
layout disables. **Saved layouts** opens the picker and lets you use a saved layout without
changing Default. **Save layout** stores the current draft as a named layout, and **Restore
Default** switches back to Default. Reconnects and daemon restarts restore Default for the
connected set. Refresh replaces the draft with the current daemon state and discards unsaved
changes. The editor marks unsaved changes and asks before a refresh or layout switch discards
them.

The daemon also publishes a tray menu on sessions with a StatusNotifier host. The menu lists
**Open GUI** first, then **Restore default layout**, followed by the saved layouts for the connected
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
the other checks. The contracts keep GTK and IPC out of the shared model, keep the socket client
out of controllers and views, and prevent feature slices from importing one another.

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

The features hold independent state. The editor uses `NotLoaded`, `NoDisplays`, and `Editing`.
`Editing` carries non-empty drafts, the saved layout names, a target (`DefaultTarget` or
`NamedTarget`), a selection (`Unselected` or `Selected`), and the baseline drafts that detect
unsaved changes. The canvas uses `Idle` and `Dragging`.

- Display arrangement: no displays, or a draft for each connected display. A display is selected
  or no display is selected. Refresh replaces the drafts and clears the selection; the window then
  selects the first display if one exists.
- Dragging: idle, or dragging one selected display with its starting logical position and a frozen
  viewport. A refresh invalidates an in-progress drag. The canvas highlights matching edges while
  dragging and supports arrow keys for the selected display.
- Output settings: no selection, or settings for the selected display. Enabled and disabled
  displays both retain editable settings. The mode belongs to the advertised modes or to the live
  mode reported at refresh. The dropdown marks an unadvertised live mode as current. Scale is a
  `DisplayScale` and rotation is a `Rotation` when edited.
- Layout list: saved layout names for the connected monitor set. Switching applies the selected
  layout without editing Default. Saving stores the current draft.
- Operations: accepted results carry their value. Expected rejections carry a domain-named variant
  such as connected displays changed, active layout changed, unsupported mode, layout not found,
  active layout deletion, or no connected displays. The window matches each variant and shows an
  error without claiming success. Socket and protocol failures remain system errors.

The daemon checks connected displays and hardware constraints again when applying or saving a
layout. A valid draft may become stale if the connected displays change after refresh.
