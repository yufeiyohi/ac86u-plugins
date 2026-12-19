#!/bin/sh
case "${1-}" in ''|*[!0-9]*) exit 2 ;; esac
exec /koolshare/scripts/zerotier_config "$1" status
