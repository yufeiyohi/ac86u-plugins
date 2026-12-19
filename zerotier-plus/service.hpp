#pragma once
#include "config.hpp"
#include "diagnostics.hpp"

bool legacy() {
    string state=run({"dbus","get","zerotier_enable"});
    if (state!="0" && (!state.empty() || fs::exists("/koolshare/scripts/zerotier_config"))) return true;
    for (const auto &p:fs::directory_iterator("/proc")) {
        string name=p.path().filename();
        if (name.find_first_not_of("0123456789")!=string::npos) continue;
        std::error_code ec;
        if (fs::read_symlink(p.path()/"exe",ec).filename()=="zerotier-one") return true;
    }
    return false;
}
void noLegacy() { require(!legacy(),"请先关闭原版 ZeroTier 并确认其进程已退出"); }
bool alive(pid_t pid) {
    std::ifstream in("/proc/"+to_string(pid)+"/stat");
    string word;
    return (in>>word>>word>>word) && word!="Z";
}
// Never kill by name or by the untrusted PID file from a migrated home.
pid_t owned() {
    pid_t found=0;
    string expected=core+'\0'+"-p9993"+'\0'+home+'\0';
    for (const auto &p:fs::directory_iterator("/proc")) {
        string name=p.path().filename();
        if (name.find_first_not_of("0123456789")!=string::npos || name=="1") continue;
        std::error_code ec;
        auto exe=fs::read_symlink(p.path()/"exe",ec);
        if (exe.filename()!="ztplus-one" && exe.filename()!="ztplus-one (deleted)") continue;
        int pid=std::stoi(name);
        if (!alive(pid)) continue;
        require(!found && fs::equivalent(exe,core,ec) && !ec && readFile(p.path()/"cmdline",4096)==expected,
                "发现未知核心进程，拒绝操作");
        found=pid;
    }
    return found;
}
void portsFree() {
    for (string file:{"tcp","tcp6","udp","udp6"}) {
        std::ifstream in("/proc/net/"+file);
        if (!in && file.back()=='6') continue;
        require(bool(in),"无法检查端口");
        string line;
        while (std::getline(in,line)) {
            std::istringstream row(line);
            string index,local,remote,state;
            if (!(row>>index>>local>>remote>>state)) continue;
            if (local.size()>=5 && local.substr(local.size()-5)==":2709")
                require(file[0]=='t' && state=="06","9993 端口已被占用");
        }
    }
}
void schedule(bool enabled) {
    if (enabled) run({"cru","a","ztplus","* * * * * /koolshare/ztplus/ctl tick >/dev/null 2>&1"});
    else run({"cru","d","ztplus"});
}
void mark(bool enabled) {
    if (!enabled) fs::remove(runtime+"wanted");
    run({"dbus","set",string("ztplus_enable=")+(enabled?"1":"0")});
    if (enabled) save(runtime+"wanted","1");
}
string cli(const Args &params) {
    require(optionalFile(home+"/zerotier-one.port")=="9993","本地管理端口未就绪");
    Args args={core,"-q","-D"+home};
    args.insert(args.end(),params.begin(),params.end());
    return run(args,3);
}
Json query(const string &name) { return Json::parse(cli({"-j",name})); }
Json info() {
    Json j=query("info");
    require(j.at("address")==identity(home),"运行节点与原身份不符");
    return j;
}
void stopNode() {
    pid_t pid=owned();
    if (!pid) return;
    require(pid==owned() && kill(pid,SIGTERM)==0,"进程已变化，未发送停止信号");
    for (int i=0;i<80 && alive(pid);++i) usleep(100000);
    require(!alive(pid),"停止超时，未强制终止");
}
void launch() {
    noLegacy();
    checkCore();
    if (owned()) { info(); return; }
    checkHome(home);
    struct stat st{};
    require(stat("/dev/net/tun",&st)==0 && S_ISCHR(st.st_mode),"请先核对 TUN 设备");
    portsFree();
    // Start in the foreground of a detached session. The executable and exact
    // argument vector remain visible to the ownership check even if the API fails.
    pid_t child=fork();
    require(child>=0,"内存不足，无法启动");
    if (!child) {
        if (setsid()<0 || chdir("/")!=0) _exit(125);
        signal(SIGHUP,SIG_IGN);
        struct rlimit stack{2097152,2097152};
        if (setrlimit(RLIMIT_STACK,&stack)!=0) _exit(125);
        execute({core,"-p9993",home},open("/dev/null",O_WRONLY));
    }
    int successes=0;
    for (int i=0;i<35;++i) {
        usleep(200000);
        if (!alive(child)) break;
        try {
            if (owned()!=child) continue;
            info();
            if (++successes==2) return;
        } catch (...) { successes=0; }
    }
    if (alive(child) && owned()==child) stopNode();
    throw Error{"启动失败或管理接口未就绪，请检查身份、端口和可用内存"};
}

