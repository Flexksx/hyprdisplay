{self, ...}: {
  perSystem = {
    config,
    pkgs,
    ...
  }: let
    python = pkgs.python314Packages;
    icon = ../hyprdisplay/gui/hyprdisplay.png;
    source = path: extraFiles:
      pkgs.lib.fileset.toSource {
        root = path;
        fileset = pkgs.lib.fileset.unions ([
            (path + /pyproject.toml)
            (path + /src)
            (path + /tests)
          ]
          ++ extraFiles);
      };
  in {
    packages.core-model = python.buildPythonPackage {
      pname = "hyprdisplay-core-model";
      version = "0.1.0";
      pyproject = true;
      src = source ../hyprdisplay/core-model [];
      build-system = [python.hatchling];
      pythonImportsCheck = ["core_model"];
    };
    packages.daemon = python.buildPythonApplication {
      pname = "daemon";
      version = "0.1.0";
      pyproject = true;
      src = source ../hyprdisplay/daemon [];
      build-system = [python.hatchling];
      dependencies = [config.packages.core-model python.dbus-fast python.pydantic python.pydantic-settings];
      pythonImportsCheck = ["daemon"];
      postInstall = ''
        install -Dm644 ${icon} "$out/share/icons/hicolor/256x256/apps/hyprdisplay.png"
      '';
      meta = {
        mainProgram = "hyprdisplay-daemon";
        platforms = pkgs.lib.platforms.linux;
      };
    };
    packages.gui = python.buildPythonApplication {
      pname = "gui";
      version = "0.1.0";
      pyproject = true;
      src = source ../hyprdisplay/gui [
        ../hyprdisplay/gui/compile-blueprints.sh
        ../hyprdisplay/gui/hatch_build.py
        ../hyprdisplay/gui/hyprdisplay-gui.desktop
        ../hyprdisplay/gui/hyprdisplay.png
      ];
      build-system = [python.hatchling];
      dependencies = [config.packages.core-model python.pygobject3 python.pycairo python.pydantic-settings];
      nativeBuildInputs = [pkgs.wrapGAppsHook4 pkgs.gobject-introspection pkgs.blueprint-compiler];
      buildInputs = [pkgs.gtk4];
      pythonImportsCheck = ["gui.main"];
      postInstall = ''
        install -Dm644 hyprdisplay-gui.desktop "$out/share/applications/hyprdisplay-gui.desktop"
        substituteInPlace "$out/share/applications/hyprdisplay-gui.desktop" \
          --replace-fail "Exec=hyprdisplay-gui" "Exec=$out/bin/hyprdisplay-gui"
        install -Dm644 ${icon} "$out/share/icons/hicolor/256x256/apps/hyprdisplay.png"
      '';
      meta = {
        mainProgram = "hyprdisplay-gui";
        platforms = pkgs.lib.platforms.linux;
      };
    };
    packages.default = self.packages.${pkgs.stdenv.hostPlatform.system}.gui;
  };
  flake.nixosModules.default = import ../infra/nix/nixos.nix self;
  flake.homeManagerModules.default = import ../infra/nix/home-manager.nix self;
}
