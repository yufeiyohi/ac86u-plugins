#!/bin/sh
# Host-side verification. Only the Linux build host runs this, never the router.
set -eu
export LC_ALL=C
bin=${1:?supply the new zerotier-one binary path}
qemu=${QEMU:-qemu-aarch64-static}
fail() { echo "FAIL: $*" >&2; exit 1; }
[ -x "$bin" ] || fail 'missing ARM64 executable'
readelf -h "$bin" | grep -q 'Machine:.*AArch64' || fail architecture
readelf -h "$bin" | grep -q 'Class:.*ELF64' || fail ELF64
if readelf -l "$bin" | grep -q INTERP || readelf -d "$bin" | grep -q NEEDED; then fail 'dynamic dependencies'; fi
readelf -lW "$bin" | awk '$1=="GNU_STACK" && $7=="RW" {ok=1} END{exit !ok}' || fail 'unsafe executable stack'
[ "$(wc -c <"$bin")" -lt 4194304 ] || fail 'exceeds device size budget'
version=$("$qemu" -cpu cortex-a53 -r 4.1.27 "$bin" -v)
[ "$version" = '1.16.2' ] || fail "version=$version"
printf 'PASS AArch64 static noexecstack <4MiB, version %s\n' "$version"
