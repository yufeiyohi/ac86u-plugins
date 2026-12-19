// ZeroTier Plus: single-action, non-resident controller. See README for trust boundaries.
#include "lan.hpp"

void resetGuard() {
    fs::remove(runtime+"tripped");
    fs::remove(runtime+"retries");
}
void stop() {
    fs::remove(runtime+"wanted");
    stopNode();
    clearLan();
    mark(false);
    schedule(false);
    resetGuard();
}
void start(const Json &cfg, bool boot) {
    noLegacy();
    if (owned()) { checkCore();info(); }
    else { checkHome(home);portsFree(); }
    schedule(true);
    try {
        mark(true);
        resetGuard();
        launch();
    } catch (...) {
        if (!owned() && !(boot && cfg.at("guard").get<bool>())) {
            mark(false); schedule(false);
        }
        throw;
    }
    if (cfg.at("lan")!="off") {
        try { applyLan(cfg,true); }
        catch (...) { clearLan();throw Error{"节点已启动，转发未就绪；将按分钟重新检查"}; }
    }
}
void tick(const Json &cfg, bool nat) {
    if (!fs::exists(runtime+"wanted")) return;
    if (legacy()) { stop(); throw Error{"原插件已启用，Plus 已停止"}; }
    if (!owned()) {
        clearLan();
        if (nat || !cfg.at("guard").get<bool>() || fs::exists(runtime+"tripped")) return;
        long now=uptimeSec(),stamp;
        std::istringstream previous(optionalFile(runtime+"retries"));
        string log;
        int count=0;
        while (previous>>stamp) if (stamp<=now && now-stamp<900) { ++count; log+=to_string(stamp)+"\n"; }
        if (count>=3) { save(runtime+"tripped","1"); return; }
        save(runtime+"retries",log+to_string(now)+"\n");
        launch();
    }
    // No ping, latency or remote API criterion. Never restart a live process.
    if (cfg.at("lan")!="off") {
        try { applyLan(cfg,nat); } catch (...) { clearLan(); throw; }
    }
}
string action(const string &cmd,Json &out) {
    if (cmd=="status") { out["data"]=status();return "状态已更新"; }
    if (cmd=="stop") { stop();return "已停止，守护不会重新拉起"; }
    if (cmd=="resetguard") { resetGuard();return "恢复次数已清零"; }
    if (cmd=="startup") {
        if (fs::exists(home) && policy().at("boot").get<bool>()) start(policy(),true);
        else if (!owned()) mark(false);
        return "已检查开机设置";
    }
    if (cmd=="tick" || cmd=="nat") { tick(policy(),cmd=="nat");return "巡检完成"; }
    if (cmd=="pre-remove") {
        require(!owned() && !fs::exists(runtime+"wanted"),"请先停止 Plus");
        clearLan(); schedule(false); return "已清理运行状态";
    }
    if (cmd=="migrate") {
        require(!owned() && !fs::exists(home) && !fs::is_symlink(home),"禁止覆盖现有身份");
        noLegacy();portsFree(); checkCore();
        string version=run({"dbus","get","softcenter_module_zerotier_version"});
        require(version=="1.5.2" || version=="1.5.3","原插件版本不在迁移范围");
        snapshot(old,home,true);
        return "已复制节点、Planet、Moon 和网络；未启动原版或 Plus";
    }
    if (cmd=="restore" || cmd=="backup" || cmd=="core-rollback" || cmd.rfind("core-update:",0)==0) {
        require(!owned() && !fs::exists(runtime+"wanted"),"请先停止服务及自动恢复");
        noLegacy();
        if (cmd=="core-rollback") switchCore(true,optionalFile(app+"previous.sum"));
        else if (cmd.rfind("core-update:",0)==0) switchCore(false,cmd.substr(12));
        else {
            checkCore();
            if (cmd=="backup") snapshot(home,base+"backup");
            else snapshot(base+"backup",home);
        }
        return "已完成，服务保持停止";
    }
    require(fs::exists(home),"请先从原插件迁移配置");
    auto cfg=policy();
    if (cmd=="start" || cmd=="restart") {
        if (cmd=="restart") { noLegacy();checkHome(home);checkCore();stop(); }
        start(cfg,false);return "本地管理接口已就绪，请核对网络状态";
    }
    if (cmd=="boot:1" || cmd=="guard:1" || cmd=="boot:0" || cmd=="guard:0") {
        if (cmd.back()=='1') noLegacy();
        cfg[cmd.substr(0,cmd.find(':'))]=cmd.back()=='1';
        setPolicy(cfg);return "已保存";
    }
    if (cmd=="lan:off") {
        clearLan();cfg["lan"]="off";cfg["lanNetwork"]="";setPolicy(cfg);return "已移除 Plus 转发规则";
    }
    noLegacy();
    if (cmd.rfind("lan:nat:",0)==0 || cmd.rfind("lan:route:",0)==0) {
        auto id=cmd.substr(cmd.rfind(':')+1);
        require(hexId(id,16),"网络 ID 无效");
        cfg["lan"]=cmd.substr(4,cmd.rfind(':')-4);cfg["lanNetwork"]=id;
        applyLan(cfg,true);
        try { setPolicy(cfg); } catch (...) { clearLan();throw; }
        return "已应用选定网络的 IPv4 转发";
    }
    auto colon=cmd.find(':');
    string op=cmd.substr(0,colon), arg=colon==string::npos?"":cmd.substr(colon+1);
    if (op=="planet" || op=="moon" || cmd=="planetreset") {
        require(!owned() && !fs::exists(runtime+"wanted"),"请先停止服务");
        if (cmd=="planetreset") {
            string b=readFile(home+"/original.planet");worldId(b,true);save(home+"/planet",b);
        } else upload(arg,op=="planet");
        return "文件已验证结构并保存，下次启动生效";
    }
    Args args;
    if (op=="join" || op=="leave") {
        require(hexId(arg,16) && arg!="0000000000000000","网络 ID 无效");
        if (op=="leave") require(arg!=cfg["lanNetwork"],"请先关闭该网络的 LAN 转发");
        args={op,arg};
    } else if (op=="orbit" || op=="deorbit") {
        // 1.16.2 uses 16-hex world filenames but /moon/{id} accepts only 10 hex digits.
        string world=arg.substr(0,16);
        require(hexId(world,16) && world.substr(0,6)=="000000" && world!="0000000000000000","仅支持 10 位 Moon 根 ID（前补 6 个零）");
        args={op,world.substr(6)};
        if (op=="orbit") {
            require(arg.size()==27 && arg[16]==':' && hexId(arg.substr(17),10) && arg.substr(17)!="0000000000","种子节点 ID 无效");
            args.push_back(arg.substr(17));
        } else require(arg.size()==16,"Moon ID 无效");
    } else throw Error{"不支持的命令"};
    require(owned()!=0,"服务未运行");checkCore();info();
    require(cli(args).rfind("200 "+op+" ",0)==0,"操作未得到核心确认");
    return "核心已接受请求，请刷新确认实际状态";
}
int main(int argc,char **argv) {
    umask(0077);
    struct rlimit noCore{0,0};setrlimit(RLIMIT_CORE,&noCore);
    setenv("PATH","/koolshare/bin:/usr/sbin:/usr/bin:/sbin:/bin:/koolshare/scripts",1);
    unsetenv("ZEROTIER_HOME");unsetenv("LD_PRELOAD");unsetenv("LD_LIBRARY_PATH");
    Json out={{"ok",false}};
    try {
        require(geteuid()==0 && argc==2 && strlen(argv[1])<=96,"参数或权限无效");
        lockData();
        out["message"]=action(argv[1],out);
        out["ok"]=true;
    } catch (const Error &e) { out["message"]=e.text; }
    catch (...) { out["message"]="操作失败，请检查配置完整性、存储空间或核心返回值"; }
    std::cout<<out.dump(-1,' ',true,Json::error_handler_t::replace)<<'\n';
    return out["ok"].get<bool>()?0:1;
}
