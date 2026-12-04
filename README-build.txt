CM5 Android 14 构建补充说明（2026-12-04）

主说明见 README.md 与 docs/BUILD.md。硬件验收状态见 docs/HARDWARE.md。
默认构建是 USB1 Hub 模式的 userdebug 工程版，无 GMS。

常用 Ubuntu 构建依赖：
  sudo apt-get install build-essential git git-lfs curl rsync zip unzip bc bison flex \
    python3 libssl-dev libelf-dev libncurses-dev zlib1g-dev libc6-dev-i386 \
    lib32z1-dev lib32ncurses-dev gcc-multilib g++-multilib device-tree-compiler \
    libxml2-utils xsltproc cpio lz4 xz-utils fakeroot cmake ninja-build

Java、Clang、Python 启动入口使用 SDK 预置版本。
Ubuntu 24.04 的旧 RenderScript 工具还依赖 libtinfo5/libncurses5 ABI 5。
可从 Ubuntu 官方签名验证的软件包源获取兼容包；不要把 ABI 6 库伪装链接成 ABI 5。

建议至少 500 GiB 空闲磁盘。已用 32 GiB RAM、-j8 构建 Android。
低内存时降低 JOBS，必要时配置交换空间。

烧录状态：r0 使用 RKDevTool 3.32「升级固件」一次正常启动。
用户明确失败场景来自 Lynx Imager，尚未定位该烧录器具体实现问题。
r1 加入触摸复位修正和 raw super 打包；r2 进一步整合桌面配置。
不能用 r0 启动成功代替 r2 整包验收，也不能宣称所有外设已通过。

首次启动可记录 UART0 日志（1500000 8N1），然后运行只读诊断：
  adb push check-cm5-device.sh /data/local/tmp/
  adb shell sh /data/local/tmp/check-cm5-device.sh

本仓库构建/打包脚本均不执行刷机或擦除。
