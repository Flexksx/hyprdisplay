# hyprdisplay-gui

The GUI displays and edits layouts through the daemon's local socket. The daemon owns display
rules, applying settings, and persistence.

The GUI is grouped by user-facing capability:

- `outputs_canvas` draws monitors and handles selection and dragging.
- `output_settings` controls the selected monitor's mode, enabled state, scale, and rotation.
- `layout_settings` refreshes, applies, saves, loads, and deletes layouts.

The slices share `layout_model.py`, which holds the editable draft. `daemon_client.py` handles IPC,
and `main.py` connects the model, controllers, and window. The window composes the views and reports
errors. Loading a layout changes the draft. Apply sends it to the daemon. Refresh replaces it with
the current daemon state.

GUI settings use the same `HYPRDISPLAY_IPC_SOCKET` override as the daemon. The default is
`$XDG_RUNTIME_DIR/hyprdisplay.sock`. Set `HYPRDISPLAY_GUI_TIMEOUT` to change the socket timeout
in seconds; it defaults to 5.

Run `just test hyprdisplay-gui` for the GUI tests. `just lint` runs import-linter contracts alongside
the other checks. The contracts keep GTK and IPC out of the shared model and controllers, keep IPC
out of views, and prevent feature slices from importing one another.
