#pragma once
#include "service.hpp"

uint32_t ipv4(const string &s) {
    struct in_addr addr{};
    require(inet_pton(AF_INET,s.c_str(),&addr)==1,"IPv4 地址无效");
    return ntohl(addr.s_addr);
}
struct Subnet {
    uint32_t network,mask;
    Subnet(const string &ip,uint32_t bits) : network(ipv4(ip)&bits), mask(bits) {
        // Never construct a catch-all rule, including for a missing netmask.
        require(mask>=0xff000000U && mask<0xfffffffeU && ((~mask)&(~mask+1))==0 && network,"不支持该子网掩码");
    }
    string cidr() const {
        char text[INET_ADDRSTRLEN];
        in_addr a{htonl(network)};
        return string(inet_ntop(AF_INET,&a,text,sizeof(text)))+"/"+to_string(__builtin_popcount(mask));
    }
};
void clearLan() {
    if (fs::exists(runtime+"rules")) {
        run({app+"firewall.sh","clear"});
        fs::remove(runtime+"rules");
    }
}
void applyLan(const Json &cfg,bool force) {
    if (cfg.at("lan")=="off") { clearLan();return; }
    require(cfg.at("lan")=="nat" || cfg.at("lan")=="route","转发选项无效");
    require(owned()!=0,"请先启动服务");
    checkCore(); info();
    for (const auto &n:query("listnetworks")) {
        if (n.at("id")!=cfg.at("lanNetwork") || n.at("status")!="OK") continue;
        string dev=n.at("portDeviceName");
        require(dev.size()>2 && dev.size()<16 && dev.substr(0,2)=="zt" &&
                dev.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789")==string::npos,"设备名异常");
        for (string value:n.at("assignedAddresses")) {
            auto slash=value.find('/');
            if (slash==string::npos || value.find(':')!=string::npos) continue;
            string prefix=value.substr(slash+1);
            require(prefix.size()<=2 && prefix.find_first_not_of("0123456789")==string::npos,"非法前缀");
            int bits=std::stoi(prefix);
            require(bits>=8 && bits<=30,"仅支持明确的 IPv4 子网（/8 至 /30）");
            Subnet zt(value.substr(0,slash),~0U<<(32-bits));
            require(run({"nvram","get","lan_ifname"})=="br0" && optionalFile("/proc/sys/net/ipv4/ip_forward")=="1",
                    "仅适用已开启转发的 br0 路由模式");
            Subnet lan(run({"nvram","get","lan_ipaddr"}),ipv4(run({"nvram","get","lan_netmask"})));
            require(((lan.network^zt.network)&lan.mask&zt.mask)!=0,"网段重叠");
            Args args={app+"firewall.sh",cfg.at("lan").get<string>(),dev,zt.cidr(),lan.cidr()};
            string spec=Json(args).dump();
            if (!force && optionalFile(runtime+"rules")==spec) return;
            save(runtime+"rules","pending");
            try { run(args);save(runtime+"rules",spec); } catch (...) { clearLan();throw; }
            return;
        }
    }
    throw Error{"指定网络未就绪或没有 IPv4 子网，未启用转发"};
}
