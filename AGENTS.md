# Project map

This repository uses the project-bootstrap template. Run project tasks through `just`.
`hyprdisplay/core` owns display rules and use cases. It depends only on the Python standard library.
Its slices are Display for live monitors and their capabilities, Layout for placement and settings
keyed by display key, and Saved Layouts for user-named profiles. Saved Layouts depends on
Layout; Layout depends on Display. Display keeps its model in `core/display/domain` and its use cases
and hardware ports in `core/display/application`. Layouts do not store connectors or available modes.
`hyprdisplay/daemon` runs the use cases and provides the Hyprland, file, and socket adapters.
`hyprdisplay/gui` is the Python GTK application.
The GUI uses core scale and rotation types and sends layout requests to the daemon over its socket.
Keep display decisions separate from Hyprland I/O. Keep the mock compositor in `tools/mock-hyprland`.

Use `just lint` to check the repository and `just format` to apply safe fixes and formatting.
The root `ruff.toml` and `ty.toml` define the shared rules. The lint recipe runs ty in each package's environment.
Core, daemon, and GUI each declare Import Linter contracts in their own `pyproject.toml`.
The contracts enforce the Python module layout and dependency direction during `just lint`.
