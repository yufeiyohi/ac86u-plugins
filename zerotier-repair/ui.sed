280s/.*/var params_chk = ["zerotier_enable"]; /
338,340d
350s/.*/                if (!confirm("关闭会中断 ZeroTier 远程访问。确认已从局域网连接？")) { E("zerotier_enable").checked = true; return false; } E("zerotier_enable").checked = false;/
404s/.*/            if (typeof response.result === "string" \&\& response.result.split("@@").length === 6) {/
593s/.*/function save(restart){ if (restart \&\& !confirm("重启将短暂断开 ZeroTier。确认已从局域网连接？")) return;/
612s/.*/    var postData = {"id": id, "method": "zerotier_config", "params": [restart ? "web_restart" : "web_submit"], "fields": dbus_new};/
622s/.*/            } else { alert("操作繁忙或日志不可用，请刷新查看实际状态"); location.reload(); }/
623s/.*/        }, error: function(){ alert("未收到回调，请检查路由器实际状态"); location.reload(); }/
626s/.*/function leave_network(o){alert("保护模式：不修改原网络。"); return;/
1233s/zerotier - 设定/本地修复版 · 仅启停与状态 · 保留原网络与 Moon，不接管 NAT 和防火墙/
1269s/zerotier_jion_btn/zt_join_disabled/
1282d
1339s/save()/save(true)/
