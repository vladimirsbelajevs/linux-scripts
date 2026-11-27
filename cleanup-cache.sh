#!/usr/bin/env bash

set -euo pipefail

usage() {
    cat <<'EOF'
Usage: ./cleanup-cache.sh [--keep 2|3]

Shows the npm download cache, pip cache, pacman cache, and Paru build caches
for Android Studio, VS Code, and Chrome. Type yes once to confirm cleanup.
Pacman keeps three cached versions per package by default.
EOF
}

keep_versions=3
case "${1:-}" in
    -h|--help)
        usage
        exit 0
        ;;
    --keep|--packages)
        keep_versions="${2-}"
        if [ "${1}" = "--packages" ] && [ "$#" -eq 1 ]; then
            keep_versions=3
        fi
        if [ "$#" -gt 2 ] || ! [[ "${keep_versions}" =~ ^[23]$ ]]; then
            usage >&2
            exit 2
        fi
        ;;
    *)
        if [ "$#" -ne 0 ]; then
            usage >&2
            exit 2
        fi
        ;;
esac

if [ "${EUID}" -eq 0 ]; then
    echo 'Run this script as your regular user. It uses sudo for pacman cache removal.' >&2
    exit 1
fi

status=0
pacman_ready=0
paru_cache="${XDG_CACHE_HOME:-${HOME}/.cache}/paru/clone"
declare -a paru_clones=()
declare -a build_files=('*.pkg.tar.*' '*.tar.gz' '*.deb' 'src/')

printf 'Package cache cleanup\n'
if npm_dir="$(npm config get cache)" && [ -n "${npm_dir}" ]; then
    printf '\n  npm download cache  %s/_cacache\n' "${npm_dir%/}"
else
    echo 'Could not locate the npm cache. Skipping its cleanup.' >&2
    npm_dir=''
    status=1
fi
if pip_dir="$(python -m pip cache dir)" && [ -n "${pip_dir}" ]; then
    printf '  pip cache           %s\n' "${pip_dir}"
else
    echo 'Could not locate the pip cache. Skipping its cleanup.' >&2
    pip_dir=''
    status=1
fi

printf '\nPacman cache (keep %s cached versions per package)\n' "${keep_versions}"
if pacman_dirs="$(pacman-conf CacheDir)" && [ -n "${pacman_dirs}" ]; then
    while IFS= read -r path; do
        printf '  %s\n' "${path}"
    done <<< "${pacman_dirs}"
    if paccache --dryrun --keep "${keep_versions}"; then
        pacman_ready=1
    fi
fi
if [ "${pacman_ready}" -eq 0 ]; then
    echo 'Could not preview the pacman cache. Skipping its cleanup.' >&2
    status=1
fi

printf '\nParu build caches in %s\n' "${paru_cache}"
for package in android-studio visual-studio-code-bin google-chrome; do
    clone="${paru_cache}/${package}"
    if [ ! -e "${clone}/.git" ]; then
        printf '  %s (no cached checkout)\n' "${package}"
    elif preview="$(git -C "${clone}" clean -ndx -- "${build_files[@]}")"; then
        if [ -n "${preview}" ]; then
            printf '  %s (%s cleanup entries)\n' "${package}" "$(wc -l <<< "${preview}")"
            paru_clones+=("${clone}")
        else
            printf '  %s (already clean)\n' "${package}"
        fi
    else
        printf 'Could not preview %s. Skipping its cleanup.\n' "${package}" >&2
        status=1
    fi
done

printf '\nClose any active package builds. Type yes to clean these caches: '
if ! read -r confirmation || [ "${confirmation}" != "yes" ]; then
    echo 'Nothing removed.'
    exit 0
fi

if [ -n "${npm_dir}" ]; then
    printf '\nCleaning the npm download cache\n'
    npm cache clean --force || status=1
fi
if [ -n "${pip_dir}" ]; then
    printf '\nCleaning the pip cache\n'
    python -m pip cache purge || status=1
fi
if [ "${pacman_ready}" -eq 1 ]; then
    printf '\nCleaning the pacman cache\n'
    sudo paccache --remove --keep "${keep_versions}" || status=1
fi
for clone in "${paru_clones[@]}"; do
    printf '\nCleaning Paru build files in %s\n' "${clone}"
    git -C "${clone}" clean -fdx -- "${build_files[@]}" || status=1
done

exit "${status}"