Json status() {
    Json s=Json::object();
    auto cfg=policy();
    for (const auto &item:defaults.items()) s[item.key()]=cfg.at(item.key());
    auto pid=owned();
    const auto limit=field("/proc/meminfo","CommitLimit:"), used=field("/proc/meminfo","Committed_AS:");
    s.update({{"pid",pid},{"running",pid!=0},{"api",false},{"state",pid?"UNKNOWN":"STOPPED"},
              {"wanted",fs::exists(runtime+"wanted")},{"legacy",legacy()},{"migrated",fs::exists(home)},{"node",""},{"core","未核验"},
              {"version",ZTP_VERSION},{"backup",fs::is_directory(base+"backup")},
              {"commitFree",limit<0||used<0?-1:limit-used},{"rss",pid?field("/proc/"+to_string(pid)+"/status","VmRSS:"):0},
              {"lanActive",fs::exists(runtime+"rules")},{"planet","未导入"},{"tripped",fs::exists(runtime+"tripped")},
              {"networks",Json::array()},{"peers",Json::array()},{"moons",Json::array()}});
    bool truncated=false;
    s["routes4"]=mainRoutes("-4",truncated);
    s["routes6"]=mainRoutes("-6",truncated);
    s["routesTruncated"]=truncated;
    if (fs::exists(home)) {
        try { s["node"]=identity(home); } catch (...) { s["state"]="IDENTITY_ERROR"; }
        try { s["planet"]=worldId(readFile(home+"/planet"),true); } catch (...) { s["planet"]="文件异常"; }
    }
    try { checkCore(); s["core"]=run({core,"-v"}); } catch (...) { s["state"]="CORE_ERROR";return s; }
    if (!pid) return s;
    try {
        auto j=info();
        s["state"]=j.value("tcpFallbackActive",false)?"TUNNELED":(j.at("online").get<bool>()?"ONLINE":"OFFLINE");
        s["api"]=true;
        size_t remaining=128;
        for (const auto &n:query("listnetworks")) {
            s["networks"].push_back(networkStatus(n,remaining,truncated));
        }
        s["routesTruncated"]=truncated;
        std::map<string,string> paths;
        for (const auto &peer:query("listpeers")) {
            auto item=peerStatus(peer);
            paths[item.at("id").get<string>()]=item.at("link").get<string>();
            if (s["peers"].size()<128) s["peers"].push_back(std::move(item));
        }
        for (const auto &moon:query("listmoons")) {
            string link="UNKNOWN";
            for (const auto &root:moon.at("roots")) {
                string id=root.at("identity").get<string>().substr(0,10);
                if (paths.count(id)) link=paths[id];
                if (link=="DIRECT") break;
            }
            s["moons"].push_back({{"id",moon.at("id")},{"link",link}});
        }
    } catch (...) { s["state"]=s["api"].get<bool>()?"PARTIAL":"API_ERROR"; }
    return s;
}