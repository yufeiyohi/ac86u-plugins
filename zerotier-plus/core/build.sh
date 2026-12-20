#!/bin/sh
# Cross-build from the pinned upstream archive; no router access, no system install.
set -eu
export LC_ALL=C
umask 022
here=$(CDPATH='' cd "$(dirname "$0")" && pwd)
work=${1:?supply an empty build directory, or one containing the two verified archives}
mkdir -p "$work"
work=$(cd "$work" && pwd)
cd "$work"
case "$work" in *' '*) echo 'Avoid spaces in the build path.' >&2; exit 2;; esac
for path in tc build out; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        echo "Use a fresh work directory; refusing to reuse $work/$path" >&2
        exit 2
    fi
done
rev=fc5c3ec22090b5b2a0f274e863651fe9ca489bf4
chain=aarch64--musl--stable-2025.08-1
fetch() {
    if [ ! -f "$1" ]; then
        curl -fLSs --max-time 900 --retry 2 -C - "$2" -o "$1.part"
        printf '%s  %s.part\n' "$3" "$1" | sha256sum -c -
        mv "$1.part" "$1"
    fi
    printf '%s  %s\n' "$3" "$1" | sha256sum -c -
}
fetch source.tgz "https://codeload.github.com/zerotier/ZeroTierOne/tar.gz/$rev" 5f48e6a9492cc2a31f28f9f15e7fad5e1b4a82e95fe451464ff2b32d6bed9fa4
fetch verified-tc.tar.xz "https://toolchains.bootlin.com/downloads/releases/toolchains/aarch64/tarballs/$chain.tar.xz" defba831ffa1175236f137069333e21ed46d4d19feb5080a90cf248b6fc2cb08
if [ -f /usr/include/natpmp.h ]; then echo 'Build in a clean host without libnatpmp-dev: upstream auto-detects host headers.' >&2; exit 1; fi
mkdir tc build
tar -xf verified-tc.tar.xz -C tc --strip-components=1 --no-same-owner
prefix=$work/tc/bin/aarch64-linux-
"${prefix}g++" --version
tar -xzf source.tgz -C build --strip-components=1 --no-same-owner
cd build
printf '%s  service/OneService.cpp\n' 458ae6d36ad9d9fd9e6bc2d63d7f119b2d69512e359be2cb7f6fd8be3920357b | sha256sum -c -
patch -p1 --batch --forward --fuzz=0 < "$here/loopback.patch"
# Preserve upstream Linux TAP, multicast, crypto, UDP, port mapping and planet/moon support.
# Limit the two HTTP listener pools, not the datapath. Reserve 1 MiB per musl pthread.
opt='-Os -fstack-protector-strong -fstack-usage -ffunction-sections -fdata-sections -fno-strict-aliasing'
make -s -j"${JOBS:-2}" CC="${prefix}gcc" CXX="${prefix}g++" ZT_EMBEDDED=1 ZT_NONFREE=0 ZT_SSO_SUPPORTED=0 ZT_STATIC=1 MINIUPNPC_IS_NEW_ENOUGH=0 \
    DEFS='-DCPPHTTPLIB_THREAD_POOL_COUNT=2 -DZT_NO_PEER_METRICS' CFLAGS="$opt" CXXFLAGS="$opt" \
    LDFLAGS='-Wl,--gc-sections,-z,relro,-z,now,-z,stack-size=1048576' one
mkdir -p "$work/out"
"${prefix}strip" --strip-unneeded -o "$work/out/zerotier-one" zerotier-one
cd "$work/out"
ln -sf zerotier-one zerotier-cli
ln -sf zerotier-one zerotier-idtool
file zerotier-one
sha256sum zerotier-one
