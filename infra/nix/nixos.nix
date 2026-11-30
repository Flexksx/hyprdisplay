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
    environment.systemPackages = [packages.hyprdisplay-daemon] ++ lib.optional cfg.gui.enable packages.hyprdisplay-gui;
    systemd.user.services.hyprdisplay = {
      description = "Hyprland display layout daemon";
      after = ["graphical-session-pre.target"];
      partOf = ["graphical-session.target"];
      wantedBy = ["graphical-session.target"];
      environment.HYPRDISPLAY_HYPRCTL = "${pkgs.hyprland}/bin/hyprctl";
      serviceConfig = {
        ExecStart = "${packages.hyprdisplay-daemon}/bin/hyprdisplay-daemon";
        Restart = "on-failure";
        RestartSec = 3;
      };
    };
  };
}
