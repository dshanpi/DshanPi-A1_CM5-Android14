# Buildroot ISP 来源与移植状态

2026-12-04 按用户指定方法，从实际运行的 Buildroot 构建虚拟机读取文件，SDK 目录名为 `rk3576_linux6.1_release_v1.0.0_20240620`。

| 项目 | Buildroot | 当前 Android |
|---|---|---|
| RKAIQ 版本 | v6.0x6.3-rc1 | v6.0x30.1 |
| ISP | ISP39 / RK3576 | ISP39 / RK3576 |
| RKAIQ 仓库提交 | `357a6f0ef66ff2ff0dbada5eca9bbf608e19e499` | 见 SDK 基线 |
| 用户态运行库 | glibc | Bionic |

已实际提取 Buildroot 的 RKAIQ 可见源码供移植对照；仅代码部分共有 2267 个文件，归档保存在开发工作区。不是完整算法源码包，不将其表述为可独立重建的 Android ISP 引擎。

本次导入的 IQ 文件：

```
external/camera_engine_rkaiq/rkaiq/iqfiles/isp39/
  ov13850_ZC-OV13850R2A-V1_Largan-50064B31.json
SHA256: 01ae49666c6e55aca4f412f2ae9fe96158a610e60c401bfafd4f373471cb4856
```

Buildroot 源码目录、构建目录与 target/etc/iqfiles 三份文件哈希一致。Android 目的路径为 `external/camera_engine_rkaiq/iqfiles/isp39/`，保留 Buildroot 原文件内容。逐字段 JSON 比较显示，与此前 Android IQ 的参数完全相同，仅文本编码换行/格式不同，因此本次导入本身不能解释或修复黑图。

Buildroot 的 `algos/ae/Android.bp` 引用了未提供的 AE `.cpp` 文件；其 RK3576 CMake 配置实际使用 C 实现和预编译算法库。不能直接用 Linux `librkaiq.so` 替换 Android 版本。当前提交保留 Android RKAIQ 引擎和 Android Camera HAL，尚未完成 Buildroot 引擎的 Android 重编译移植。

进一步检查 AE/AWB 的 AArch64 静态库：扣除库内部定义后，外部依赖主要是 RKAIQ 自有函数和普通 C 数学、内存、文件接口；Android libc 提供其中的 `fopen64` 等接口。这使重新链接成为待验证的方向，但符号存在不等于完整 ABI 兼容。仍需验证 Bionic 编译/链接、结构布局、HAL API 与运行行为；若静态库不能复用，需要匹配版本的算法源码或 Android 库。

## ISP39 内核接口检查

使用 AArch64 编译器编译四套真实头文件并读取目标文件常量，得到以下布局（字节）：

| 项目 | Buildroot 6.1.75 内核与配套 RKAIQ | Android 6.1.141 内核与当前 RKAIQ |
|---|---:|---:|
| `isp39_isp_params_cfg` 大小 | 13731 | 13827 |
| `rkisp39_stat_buffer` 大小 | 13558 | 13562 |
| 统计 `meas_type` 偏移 | 13546 | 13550 |
| 统计 `frame_id` 偏移 | 13550 | 13554 |
| 统计 `params_id` 偏移 | 13554 | 13558 |

Android 参数尾部增加 `sensor_exposure_cfg`，统计结构增加 `buf_bay3d_iir_index`。两套 SDK 各自的引擎与内核在上述检查项上匹配，但 Buildroot 引擎与 Android 内核不匹配。因此，移植时必须适配新参数大小及统计偏移，不能只替换库。当前 Android 引擎的这些布局已与内核匹配，此发现**不是当前黑图根因已定位的证明**。

工具 `tools/camera/check-isp-uapi.py` 可复核这些布局；它只做编译和常量提取，不访问摄像头，也不证明全部 ABI 或画面功能正常。

## 当前摄像头状态

- OV13850 三路拓扑：m00=I2C2/vir0，m01=I2C3/vir1，m02=I2C5/vir3。
- 已在 m00 抓到非零、可辨识场景的 CIF 原始帧，传感器内置彩条也可捕获。
- 当时 Android HAL 预览与 ISP 输出的 YUV 为黑图，未完成修复。
- 原始数据、现场图片和设备日志未提交到公共仓库。

Android Camera HAL 自己管理 3A，不同时启动 Buildroot 的独立 `rkaiq_3A_server`。历史 Buildroot 切流重启 3A 试验不等于 Android 摄像头修复。
