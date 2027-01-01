# YZD-S18 GPU、视频编解码与 USB 硬盘适配记录

本报告来自一台 YZD-S18（S905X3、4GB 内存、8GB eMMC），飞牛系统版本
`1.2.1102`，验证日期为 2026-12-05。这里提供修复代码、当前实测 DTS/DTB
和复现说明，供上游审查；**没有从源码完整编译飞牛内核**，也不默认替换所有
YZD-S18 用户的 DTB 或安装第三方驱动。

## 本次提交修改了什么

1. `renas` 设置 MBR 磁盘标识时，改用 `sfdisk --disk-id` 并检查失败。
   本地生成镜像时，原先仅输入 `label-id` 的方式没有得到预期磁盘标识，导致
   实际 PARTUUID 与 `fnEnv.txt` 写入值不一致。修正后的镜像检查了分区标识、
   FAT/Btrfs 文件系统及启动引用。
2. `renas` 中 DTB 文件名替换改为只处理 FDT 配置行、一次替换文件名。
   原先依次替换 `meson.*.dtb`、`sun.*.dtb`、`rk.*.dtb`，会再次匹配刚替换进去的
   自定义文件名：`working` 含有 `rk`，从而产生重复前缀、错误启动路径。
   回归测试覆盖 uEnv、extlinux 以及不应被修改的其他 `.dtb` 字符串。
3. `device-tree/` 附上当前真机实际启动使用的 DTB、对应反编译 DTS，以及仅展示
   解码器修改的最小覆盖文件。这些文件是实测附件，**不是全局板型默认配置**。
4. 附上驱动兼容性修改补丁、启动顺序示例、测试方法，以及已有硬盘处理的复核结果。

## 真机驱动修复

当前保留官方内核 `6.18.18.c1278-trim`（#1278，2026-11-27 构建）。其配置关闭了
`CONFIG_DRM_PANFROST` 和 `CONFIG_VIDEO_MESON_VDEC`。修复前仅有显示控制器的
`card0`，没有 `renderD128` 和视频编解码设备；系统 Mesa 25.0.7 已包含 Panfrost。

分别从源码补编以下模块，没有替换为通用主线内核：

