# R3 摄像头工程镜像

2026-12-04 完成 Android 编译、Rockchip 整包封装、包内验证与本机下载校验。本镜像尚未刷入样机，不能据此宣称所有外设已验收。

下载：[R3 Release](https://github.com/dshanpi/DshanPi-A1_CM5-Android14/releases/tag/android14-r3-20261204)。发布附件为 ZIP 压缩包（899192145 字节），解压得到下表的整包镜像。ZIP SHA256：`f16dc9efd40f58390adf6b6804a08c90661cfd8c39abe701a1c77ad4e2f769fc`。

烧写步骤统一参照 [官方 eMMC 烧写教程](https://wiki.dshanpi.org/docs/DshanPi-A1_CM5/QuickStart/FlashEMMC)。RKDevTool「升级固件」选择解压后的 `.img`。附件 `SHA256SUMS.txt` 同时列出压缩包与原始镜像校验值。

| 项目 | 值 |
|---|---|
| 构建目标 | `rk3576_cm5-userdebug` |
| 构建时指定的编号 | `cm5_20261204_r3` |
| 源码与校验脚本提交 | `e700a075d11e8a7e53e369a910e0cc7054eb107a` |
| 文件 | `update-cm5-android14-r3-camera-20261204.img` |
| 字节数 | `3391851139` |
| SHA256 | `a33d49885a93d062bea79d9cfdee4dec80ec71098903f0bc8033fb1a969c6dbd` |
| 静态检查 | 103 项通过 |
| 整包解包与文件系统检查 | 80 项通过 |

2026-12-14 复查已解包的分区发现，增量构建沿用了旧属性，系统实际显示 `cm5_20261203`，vendor 增量编号为 `cm5_20261204_r2`。请用上表 SHA256 辨认镜像。

保留 R2 的 Smart Dock、自由窗口、HDMI/DP Auto 默认策略与 GT911 复位修正。新增 Buildroot RKAIQ 的 Bionic 移植、ISP39 参数/统计/Mesh 接口适配、匹配的 Android 相机桥接库，以及拍照切流时重新下发 ISP 模块使能位的修复。

在现有 r0 板上临时加载与本镜像完全相同的两份库，m00 OV13850 已验证系统相机预览、4096×3072 JPEG 保存、拍照返回预览。预览观察窗口约 30 fps，无 ISP 错误/丢帧；修复后未再观察到 AE 统计失效。测试结束恢复原库，SELinux 保持 Enforcing。库哈希见 [构建产物记录](isp-build-r3.json)，接口检查见 [UAPI 记录](isp-uapi-r3.json)。

验证覆盖 46 份适配文件、boot/recovery 内核及 DTB、分区容量、super 元数据与逻辑分区，并从实际 vendor 文件系统提取两份 ISP 库与构建产物逐字节核对。其余桌面、无线固件/模块和配置检查继续保留。super 以 raw 格式封装，镜像未进入 Git 源码历史。

尚待验收：R3 冷启动与首次配置、m01/m02、多路并发、录像、长时间运行与画质、Bay3D/YUVME 警告、AIC 无线深度休眠问题、蓝牙配对/音频、触摸与显示热插拔及其他外设。完整 Windows 式外屏排列、每屏缩放与跨屏拖拽仍未实现。

未执行刷机、重启或擦除。官方 RKDevTool 3.32「升级固件」已有 r0 成功记录；R3 仍需独立刷机验收。更多细节见 [ISP 移植](ISP.md) 和 [硬件状态](HARDWARE.md)。
