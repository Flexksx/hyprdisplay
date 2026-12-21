# Project map

This repository uses the project-bootstrap template. Run project tasks through `just`.
`hyprdisplay/daemon` contains the display domain and Hyprland adapter.
`hyprdisplay/gui` is the Python GTK application.
`hyprdisplay/core` holds the display scale and rotation types used by both.
Keep display decisions separate from Hyprland I/O. Keep the mock compositor in `tools/mock-hyprland`.
