{
  perSystem = {pkgs, ...}: {
    shellPackages = with pkgs; [
      uv
      pkg-config
      gobject-introspection
      gtk4
      cairo
      blueprint-compiler
      xvfb-run
    ];
  };
}
