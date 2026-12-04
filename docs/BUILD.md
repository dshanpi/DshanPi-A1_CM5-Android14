# 构建与验证

使用 Linux x86_64 上匹配的 RK3576 Android 14 SDK。当前适配使用 Linux 6.1.141、Android API 34、arm64、`rk3576_cm5-userdebug`，默认 USB1 Hub 底板模式。

1. 按厂商 SDK 文档安装构建依赖。使用 SDK 自带 JDK、Clang 和 Python；脚本会建立 `out/cm5-host-bin` 的 Python 链接。建议至少 32 GiB 内存，首次完整编译需数百 GiB 空间。
2. 查看 `baseline-commits.txt` 与 `source-manifest.json`。运行 `apply-overlay.py SDK --check`，确认适配文件的原始哈希匹配。
3. 运行 `apply-overlay.py SDK`。它先检查所有文件，再备份将被替换的内容到 `SDK/out/cm5-overlay-backups/`；遇到不匹配的本地修改会停止。已应用的同版文件可重复检查。
4. 在 SDK 根目录运行 `BUILD_NUMBER=cm5_20261204_r2 JOBS=8 BOARD_MODE=usb bash /path/to/repo/rebuild-cm5.sh`。
5. 运行下列校验，保存输出与最终镜像 SHA256。

```bash
python3 /path/to/repo/verify-cm5.py --sdk "$PWD" \
  --dtb "$PWD/kernel-6.1/cm5-dtb/rk-kernel.dtb" \
  --installed-root "$PWD/out/target/product/rk3576_cm5" \
  --output "$PWD/out/cm5-static.json"
python3 /path/to/repo/verify-package.py --sdk "$PWD" \
  --image "$PWD/rockdev/Image-rk3576_cm5/update.img" \
  --work "$PWD/out/cm5-package-verification"
sha256sum rockdev/Image-rk3576_cm5/update.img
```

`package-cm5.sh` 将 sparse super 展开成 raw super 再封装 RK3576 固件，并校验分区容量。该选择避免烧录器依赖 sparse 展开能力，不代表已经定位 Lynx Imager 的具体错误。

官方 RKDevTool 3.32「升级固件」已用于 r0 启动验证。新镜像仍需重新刷机验收。使用正确的 CM5 Loader 和整包；不要混用 Buildroot 的分区表或 boot 镜像。

`BOARD_MODE=pcie1` 是另一份硬件复用配置，需要相应硬件改动，并禁用冲突的 USB1 和用户 LED。它不是可以同时打开所有接口的软件开关。

原 SDK 依赖安装细节见 `README-build.txt`，其中历史构建日期和旧固件说明仅用于追溯。
