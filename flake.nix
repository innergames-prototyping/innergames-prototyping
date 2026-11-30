{
  description = "A Node devshell";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      nixpkgs,
      flake-utils,
      ...
    }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs {
          inherit system;
        };
      in
      {
        devShells.default =
          with pkgs;
          mkShell {
            buildInputs = [
              nodejs
              python3
              pkg-config
            ];
            shellHook = ''
              git config core.hooksPath >/dev/null || git config core.hooksPath .githooks
            '';
          };
      }
    );
}
