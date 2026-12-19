#pragma once
#include "os.hpp"

// Display only globally routable candidates from observed, unexpired paths.
// This is not a reachability test; NAT peers can share the same public IP.
bool publicCandidate(const in_addr &ip) {
    uint32_t a=ntohl(ip.s_addr);
    unsigned first=a>>24, second=(a>>16)&255;
    if (!first || first==10 || first==127 || first>=224) return false;
    if ((first==100 && second>=64 && second<=127) || (first==169 && second==254) ||
        (first==172 && second>=16 && second<=31) || (first==192 && second==168) ||
        (first==198 && (second==18 || second==19))) return false;
    switch (a>>8) {
        case 0xc00000: case 0xc00002: case 0xc05863: case 0xc63364: case 0xcb0071: return false;
        default: return true;
    }
}
bool publicCandidate(const in6_addr &ip) {
    const auto *b=ip.s6_addr;
    // Global unicast, excluding documentation, transition and special use ranges.
    return (b[0]&0xe0)==0x20 && !(b[0]==0x20 && b[1]==0x01 &&
           (b[2]<2 || (b[2]==0x0d && b[3]==0xb8))) && !(b[0]==0x20 && b[1]==2) &&
           !(b[0]==0x3f && b[1]==0xff && b[2]<0x10);
}
Json peerStatus(const Json &peer) {
    string endpoint,publicIp;
    if (!peer.value("tunneled",false)) {
        for (const auto &p:peer.at("paths")) {
            if (!p.is_object() || !p.value("active",false) || p.value("expired",false)) continue;
            string addr=p.value("address","");
            auto slash=addr.rfind('/'); // R2 uses IP/port for both IPv4 and IPv6.
            if (slash==string::npos || addr.find('\0')!=string::npos) continue;
            string ip=addr.substr(0,slash),port=addr.substr(slash+1);
            if (port.empty() || port.size()>5 || port.find_first_not_of("0123456789")!=string::npos ||
                std::stoi(port)<1 || std::stoi(port)>65535) continue;
            in_addr a{};in6_addr b{};
            bool v4=inet_pton(AF_INET,ip.c_str(),&a)==1;
            if (!v4 && inet_pton(AF_INET6,ip.c_str(),&b)!=1) continue;
            bool preferred=p.value("preferred",false);
            if (preferred) endpoint=(v4?ip:"["+ip+"]")+":"+port;
            if ((preferred || publicIp.empty()) && (v4?publicCandidate(a):publicCandidate(b))) publicIp=ip;
        }
    }
    if (endpoint.empty()) publicIp.clear(); // No confirmed direct path for this peer.
    return {{"id",peer.at("address")},{"role",peer.at("role")},{"latency",peer.at("latency")},
            {"link",endpoint.empty()?"RELAY":"DIRECT"},{"endpoint",endpoint},{"publicIp",publicIp}};
}

// These fixed, read-only queries are independent of ZeroTier and ip_forward.
// Keep the callback bounded; no route lookups or commands supplied by the Web UI.
Json mainRoutes(const string &family,bool &truncated) {
    try {
        std::istringstream in(run({"ip",family,"route","show","table","main"},2));
        Json routes=Json::array();
        string line;
        size_t bytes=0;
        while (std::getline(in,line)) {
            line=trim(line);
            if (line.empty()) continue;
            bytes+=line.size();
            if (routes.size()>=128 || bytes>12288) { truncated=true;break; }
            routes.push_back(line);
        }
        return routes;
    } catch (const Error &) { return nullptr; } // Distinguish unavailable from empty.
}
Json inBr0(const string &dev) {
    if (dev.size()<3 || dev.size()>=16 || dev.substr(0,2)!="zt" ||
        dev.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789")!=string::npos) return nullptr;
    std::error_code ec;
    string net="/sys/class/net/";
    if (!fs::is_directory(net+dev,ec) || !fs::is_directory(net+"br0/brif",ec)) return nullptr;
    bool member=fs::exists(net+"br0/brif/"+dev,ec);
    if (ec) return nullptr;
    return member;
}
Json networkStatus(const Json &n,size_t &remaining,bool &truncated) {
    const string dev=n.at("portDeviceName");
    Json routes=Json::array();
    if (n.contains("routes")) for (const auto &route:n.at("routes")) {
        if (!remaining) { truncated=true;break; }
        routes.push_back({{"target",route.at("target")},{"via",route.at("via")},{"metric",route.at("metric")}});
        --remaining;
    }
    return {{"id",n.at("id")},{"name",n.at("name")},{"status",n.at("status")},{"dev",dev},
            {"ips",n.at("assignedAddresses")},{"bridge",n.contains("bridge")?n.at("bridge"):Json(nullptr)},
            {"inBr0",inBr0(dev)},{"routes",routes}};
}
