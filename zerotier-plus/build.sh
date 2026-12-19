#!/bin/sh
# Reuse the verified ZeroTier build work tree, including its ARM64 musl compiler.
set -eu
cd "$(dirname "$0")"
work=${1:?absolute path to R2 build workspace}
case "$work" in /*) ;; *) exit 2;; esac
version=$(cat version)
mkdir -p build dist
src=$work/build
printf '%s  %s\n' 059743e48b37e41579ee3a92e82e984bfa0d2a9a2b20b175d04db8089f46f047 "$src/ext/nlohmann/json.hpp" | sha256sum -c -
"$work/tc/bin/aarch64-linux-g++" -std=c++17 -static -s -Os -march=armv8-a+crypto \
    -Wall -Wextra -Werror -ffile-prefix-map="$work"=r2 -fstack-protector-strong -ffunction-sections -fdata-sections \
    -Wl,--gc-sections,-z,relro,-z,now,-z,noexecstack -isystem "$src" -isystem "$src/ext" \
    -DZTP_VERSION="\"$version\"" ctl.cpp "$src/node/Utils.o" -o build/ctl
file build/ctl
python3 -B package.py "$work/out/zerotier-one" "${2:-dist/ztplus_${version}_hnd.tar.gz}"
