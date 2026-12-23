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
            pkgs.wqy_microhei          # 绘图/排版用中文字体（MEC_CJK_FONT）
            pkgs.typst                 # 论文 section 用 Typst 排版
          ];

          env = {
            # 禁止 uv 自行下载解释器，统一使用 devShell 里的 nix python
            UV_PYTHON_DOWNLOADS = "never";
            UV_PYTHON = "${pkgs.python313}/bin/python3.13";
            PYTHONDONTWRITEBYTECODE = "1";
            # matplotlib 不会自动用 fontconfig，这里直接给字体文件路径
            MEC_CJK_FONT = "${pkgs.wqy_microhei}/share/fonts/truetype/wqy-microhei.ttc";
            # 让 PyPI 的 manylinux wheel（numpy/scipy/matplotlib）能找到
            # NixOS 上不在默认路径的系统库
            LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [
              pkgs.stdenv.cc.cc.lib
              pkgs.zlib
              pkgs.freetype
            ];
          };

          shellHook = ''
            # recipe 名补全（在 code 目录里直接 `just ru<TAB>`）
            case "''${SHELL##*/}" in
              zsh)  eval "$(just --completions zsh)" ;;
              bash) eval "$(just --completions bash)" ;;
              fish) just --completions fish | source ;;
            esac
            echo "MEC devshell | $(python3 --version) | uv $(uv --version)"
            echo "日常: just sync | just run 26-12-02 --plot | just clean-all"
          '';
        };
      });

      formatter = forAllSystems (pkgs: pkgs.nixpkgs-fmt);
    };
}