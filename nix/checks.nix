{...}: {
  perSystem = {config, ...}: {
    checks = {
      inherit (config.packages) core-model daemon gui;
    };
  };
}
