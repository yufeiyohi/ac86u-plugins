#!/bin/sh
# Invoked only under ctl's exclusive lock. Never change policies, INPUT or WAN rules.
set -eu
[ ! -d /tmp/.xt ] || export XTABLES_LIBDIR=/tmp/.xt
f() { iptables -t filter "$@"; }
n() { iptables -t nat "$@"; }
# The two exact hook rules also serve as ownership checks. Fail closed on
# namespace conflicts instead of flushing an unknown chain of the same name.
clear_rules() {
    ft=$(f -S) || return 1
    nt=$(n -S) || return 1
    have_f=0; have_n=0
    if printf '%s\n' "$ft" | grep -qx -- '-N ZTP_FWD'; then
        f -C FORWARD -i zt+ -o br0 -j ZTP_FWD || return 1
        have_f=1
    fi
    if printf '%s\n' "$nt" | grep -qx -- '-N ZTP_NAT'; then
        n -C POSTROUTING -o br0 -j ZTP_NAT || return 1
        have_n=1
    fi
    if [ "$have_n" = 1 ]; then
        n -D POSTROUTING -o br0 -j ZTP_NAT && n -F ZTP_NAT && n -X ZTP_NAT || return 1
    fi
    if [ "$have_f" = 1 ]; then
        if f -C FORWARD -i br0 -o zt+ -j ZTP_FWD 2>/dev/null; then
            f -D FORWARD -i br0 -o zt+ -j ZTP_FWD || return 1
        fi
        f -D FORWARD -i zt+ -o br0 -j ZTP_FWD && f -F ZTP_FWD && f -X ZTP_FWD || return 1
    fi
    return 0
}
case ${1-} in
    clear) clear_rules; exit 0;;
    nat|route) [ "$#" = 4 ] || exit 2;;
    *) exit 2;;
esac
case $2 in zt?*) ;; *) exit 2;; esac
case $2 in *[!a-z0-9]*) exit 2;; esac
case $3$4 in *[!0-9./]*) exit 2;; esac
clear_rules
trap 'clear_rules || : ' EXIT
f -N ZTP_FWD
f -I FORWARD -i zt+ -o br0 -j ZTP_FWD || { f -X ZTP_FWD; exit 1; }
f -I FORWARD -i br0 -o zt+ -j ZTP_FWD
f -A ZTP_FWD -i br0 -o "$2" -s "$4" -d "$3" -m state --state ESTABLISHED,RELATED -j ACCEPT
if [ "$1" = nat ]; then
    n -N ZTP_NAT
    n -I POSTROUTING -o br0 -j ZTP_NAT || { n -X ZTP_NAT; exit 1; }
    n -A ZTP_NAT -s "$3" -d "$4" -o br0 -j MASQUERADE
fi
f -A ZTP_FWD -i "$2" -o br0 -s "$3" -d "$4" -j ACCEPT
trap - EXIT
