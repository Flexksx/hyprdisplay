# hyprdisplay

Display management for Hyprland, with a graphical app and a background daemon.

The daemon configures connected monitors and restores their saved settings. The GTK app shows
connected displays, lets you drag them, select modes, and save or load named layouts. Changes are
applied only when you select Apply. Refresh reloads connected displays and discards pending changes.

Enter the development shell with `nix develop`, then run `just sync`. In a Hyprland session, start
`just start unit hyprdisplay-daemon`, then `just start unit hyprdisplay-gui` in another terminal.
The app connects to the daemon through a local Unix socket. Both must use the same
`HYPRDISPLAY_IPC_SOCKET` if the default is overridden.

Use `just` to list project tasks. `just test repo` runs the daemon and mock in separate processes
with isolated sockets and configuration. `just test all` also runs the app tests.
