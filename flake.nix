{
  description = "MEC experiment workspace (Python via uv inside a nix devShell)";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAllSystems = f: nixpkgs.lib.genAttrs systems (s: f nixpkgs.legacyPackages.${s});
    in
    {
      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [
            pkgs.python313
            pkgs.uv
            pkgs.just
            pkgs.git
          ];

          env = {
            # 禁止 uv 自行下载解释器，统一使用 devShell 里的 nix python
            UV_PYTHON_DOWNLOADS = "never";
            UV_PYTHON = "${pkgs.python313}/bin/python3.13";
            # 依赖只走 uv 缓存，不在仓库里留 venv 之外的东西
            UV_PROJECT_ENVIRONMENT = ".venv";
            PYTHONDONTWRITEBYTECODE = "1";
            # 让 PyPI 的 manylinux wheel（numpy/scipy/matplotlib）能找到
            # NixOS 上不在默认路径的系统库
            LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [
              pkgs.stdenv.cc.cc.lib
              pkgs.zlib
              pkgs.freetype
            ];
          };

          shellHook = ''
            echo "MEC devshell | $(python3 --version) | uv $(uv --version)"
            echo "用法: just --list"
            echo "例:   just sync 26-12-02/code-draft"
            echo "      just run 26-12-02/code-draft fit_magnet.py --data ../raw/raw_data.toml --plot"
          '';
        };
      });

      formatter = forAllSystems (pkgs: pkgs.nixpkgs-fmt);
    };
}