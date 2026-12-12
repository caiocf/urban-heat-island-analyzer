#!/usr/bin/env bash
set -euo pipefail

project_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
power_pack_dir="${1:-"$project_dir/../sample-geospatial-kiro-power-pack"}"
setup_dir="${UHI_SETUP_DIR:-"$project_dir/output/setup-local"}"
python_version="${UHI_PYTHON:-3.12}"

if ! command -v uv >/dev/null; then
    echo "Instale o uv antes de executar este script: https://docs.astral.sh/uv/getting-started/installation/" >&2
    exit 1
fi
if [[ $# -eq 0 && ! -e "$power_pack_dir" ]]; then
    power_pack_dir="$setup_dir/sample-geospatial-kiro-power-pack"
    if [[ ! -e "$power_pack_dir" ]]; then
        git clone https://github.com/aws-samples/sample-geospatial-kiro-power-pack.git "$power_pack_dir"
        git -C "$power_pack_dir" checkout --detach b0e30021b1f5a79815ca4648fdd08e941619407e
    fi
fi
if [[ ! -f "$power_pack_dir/packages/geo-common/pyproject.toml" ]]; then
    echo "Power Pack não encontrado. Passe o caminho do clone como primeiro argumento." >&2
    exit 1
fi
power_pack_dir="$(cd -- "$power_pack_dir" && pwd -P)"
mkdir -p "$setup_dir"
setup_dir="$(cd -- "$setup_dir" && pwd -P)"
cd "$project_dir"

app_env="${UHI_ANALYZER_ENV:-"$setup_dir/analyzer"}"
mcp_env="$setup_dir/mcp"

if [[ ! -x "$mcp_env/bin/python" ]]; then
    uv venv --python "$python_version" "$mcp_env"
fi

printf '\nCompilando e instalando os pacotes MCP\n'
uv pip install --python "$mcp_env/bin/python" \
    -e "$power_pack_dir/packages/geo-common" \
    -e "$power_pack_dir/packages/geo-stac" \
    -e "$power_pack_dir/packages/geo-vector"

"$mcp_env/bin/python" "$power_pack_dir/scripts/smoke_mcp.py" geo-stac geo-vector

if [[ -z "${UHI_ANALYZER_ENV:-}" ]]; then
    if [[ ! -x "$app_env/bin/python" ]]; then
        uv venv --python "$python_version" "$app_env"
    fi
    printf '\nInstalando o analisador\n'
    uv pip install --python "$app_env/bin/python" -e "$project_dir[dev]"
elif [[ ! -x "$app_env/bin/uhi-analyzer" ]]; then
    echo "O ambiente indicado em UHI_ANALYZER_ENV precisa ter uhi-analyzer instalado." >&2
    exit 1
fi

"$app_env/bin/python" - "$setup_dir" "$mcp_env" <<'PY'
import json
import sys
from pathlib import Path

setup_dir, mcp_env = map(Path, sys.argv[1:])
servers = {
    name: {"command": str(mcp_env / "bin" / name), "args": []}
    for name in ("geo-stac", "geo-vector")
}
(setup_dir / "mcp.json").write_text(
    json.dumps({"mcpServers": servers}, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8",
)
config = ['[backend]', 'stac = "mcp"', 'raster = "direct"']
for name, spec in servers.items():
    command = json.dumps(spec["command"], ensure_ascii=False)
    config.extend(("", f"[mcp.{name}]", f"command = {command}", "args = []"))
(setup_dir / "mcp.toml").write_text("\n".join(config) + "\n", encoding="utf-8")
PY

printf '\nExecutando demonstração offline\n'
MPLCONFIGDIR="$setup_dir/matplotlib" "$app_env/bin/uhi-analyzer" \
    --config "$setup_dir/mcp.toml" --demo-synthetic --output-dir "$setup_dir/demo"

printf '\nMapa: %s\nConfiguração para a CLI: %s\nConfiguração para o Kiro: %s\n' \
    "$setup_dir/demo/lst_temperature.png" "$setup_dir/mcp.toml" "$setup_dir/mcp.json"
