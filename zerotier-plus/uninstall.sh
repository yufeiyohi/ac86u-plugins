#!/bin/sh
set -eu
[ "$#" = 0 ] || exit 2
export PATH=/koolshare/bin:/koolshare/scripts:/usr/sbin:/usr/bin:/sbin:/bin
K=/koolshare
[ -d "$K/ztplus" ] && [ ! -L "$K/ztplus" ] || exit 1
"$K/ztplus/ctl" pre-remove
rm -f "$K/init.d/S97ztplus.sh" "$K/init.d/N97ztplus.sh" "$K/scripts/ztplus_config" \
    "$K/res/icon-ztplus.png" "$K/webs/Module_ztplus.asp"
rm -rf "$K/ztplus"
for key in name title description version install; do dbus remove "softcenter_module_ztplus_$key"; done
dbus remove ztplus_enable
rm -f "$K/scripts/uninstall_ztplus.sh"
echo 'ZeroTier Plus 已卸载；保留 /koolshare/configs/ztplus 私有配置和备份。'
