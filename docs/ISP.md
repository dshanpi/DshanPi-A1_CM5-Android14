# Buildroot ISP 来源与 Android 移植

2026-12-04 按用户指定方法，从其 Buildroot SDK `rk3576_linux6.1_release_v1.0.0_20240620` 提取配套 RKAIQ，重新编译为 Android 14/Bionic 库。没有将 Linux 动态库直接复制到 Android，也不在 Android HAL 旁启动独立 `rkaiq_3A_server`。

| 项目 | Buildroot 输入 | Android 目标 |
|---|---|---|
| RKAIQ | v6.0x6.3-rc1 | 用此版本替换 SDK 的 v6.0x30.1 |
| 源码提交 | `357a6f0ef66ff2ff0dbada5eca9bbf608e19e499` | 补丁见 `tools/isp/buildroot-android.patch` |
| ISP / CPU | ISP39 / AArch64 | RK3576 / AArch64 |
| 内核 | 6.1.75 | 6.1.141 |
| 运行库 | glibc | Bionic，API 34 |

`tools/isp/input-manifest.json` 固定 2287 个输入文件的 SHA256，包括需要从配套 SDK 获取的算法静态库。仓库仅提交适配补丁、构建工具和来源记录，不提供厂商 SDK/算法库全集。

## 已验证的路径

- 同一独立采集程序、同一 m00 OV13850、2112×1568 NV12：原 Android 引擎的抽样 Y 值全部为 0；移植引擎连续采集 90 帧成功，末帧 Y 范围 0–255，均值约 128.8，画面可辨识。
- Android `librkisp.so` 的 14 个源文件使用新引擎的配套头文件重编译。原桥接库导入的 47 个 RKAIQ 符号均由新库提供；这项符号检查本身不等于完整 ABI 验证。
- 在现有 r0 板子上临时加载新引擎与桥接库，系统 `com.android.camera2` 已能预览。预览为 800×600，传感器输入 2112×1568；实测约 30 fps，观测窗口内 ISP 错误与丢帧计数为 0。
- 反复开关相机后可重新预览。修复下述切流问题后，4096×3072 JPEG 已保存到 MediaStore，可以完整解码；拍照返回预览后 AE/AWB、Gamma 等模块保持启用，采集日志没有 `aec_stats_valid=false`。
- 实测保持 SELinux Enforcing。临时 bind mount 测试结束后卸载，原库哈希、相机服务状态均已回读确认恢复；未刷机、未重启。

现场画面、原始帧、设备日志只保存在本地私有工作目录，不提交公共仓库。

## 内核接口与重启适配

| 检查项 | 原 Buildroot | Android / 移植后 |
|---|---:|---:|
| `isp39_isp_params_cfg` | 13731 | 13827 |
| `rkisp39_stat_buffer` | 13558 | 13562 |
| 统计 `meas_type` 偏移 | 13546 | 13550 |
| 统计 `frame_id` 偏移 | 13550 | 13554 |
| 统计 `params_id` 偏移 | 13554 | 13558 |
| Mesh 缓冲数量 | 2 | 3 |

补丁补齐曝光尾部、Bay3D 统计索引、第三个 Mesh 槽位及 `data1_oft`。缺少 Mesh 适配的中间版本在 CAC prepare 时失败，修复后通过采集。`tools/camera/check-isp-uapi.py` 编译真实 AArch64 头文件并提取 16 项大小、偏移、ioctl 常量，构建必须通过移植头文件与 Android 内核的匹配检查。

拍照切换传感器分辨率会停止并重新准备 ISP。Buildroot 版本即使处于 PREPARED 状态，也会因为模块使能缓存没变化而清除 `module_en_update`；Android 内核此时已在 STREAMOFF 中关闭模块，导致再次启动后 AE 统计失效、图像变暗。补丁采用当前 Android SDK 已有的状态判断：仅在 `CAM_HW_STATE_STARTED` 时抑制重复更新，保证准备阶段重新下发使能位。该问题在预览、拍照、返回预览的实机序列中复现并验证修复。

## Bionic 构建

使用 SDK Clang 17、真实 Bionic 生成头文件、Android CRT、libc/libm/libdl/libutils/libcutils/liblog 和编译器内建库。原算法归档仍来自 Buildroot；AF 归档中的 `__assert_fail` 用隐藏兼容函数转到 Bionic `__assert2`。genMesh 使用配套 Android64 归档。链接启用 `--no-undefined`，产物不包含 RPATH/RUNPATH 或 glibc 动态依赖。

另有 C 常量初始化、结构尾部数组、属性 API 头文件和 IQ 生成脚本的 Clang/Bionic 兼容修改。完整补丁用于独立工作目录，保留原 SDK 引擎源码用于依赖引导。

`tools/isp/build-isp.sh` 先生成 Android 依赖，再构建引擎和桥接库。CM5 正常构建同时选择两个生成模块；其他板型不改变。步骤见 [构建说明](BUILD.md)。

IQ 文件仍为 Buildroot 原文件 `ov13850_ZC-OV13850R2A-V1_Largan-50064B31.json`，SHA256 `01ae49666c6e55aca4f412f2ae9fe96158a610e60c401bfafd4f373471cb4856`。它与此前 Android IQ 参数一致，仅格式不同；只导入 IQ 不足以修复黑图。

## 尚未验收

m01/m02、多路并发、视频录制、长时间运行、休眠唤醒、各档分辨率和完整画质尚未完成。Bay3D/YUVME 仍有缓冲区/统计警告，Bay3D 在观察窗口内为关闭状态，不能宣称降噪功能全部正常。摄像头安装方向、颜色和曝光仍需按最终硬件形态验收。临时加载验证不代替新整包的冷启动验证。
