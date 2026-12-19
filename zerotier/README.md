# ZeroTier One 1.16.2 · RT-AC86U ARM64 测试版 R2

这是按 RT-AC86U 的 ARMv8-A 环境，从 ZeroTier 官方稳定版源码交叉编译的独立节点程序，不是官方预编译文件，不是固件、Linux 内核或 Koolcenter 软件中心插件。**不能上传到软件中心安装，也不要覆盖 /koolshare/bin。** 没有自启动、自动更新、配置迁移、Web 管理界面或额外 NAT/防火墙规则。此归档不含真实节点配置、账户、密钥、Planet 或 Moon。

## R2 与 R1 的区别

- TCP 管理 API 及启动时的临时 TCP 端口探测仅绑定 `127.0.0.1` 和 `::1`。本机 CLI 仍需认证，`allowManagementFrom` 不能开启外部 TCP 监听。远程管理请先通过受信任的 SSH 连接登录设备，在设备上执行 CLI。
- UDP 数据通信仍按上游逻辑选择网卡和端口，默认主端口为 9993。连接其他 Moon 不需要对外开放 TCP 9993。若设备自身担任 Moon，需要让客户端能够访问它公布的稳定 UDP 端点；不要求套接字显示为 `0.0.0.0`。本补丁不调整防火墙、端口映射策略或转发规则。
- 两版 `-v` 均为 `1.16.2`，请对照仓库 `zerotier/SHA256SUMS` 的二进制摘要，不能仅凭版本号判断是否为 R2。R2 尚未完成真机验证，不代表已解决 `std::bad_alloc`。

## 文件与首次检查

- `bin/zerotier-one`：ARM64 静态可执行程序。`bin/zerotier-cli` 和 `bin/zerotier-idtool` 是同目录相对软链接。请用 tar 解压以保留权限和链接。
- `SHA256SUMS`：程序和随附文本的校验值。`source/`：Linux 交叉编译和隔离验证脚本；`licenses/`：相关许可文本。
- 已有 1.5.2 专用补丁 v1.0 与本包无关，不能用来安装 1.5.3 或本程序。

如果已将归档放在路由器上受限的临时目录，并从该目录解压，**进入归档解压后的顶层目录**，首次仅检查版本：

```sh
uname -m
./bin/zerotier-one -v
./bin/zerotier-cli -v
```

目标输出为 `aarch64`、`1.16.2`、`1.16.2`。版本检查不启动服务。若固件中有 `sha256sum` 可执行 `sha256sum -c SHA256SUMS`，否则请先在 Mac 上用 `shasum -a 256 -c SHA256SUMS` 校验解压后的文件。不要对本程序使用旧插件的 LD_LIBRARY_PATH 或替换其动态库。

## R2 真机试运行的条件（尚未执行）

1. 保持 LAN SSH 连接，不依赖待测 ZeroTier 节点管理路由器。旧插件保持关闭，核对开关、进程、9993 端口和其他自启脚本，禁止新旧实例共用身份同时运行。不要删除原配置、残留 PID 或备份。
2. 确认备份可恢复。在路由器上另建仅管理员可读写的临时目录（umask 077），**在设备本地**复制原 identity.public、identity.secret、authtoken.secret、planet、moons.d、networks.d 及必要的 local.conf。先确认目录中没有指回生产目录的软链接。不要把密钥发送到聊天或打入归档。不要直接使用生产目录，不要复制运行中的 PID、端口文件和控制器数据。
3. 必须指定独立的绝对配置目录。上游默认目录不是 Koolcenter 目录，不带参数直接启动可能产生另一个节点。只在确认临时目录、身份和接入授权后，以下为**手动前台测试**命令（`ZT_TRIAL` 须事先设为已准备好的独立测试目录）：

```sh
( : "${ZT_TRIAL:?请先设置测试目录}"; case "$ZT_TRIAL" in /tmp/*) ;; *) exit 1;; esac
  [ -s "$ZT_TRIAL/identity.secret" ] && [ -s "$ZT_TRIAL/planet" ] &&
  exec ./bin/zerotier-one -p9993 "$ZT_TRIAL" )
```

在第二个 LAN SSH 会话的同一包目录中设置相同变量，执行 `./bin/zerotier-cli "-D${ZT_TRIAL:?}" info`、`./bin/zerotier-cli "-D${ZT_TRIAL:?}" listnetworks` 和 `./bin/zerotier-cli "-D${ZT_TRIAL:?}" listmoons`。正常组网会创建临时虚拟网卡，并可能按原有设置添加路由。只有在原节点 ID、网络 OK、原虚拟 IP、双向访问以及所需的 LAN 转发均通过验证后，才可考虑长期替换。`ONLINE` 不代表已可转发。检查 `/proc/meminfo` 中 CommitLimit 与 Committed_AS 的差额、进程线程数及日志，观察至少 30–60 分钟并覆盖平常业务负载。无需更改全局 overcommit、Swap 或固件配置。

