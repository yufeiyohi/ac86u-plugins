# ZeroTier Plus 0.1.3 · RT-AC86U / Koolcenter HND

独立插件 `ztplus`，内含 ZeroTier 1.16.2 R2，无需另装核心。0.1.3 修复重启后 TUN 驱动未加载、透明代理在非本机地址使用 UDP 9993 导致启动误判的问题。核心和已有节点配置不变。

0.1.2 修复左侧「软件中心」重复打开插件的问题，并在「刷新状态」旁增加「← 返回软件中心」。两个入口都指向 `/Module_Softcenter.asp`，无需浏览器历史记录。

0.1.1 修复华硕导航和语言菜单布局，增加对等节点直连地址与可见公网 IP、路由表和桥接状态。**已在 RT-AC86U（Koolcenter 1.9.67）通过 SSH 执行包内安装脚本，依次完成 0.1.0 → 0.1.1 → 0.1.2 原地升级**，核心进程未重启，身份与配置保留，网络在线。浏览器自动化使用模拟固件环境，未在实机浏览器中完整验证手动上传流程及最终视觉效果。构建和发布不会连接路由器。

## 下载安装

在 [Releases](https://github.com/yufeiyohi/ac86u-plugins/releases) → **Assets** 下载对应版本的 `ztplus_<版本>_hnd.tar.gz`，核对同名 `.sha256`。在局域网打开 Koolcenter → 软件中心 → 离线安装，选择原始 **`.tar.gz`**，不解压，不选 Source code、校验文件或独立 R2 归档。升级前确保有备份和备用管理通道。升级后强制刷新页面，核对插件版本、节点、网络及路由。已迁移的 Plus 不需要重新安装原插件或再次迁移。

## 行为与限制

- 目标为 RT-AC86U、aarch64、HND 软件中心，现有 ZeroTier 插件 1.5.2 / 1.5.3 的迁移场景。不是全新节点向导。原版与 Plus 可同时保留，但不可同时运行。首次安装本身不导入、不启动，不默认开启守护、自启或 LAN 转发。重新安装保留旧的 Plus 配置，**包括原来保存的开机设置**。
- `/koolshare/ztplus` 放短时运行的静态 ARM64 控制程序 `ctl` 和独立核心 `ztplus-one`；`/koolshare/configs/ztplus` 是私有数据（目录 0700），`home`、`backup` 分离。`/tmp/.ztplus` 仅存运行意图、限频及规则状态。Web 入口为 `Module_ztplus.asp`，`ztplus_config` 只接受数字回调 ID 和单条白名单命令。依赖固件管理界面的鉴权，**不要向公网开放管理页**。
- 首次迁移仅读取原插件 `/koolshare/configs/zerotier-one`，复制身份、Planet、`moons.d/*.moon`、网络加入文件及安全的网络本地设置。不复制 API Token、PID、端口、缓存、控制器或插件脚本。新 Token 由核心在本机生成。记录原始公有身份和 Planet 供比对与恢复。源目录存在自定义 `local.conf`、意外软链接或开启默认路由/全局路由/DNS 的网络设置时拒绝迁移。Plus 使用 `portMappingEnabled=false`，不改系统 overcommit、Swap、DNS 或全局转发开关。加入受信网络仍可能接受其管理的私网路由。
- 进程操作加排他锁。启动前检查原开关、现有实例、身份、核心校验、端口、TUN。用绝对路径、独立 home 和 `-p9993` 启动；读取 `/proc` 校验可执行文件和完整参数，不向迁移的 PID 文件或同名进程群发信号。仅用 TERM 停机。R2 TCP 管理接口仅回环，UDP 仍用于组网。旧插件不是本插件控制的服务；若用户另行打开原版，Plus 在下次巡检检测到冲突会停止自身，不能拦截从外部强行启动的原版。
- 手动启动、开机自启和守护恢复共用同一套检查。若 TUN 缺失或驱动尚未就绪，调用固件的 `/sbin/modprobe tun`，等待并验证 `/dev/net/tun` 是可打开的 `10:200` 字符设备。拒绝异常节点和软链接，不手工创建设备、不卸载驱动。仅查看状态不会加载驱动。
- 判断 UDP 9993 占用时，检查 IPv4 接口地址和内核 `local` 路由表，包括只通过本地路由声明的地址或网段。仅对确认非本机的单播 IPv4 地址放行，最终仍由 R2 实际绑定。无法核实、本机地址、通配地址、UDPv6 或 TCP 监听占用时仍拒绝启动，不停止其他服务或更改端口。
- `S97ztplus.sh` 处理开机、关机，`N97ztplus.sh` 处理 NAT 重建。启动时通过 `cru` 注册每分钟的短时任务，无常驻管理服务。只有明确启用恢复且服务应运行、进程已消失时才重试，15 分钟最多 3 次，随后锁定到人工复位或手动启动。不会因海外丢包、节点 OFFLINE、RELAY、延迟或单次 CLI 失败重启。手动停止撤销本轮运行意图；若不希望下次开机恢复，另行关闭开机启动。
- Web 提供运行概览、网络与 LAN、路由表、Moon / Planet、迁移与维护。按需查询状态，最多展示 128 个对等节点。`CommitLimit - Committed_AS` 是承诺额度余量，不是物理空闲内存。ONLINE、DIRECT、CLI 成功都不保证业务可达。`orbit` 仅表示请求被接受，未取得世界定义前可能还不在 `listmoons` 中。1.16.2 的 `/moon/{id}` 只支持 10 位十六进制字符串；16 位文件 ID 必须以前 6 位零补齐，插件调用 CLI 时去掉这 6 位。
- 仅在停机后上传可信的 Planet 或 Moon 二进制（不是 JSON、私钥或密钥包）。由上游 World 解析器验证类型与结构，**不能凭文件结构验证新信任根的来源**。World 经软件中心的 `/_upload` 临时区传入，处理后移除临时文件。可单独恢复迁移时的 Planet。快照在停机时创建，本地只保留一份，包含身份私钥及 Plus 设置，不含运行期令牌和程序。新快照覆盖旧快照，恢复后不自动启动。请另行做好可信的离机备份；不得上传私钥到聊天、代码库或 Web 下载目录。
- IPv4 转发仅针对一个状态 OK、具备 IPv4 前缀（/8–/30）的网络，使用首个 IPv4 子网和当前 `br0` LAN 子网。拒绝重叠网段，要求固件已启用 `ip_forward`。路由模式保留源地址且需要回程路由；NAT 模式额外对该源网段到 LAN 做 MASQUERADE。需信任该网络成员并配置控制器端 LAN 路由。`ZTP_FWD`、`ZTP_NAT` 是保留链名，依赖固件 iptables 的 `-S`、`-C`、state 和 MASQUERADE。关闭只移除 Plus 的规则，**不阻断固件本已允许的访问**。不添加到 INPUT 的规则，不开放 TCP 9993，不修改默认策略。页面的规则标志表示上次应用情况，不等于实时流量检测。

## 查看地址、路由与桥接

- 「运行概览 → 对等节点」的**当前直连地址**是 R2 首选活跃路径的物理 IP 和端口（IPv6 用方括号）；**公网 IP** 是活跃路径中可见的公网候选，优先首选路径，其次取其他活跃路径中的一个。它不保证从公网可达，可能被多台主机共用。中继、过期或未观测到的地址显示 `—`。节点 ID 才是稳定标识；`listpeers` 不提供可靠的对端虚拟 IP/主机名映射，不查询外部服务或控制器。
- 「路由表」分别显示 `listnetworks` 中的管理路由与 `ip -4/-6 route show table main` 的只读快照。标注经本机的管理路由和主表中的重复目标；不推断最终选路，不包含其他策略表。每次刷新最多展示 128 条管理路由，主表按地址族各最多 128 行、12 KiB，超限提示截断。读取失败与空表分别提示，核心停止时仍可查看主表。地址和路由含网络拓扑，分享截图前请脱敏。
- 「网络与 LAN」分别展示控制器 `bridge` 授权和本机接口在 `br0` 的成员状态。Active Bridge 允许转发其他 MAC 的以太网帧，不代表已建立 Linux 网桥。Plus 不执行二层桥接。三层访问需在远端有经此节点到 LAN 的路由；回程经过本机时优先路由模式，无法设置回程时才考虑 NAT。关闭仅撤销 Plus 规则，不会覆盖固件策略。

## 构建与验证

[core/](core/) 存放 R2 核心构建脚本、补丁、[校验值](core/SHA256SUMS)、许可和隔离测试，并非独立插件。`core/README.md` 是安装包随附的原始 R2 测试版说明，其中的旧仓库路径 `zerotier/` 现为 `zerotier-plus/core/`。构建插件请用下列命令。

Linux 构建机需要 `core/build.sh` 使用的 Bootlin AArch64 musl 工具链、Python 3.12+、Pillow、Node.js、静态 BusyBox、支持静态链接的宿主 GCC、iptables、iproute2 和 util-linux。浏览器测试另需 Chrome / Chromium、Python `websockets`。只在支持独立挂载、PID、网络命名空间和 `/dev/net/tun` 的隔离测试机上运行；浏览器在无外网的临时命名空间内使用本地测试页。不要在生产路由器执行构建或测试命令。

```sh
# 从仓库根目录执行。也可以直接复用已完成 R2 构建的绝对工作目录。
work=$(mktemp -d)
sh zerotier-plus/core/build.sh "$work"
sh zerotier-plus/core/verify.sh "$work/out/zerotier-one"
cd zerotier-plus
sh build.sh "$work"
python3 -B test_package.py
node --test test-ui.js
export QEMU=/usr/bin/qemu-aarch64-static
unshare -mnfp --mount-proc --kill-child python3 -B test_plugin.py
unshare -mnfp --mount-proc --kill-child python3 -B test_firewall.py
unshare -mnfp --mount-proc --kill-child python3 -B test_browser.py
```

- `build.sh` 复用已校验的 R2 工作树、Bootlin musl GCC、上游 World 头文件、`Utils.o` 和 nlohmann/json。`package.py` 钉住 R2 二进制 SHA256、白名单打包并拒绝覆盖已有输出。默认 `dist/ztplus_0.1.3_hnd.tar.gz`；新产物请指定未使用的第二参数路径或先将已有候选版归档到安全位置。同版本验证脚本默认读取 `dist` 中的标准文件名。
- `test_plugin.py` 使用新生成的测试节点、Planet、Moon 和隔离 TAP。安装脚本在 chroot 中执行；测试替换 `uname`、固件工具和回调、用 QEMU 包装 ARM 控制器并更新测试副本的控制器校验。原生子进程代理负责转发信号给 QEMU 中的包内 R2，代理的 RSS 不代表路由器的内存。仅测试副本使用这些适配，不改系统 binfmt。`test_browser.py` 模拟固件菜单初始化（含 `Loading` 与全局 `menu_hook`）和 HTTP 桥，转发到实际插件脚本。可选 `ZTP_ASUS_CSS` 指向本地测试目录内的 `index_style.css`、`form_style.css`、`element.css`、`softcenter.css`（平铺，不提交、不随包分发），验证语言下拉、导航分栏、五个标签以及侧栏和顶部按钮返回软件中心的行为。测试不能替代完整固件 JS 和真实浏览器验收。`test_firewall.py` 单独在新网络命名空间用真实内核 iptables、两端 veth 和 ICMP 检验规则、转发、NAT 及清理，要求测试命名空间 IPv4 转发已打开。该测试不模拟华硕硬件加速。
- 包中 `source/` 附 R2 补丁和来源说明，许可见 `licenses/`。原版软件中心代码和设备配置不打包。

## 发布规范

正式包由 [GitHub Actions](../.github/workflows/ztplus.yml) 从源码编译和测试，**不再从本地上传**。普通 PR（修改插件、R2 或工作流）和手动 Run workflow 只构建，成功后在当次运行的 Artifacts 保留 7 天；不会发布。试用时先解开 Actions 的外层 ZIP，内部 `.tar.gz` 不解压。正式下载请使用 Releases。

发布前置条件：管理员须为 `ztplus-v*` 配置并启用**两套独立的标签 rulesets**：创建规则仅允许仓库管理员和 Deploy keys 绕过；另一套规则禁止更新和删除标签，绕过列表必须为空（管理员也不能绕过）。GitHub 按部署密钥类别而非单把密钥授权，因此本仓库只应保留一把可信的可写部署密钥。工作流不会修改仓库设置。

新标签 push 在检出、构建前要求 `github.ref_protected` 为真，否则给出配置 rulesets 的错误并停止；PR 和手动构建不要求该标志，构建任务始终只有只读权限。**`ref_protected` 只能表明引用受保护，不能验证具体规则、启用状态或绕过权限是否符合上述要求**，仍须管理员核实。发布前后的标签复查不能替代禁止更新和删除的规则，也不能让远程检查与发布成为原子操作。

**自动打标签的一次性配置**：保护 `main`，必须通过 PR 合并，禁止强推和删除，不设绕过。Settings → Environments → `ztplus-release` 仅允许 `main` 分支，不允许标签或其他分支。为此仓库单独生成一对 Ed25519 密钥，公钥添加到 Settings → Deploy keys 并启用写权限；私钥只存为该环境的 `ZTPLUS_TAG_DEPLOY_KEY`，不使用账号私钥、个人 Token 或仓库级密钥。部署密钥能写入本仓库，不只限于标签，且不会自动到期。只允许可信人员合并，尤其要审核可用此环境的工作流。撤销时先删除对应的 Deploy Key，再移除创建规则里的 Deploy keys 例外和环境密钥；仍可由管理员手动打标签。

1. **合并递增版本的 PR 即表示确认发布**。仅在准备发布时递增 `version`（如 `0.1.9` → `0.1.10`）并同步页面版本，按上一份正式包的控制程序和页面哈希更新升级白名单。核实核心和脚本兼容性、原地升级和失败回退。`build/`、`dist/`、私有配置和设备数据不得提交。
2. PR 构建通过后由维护者合并到 `main`。[自动打标签任务](../.github/workflows/ztplus-auto-tag.yml) 要求合并提交的第一父提交是推送前的 `main`，双亲合并的第二父提交是 PR 最终提交，且 PR 最终提交的 `version` 与合并后相同。支持单父 squash 和普通双亲 merge；不满足这些条件的批量推送或多提交 rebase 不自动打标签。

   CI 须匹配精确运行名、PR 最终 SHA，且已有 PR 关联不得冲突。按运行 ID 和当前尝试号核验唯一成功的 `build` 及其产物上传步骤；该步骤名由 PR 编号和目标分支生成，PR 标题不能作为证据。更新的运行若归属不明，不回退到旧成功。版本未变或同一提交已打对应标签时跳过；直接推送、版本回退、标签冲突或检查失败不创建标签。

   只有独立的写入任务使用环境密钥。它通过临时 SSH agent 和固定的 GitHub 主机公钥连接，在临时裸仓库中获取 `main`，不检出或运行仓库代码。仅当获取到的提交和版本仍匹配时，才通过 SSH 非强制推送一个新标签并回读校验。若 `main` 已前进，须人工复核，禁止盲目重试。内置 `GITHUB_TOKEN` 创建的标签不会触发后续 push 工作流，不能替代部署密钥。

   **手动备用**：仅在自动任务未建标签、管理员已确认目标提交和测试结果时，从仓库根目录执行（`SHA` 为审核过的完整合并提交）：

   ```sh
   git switch main && git pull --ff-only && test "$(git rev-parse HEAD)" = "$SHA" &&
     tag=$(sh zerotier-plus/release.sh --tag) &&
     git push origin "$SHA:refs/tags/$tag"
   ```

3. 新建 `ztplus-v<版本>` 标签后，Actions 按事件 SHA 检出并核对 HEAD，重新构建该提交，核对源码、工具链与核心的 SHA256，运行打包、前端、QEMU、网络隔离和浏览器测试。只有标签匹配且测试通过，独立发布任务才会使用 GitHub 内置令牌创建 Release，以已测试的完整提交 SHA 作为 `--target`，说明中的源码链接也固定到该 SHA。创建前立即复查远程标签指向的提交；上传 `.tar.gz` 和 `.sha256` 后，再下载两者逐字节核验并再次复查标签。此阶段不使用部署密钥或路由器凭据。工作流不会合并 PR 或连接路由器。
4. 不移动旧标签，不覆盖已有 Release。失败时先检查 Actions 日志和现有附件；发布后复查失败可能已留下 Release，工作流不会自动删除或覆盖，须人工核查。如果只是网络故障且尚未创建 Release，可重新运行原任务。源码需要修改时请递增版本并使用新标签。

`sh zerotier-plus/release.sh --tag` 只计算标签名，`--check` 只检查已有包并打印摘要，两者都不上传。本地检查发布规则可用 `python3 -B zerotier-plus/test_release.py`（需要 PyYAML、Git、OpenSSH 客户端；标签测试只使用临时密钥和本地文件协议）；交叉编译仅在需要独立复现时使用上面的构建步骤。

## 经授权后的设备验收与回退

1. 用 LAN 管理通道，全程留有替代访问方式。先检查系统、软件中心、JFFS 空间（安装器要求至少 5 MiB 可用，还需预留备份及核心升级空间）、`cru`、`dbus`、`curl`、`/usr/sbin/openssl`、TUN、旧版开关和 9993 占用。核对完整安装包的 SHA256 后，按上文步骤安装。
2. **已有 Plus：** 标准 0.1.0、0.1.1 和 0.1.2 可直接升级至 0.1.3，标准 0.1.3 可重复安装，无需先卸载。安装器校验管理程序、页面、核心和脚本，在持锁期间仅替换管理程序及页面并更新版本记录，不改运行状态和网络设置。替换途中出错会尝试恢复旧程序和页面。非标准核心、改动过的文件或未知版本会拒绝覆盖；若异常中断后遗留 `/koolshare/.ztplus-install`，请先核查版本、暂存文件和备份，不要强行覆盖。

   **首次迁移：** 确认新插件安装后未启用。停用旧版且确认进程退出后，在「迁移与维护」首次导入，核对身份，再创建独立快照。保持开机、异常恢复和转发关闭，手动启动验证节点、地址、网络、Planet/Moon、管理监听与实际双向通信。其余开关分步验收，重启、NAT 和故障注入需另行确认。
3. 回退时先关闭 Plus 自启、关闭其 LAN 规则、停止并确认进程和端口释放，再决定是否恢复原版。原版存在已知不稳定记录，不能自动拉起。卸载仅移除 Plus 应用、菜单和启动项，保留私有配置和备份。若异常断电后存在 `.previous` 目录，先停机核对副本，不要直接删除或再次迁移。
4. 核心升级不经过 Web。仅管理员通过 LAN SSH 把**独立核验过、保持 R2 管理接口安全约束的兼容 ARM64 程序**放在私有路径 `/koolshare/ztplus/candidate`。停机后用 `/koolshare/ztplus/ctl core-update:<可信来源给出的64位小写SHA256>`，回退用 `/koolshare/ztplus/ctl core-rollback`。保留上一个核心。校验和版本检查不构成发布者认证，禁止执行未知来源的候选文件。能力测试使用测试替身验证切换，不代表另一个真实版本已验证。
