# CM5 桌面

预装上游 Smart Dock 1.15.0，保留 F-Droid 签名和普通应用 UID。Launcher3 保留作为恢复桌面。

CM5 专用 framework overlay 在启动时打开自由窗口和多窗口支持。仅在 userdebug/eng 变体中，`cm5-desktop-init` 在 `sys.boot_completed=1` 后执行一次：

- 新安装时写入深色、48dp 底栏、横屏、鼠标键盘使用的桌面预设；已有 Smart Dock 配置会保留。
- 设定默认 HOME、自由窗口、允许调整应用窗口，授予桌面已使用的悬浮窗、使用统计和设置权限。
- 启用 Smart Dock 的辅助功能服务，合并已有服务列表。
- 启用系统手势导航 overlay，解决原系统底部任务栏露出的白边。

首次配置备份及完成标记在 `/data/system/cm5-desktop/`。后续启动不反复覆盖用户选择。该初始化过程使用 SDK 现有的工程调试 su 域；没有新增 SELinux 放行规则，也不关闭系统 Enforcing。正式 user 发行版需要改为经过权限审查的系统初始化实现。

在当前 r0 板上验证了脚本首次执行、重复执行跳过、原有偏好保留和默认 HOME；这不替代 r2 清除 userdata 后首次开机的验收。

## 显示输出

设置 `vendor.hwc.enable_display_configs=true` 暴露硬件支持的显示模式，并将 HDMI-A-1、DP-1 的默认分辨率策略设为 `Auto`。新装系统由 HWC 根据 EDID 选择模式；已有 userdata 的持久化分辨率可能覆盖这些默认值。

R4 源码新增平台签名的 `CM5Display` 系统应用。R3 及更早发布镜像不包含以下新功能。

### 使用

打开应用列表中的 **CM5 显示设置**，或系统设置的显示页面入口，先选择屏幕，再操作：

- **分辨率与刷新率**：外屏支持自动首选模式和显示器提供的手动模式。内屏使用面板固定时序。
- **界面缩放**：只改变所选屏幕的文字和图标大小；提供恢复系统默认选项。
- **打开此屏幕桌面**：内屏继续使用 Smart Dock；外屏使用 CM5 应用桌面，应用按所在屏幕启动，可选窗口或全屏。

分辨率与缩放变更均需在 20 秒内确认，否则恢复原配置。倒计时由独立于 Activity 的控制器管理，界面重建不会丢失；未确认配置先写恢复记录，系统应用进程重启后恢复。拔出正在预览的屏幕不会确认变更，重连使用已确认配置。

设置按 Android `Display.getUniqueId()` 保存，不绑定易变的逻辑 display ID。此 Rockchip SDK 物理显示标识通常对应连接器端口（例如 `local:1`），不是显示器 EDID 序列号；同一接口更换显示器时，已保存的手动模式不可用会回退到自动。

### 系统集成

- 使用 Android Display API 选择 EDID 首选模式；HWC 不支持 boot-mode 查询时，采用其模式列表中的首选项。Rockchip `GetDisplayConfigs` 将 EDID preferred 放在首位。
- 打开外屏系统装饰、自由窗口和本地输入法策略；CM5 framework overlay 指定 `org.dshanpi.display` 为 secondary HOME，保留原 Smart Dock 签名和内屏 HOME。
- 缩放通过 `setForcedDisplayDensityForUser` 写入指定屏幕，已确认偏好在启动与重连时恢复。
- 只管理实体内屏和外接屏，不操作投屏/应用虚拟显示。无新增 SELinux 放行，保持 Enforcing。
- 应用使用系统持久进程保证未确认设置的恢复；接口没有导出的控制服务或可任意写设置的广播入口。

鼠标采用 Android 14 桌面模式的外屏路由，内屏可触摸操作。这一版没有 Windows 式屏幕排列、连续鼠标跨屏、拖动窗口跨屏，也没有镜像/扩展切换或更改主屏的 UI。某些 singleTask 应用只能保留一个实例，在另一屏启动可能移动已有任务；不支持调整尺寸的应用应选全屏。

### 已完成的实板检查

在 r0 样机临时启用完整 HWC 模式列表、安装同源平台签名应用并使用可撤销的 framework 资源覆盖测试：

| 检查 | 结果 |
|---|---|
| EDID 模式列表 | HDMI 暴露 20 个模式，首选 2560×1440 @ 60 Hz |
| 自动分辨率 | DRM 实际输出从 1920×1080 切为 2560×1440 @ 60 Hz |
| 独立 HOME | HDMI 上存在独立 `type=home` 任务，内屏继续自身活动 |
| 外屏应用启动 | 从外屏图标打开计算器，任务位于外屏；内屏显示设置不移动 |
| 独立缩放 | 外屏 240→266 dpi，内屏保持 1024×768、160 dpi |
| 缩放超时 | 未确认自动恢复外屏 240 dpi |
| 缩放确认 | 266 dpi 保存，控制器进程重新启动后保留 |
| 分辨率超时 | 手动 1920×1080 @ 60 Hz 实际生效，超时恢复 2560×1440 @ 60 Hz |
| 未确认时进程重启 | 恢复原分辨率，保留先前已确认的外屏缩放 |
| 实际固件资源重载 | 临时挂载本次生成的 vendor framework RRO，重启 Android framework 后内屏自动启动 Smart Dock、HDMI 自动启动 CM5 HOME |

SDK 将 `DEVICE_PACKAGE_OVERLAYS` 编译为 `vendor/overlay/framework-res__auto_generated_rro_vendor.apk`，因此包内校验检查这份实际 RRO，不能只检查原始 `framework-res.apk`。仅通过 shell 创建的动态资源覆盖不能代替该项启动验证。

整包冷启动、首次启动设置入口、HDMI 物理拔插、外屏输入法和多应用长期使用仍需完整固件验收。用户本轮选择只测试 HDMI，DP 接口没有连接实测，不将共用代码适配写成 DP 验收通过。

DocumentsUI 等应用可能主动隐藏第三方悬浮窗，属于其自身行为。
