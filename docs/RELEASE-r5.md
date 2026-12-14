# R5 无线休眠恢复候选镜像

2026-12-14 完成 Android 14 工程整包构建。目标是解决 CM5 从深度休眠唤醒后 Wi-Fi 和蓝牙同时失效的问题。**尚未刷入样机，恢复效果与待机功耗待测。**

| 项目 | 值 |
|---|---|
| 构建目标 | `rk3576_cm5-userdebug` |
| 底板模式 | USB1 Hub（`BOARD_MODE=usb`） |
| 构建编号 | `cm5_20261214_r5` |
| 源码 | [7d6fe0e](https://github.com/dshanpi/DshanPi-A1_CM5-Android14/commit/7d6fe0e8b15c8d023bf64b7be52cc634e99ca17c) |
| 文件 | `update-cm5-android14-r5-radio-20261214.img` |
| 字节数 | `3391851139` |
| SHA256 | `48efd6bf44e4d6983f18cba88dabf34fa0566d66228ed37e33901afecbc7c616` |

## 本次改动与检查

- 下载后重新计算镜像和 5 份配套记录的 SHA256，与构建机清单一致。RKFW 镜像末尾的 MD5 也已独立复核。
- USB1 模式的设备树反编译后，相比 R4 仅将 `rockchip,sleep-io-ret-config` 从 `0x08` 改为 `0x1c`。保留 VCCIO3，增加无线使能脚所在的 VCCIO2 和 SDIO、UART 所在的 VCCIO4。内核和三个 AIC 模块与 R4 一致，保留深度休眠。
- 修正增量编译沿用旧构建编号的问题。检查生成的版本属性和指纹，并从最终镜像解出 `super` 的 8 个逻辑分区，逐个比对 `build.prop`。
- 通过 143 项静态检查和 90 项整包检查。USB1 和 PCIe1 设备树分别通过 76 项检查。整包内启动和恢复分区的 DTB 以及两份资源中的 DTB 均与 USB1 版本一致。PCIe1 仅做了设备树检查。
- 与 [R4](RELEASE-r4.md) 解包记录对照，35 个受检文件的 SHA256 全部一致，包括 Smart Dock、CM5 显示设置、显示资源覆盖、相机库、OV13850 参数、无线固件和驱动。U-Boot 的 FIT 包含 ATF 和 OP-TEE，无需单独的 `trust.img`。

## 烧写与实板验收

整包使用展开后的 raw super。烧写前备份数据，核对 SHA256，按 [官方 eMMC 烧写教程](https://wiki.dshanpi.org/docs/DshanPi-A1_CM5/QuickStart/FlashEMMC) 在 RKDevTool「升级固件」中选择上述 `.img`。本页记录工程构建结果，GitHub Releases 上的 R3 附件不包含 R4、R5 改动。

1. 冷启动后核对 `adb shell getprop ro.build.version.incremental` 输出为 `cm5_20261214_r5`，并确认 SELinux 为 Enforcing。
2. 连接 Wi-Fi，开启蓝牙，按 [休眠前后检查](RADIO.md#休眠前后检查) 采集数据。预期 `retention` 为 `0000001c`。分别测试短时间、多轮和长时间深度休眠，核对唤醒后的扫描与网关连通性。
3. 单独测试蓝牙配对及音频，比较休眠功耗，检查以太网恢复。同步回归 HDMI 热插拔、外屏独立桌面、缩放和相机预览。DP 暂未实测。

完整构建信息见 [release-r5.json](release-r5.json)。
