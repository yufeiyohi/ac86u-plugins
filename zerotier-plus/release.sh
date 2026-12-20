#!/bin/sh
# Read-only helpers. Only the GitHub Actions tag job publishes releases.
set -eu
usage() { echo 'sh release.sh --tag | --check (publish by pushing the version tag)' >&2; exit 2; }
[ "$#" = 1 ] || usage
case $1 in --tag|--check) ;; *) usage;; esac
cd "$(dirname "$0")"
v=$(cat version)
case $v in *[!0-9.]*) echo 'Invalid version' >&2; exit 2;; esac
printf '%s\n' "$v" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' || exit 2
printf 'ztplus-v%s\n' "$v"
[ "$1" = --check ] || exit 0
asset=ztplus_${v}_hnd.tar.gz
[ -f "dist/$asset" ] && [ ! -L "dist/$asset" ] || { echo 'Missing package' >&2; exit 1; }
cd dist
sha256sum "$asset"
