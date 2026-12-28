#!/usr/bin/env bash
# OpenClare is independent of the generators and shared Hi3D.
data=${XDG_DATA_HOME:-$HOME/.local/share}
root=$data/openclare-cli
bin=$HOME/.local/bin/openclare
marker=$root/.managed-openclare
[[ $EUID != 0 && $HOME == /* && $data == /* ]] || {
    echo 'Run as a regular user with absolute HOME and XDG_DATA_HOME paths.' >&2
    exit 1
}

lock_runtime() {
    # Use the same directory lock as the generator scripts.
    if [[ -d $data ]]; then
        exec 9< "$data"
        flock -x 9
    fi
}

managed_link() {
    [[ -L $bin && $(readlink -- "$bin") == "$root/openclare" ]]
}

check_runtime() {
    local file
    if [[ ! -e $root && ! -L $root ]]; then return 0; fi
    if [[ ! -d $root || -L $root || ! -O $root || ! -f $marker ||
          -L $marker || ! -O $marker || $(cat "$marker") != 3d-gen-openclare-v1 ]]; then
        echo "Unmanaged runtime. Leaving $root untouched." >&2
        return 1
    fi
    for file in "$root"/{openclare,version}; do
        if [[ -L $file || ( -e $file && ( ! -f $file || ! -O $file ) ) ]]; then
            echo "Unexpected file at $file. Stopping." >&2
            return 1
        fi
    done
}
