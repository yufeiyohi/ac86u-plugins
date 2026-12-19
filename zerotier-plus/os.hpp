// Linux helpers for the short-lived router control process. No shell command interpolation.
#pragma once
#include <algorithm>
#include <arpa/inet.h>
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <poll.h>
#include <sstream>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/sysinfo.h>
#include <sys/wait.h>
#include <unistd.h>
#include <nlohmann/json.hpp>

namespace fs = std::filesystem;
using std::string;
using std::to_string;
using Args = std::vector<string>;
using Json = nlohmann::json;
using Clock = std::chrono::steady_clock;
const string app = "/koolshare/ztplus/", core = app+"ztplus-one";
const string base = "/koolshare/configs/ztplus/", home = base+"home", runtime = "/tmp/.ztplus/";
const string old = "/koolshare/configs/zerotier-one";

struct Error { string text; };
void require(bool ok, const string &msg) { if (!ok) throw Error{msg}; }
bool hexId(const string &s, size_t n) {
    return s.size()==n && s.find_first_not_of("0123456789abcdef")==string::npos;
}
string trim(string s) {
    while (!s.empty() && (s.back()=='\r'||s.back()=='\n'||s.back()==' ')) s.pop_back();
    return s;
}
void privateDir(string path) {
    if (path.back()=='/') path.pop_back();
    struct stat st{};
    require((mkdir(path.c_str(),0700)==0 || errno==EEXIST) && lstat(path.c_str(),&st)==0 &&
            S_ISDIR(st.st_mode) && st.st_uid==0 && !(st.st_mode & 0077), "私有目录不存在或权限不安全");
}
void lockData() {
    privateDir(base);
    privateDir(runtime);
    // Held until process exit, never inherited by the daemon or another command.
    int fd=open((base+".lock").c_str(),O_RDWR|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0600);
    require(fd>=0 && flock(fd,LOCK_EX|LOCK_NB)==0,"有其他操作正在进行，请稍后重试");
}
string readFile(const string &path, size_t limit=1024*1024) {
    struct stat st{};
    int fd=open(path.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    require(fd>=0,"无法读取必要文件");
    string out;
    char buf[4096];
    ssize_t n=0;
    bool ok=fstat(fd,&st)==0 && S_ISREG(st.st_mode) && st.st_size>=0 && size_t(st.st_size)<=limit;
    while (ok && (n=read(fd,buf,sizeof(buf)))>0) {
        out.append(buf,n);
        ok=out.size()<=limit;
    }
    close(fd);
    require(ok && n==0,"文件格式或大小不符");
    return out;
}
string optionalFile(const string &f) {
    return fs::exists(f) ? trim(readFile(f)) : "";
}
void save(const string &path,const string &data,mode_t mode=0600) {
    string tmp=path+".tmp";
    fs::remove(tmp);
    int fd=open(tmp.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,mode);
    require(fd>=0,"创建文件失败，请检查可用空间");
    size_t done=0;
    while (done<data.size()) {
        ssize_t n=write(fd,data.data()+done,data.size()-done);
        if (n<=0) break;
        done+=n;
    }
    bool ok=done==data.size() && fsync(fd)==0;
    if (close(fd)!=0 || !ok || rename(tmp.c_str(),path.c_str())!=0) {
        fs::remove(tmp); throw Error{"保存失败，原文件未替换"};
    }
}
[[noreturn]] void execute(const Args &args,int output) {
    int nullfd=open("/dev/null",O_RDWR);
    if (nullfd<0 || dup2(nullfd,0)<0 || dup2(output,1)<0 || dup2(nullfd,2)<0) _exit(125);
    if (nullfd>2) close(nullfd);
    if (output>2) close(output);
    std::vector<char*> av;
    for (auto &s:args) av.push_back(const_cast<char*>(s.c_str()));
    av.push_back(nullptr);
    execvp(av[0],av.data());
    _exit(127);
}
string run(const Args &args, int seconds=4) {
    int p[2];
    require(pipe2(p,O_CLOEXEC)==0,"无法创建管道");
    pid_t child=fork();
    if (!child) { close(p[0]); execute(args,p[1]); }
    close(p[1]);
    if (child<0) { close(p[0]); throw Error{"内存不足，无法启动子进程"}; }
    string output;
    auto end=Clock::now()+std::chrono::seconds(seconds);
    int code=0;
    bool exited=false;
    pollfd poller{p[0],POLLIN,0};
    while (Clock::now()<end && output.size()<1024*1024) {
        char buf[4096];
        int ready=poll(&poller,1,100);
        if (ready<0 && errno!=EINTR) break;
        if (ready<=0) continue;
        ssize_t n=read(p[0],buf,sizeof(buf));
        if (n>0) { output.append(buf,n); continue; }
        if (waitpid(child,&code,WNOHANG)==child) { exited=true; break; }
        usleep(5000);
    }
    close(p[0]);
    if (!exited) { kill(child,SIGKILL); waitpid(child,&code,0); }
    require(exited && WIFEXITED(code) && WEXITSTATUS(code)==0,"命令失败或超时："+fs::path(args[0]).filename().string());
    return trim(output);
}
string digest(const string &path) {
    require(fs::is_regular_file(fs::symlink_status(path)),"校验对象不是普通文件");
    string text=run({"/usr/sbin/openssl","dgst","-sha256",path});
    auto hash=text.substr(text.find_last_of(' ')+1);
    require(hexId(hash,64),"SHA256 不可用");
    return hash;
}
void checkCore() {
    require(digest(core)==trim(readFile(app+"core.sum",128)),"核心校验失败，已阻止运行");
}
long field(const string &file, const string &key) {
    std::ifstream in(file);
    string word;
    while (in>>word) {
        long value;
        if (word==key && (in>>value)) return value;
        std::getline(in,word);
    }
    return -1;
}
long uptimeSec() {
    struct sysinfo info{};
    require(sysinfo(&info)==0,"未能读取系统运行时间");
    return info.uptime;
}
