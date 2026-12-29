{...}: {
  perSystem = {
    config,
    pkgs,
    ...
  }: let
    python = pkgs.python314Packages;
  in {
    checks.hyprdisplay-core-model = config.packages.hyprdisplay-core-model.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytestCheckHook];
    });
    checks.hyprdisplay-protocol = config.packages.hyprdisplay-protocol.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytestCheckHook];
    });
    checks.hyprdisplay-daemon = config.packages.hyprdisplay-daemon.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytestCheckHook pkgs.dbus];
    });
    checks.hyprdisplay-gui = config.packages.hyprdisplay-gui.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytest pkgs.xvfb-run];
      doCheck = true;
      dontUsePytestCheck = true;
      checkPhase = ''
        runHook preCheck
        xvfb-run -a pytest
        runHook postCheck
      '';
    });
  };
}
