# 构建与验证

使用 Linux x86_64 上匹配的 RK3576 Android 14 SDK。当前适配使用 Linux 6.1.141、Android API 34、arm64、`rk3576_cm5-userdebug`，默认 USB1 Hub 底板模式。

1. 按厂商 SDK 文档安装构建依赖。使用 SDK 自带 JDK、Clang 和 Python；脚本会建立 `out/cm5-host-bin` 的 Python 链接。建议至少 32 GiB 内存，首次完整编译需数百 GiB 空间。
2. 查看 `baseline-commits.txt` 与 `source-manifest.json`。运行 `apply-overlay.py SDK --check`，确认适配文件的原始哈希匹配。
3. 运行 `apply-overlay.py SDK`。它先检查所有文件，再备份将被替换的内容到 `SDK/out/cm5-overlay-backups/`；遇到不匹配的本地修改会停止。已应用的同版文件可重复检查。
4. 安装主机 `cmake`、`ninja-build`、`patch`，取得匹配版本的 Buildroot RKAIQ 源码及算法静态库。设置 `CM5_BUILDROOT_RKAIQ=/path/to/BuildrootSDK/external/camera_engine_rkaiq/rkaiq`。脚本将校验 `tools/isp/input-manifest.json` 中 2287 个输入文件；厂商算法库需从配套 SDK 获取。
5. 在 SDK 根目录运行 `CM5_BUILDROOT_RKAIQ="$CM5_BUILDROOT_RKAIQ" BUILD_NUMBER=cm5_20261214_r5 JOBS=8 BOARD_MODE=usb bash /path/to/repo/rebuild-cm5.sh`。
6. 运行下列校验，保存输出与最终镜像 SHA256。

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

烧写请参照 [官方 eMMC 烧写教程](https://wiki.dshanpi.org/docs/DshanPi-A1_CM5/QuickStart/FlashEMMC)。官方 RKDevTool 3.32「升级固件」已用于 r0 启动验证。新镜像仍需重新刷机验收。使用正确的 CM5 Loader 和整包，不要混用 Buildroot 的分区表或 boot 镜像。

SDK 增量构建可能沿用旧的 `build.prop`。R5 构建脚本仅在编号不匹配时清理产品输出目录中相关的生成文件，交给原生构建规则重建。校验会检查系统显示编号、各分区的增量编号和指纹，并比对 super 内 8 个逻辑分区的属性文件。旧版镜像请按 SHA256 区分。

`BOARD_MODE=pcie1` 是另一份硬件复用配置，需要相应硬件改动，并禁用冲突的 USB1 和用户 LED。它不是可以同时打开所有接口的软件开关。

ISP 构建先以 `CM5_ISP_BOOTSTRAP=true` 编译 SDK 原库依赖，提取该 SDK 的真实编译命令，随后在独立目录重新编译 Buildroot RKAIQ 和 Android `librkisp`。正常 CM5 构建通过 Soong/Make 模块选择这两个配套产物；其他产品保留原引擎。不要在最终整包构建中设置 `CM5_ISP_BOOTSTRAP=true`。

可通过 `CM5_ISP_WORK` 指定 ISP 工作目录。更换补丁或输入清单后选择新目录，保留旧目录用于比对。生成的厂商 `.so` 不提交仓库；`isp/build-manifest.json` 记录来源、目标运行库和两份产物哈希。静态与整包校验均检查两个库确实进入镜像。

原 SDK 依赖安装细节见 `README-build.txt`，其中历史构建日期和旧固件说明仅用于追溯。
