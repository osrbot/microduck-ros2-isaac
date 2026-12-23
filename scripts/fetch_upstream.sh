#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
lock_file="$project_dir/upstream.lock"
reference_dir="$project_dir/reference"

python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else "fetch_upstream.sh needs Python 3.11+ (tomllib); use a suitable local environment")'

if [[ $# -gt 0 ]]; then
    if [[ $# -ne 1 || $1 != --check ]]; then
        printf 'Usage: %s [--check]\n' "$0" >&2
        exit 2
    fi
    # Compare only the active sources. Historical playback inputs stay fixed.
    python3 - "$lock_file" <<'PYTHON'
import json
import subprocess
import sys
import tomllib
import urllib.request

with open(sys.argv[1], "rb") as stream:
    lock = tomllib.load(stream)
for name in ("microduck_rl", "microduck_runtime", "mujoco_policies", "grasp"):
    cfg = lock[name]
    if "url" in cfg:
        ref = f"refs/heads/{cfg['branch']}"
        result = subprocess.run(["git", "ls-remote", "--exit-code", cfg["url"], ref],
                                check=True, capture_output=True, text=True, timeout=30)
        current, latest = cfg["commit"], result.stdout.split()[0]
    else:
        with urllib.request.urlopen("https://huggingface.co/api/models/" + cfg["repo"], timeout=30) as response:
            current, latest = cfg["revision"], json.load(response)["sha"]
    status = "current" if current == latest else "changed"
    print(f"{name:20} {status:8} tutorial={current[:12]} upstream={latest[:12]}")
PYTHON
    exit 0
fi

read_lock_value() {
    local section=$1
    local key=$2
    python3 - "$lock_file" "$section" "$key" <<'PY'
import sys
import tomllib

with open(sys.argv[1], "rb") as stream:
    data = tomllib.load(stream)
print(data[sys.argv[2]][sys.argv[3]])
PY
}

sync_repo() {
    local directory_name=$1
    local section=$2
    local url
    local commit
    local destination="$reference_dir/$directory_name"
    url=$(read_lock_value "$section" url)
    commit=$(read_lock_value "$section" commit)

    if [[ -e "$destination" && ! -d "$destination/.git" ]]; then
        printf 'Refusing to replace non-Git path: %s\n' "$destination" >&2
        return 1
    fi

    if [[ ! -d "$destination/.git" ]]; then
        git init "$destination"
        git -C "$destination" remote add origin "$url"
    elif [[ -n $(git -C "$destination" status --porcelain) ]]; then
        printf 'Refusing to change dirty reference checkout: %s\n' "$destination" >&2
        return 1
    fi

    if [[ $(git -C "$destination" remote get-url origin) != "$url" ]]; then
        printf 'Reference origin differs from lock: %s\n' "$destination" >&2
        return 1
    fi
    if ! git -C "$destination" cat-file -e "$commit^{commit}" 2>/dev/null; then
        git -C "$destination" fetch --depth 1 origin "$commit"
    fi
    if [[ $(git -C "$destination" rev-parse --verify HEAD 2>/dev/null || true) != "$commit" ]]; then
        git -C "$destination" checkout --detach "$commit"
    fi
    test "$(git -C "$destination" rev-parse HEAD)" = "$commit"
    printf '%s=%s\n' "$section" "$commit"
}

mkdir -p "$reference_dir"
sync_repo microduck_rl microduck_rl
# Keep the old reference/microduck snapshot and its circus policy inputs intact.
sync_repo microduck_runtime microduck_runtime
sync_repo bam bam
python3 "$project_dir/scripts/fetch_policies.py"