| 模块 | 来源 |
| --- | --- |
| `panfrost` | Linux 6.18.18 的 `drivers/gpu/drm/panfrost` |
| `meson-vdec` | [meson-sm1-codecs](https://github.com/ray38080289/meson-sm1-codecs)，快照 `eb7a444` |
| `v4l2-h264` | Linux 6.18.18 的 `drivers/media/v4l2-core/v4l2-h264.c` |
| `amvenc_avc`、`amvenc_hevc` | 同一 meson-sm1-codecs 快照 |

视频驱动项目已声明其非导入部分为 AI 生成，并列出已知限制；本报告不代表这些
第三方驱动已获得 Linux 上游认可。固件来自该项目固定提交的 CoreELEC、StarFive
和 linux-firmware 来源，并通过项目预期哈希校验。本 PR 不附带固件或 `.ko` 二进制。

为适配飞牛当前头文件，做了以下小范围修改，见 `codec-compat.patch`：

- 三处 `kzalloc_obj(*p)` 改为 `kzalloc(sizeof(*p), GFP_KERNEL)`。
- 两个编码器使用旧接口 `v4l2_m2m_buf_copy_metadata(src, dst, false)`，由编码器
  自行设置关键帧标记。
- 飞牛未提供所需 H.264 辅助符号，因此补编单独的 `v4l2-h264` 模块。

这个兼容补丁供针对指定驱动快照审查、复现，不由 `renas` 自动应用。

### 头文件兼容性处理与边界

当前配置的软件源和本地文件中没有找到 c1278 对应头文件。最初用设备已保留的
c1191 内核和配套头文件临时验证，提前备份启动配置并设置开机自动恢复；随后才
针对 c1278 重新编译驱动。

c1278 构建使用 c1191 已准备头文件的独立副本，仅更新生成的版本字符串。依据为：

- 两版 `/boot/config-*` 仅版本注释不同，配置完全一致。
- 从 c1191 内核 Image 提取的 BTF 与 c1278 运行时 `/sys/kernel/btf/vmlinux`
  **逐字节一致**，SHA-256 均为：
  `6960ccae62b6974870e326cd9dabfd212bba18bee90e285bb5fc754135672283`。
- 编译和 modpost 通过，模块正常加载，没有强制加载或绕过内核版本检查。
- 在 c1278 上完成下述实际测试，并再次重启验证持久化。

**BTF/配置一致不等于通用 ABI 保证。** 这是针对这台设备两版内核的兼容性判断，
不应做成任意版本复用旧头文件的自动安装流程。仍应优先使用官方匹配头文件和源码；
以后升级内核要重新编译、重新检查兼容性。内核 Image 和 initramfs 未被替换。

## 当前 DTS / DTB

基础是设备此前可用的 `working_s905x3-usbdelay10s.dtb`，**不是上游默认 YZD-S18
DTB**。原文件已有 GPU、解码器节点和 10 秒 USB 电源启动延迟。

本次 GPU/视频适配只修改解码器的两项属性，保留 SPI 44、SPI 32，新增 SPI 43：

```dts
&{/soc/video-decoder@ff620000} {
    interrupts = <0 44 1>, <0 32 1>, <0 43 1>;
    interrupt-names = "vdec", "esparser", "mbox0";
};
```

SPI 43 是厂商 SM1 的 mailbox 0 中断。没有它时，新驱动提示
`HEVC mailbox IRQ is unavailable`，HEVC 解码输出为 0 帧；补齐后，实测全部
HEVC 帧解码正确。H.264 使用 mailbox 1（SPI 44），esparser 的 SPI 32 保留。

参考：[厂商 SM1 中断映射](https://nest-open-source.googlesource.com/manifest_repos/kernel/+/1650886512330522da41d487bb2ce75fd5da5ec8/arch/arm/boot/dts/amlogic/meson-sm1.dtsi)。

文件：`device-tree/meson-sm1-yzd-s18-gpu-video.dtb`。
SHA-256：`87bc11c8513c9e2c491841c1c0012e0c54e0c89d3c88a48e508d3c5616502a48`。

这是 `/boot` 实际加载的原样文件，不是含 bootloader 运行时注入属性的系统 FDT。
对应 `.dts` 直接从同一个 DTB 反编译生成，含数字 phandle 和继承的板级定义，
不能视为厂商原始源码。请先审查板级电源、时钟等定义，不要部署到其他盒子。

## 启动顺序与飞牛识别

模块安装在 `/lib/modules/<内核版本>/updates/gpu-video/`，通过严格检查运行版本的
oneshot 服务，在 `mediasrv.service` 前加载 GPU、解码器和两个编码器。
`examples/` 提供启动顺序示例，不是完整驱动/固件安装器，也不会强制改用户设置。
c1278 验证通过后，关闭了先前临时 c1191 测试的自动恢复服务。

顺序很重要：原先媒体服务启动时只识别到解码器；全部驱动提前加载后，日志为：

```text
v4l2 mem2mem in working, decoder '/dev/video0', encoder '/dev/video2', dec 0x4e, enc 0x6
gpu enable: true, selected sequence list: [1]
```

已在保存配置中启用加速，并在再次重启后确认没有丢失。这说明飞牛服务识别并启用
了设备，**不代表每次视频播放都实际选择服务器硬解码**。

## 已验证内容

| 项目 | 实际结果和范围 |
| --- | --- |
| GPU EGL 渲染与像素回读 | `Mali-G31 (Panfrost)`、OpenGL ES 3.1；RGBA `[64,128,191,255]` 正确，拒绝软件渲染器 |
| H.264 / HEVC 硬编码 | 1080p30 测试画面，各 60 帧，V4L2 硬编码成功 |
| H.264 / HEVC 硬解正确性 | 各 60 帧；输出 NV12 的逐帧 MD5 与软件解码完全一致 |
| HEVC 硬解 → H.264 硬编 | c1278 上 1080p、60 帧完整链路通过 |
| 早期 c1191 短测速度 | HEVC→H.264 约 39fps，H.264→HEVC 约 47fps；仅 60 帧样本，不是持续性能基准 |
| 重启持久化 | c1278、修复 DTB、渲染/视频节点、驱动服务和媒体服务正常，加速设置保持 true |
| 存储共存 | 多次测试重启后独立数据卷挂载、已有容器和媒体服务正常 |
| 生成镜像离线检查 | gzip、FAT、Btrfs 只读检查、DTB 哈希/路径、root UUID/fstab 与启动分区引用通过 |

最初脚本中的 FFmpeg 因读取终端输入被作业控制暂停，测试超时；加上 `-nostdin`
后通过，不能把这次超时写成已证实的驱动卡死。硬解逐帧比较方法见
`examples/validate-codecs.sh`。

尚未验证：4K、HDR 色调映射、OpenCL/Vulkan、全部编码配置、拖动/并发可靠性、
长时间稳定性、Jellyfin 界面，以及某次飞牛播放实际是否选用了 V4L2。
观察过一次用户播放，当时没有 FFmpeg 转码进程/视频设备占用，中断计数未增长，
所以那次没有证实服务器硬解；原片直播放可以由客户端解码，与服务器开关无冲突。

## 硬盘相关处理：此前已有措施，本次复核

硬件为 HGST HTS721010A9E630 1TB SATA 硬盘，经 JMS567 桥接，USB ID `152d:0562`。
系统在 eMMC，数据盘独立。以下两项是此前已有的本地处理，GPU 工作中予以保留：

1. USB 电源 regulator 添加/保留 10 秒启动等待，当前运行树读取
   `startup-delay-us=10000000`。这是这块板子的电源时序规避措施，不能表述为
   所有 YZD-S18 都需要 10 秒，也不是重新编写磁盘驱动。
2. udev 按目标硬盘 WWN 设置 SCSI `manage_shutdown=1`，允许关机阶段向磁盘发送
   停转请求，同时保留 UAS。下面使用占位符，不提交用户实际硬盘 WWN，不全局套用：

```udev
ACTION=="add|change", SUBSYSTEM=="block", ENV{DEVTYPE}=="disk", ENV{ID_WWN}=="<YOUR_DISK_WWN>", ATTR{device/scsi_disk/*/manage_shutdown}="1"
```

重启后已检查：`manage_shutdown` 为 `1`，`lsusb -t` 显示 `uas`、`5000M`，数据卷
正常挂载。没有禁用 UAS，没有新增 usb-storage quirk，没有格式化或重建数据分区。
当前检查的启动日志中仍有一次 `reset SuperSpeed USB device`，所以不能声称所有
USB 重置问题已消除。

本次没有测量物理盘片停转、突然断电安全或长时间磁盘 I/O；只确认 sysfs 标志生效，
不代表已证明桥接芯片实际执行停转命令。

## 回退与合入范围

原启动配置、媒体设置、内核/DTB、模块和测试结果均有备份。回退恢复原 DTB/启动
配置、关闭驱动自动加载后重启，不涉及格式化数据盘。
本提交不附带绑定具体内核的模块、不全局替换默认 DTB、不硬编码用户磁盘标识，
也不把旧头文件兼容措施当作所有飞牛内核都安全的方案。
