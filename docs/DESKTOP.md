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

### 后续多屏适配范围

| 功能 | 已有基础 | 剩余工作 |
|---|---|---|
| 自动分辨率和刷新率 | Rockchip HWC 读取 EDID preferred mode，提供显示模式列表 | 验证 HDMI/DP 热插拔、模式切换失败回退、旧 userdata 的持久化配置 |
| 外屏独立桌面 | Framework 支持外屏系统装饰；Smart Dock 1.15.0 声明 `SECONDARY_HOME` | 联调外屏 HOME、应用启动目标、任务焦点和输入法，不只打开开发者选项 |
| 每屏界面缩放 | WindowManager 的 `setForcedDisplayDensityForUser` 接收 display ID | 加入每屏设置入口和持久化，区分逻辑 DPI 与物理输出分辨率 |
| 镜像/扩展和主屏选择 | 现有显示、窗口管理接口可作为基础 | 明确切换时任务迁移、内屏状态、断开外屏后的恢复行为 |
| 屏幕排列、鼠标连续跨屏和拖动窗口跨屏 | 当前版本没有完整可用的桌面交互 | 需要改造输入路由和窗口管理，并处理不同 DPI、坐标边界及应用兼容性 |

先完成自动模式、独立桌面和缩放，再做连续跨屏交互。不得把逻辑 display ID 硬编码为固定 HDMI/DP 编号；热插拔后应重新枚举并按稳定显示标识匹配。上述是实施范围，不代表 R2 已具备这些功能。

DocumentsUI 等应用可能主动隐藏第三方悬浮窗，属于其自身行为。
