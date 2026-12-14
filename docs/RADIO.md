# Wi-Fi / Bluetooth 休眠恢复故障

2026-12-04 在运行 r0 的 CM5 上观察到：

1. 开机初期 AIC8800D80 正常接收固件命令回复。
2. 内核约 33 秒进入 `suspend entry (deep)`，恢复约 41 秒时报告 `aicwf_sdio_wakeup: sdio wakeup fail`。
3. 随后扫描命令超时，驱动报告 `cmd queue crashed`；Android 扫描持续返回 `Device or resource busy`。
4. 蓝牙 UART 可以打开，但 HCI 初始化超时，Bluetooth 进程在 `starting HciHalHidl` 断言退出。

开关 Wi-Fi / 蓝牙未恢复，单独重载模块也未恢复。仅对已经核实承载 AIC 的 `2a320000.mmc` SDIO 控制器重新绑定，再加载三个 AIC 模块，恢复了 Wi-Fi 连接和蓝牙 ON。Wi-Fi 对网关的 4 个 ping 全部返回；对构建主机的 5 个 ping 也全部返回，但后者延迟较高。蓝牙恢复后保持 ON 超过一分钟，未进行配对和音频验收。

当前结论是 **深度休眠后的无线芯片/SDIO 恢复失败**。具体供电、时钟及驱动恢复责任点尚未确定；不能据恢复成功宣称已经修好休眠。r2 桌面固件目前没有加入该问题的永久修复。

临时恢复工具保留相同操作顺序、设备身份校验及原开关状态恢复：

```bash
adb push tools/radio/recover-aic.sh /data/local/tmp/
adb shell su 0 sh /data/local/tmp/recover-aic.sh
```

它会暂时中断无线服务，只针对上述 CM5 AIC 控制器，不会自动周期运行。再次进入深度休眠仍可能复现。后续应在冷启动、连续休眠/唤醒、Wi-Fi 与蓝牙共用场景下验证真正的驱动修复。

## R5 休眠保持实验

对照核心板原理图第 15、16、23 页，GPIO4_B0 与 GPIO4_B2 控制无线模块的 WLAN/BT 使能，属于 VCCIO2。SDMMC1_M1 的 GPIO2_A6 至 GPIO2_B3 和 UART7_M0 位于 VCCIO4。Android 旧 DTB 只开启 VCCIO3 保持。虽然 MMC 已配置 `keep-power-in-suspend`，上游 3.3 V 电源也配置为休眠保持，二者都不能保证使能脚电平在深度休眠中不发生变化。

R5 把 `rockchip,sleep-io-ret-config` 从 `0x08` 改成 `0x1c`，保留原有 VCCIO3，增加 VCCIO2 和 VCCIO4。RK3576 的 `rockchip_pm_config` 将该值交给固件。默认 USB 模式下 R4 与 R5 的 DTB 反编译结果仅此一处不同。两个 IO 域还覆盖其他引脚，需要同时观察休眠功耗、以太网及其余外设恢复。

Buildroot 参考驱动关闭了 `CONFIG_SDIO_PWRCTRL`，Android 驱动打开了该选项。两边的驱动版本和平台分支也有差异。R5 保留原 Android 无线模块与电源管理逻辑，便于单独评估引脚保持效果。未禁用深度休眠，也没有加入周期性重置。**修复效果尚待 R5 实板验证。**

## 休眠前后检查

在主机使用 Python 3 与 adb，连接 CM5 userdebug。先连上允许网关 ping 的 Wi-Fi，打开蓝牙。用新的文件名保存休眠前的基线。

```bash
python3 tools/radio/check-resume.py --before cycle01.json
```

让样机按正常电源策略进入深度休眠，唤醒、等待 ADB 和无线连接恢复后执行下列命令。多台设备可加 `-s 序列号`。

```bash
python3 tools/radio/check-resume.py --after cycle01.json
```

检查同一次开机、休眠成功计数、AIC 驱动的挂起和恢复回调、非启动 CPU 关停及重新上线、SDIO 与队列错误、新鲜扫描结果、经 wlan0 的网关连通性，以及测试首尾蓝牙是否 ON。日志滚动、只有熄屏或中途取消休眠都会使本轮证据不足。基线使用独立文件，已有文件不会被覆盖。脚本只发起扫描和本地网关 ping，不切换无线开关、不触发休眠、不重置设备，不记录 SSID、BSSID 或网关地址。

R5 预期 `retention` 为 `0000001c`，`build` 为 `cm5_20261214_r5`。返回 0 表示当前阶段的检查通过。蓝牙 ON 不能证明配对、音频链路或持续传输正常。需要每轮重新采集基线，分别测试短时、多轮和长时间休眠。

对已有内核日志可用 `python3 tools/radio/check-resume.py --log kernel.txt`。此模式只汇总日志证据，检测到故障返回 1，无已知错误返回 2，不能单独判定无线功能通过。
