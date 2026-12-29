# Project map

This repository uses the project-bootstrap template. Run project tasks through `just`.
`hyprdisplay/core-model` owns the shared domain model and pure rules. It depends only on the Python standard library.
Display owns the live Display Setup. Its Display Set includes every connected display identity,
including disabled displays. Layout owns the default and named layouts for each display set.
Layouts store settings by display key and omit connectors and available modes.
The Layout domain decides how to respond to a setup change, including which default to restore.
The shared model's import graph must stay acyclic.
`hyprdisplay/protocol` owns the IPC messages shared by the daemon and GUI. It depends on the
shared model and pydantic, and never imports the daemon, GUI, or GTK.
`hyprdisplay/daemon` groups operations by capability. `daemon.displays` owns live display
operations and Hyprland commands. `daemon.layouts` owns layout operations and file storage.
The CLI, socket handler, and Hyprland event listener call these operations.
`hyprdisplay/gui` is the Python GTK application.
The GUI uses core display types and protocol messages and sends layout requests to the daemon
over its socket. Keep display decisions separate from Hyprland I/O. Keep the mock compositor in
`tools/mock-hyprland`.

Use `just lint` to check the repository and `just format` to apply safe fixes and formatting.
The root `pyproject.toml` declares Ruff and ty for the workspace. The root `ruff.toml` and `ty.toml` define their rules.
The model, protocol, daemon, and GUI packages each declare Import Linter contracts in their own `pyproject.toml`.
The contracts enforce the Python module layout and dependency direction during `just lint`.
