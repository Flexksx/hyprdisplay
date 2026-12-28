# Project map

This repository uses the project-bootstrap template. Run project tasks through `just`.
`hyprdisplay/core-model` owns the shared domain model and pure rules. It depends only on the Python standard library.
Display owns the live Display Setup. Its Display Set includes every connected display identity,
including disabled displays. Layout owns the default and named layouts for each display set.
Layouts store settings by display key and omit connectors and available modes.
The Layout domain decides how to respond to a setup change, including which default to restore.
The shared model's import graph must stay acyclic.
`hyprdisplay/daemon` owns the application use cases and ports. Startup wires them to the Hyprland,
file, and socket adapters.
Its Hyprland package separates incoming compositor events from outgoing commands.
The command adapter reads a Display Setup through the port owned by the Display application.
`hyprdisplay/gui` is the Python GTK application.
The GUI uses core scale and rotation types and sends layout requests to the daemon over its socket.
Keep display decisions separate from Hyprland I/O. Keep the mock compositor in `tools/mock-hyprland`.

Use `just lint` to check the repository and `just format` to apply safe fixes and formatting.
The root `ruff.toml` and `ty.toml` define the shared rules. The lint recipe runs ty in each package's environment.
The model, daemon, and GUI packages each declare Import Linter contracts in their own `pyproject.toml`.
The contracts enforce the Python module layout and dependency direction during `just lint`.
