{...}: {
  perSystem = {
    config,
    pkgs,
    ...
  }: let
    python = pkgs.python314Packages;
  in {
    checks.core-model = config.packages.core-model.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytestCheckHook];
    });
    checks.daemon = config.packages.daemon.overridePythonAttrs (_: {
      nativeCheckInputs = [python.pytestCheckHook pkgs.dbus];
    });
    checks.gui = config.packages.gui.overridePythonAttrs (_: {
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
