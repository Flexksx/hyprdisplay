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
errors. Apply sends the draft to the daemon and saves it as the automatic, nameless layout for
the current monitors. Named layouts are optional snapshots for that same set of monitors. Loading
a named layout changes the draft. Refresh replaces it with the current daemon state.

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
recompile the templates before running. `just build gui` and `nix build .#gui` compile them into
the Python wheel. The installed GUI does not need the compiler. Edit the `.blp` sources, not the
generated `.ui` files. Run `xvfb-run -a env GDK_BACKEND=x11 just test gui` to exercise the GTK
interaction test without a graphical session.

## UI states

The features hold independent state. The editor uses `NotLoaded`, `Unselected`, and `Selected`;
the canvas uses `Idle` and `Dragging`; saved layouts use `NoLayouts` and `SavedLayouts`.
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
- Named layouts: an empty list, or names for the connected monitor set. Load and delete use a
  selected name. Adding a name is optional and saves the current draft as a separate snapshot.
- Operations: success carries the result, including an empty result, and failure carries the
  exception. The message is presentation only. Loading changes the draft; applying sends the draft
  to the daemon. A failed operation displays an error without claiming success.

The daemon checks connected displays and hardware constraints again when applying or saving a
layout. A valid draft may become stale if the connected displays change after refresh.
