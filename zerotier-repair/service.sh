#!/bin/sh
# RT-AC86U / HND 1.5.2. Only manage this existing installation.
PATH=/koolshare/bin:/koolshare/scripts:/sbin:/bin:/usr/sbin:/usr/bin
export PATH
umask 077
K=/koolshare
H=$K/configs/zerotier-one
BIN=$K/bin/zerotier-one
CLI=$K/bin/zerotier-cli
LOCK=/tmp/.ac86u-zt-control
PORT=$H/zerotier-one.port
PIDFILE=$H/zerotier-one.pid
EXPECTED=@NODE_DIGEST@

hash() { md5sum "$1" | awk '{print $1}'; }
readval() { cat "$1" 2>/dev/null || :; }
node_id() { cut -d: -f1 "$H/identity.public" 2>/dev/null; }
ready() {
    for item in identity.secret identity.public authtoken.secret planet; do
        [ -s "$H/$item" ] && [ ! -L "$H/$item" ] || { echo "缺失或异常：$item，拒绝启动。"; return 1; }
    done
    [ "$(node_id | tr -d '\n' | md5sum | awk '{print $1}')" = "$EXPECTED" ] || { echo '不是生成脚本时指定的节点。'; return 1; }
    set -- "$H"/networks.d/????????????????.conf
    [ -s "$1" ] || { echo '未找到原网络。'; return 1; }
    set -- "$H"/moons.d/*.moon
    [ -s "$1" ] || { echo '未找到原 Moon。'; return 1; }
    [ -c /dev/net/tun ] || { echo 'TUN 未就绪。'; return 1; }
    [ -x "$BIN" ] && [ -x "$CLI" ] && [ "$(hash "$BIN")" = c728e646b8cd5cceb1bc2703cbec5c93 ] || { echo '主程序不匹配。'; return 1; }
    [ ! -L "$PIDFILE" ] && [ ! -L "$PORT" ] || { echo '拒绝使用软链 PID/端口文件。'; return 1; }
}
# 0 = verified process, 1 = absent, 2 = ambiguous. Never signal a bare PID.
probe() {
    PID=$(readval "$PIDFILE")
    case "$PID" in
        '') ;;
        *[!0-9]*|0*|1) return 2 ;;
        *)
            [ "${#PID}" -le 8 ] || return 2
            if [ -d "/proc/$PID" ] && [ "$(awk '{print $3}' "/proc/$PID/stat" 2>/dev/null)" != Z ]; then
                actual=$(readlink -f "/proc/$PID/exe" 2>/dev/null) || return 2
                [ -n "$actual" ] && [ "$actual" = "$(readlink -f "$BIN")" ] || return 2
                return 0
            fi ;;
    esac
    command -v pidof >/dev/null 2>&1 || return 2
    # Old BusyBox pidof also reports exited children until init reaps them.
    for candidate in $(pidof zerotier-one 2>/dev/null); do
        [ -d "/proc/$candidate" ] || continue
        [ "$(awk '{print $3}' "/proc/$candidate/stat" 2>/dev/null)" = Z ] || return 2
    done
    return 1
}
ztcli() { LD_LIBRARY_PATH=/koolshare/lib:/usr/lib:/lib "$CLI" "-D$H" "$@" </dev/null; }
info() {
    state=UNKNOWN; node=-; ver=-
    p=$(readval "$PORT")
    case "$p" in ''|0*|*[!0-9]*) return 1;; esac
    [ "$p" -le 65535 ] || return 1
    raw=$(ztcli info 2>/dev/null) || return 1
    # The ASP renders these fields as HTML. Never pass arbitrary output through.
    safe=$(printf '%s\n' "$raw" | awk 'NR==1 && $1==200 && $2=="info" && length($3)==10 && $3~/^[a-f0-9]+$/ && $4~/^[0-9.]+$/ && $5~/^[A-Z_]+$/ {print $3,$4,$5}')
    [ -n "$safe" ] || return 1
    set -- $safe
    [ "$1" = "$(node_id)" ] || return 1
    node=$1; ver=$2; state=$3
}
summary() {
    if probe; then
        if info; then
            summary_text="进程运行中 PID=$PID 端口=$p"
        else
            summary_text='进程存在，控制接口未就绪或身份不符'
        fi
    else
        rc=$?; state=UNKNOWN; node=-; ver=-
        if [ "$rc" = 1 ]; then summary_text='进程未运行'; else summary_text='PID 或进程归属异常'; fi
    fi
    printf '%s@@@@@@节点：%s@@版本：%s@@%s\n' "$summary_text" "$node" "$ver" "$state"
}
claim() {
    mkdir -m 700 "$LOCK" 2>/dev/null || { echo '有操作进行中或存在残留锁，未执行。'; return 1; }
    trap 'rm -f "$LOCK/page"; rmdir "$LOCK" 2>/dev/null || :' EXIT
    trap 'exit 1' INT HUP TERM
}
launch() {
    if probe; then
        if info; then echo "已在运行：PID=$PID $state，未重复启动。"; return 0; fi
        echo '进程存在但控制接口异常，不启动第二份。'; return 1
    else
        [ "$?" = 1 ] || { echo 'PID 异常或存在未知实例，未启动。'; return 1; }
    fi
    ready || return 1
    # Keep startup stderr private and away from /tmp/upload. No flash log.
    d=/tmp/.ac86u-zt-stderr
    if [ ! -d "$d" ]; then mkdir -m 700 "$d" || return 1; fi
    [ ! -L "$d" ] && [ ! -L "$d/last" ] && [ "$(ls -nd "$d" | awk '{print $1,$3}')" = 'drwx------ 0' ] || { echo '日志目录权限异常。'; return 1; }
    echo '使用原配置启动，默认端口 9993。'
    (
        # Match the working SSH stack limit without touching httpdb or other plugins.
        ulimit -s 2048 || exit 1
        export LD_LIBRARY_PATH=/koolshare/lib:/usr/lib:/lib
        exec "$BIN" -d "$H"
    ) </dev/null > /dev/null 2>"$d/last" || { echo '启动命令返回失败。'; return 1; }
    n=0; prev=
    while [ "$n" -lt 10 ]; do
        sleep 1; n=$((n+1))
        if probe && info; then
            if [ "$prev" = "$PID" ]; then
                echo "控制接口连续响应，PID=$PID 端口=$p 节点状态=$state。"
                [ "$state" = ONLINE ] || echo '本地接口可用不等于组网成功，稍后复查网络。'
                return 0
            fi
            prev=$PID
        else
            prev=
            if grep -q bad_alloc "$d/last"; then echo '检测到 bad_alloc，未重试或关闭开关。'; return 1; fi
        fi
    done
    echo '未能确认启动，保留用户开关，不强杀、不重复拉起。'; return 1
}
stop_owned() {
    if probe; then
        target=$PID
        # Only the known explicit-home invocation (including the report’s manual instance).
        args=$(tr '\000' '\n' <"/proc/$PID/cmdline" 2>/dev/null) || return 1
        [ "$args" = "$(printf '%s\n' "$BIN" -d "$H")" ] || { echo '启动参数不匹配，拒绝停止。'; return 1; }
        probe && [ "$PID" = "$target" ] && kill -TERM "$target" || return 1
        left=8
        while [ "$left" -gt 0 ]; do
            sleep 1; left=$((left-1))
            if [ ! -d "/proc/$target" ] || [ "$(awk '{print $3}' "/proc/$target/stat" 2>/dev/null)" = Z ]; then echo '服务已停止。'; return 0; fi
        done
        echo '停止超时，不强杀。'; return 1
    else
        [ "$?" = 1 ] || { echo 'PID 存疑，拒绝停止。'; return 1; }
        echo '服务未运行。'
    fi
}
