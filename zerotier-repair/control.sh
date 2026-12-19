# Called either by init.d (ACTION) or httpdb (numeric ID, ACTION).
LOG=/tmp/upload/zerotier_log.txt
reply() {
    curl -fsS -m 4 -X POST -d "$1" "http://127.0.0.1:3030/_resp/$id" </dev/null >/dev/null
}
run_action() {
    enabled=$(dbus get zerotier_enable) || { echo '无法读取插件开关。'; return 1; }
    case "$1:$enabled" in
        start:1|web_submit:1) launch ;;
        start:0|restart:0) echo '未启用，跳过。' ;;
        web_submit:0|stop:0|stop:1|kill:0|kill:1) stop_owned ;;
        restart:1|web_restart:1) ready && stop_owned && launch ;;
        *) echo '保护模式：不支持此操作或开关状态异常。'; return 1 ;;
    esac
}
web() {
    if ! claim; then reply busy; return 1; fi
    [ -d /tmp/upload ] && [ ! -L /tmp/upload ] && [ ! -d "$LOG" ] || { reply log_error; return 1; }
    echo 'ZeroTier 本地修复版：正在处理…' >"$LOCK/page" || return 1
    chmod 644 "$LOCK/page" && mv -f "$LOCK/page" "$LOG" || return 1
    code=0
    if reply "$id"; then
        run_action "$1" >"$LOCK/page" || code=1
    else
        echo 'Web 回调失败，未执行启停。' >"$LOCK/page"; code=1
    fi
    printf '%s\n' XU6J03M6 >>"$LOCK/page" || return 1
    chmod 644 "$LOCK/page" && mv -f "$LOCK/page" "$LOG" || return 1
    return "$code"
}
case "${1-}" in
    start_nat|nat-start) exit 0 ;; # No firewall authority. Never treat as stop/restart.
    start|stop|restart|kill)
        claim || exit 1
        run_action "$1" ;;
    ''|*[!0-9]*) exit 2 ;;
    *) id=$1
        [ "${#id}" -le 10 ] || exit 2
        case "${2-}" in
            status) reply "$(summary)" ;;
            *) web "${2-}" ;;
        esac ;;
esac
