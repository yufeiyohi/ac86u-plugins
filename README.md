# ASUS RT-AC86U 插件与工具

这里按功能维护 RT-AC86U（HND、aarch64）相关源码、构建脚本和隔离测试。各目录可独立使用，不是整机固件。**不要把仓库 ZIP 或独立节点归档上传到软件中心。**

| 目录 | 用途 | 适用范围 |
|---|---|---|
| [zerotier-plus](zerotier-plus/) | ZeroTier Plus 独立软件中心插件，使用 R2 核心 | RT-AC86U HND，已验证 0.1.0 → 0.1.1 → 0.1.2 真机原地升级；首次迁移需停用旧版 |
| [zerotier](zerotier/) | 从官方源码交叉编译的 ARM64 独立节点 | 1.16.2 R2，管理接口限本机；UDP 通信保持上游逻辑。独立测试版，不是软件中心安装包 |
| [zerotier-repair](zerotier-repair/) | 旧插件启停、状态与回滚脚本 | 仅 Koolcenter HND 1.5.2，**不适配 1.5.3**，不能用于安装新版核心 |

[R1 基线](https://github.com/yufeiyohi/ac86u-plugins/tree/0474ea1bd6f85ae63353a2cc3c3a0eab5a0a76ed/zerotier) 仅供对照。R1 和 R2 共用上游版本号，请通过 [R2 二进制校验值](zerotier/SHA256SUMS) 区分。

## 下载和安装 ZeroTier Plus

从 [GitHub Releases](https://github.com/yufeiyohi/ac86u-plugins/releases) 的 **Assets** 下载 `ztplus_<版本>_hnd.tar.gz`。核对同名 `.sha256` 后，打开 Koolcenter → 软件中心 → 离线安装，选择原始 `.tar.gz` 文件，不解压。不要选择 GitHub 自动生成的 Source code 压缩包。首次迁移和可直接升级的版本见 [安装说明](zerotier-plus/README.md)。

维护者请看 [ZeroTier Plus 发布规范](zerotier-plus/README.md#发布规范)：PR 由 GitHub Actions 试编译，只有推送匹配版本的新 `ztplus-v*` 标签才会自动上传正式包及 SHA256 校验文件。

## 使用边界

- 先确认路由器的型号、架构和插件版本，再阅读对应目录说明。不要让两个进程同时使用同一节点身份。
- Git 保存源码、脚本、文档、补丁、许可和测试。编译后的 Plus 安装包及校验文件随版本发布到 Releases，不提交到源码目录。离线构建输入、工具链和设备专用脚本仅在本地保留。
- 不提交真实网络配置、节点身份、管理令牌、SSH 配置、设备日志或备份。测试使用临时合成节点，厂商插件测试样本需单独准备。
- 构建、硬件试运行、正式安装是独立步骤。这里没有自动部署任务，不更改全局内存策略。Plus 的 LAN 转发和 NAT 默认关闭；仅显式开启后管理插件专属规则。
