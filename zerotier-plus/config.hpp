#pragma once
#include "os.hpp"
#include <node/World.hpp>

const string policyFile="/plus.json";
const string localConf=R"({"settings":{"portMappingEnabled":false}})";
const Json defaults={{"boot",false},{"guard",false},{"lan","off"},{"lanNetwork",""}};
Json policy() {
    return fs::exists(home) ? Json::parse(readFile(home+policyFile,2048)) : defaults;
}
void setPolicy(const Json &cfg) { save(home+policyFile,cfg.dump()); }

// Structural validation by the same upstream parser as R2. The operator must
// independently trust the origin of a newly installed trust anchor.
string worldId(const string &bytes, bool planet) {
    using namespace ZeroTier;
    try {
        if (bytes.empty() || bytes.size()>ZT_WORLD_MAX_SERIALIZED_LENGTH) throw 0;
        Buffer<ZT_WORLD_MAX_SERIALIZED_LENGTH> buf(bytes.data(),bytes.size());
        World world;
        if (world.deserialize(buf)!=bytes.size() || !world.id() || world.roots().empty() ||
            world.type()!=(planet?World::TYPE_PLANET:World::TYPE_MOON)) throw 0;
        for (auto &root:world.roots()) if (root.identity.hasPrivate()) throw 0;
        char id[17];
        snprintf(id,sizeof(id),"%016llx",(unsigned long long)world.id());
        return id;
    } catch (...) { throw Error{"Planet/Moon 类型或文件结构无效"}; }
}
string identity(const string &dir) {
    string pub=trim(readFile(dir+"/identity.public",256));
    string priv=trim(readFile(dir+"/identity.secret",512));
    require(pub.size()==141 && hexId(pub.substr(0,10),10) && pub.substr(10,3)==":0:" &&
            hexId(pub.substr(13),128) && priv.compare(0,142,pub+":")==0 && hexId(priv.substr(142),128),
            "节点身份缺失或公私身份文件不匹配");
    require(pub==trim(readFile(dir+"/pinned.public",256)),"节点身份已变化，拒绝启动");
    return pub.substr(0,10);
}
void checkNetwork(const string &text) {
    std::istringstream input(text);
    string line;
    while (std::getline(input,line)) {
        line=trim(line);
        require(line.empty() || line=="allowManaged=1" || line=="allowManaged=0" || line=="allowGlobal=0" ||
                line=="allowDefault=0" || line=="allowDNS=0", "网络包含默认路由、全局路由、DNS 或未知设置，已拒绝导入");
    }
}
void checkHome(const string &dir) {
    require(fs::is_directory(fs::symlink_status(dir)),"缺少独立配置，请先迁移");
    for (const auto &e:fs::recursive_directory_iterator(dir))
        require(!e.is_symlink(),"配置目录存在软链接");
    identity(dir);
    require(trim(readFile(dir+"/local.conf"))==localConf,"本地策略被修改");
    worldId(readFile(dir+"/planet"),true);
    for (auto &e:fs::directory_iterator(dir+"/networks.d"))
        if (e.path().stem().extension()==".local") checkNetwork(readFile(e.path()));
    for (auto &e:fs::directory_iterator(dir+"/moons.d"))
        if (e.path().extension()==".moon") {
            string b=readFile(e.path());
            if (!b.empty()) require(worldId(b,false)==e.path().stem().string(),"Moon ID 与文件名不匹配");
        }
}
void promote(const string &from,const string &to) {
    string previous=to+".previous";
    require(!fs::exists(previous),"检测到未完成的操作，需先核对上一个副本");
    bool replace=fs::exists(to);
    if (replace) fs::rename(to,previous);
    try { fs::rename(from,to); }
    catch (...) { if (replace) fs::rename(previous,to); throw; }
    if (replace) fs::remove_all(previous);
}
// Never clone the whole legacy home: no API tokens, pid/port, controller data,
// peers, user scripts or unrelated state. Only a stopped, verified source.
void snapshot(const string &source,const string &dest,bool first=false) {
    require(fs::is_directory(fs::symlink_status(source)),"未找到有效的源配置目录");
    string stage=base+"stage";
    fs::remove_all(stage);
    privateDir(stage);
    try {
        if (first) {
            require(!fs::exists(source+"/local.conf") && !fs::is_symlink(source+"/local.conf"),
                    "原插件有自定义 local.conf，需先人工核对");
        } else checkHome(source);
        for (string f:{"identity.public","identity.secret","planet"}) save(stage+"/"+f,readFile(source+"/"+f,65535));
        save(stage+"/pinned.public",readFile(source+"/"+(first?"identity.public":"pinned.public")));
        save(stage+"/original.planet",readFile(source+"/"+(first?"planet":"original.planet")));
        save(stage+"/local.conf",localConf);
        save(stage+policyFile,first ? defaults.dump() : Json::parse(readFile(source+policyFile,2048)).dump());
        int count=0;
        for (string folder:{"/networks.d","/moons.d"}) {
            privateDir(stage+folder);
            string src=source+folder;
            if (!fs::exists(src) && !fs::is_symlink(src)) continue;
            require(fs::is_directory(fs::symlink_status(src)),"不允许导入链接目录");
            for (auto &e:fs::directory_iterator(src)) {
                string name=e.path().filename();
                require(!e.is_symlink(),"配置含软链接");
                if (name.size()<=16 || !hexId(name.substr(0,16),16)) continue;
                auto suffix=name.substr(16);
                if (folder=="/networks.d" ? (suffix!=".conf" && suffix!=".local.conf") : suffix!=".moon") continue;
                require(++count<=96,"配置目录过大");
                save(stage+folder+"/"+name,readFile(e.path(),65535));
            }
        }
        checkHome(stage);
        run({core,"-i","validate",stage+"/identity.secret"},10);
        require(run({core,"-i","getpublic",stage+"/identity.secret"})==trim(readFile(stage+"/identity.public")),"身份校验失败");
        if (dest==home && !first && fs::exists(home+"/pinned.public"))
            require(readFile(stage+"/pinned.public")==readFile(home+"/pinned.public"),"拒绝恢复其他节点的配置");
        promote(stage,dest);
    } catch (...) { fs::remove_all(stage); throw; }
}
void upload(const string &token,bool planet) {
    require(hexId(token,8) && fs::is_directory(fs::symlink_status("/tmp/upload")),"上传编号无效");
    string file="/tmp/upload/ztplus-"+token+(planet?".planet":".moon");
    struct stat st{};
    require(lstat(file.c_str(),&st)==0 && S_ISREG(st.st_mode) && st.st_nlink==1 && st.st_uid==0,
            "找不到本次上传的普通文件");
    string bytes=readFile(file,65535);
    fs::remove(file);
    string id=worldId(bytes,planet);
    if (!planet) require(id.substr(0,6)=="000000","当前核心只支持 10 位 Moon 根 ID");
    save(planet ? home+"/planet" : home+"/moons.d/"+id+".moon",bytes);
}
// Administrative CLI only. The candidate is staged by root outside the web upload tree.
void switchCore(bool rollback,const string &expected) {
    string src=app+(rollback?"previous":"candidate"), tmp=app+"next";
    require(hexId(expected,64) && digest(src)==expected,"核心 SHA256 不匹配");
    save(tmp,readFile(src,8*1024*1024),0700);
    require(digest(tmp)==expected,"核心复制校验失败");
    string ver=run({tmp,"-v"});
    require(!ver.empty() && ver.size()<32 && ver.find_first_not_of("0123456789.")==string::npos,"核心版本无效");
    if (!rollback) {
        checkCore();
        save(app+"previous",readFile(core,8*1024*1024),0700);
        save(app+"previous.sum",digest(core));
        require(digest(app+"previous")==digest(core),"回滚副本校验失败");
    }
    fs::rename(tmp,core);
    save(app+"core.sum",expected);
    checkCore();
    if (!rollback) fs::remove(src);
}
