#!/bin/sh
set -eu
umask 077
export PATH=/koolshare/bin:/koolshare/scripts:/usr/sbin:/usr/bin:/sbin:/bin
K=/koolshare
A=$K/ztplus
D=$K/configs/ztplus
S=/tmp/ztplus
stage=$K/.ztplus-install
files='scripts/ztplus_config webs/Module_ztplus.asp res/icon-ztplus.png init.d/S97ztplus.sh init.d/N97ztplus.sh'
fail() {
    echo "ZeroTier Plus: $1" >&2
    if [ -d "$A" ]; then exit 2; fi
    exit 1
}
if [ "$(nvram get productid)" != RT-AC86U ] || [ "$(uname -m)" != aarch64 ]; then fail '仅支持 RT-AC86U / aarch64'; fi
if [ ! -d "$K/configs" ] || [ -L "$K/configs" ] || [ -L "$D" ]; then fail '配置路径异常'; fi
# RT-AC86U's trimmed ash supports type, but not command -v.
for x in dbus cru curl /usr/sbin/openssl; do type "$x" >/dev/null 2>&1 || fail "缺少 $x"; done
web=webs/Module_ztplus.asp
key=softcenter_module_ztplus_version
digest() { /usr/sbin/openssl dgst -sha256 "$1" | awk '{print $NF}'; }
verify() { [ "$(digest "$1")" = "$2" ] || fail "校验失败：$1"; }
space() { [ "$(df -k /jffs | awk 'END {print $(NF-2)}')" -ge 5120 ] || fail 'JFFS 可用空间不足 5 MiB'; }

