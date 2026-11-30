{self, ...}: {
  perSystem = {pkgs, ...}: let
    python = pkgs.python314Packages;
    source = path:
      pkgs.lib.fileset.toSource {
        root = path;
        fileset = pkgs.lib.fileset.unions [
          (path + /pyproject.toml)
          (path + /src)
          (path + /tests)
        ];
      };
    desktop = pkgs.makeDesktopItem {
      name = "hyprdisplay-gui";
      desktopName = "Hyprdisplay";
      exec = "hyprdisplay-gui";
      categories = ["Settings" "HardwareSettings"];
    };
  in {
    packages.hyprdisplay-daemon = python.buildPythonApplication {
      pname = "hyprdisplay-daemon";
      version = "0.1.0";
      pyproject = true;
      src = source ../apps/hyprdisplay-daemon;
      build-system = [python.hatchling];
      dependencies = [python.pydantic python.pydantic-settings];
      nativeCheckInputs = [python.pytestCheckHook];
      pythonImportsCheck = ["hyprdisplay_daemon"];
      meta = {
        mainProgram = "hyprdisplay-daemon";
        platforms = pkgs.lib.platforms.linux;
      };
    };
    packages.hyprdisplay-gui = python.buildPythonApplication {
      pname = "hyprdisplay-gui";
      version = "0.1.0";
      pyproject = true;
      src = source ../apps/hyprdisplay-gui;
      build-system = [python.hatchling];
      dependencies = [python.pygobject3 python.pycairo python.pydantic-settings];
      nativeBuildInputs = [pkgs.wrapGAppsHook4 pkgs.gobject-introspection];
      buildInputs = [pkgs.gtk4];
      nativeCheckInputs = [python.pytestCheckHook];
      pythonImportsCheck = ["hyprdisplay_gui"];
      postInstall = ''
        mkdir -p "$out/share/applications"
        cp ${desktop}/share/applications/*.desktop "$out/share/applications/"
        substituteInPlace "$out/share/applications/hyprdisplay-gui.desktop" \
          --replace-fail "Exec=hyprdisplay-gui" "Exec=$out/bin/hyprdisplay-gui"
      '';
      meta = {
        mainProgram = "hyprdisplay-gui";
        platforms = pkgs.lib.platforms.linux;
      };
    };
    packages.default = self.packages.${pkgs.stdenv.hostPlatform.system}.hyprdisplay-gui;
  };
  flake.nixosModules.default = import ../infra/nix/nixos.nix self;
  flake.homeManagerModules.default = import ../infra/nix/home-manager.nix self;
}
