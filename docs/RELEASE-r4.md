# R4 多屏工程镜像

2026-12-04 完成 Android 编译、Rockchip 整包封装、111 项静态检查及 82 项包内检查。R4 整包尚未刷入样机，DP、物理拔插和冷启动不能据此判定通过。

| 项目 | 值 |
|---|---|
| 构建目标 | `rk3576_cm5-userdebug` |
| 构建时指定的编号 | `cm5_20261204_r4` |
| 源码与校验脚本提交 | `7b1e409212b851c61424d7c0f8105175a8315807` |
| 文件 | `update-cm5-android14-r4-display-20261204.img` |
| 字节数 | `3391851139` |
| SHA256 | `dfd0d0ae59f836b6addb5370d3deb0e620229e82c03446d52b923dbe856fecef` |

2026-12-14 复查已解包的分区发现，增量构建沿用了旧属性，系统实际显示 `cm5_20261203`，vendor 增量编号为 `cm5_20261204_r2`。请用上表 SHA256 辨认镜像。

保留 R3 摄像头库、板级及桌面集成。新增 CM5 显示设置、独立外屏 HOME、按所在屏幕启动应用、自动/手动分辨率、每屏缩放和 20 秒确认恢复。系统设置页面入口由系统应用注册，应用列表也提供独立入口。

在 r0 样机安装与整包相同的 APK，并临时挂载本次生成的 vendor framework RRO，完成 HDMI 2560×1440 @ 60 Hz 自动模式、1920×1080 手动切换及恢复、独立桌面/应用任务、独立密度保存与恢复。Android framework 重启后，内屏自动启动 Smart Dock，外屏自动启动 CM5 HOME。APK SHA256 为 `1d9703ed44a616bd57a1117f3376f444c86150457be42564cf66cfb09c011c6a`，测试期间保持 SELinux Enforcing。

样机的临时挂载不等同于刷入 R4，硬件重启会撤销挂载。完整验收仍需刷入后冷启动，检查系统设置入口、HDMI/DP 物理拔插、外屏输入法及长时间运行。本轮用户选择仅测 HDMI，DP 未实测。Windows 式排列、连续鼠标跨屏和窗口跨屏拖拽不在该阶段范围。相机及其他外设的剩余项目继承 [R3 发布记录](RELEASE-r3.md)。

详细行为见 [桌面说明](DESKTOP.md)，机器可读记录见 [release-r4.json](release-r4.json)。

烧写操作统一参照 [官方 eMMC 烧写教程](https://wiki.dshanpi.org/docs/DshanPi-A1_CM5/QuickStart/FlashEMMC)，RKDevTool「升级固件」选择 `.img`。R4 记录与 [已发布的 R3 Release](https://github.com/dshanpi/DshanPi-A1_CM5-Android14/releases/tag/android14-r3-20261204) 分开，R3 附件不包含本次多屏改动。