# Koolcenter 1.9.67 clears the DB version before running us. Identify the
# previous build by its binaries, not a possibly missing version string.
upgrade_cleanup() {
    rc=$?
    trap - EXIT
    trap '' HUP TERM INT
    set +e
    retained=0
    if [ "$swapping" = 1 ]; then
        mv -f "$stage/old.ctl" "$A/ctl" || retained=1
        mv -f "$stage/old.asp" "$K/$web" || retained=1
        [ "$(digest "$A/ctl")" = "$old_ctl" ] && [ "$(digest "$K/$web")" = "$old_web" ] || retained=1
    fi
    if [ "$rc" != 0 ] && [ "$swapping" != done ]; then
        if [ "$(dbus get "$key")" != "$previous" ]; then
            dbus set "$key=$previous" && [ "$(dbus get "$key")" = "$previous" ] || retained=1
        fi
        rc=2  # the firmware removes the install flag on exit status 1
    fi
    if [ "$retained" = 1 ]; then
        echo 'ZeroTier Plus: 回退未完全验证，请检查版本记录及 .ztplus-install，勿重复安装' >&2
    elif [ "$staged" = 1 ]; then
        rm -rf "$stage" || exit 2
    fi
    exit "$rc"
}
upgrade() {
    [ ! -L "$A" ] && [ -d "$D" ] && [ ! -L "$K/webs" ] || fail '插件路径异常'
    [ "$(dbus get softcenter_module_ztplus_install)" = 1 ] && [ "$(dbus get softcenter_module_ztplus_name)" = ztplus ] || fail '插件注册异常'
    [ -f "$A/ctl" ] && [ ! -L "$A/ctl" ] || fail '管理程序异常'
    old_ctl=$(digest "$A/ctl")
    case "$old_ctl" in
        de899a9d682f6669dca63c219ab39e918a10287a86967a65992e97a6ced40dba)
            previous=0.1.0; old_web=4fdcb118209da01ff84618a03fa1ab2af4b18b02d832073284758051eeeb4f1b;;
        c0955aa6fe2b23952e3eeb8cd98a97ef9204c2503e90091494543594aea7468a)
            previous=0.1.1; old_web=048c8920b8b0da98ce9789764207ae9bd1628448596747c86ef4f76ced0a0ae1;;
        62a7df3e3103537985208aed696f66f4f259651fb9a9055fe93a0f45db05ee6f)
            previous=0.1.2; old_web=f83a222fa4c3556d360e368badb8e63b12238d676e02a258d49d1848ac78b203;;
        @CTL@) previous=@VERSION@; old_web=@WEB@;;
        *) fail '未知管理程序版本，拒绝覆盖';;
    esac
    recorded=$(dbus get "$key" || :)
    [ -z "$recorded" ] || [ "$recorded" = "$previous" ] || fail '安装版本与程序不一致'
    staged=0; swapping=0
    trap upgrade_cleanup EXIT
    trap 'exit 2' HUP TERM INT
    [ ! -L "$D/.lock" ] && { [ ! -e "$D/.lock" ] || [ -f "$D/.lock" ]; } || fail '锁路径异常'
    exec 9>>"$D/.lock"
    flock -n 9 || fail '有其他操作，请稍后重试'
    space
    [ ! -e "$stage" ] && [ ! -L "$stage" ] || fail '暂存目录已存在，请先检查上次安装'
    for f in $files scripts/uninstall_ztplus.sh ztplus/ctl ztplus/ztplus-one ztplus/core.sum ztplus/firewall.sh; do
        [ -f "$K/$f" ] && [ ! -L "$K/$f" ] || fail "文件异常：$f"
        case "$f" in
            ztplus/ctl|"$web") continue;;
            ztplus/*) src=app/${f#ztplus/};;
            scripts/uninstall_ztplus.sh) src=uninstall.sh;;
            *) src=$f;;
        esac
        cmp -s "$S/$src" "$K/$f" || fail "文件不同，无法原地升级：$f"
    done
    verify "$A/ztplus-one" '@CORE@'
    verify "$A/ctl" "$old_ctl"
    verify "$K/$web" "$old_web"
    [ "$(cat "$S/version")" = '@VERSION@' ] || fail '版本文件异常'
    if [ "$previous" != '@VERSION@' ]; then
        mkdir "$stage"; staged=1
        cp -p "$A/ctl" "$stage/old.ctl"; cp -p "$K/$web" "$stage/old.asp"
        verify "$stage/old.ctl" "$old_ctl"; verify "$stage/old.asp" "$old_web"
        cp "$S/app/ctl" "$stage/new.ctl"; cp "$S/$web" "$stage/new.asp"
        chmod 700 "$stage/new.ctl"; chmod 644 "$stage/new.asp"
        verify "$stage/new.ctl" '@CTL@'; verify "$stage/new.asp" '@WEB@'
        swapping=1
        mv -f "$stage/new.ctl" "$A/ctl"
        mv -f "$stage/new.asp" "$K/$web"
        verify "$A/ctl" '@CTL@'; verify "$K/$web" '@WEB@'
    fi
    dbus set "$key=@VERSION@"
    [ "$(dbus get "$key")" = '@VERSION@' ] || fail '软件中心版本写入失败'
    swapping=done
    echo 'ZeroTier Plus @VERSION@ 已就绪，核心、配置和运行状态保持不变。'
}
if [ -d "$A" ]; then
    upgrade
    exit 0
fi
for f in ztplus .ztplus-install $files scripts/uninstall_ztplus.sh; do
    if [ -e "$K/$f" ] || [ -L "$K/$f" ]; then fail "已有 $f，拒绝覆盖，请先检查安装状态"; fi
done
space
verify "$S/$web" '@WEB@'
mkdir "$stage" || fail '创建暂存目录失败'
installed=0
cleanup() {
    if [ "$installed" = 0 ]; then
        for f in $files scripts/uninstall_ztplus.sh; do rm -f "$K/$f"; done
        for key in name title description version install; do dbus remove "softcenter_module_ztplus_$key" || :; done
        dbus remove ztplus_enable || :
        rm -rf "$stage" "$A"
    fi
}
trap cleanup EXIT
trap 'exit 1' HUP TERM INT
for f in ctl ztplus-one core.sum firewall.sh; do cp "$S/app/$f" "$stage/$f"; done
verify "$stage/ztplus-one" '@CORE@'
verify "$stage/ctl" '@CTL@'
[ "$(cat "$stage/core.sum")" = '@CORE@' ] || fail '核心清单异常'
chmod 700 "$stage/ctl" "$stage/ztplus-one" "$stage/firewall.sh"
if [ ! -d "$D" ]; then mkdir "$D"; fi
chmod 700 "$D"
mv "$stage" "$A"
for f in $files; do cp "$S/$f" "$K/$f"; done
cp "$S/uninstall.sh" "$K/scripts/uninstall_ztplus.sh"
chmod 755 "$K/scripts/ztplus_config" "$K/scripts/uninstall_ztplus.sh" "$K/init.d/S97ztplus.sh" "$K/init.d/N97ztplus.sh"
chmod 644 "$K/webs/Module_ztplus.asp" "$K/res/icon-ztplus.png"
dbus set ztplus_enable=0
dbus set softcenter_module_ztplus_name=ztplus
dbus set 'softcenter_module_ztplus_title=ZeroTier Plus'
dbus set 'softcenter_module_ztplus_description=独立节点、私有 Planet 与 Moon 管理'
dbus set "softcenter_module_ztplus_version=$(cat "$S/version")"
dbus set softcenter_module_ztplus_install=1
installed=1
echo 'ZeroTier Plus 已安装，不自动迁移或启动。请从局域网打开管理页面。'