结束：在前台按 Ctrl+C，确认进程、测试网卡和相关端口已经释放，核对路由恢复。确认旧配置未受影响后再决定是否恢复原服务（原服务自身存在不稳定问题）。不要在测试进程运行时删除临时目录。测试结束后应清理临时密钥副本。正式部署和 Web 集成另行确认。

## 构建依据

- 上游：[ZeroTierOne 1.16.2](https://github.com/zerotier/ZeroTierOne/releases/tag/1.16.2)，[对应完整源码](https://github.com/zerotier/ZeroTierOne/tree/fc5c3ec22090b5b2a0f274e863651fe9ca489bf4)。使用上游 Linux Makefile，不包含 nonfree 控制器。R2 对 `service/OneService.cpp` 的全部修改见 `source/loopback.patch`，同样遵循 MPL-2.0（见 `licenses/LICENSE-MPL.txt`）。源码下载地址、哈希与编译参数见 `source/build.sh`，可免费获取源码并应用补丁。
- Bootlin AArch64 musl stable 2025.08-1，GCC 14.3.0、musl 1.2.5。ARMv8-A+crypto、静态链接、无动态解释器、非可执行栈。按照上游 1 MiB 线程栈建议设置 ELF 栈参数；将本地控制接口的两个 HTTP 工作池各限制为 2 个工作线程，不是限制转发线程。关闭每对端指标采集、SSO 和外部遥测导出；保留原协议、TAP、Moon、Planet 和上游端口映射功能。需要浏览器 SSO 的网络不适用。没有修改加密、身份或协议实现。
- 上游默认的嵌入式构建不附带软件中心脚本或控制器。本包是节点客户端，用于连接已有网络。

## 重建与隔离测试（仅 Linux x86_64 构建机）

需要 curl、make、patch、tar、xz、binutils、file、sha256sum、Python 3、qemu-aarch64-static、iproute2（含 ss）、strace、ping、unshare、nsenter 及 /dev/net/tun。使用允许网络命名空间及进程跟踪的独立测试环境。以下命令从解压后的包目录执行；如果从 Git 仓库执行，先进入 `zerotier/` 并去掉命令中的 `source/` 前缀。用全新构建目录，构建脚本拒绝复用旧的工具链目录和目标文件。

```sh
work=$(mktemp -d)
sh source/build.sh "$work"
sh source/verify.sh "$work/out/zerotier-one"
# 下列命令需测试机具备 root 及创建网络命名空间的权限
unshare -mnfp --mount-proc --kill-child python3 -B source/test_bind.py "$work/out"
unshare -mnfp --mount-proc --kill-child python3 -B source/lab.py "$work/out"
# 仅在上述测试通过后打包，输出文件必须不存在
python3 -B source/test_package.py "$work/out/zerotier-one"
python3 -B source/package.py "$work/out/zerotier-one" "$work/ZeroTier-1.16.2-RT-AC86U-arm64-r2.tar.gz"
```

`test_bind.py` 同时检查固定及随机端口、启动时的 TCP 监听调用、本机管理 API 认证、非回环地址拒绝连接及 IPv4/IPv6 UDP 主辅端口。`package.py` 只接受与参考 R2 摘要完全相同的二进制；如自编译结果不同，请先检查差异，不要直接更新摘要。包根目录的 `SHA256SUMS` 校验所有普通文件（自身除外），`source/SHA256SUMS` 仅固定核心程序摘要。

可设置 `QEMU` 为模拟器绝对路径。`lab.py` 的可选第二参数是独立旧版测试目录，其下须有原版 `koolshare/bin` 与 `koolshare/lib`；脚本不需要生产配置。测试用零外网的两个网络命名空间、veth 和 TAP，临时生成本地 Planet、Moon 与身份，验证 ad-hoc IPv6 通信、24 次 CLI 调用、重新启动后的身份、网络、地址与通信。可选旧版对照从 1.12.2 切换到本程序。实验中的 `-U` 仅用于隔离测试，不是部署要求。`-r 4.1.27` 仅模拟 uname 报告值，系统调用仍由 Linux 构建机内核处理。该测试不能证明真机内存占用、固件系统调用兼容性、自建控制器授权或长期稳定性。
