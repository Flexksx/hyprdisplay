self: {
  config,
  lib,
  pkgs,
  ...
}: let
  cfg = config.services.hyprdisplays;
  packages = self.packages.${pkgs.stdenv.hostPlatform.system};
in {
  options.services.hyprdisplays = {
    enable = lib.mkEnableOption "the Hyprdisplay user daemon";
    gui.enable = lib.mkEnableOption "the Hyprdisplay graphical application";
  };

  config = lib.mkIf cfg.enable {
    home.packages = [packages.hyprdisplay-daemon] ++ lib.optional cfg.gui.enable packages.hyprdisplay-gui;
    systemd.user.services.hyprdisplay = {
      Unit = {
        Description = "Hyprland display layout daemon";
        After = ["graphical-session-pre.target"];
        PartOf = ["graphical-session.target"];
      };
      Service = {
        ExecStart = "${packages.hyprdisplay-daemon}/bin/hyprdisplay-daemon";
        Environment = "HYPRDISPLAY_HYPRCTL=${pkgs.hyprland}/bin/hyprctl";
        Restart = "on-failure";
        RestartSec = 3;
      };
      Install.WantedBy = ["graphical-session.target"];
    };
  };
}
