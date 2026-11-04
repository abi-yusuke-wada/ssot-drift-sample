{
  description = "SSOT and drift detection example";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/e7a3ca8092b61ff85b6a45bf863ea2b2d6a661b3";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" "x86_64-darwin" "aarch64-darwin" ];
      forEachSystem = nixpkgs.lib.genAttrs systems;
    in {
      devShells = forEachSystem (system:
        let pkgs = import nixpkgs { inherit system; };
        in {
          default = pkgs.mkShell {
            packages = with pkgs; [ gnumake git python313 uv nodejs_latest opentofu ];
            UV_PYTHON_DOWNLOADS = "never";
            shellHook = ''
              export UV_CACHE_DIR="$PWD/.cache/uv"
              export npm_config_cache="$PWD/.cache/npm"
            '';
          };
        });
    };
}
