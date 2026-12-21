# Project map

This repository uses the project-bootstrap template. Run project tasks through `just`.
`hyprdisplay/daemon` contains the display domain and Hyprland adapter.
`hyprdisplay/gui` is the Python GTK application.
`hyprdisplay/core` holds the display scale and rotation types used by both.
Keep display decisions separate from Hyprland I/O. Keep the mock compositor in `tools/mock-hyprland`.

Use `just lint` to check the repository and `just format` to apply safe fixes and formatting.
The root `ruff.toml` and `ty.toml` define the shared rules. The lint recipe runs ty in each package's environment.
