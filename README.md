# hyprdisplay

Display management for Hyprland, with a graphical app and a background daemon.

The daemon configures connected monitors and restores their saved settings. The GTK app shows
connected displays, lets you drag them, select modes, enable or disable monitors, and save, use,
or delete named layouts. Changes are applied when you save the current draft. Refresh reloads
connected displays and discards pending changes.

Enter the development shell with `nix develop`, then run `just sync`. In a Hyprland session, start
`just start daemon`, then `just start gui` in another terminal.
The app connects to the daemon through a local Unix socket. Both must use the same
`HYPRDISPLAY_IPC_SOCKET` if the default is overridden.

The daemon owns application use cases, ports, and adapters. The daemon and GTK app share the pure
domain model from `hyprdisplay/core-model` and the wire messages from `hyprdisplay/protocol`.
The mock compositor lives in `tools/mock-hyprland`.

Use `just` to list project tasks. `just test repo` runs the daemon and mock in separate processes
with isolated sockets and configuration. `just test all` also runs the package tests.

## Nix

The flake provides `hyprdisplay-daemon`, `hyprdisplay-gui`, `hyprdisplay-protocol`, and
`hyprdisplay-core-model` packages, plus NixOS and Home Manager modules. Import one module into
your configuration and enable the service:

```nix
{
  imports = [inputs.hyprdisplay.nixosModules.default];
  # For Home Manager, use inputs.hyprdisplay.homeManagerModules.default instead.
  services.hyprdisplays = {
    enable = true;
    gui.enable = true;
  };
}
```

The service runs as a user service in the graphical session. The session must import
`HYPRLAND_INSTANCE_SIGNATURE`, `XDG_RUNTIME_DIR` and a `PATH` containing `hyprctl` into the systemd
user environment. Hyprland session managers such as UWSM do this. The daemon resolves `hyprctl`
from `PATH`; set `HYPRDISPLAY_HYPRCTL` to override it. Run `hyprdisplay-gui` or launch Hyprdisplay
from the app menu. Use `journalctl --user -u hyprdisplay` to inspect daemon logs.

To build without enabling the service, run `nix build .#hyprdisplay-daemon` or
`nix build .#hyprdisplay-gui`.
