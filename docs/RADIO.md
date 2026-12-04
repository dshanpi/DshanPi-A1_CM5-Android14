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
