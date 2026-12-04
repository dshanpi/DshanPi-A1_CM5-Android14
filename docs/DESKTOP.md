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

当前未默认启用实验性的外接屏桌面模式。Windows 式屏幕排列、鼠标跨屏、窗口跨屏拖动和每屏独立缩放尚未实现/验证。Smart Dock 本身也不能替代系统显示管理。

DocumentsUI 等应用可能主动隐藏第三方悬浮窗，属于其自身行为。
