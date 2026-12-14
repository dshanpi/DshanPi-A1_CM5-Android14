# DshanPi A1 CM5 Android 14

RK3576 CM5 核心板与官方底板的 Android 14 适配层，构建目标为 `rk3576_cm5-userdebug`。
本仓库包含板级源码、设备树、Android 产品配置、Smart Dock 桌面集成和构建/校验脚本。
需要配套的 Rockchip RK3576 Android 14 SDK；本仓库不包含完整 AOSP/厂商 SDK。

## 当前进度

- r0 整包已通过官方 RKDevTool 3.32「升级固件」刷入并启动 Android。
- 当前源码加入 GT911 复位极性修正、Smart Dock 1.15.0、首次启动桌面设置、自由窗口支持和显示器 EDID 模式选择。
- Buildroot RKAIQ 已重新编译为 Android/Bionic 库，并配套重编译相机桥接库。m00 OV13850 的系统相机预览、4096×3072 拍照与返回预览已通过临时加载实测；新整包冷启动及其他摄像头仍待验收，见 [ISP 记录](docs/ISP.md)。
- r3 摄像头整包已完成编译、103 项静态检查、80 项包内检查及本机 SHA256 校验，尚未刷机。文件信息见 [R3 发布记录](docs/RELEASE-r3.md)；历史版本见 [R2 记录](docs/RELEASE-r2.md)。
- R4 加入 CM5 显示设置、外屏独立桌面、按屏启动应用、每屏缩放及 20 秒确认恢复。HDMI 首选 2560×1440、独立应用任务、缩放与恢复已在 r0 样机增量验证；整包通过 111 项静态检查与 82 项包内检查。DP 和新整包冷启动仍待验收，见 [R4 记录](docs/RELEASE-r4.md) 和 [桌面说明](docs/DESKTOP.md)。
- R5 针对 AIC8800D80 深度休眠后 Wi-Fi 和蓝牙同时失效，增加 VCCIO2、VCCIO4 引脚保持，并解决增量构建沿用旧版本号的问题。工程整包通过 143 项静态检查与 90 项包内检查。实际唤醒效果与休眠功耗待实测，见 [R5 记录](docs/RELEASE-r5.md) 和 [无线验证方法](docs/RADIO.md)。

这是一份工程版适配，不能据此宣称所有外设、摄像头画质或 Windows 式多屏操作已经通过验收。

## 下载与烧写

镜像通过 [GitHub Releases](https://github.com/dshanpi/DshanPi-A1_CM5-Android14/releases) 发布。下载对应版本的 `.img.zip`，校验 `SHA256SUMS.txt` 后解压；烧写操作统一参照 [官方 eMMC 烧写教程](https://wiki.dshanpi.org/docs/DshanPi-A1_CM5/QuickStart/FlashEMMC)。使用 RKDevTool「升级固件」时选择解压得到的 `.img`，不要选择 ZIP。各版本的验证范围以其发布说明为准。

## 构建

先取得匹配的厂商 SDK，阅读 [构建说明](docs/BUILD.md)，再执行：

```bash
python3 /path/to/DshanPi-A1_CM5-Android14/apply-overlay.py /path/to/android-sdk --check
python3 /path/to/DshanPi-A1_CM5-Android14/apply-overlay.py /path/to/android-sdk
cd /path/to/android-sdk
CM5_BUILDROOT_RKAIQ=/path/to/BuildrootSDK/external/camera_engine_rkaiq/rkaiq \
BUILD_NUMBER=cm5_20261214_r5 JOBS=8 BOARD_MODE=usb \
    bash /path/to/DshanPi-A1_CM5-Android14/rebuild-cm5.sh
```

输出：`rockdev/Image-rk3576_cm5/update.img`。构建脚本不执行刷机。

## 文件

| 路径 | 内容 |
|---|---|
| `overlay/` | 相对 SDK 根目录的适配文件 |
| `source-manifest.json` | SDK 基线、每个源文件原始与目标 SHA256 |
| `baseline-commits.txt` | 厂商 SDK 子仓库提交 |
| `review.patch` | 可阅读的适配差异；应用请使用 `apply-overlay.py` |
| `rebuild-cm5.sh` / `package-cm5.sh` | 内核、Android 和 Rockchip 整包构建 |
| `verify-cm5.py` / `verify-package.py` | 源码/设备树、分区容量、包头和 super 几何校验 |
| `third_party/smartdock/` | 固定版本的上游对应源码 |
| `tools/camera/` | 传感器控制读取和彩条、CIF 原始帧诊断工具 |
| `tools/radio/` | 休眠前后检查与手动恢复工具 |
| `tools/isp/` | Buildroot RKAIQ 补丁、输入哈希清单与 Bionic/桥接库构建脚本 |

另见 [硬件状态](docs/HARDWARE.md)、[桌面说明](docs/DESKTOP.md)、[Buildroot ISP 来源](docs/ISP.md)、[无线休眠故障与恢复](docs/RADIO.md)。

## 许可证

仓库自有内容使用根目录许可证。来自 Linux、AOSP、Rockchip 和 Smart Dock 的文件保留各自版权及许可证，不因收录而重新许可。Smart Dock 的 APK 保留 F-Droid 签名，对应源码与许可证一并提供；厂商算法库仍需从配套 SDK 获取。
