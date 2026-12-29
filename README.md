# latent-venus — DC-S9 FW 0210 · State 8 持久化底座 + SD 卡自启包 + 通用 5 栏多语言 OSD 扩展菜单

> **Latent Venus** 是一个 LUMIX DC-S9（FW 0210）/ Venus Engine 固件研究项目。名字取自摄影中的「潜影」（latent image）——能力早已存在于机器之中，只是等待显影。

[中文](#中文) · [English](#english) · [Standalone English Edition (README_EN.md)](README_EN.md) · [v1.0.9 发布说明 (CN/EN)](03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md)

![Latent Venus 宣传图](03_osd_firmware_pack/previews/promo_stable10_beta_zh_16x9.png)

## 中文

> ⚠️ **重要提示：需要全功能 TYPE-C 或 USB 3.0 接口及数据线，否则会导致无法刷入。**

> **兄弟项目**：[lumix-s9-mod](https://github.com/wlxz-v/lumix-s9-mod) 专注 **100% RAM-only 运行期固件调制**（ProRes / All-Intra 解锁、真 0% 降噪与锐化、自定义传感器读出模式等）；本仓库 **latent-venus** 负责 **Flash State 8 持久化底座、SD 卡自启功能包、以及通用 5 栏多语言 OSD 扩展菜单固件包（最新正式版：`v1.0.9` 中文 `S9_0210_1.0.9_CN.zip` / 英文 `S9_0210_1.0.9_EN.zip`，**7 文件**含外置字库 `S9FONT.BIN`，修复 T43 模式切换后取景比例异常、二次开机 Layer0 唤醒守护、冷启 `S9LOG_PREV.BIN` 黑匣子与可开关状态角标，保留 `0x0118/0x011B` NTSC 安全载体）**。

### 可移植性约定

仓库内**不含任何绝对路径**。所有文档链接、命令示例、构建入口均以**仓库根目录**为基准，clone 到任意位置（Windows / macOS / Linux）后按原样执行即可。

### 目录结构

```text
latent-venus/                                  [根目录：总项目]
├── README.md                                  本总览（中英双语）
├── README_EN.md                               独立英文总览
├── S9_一键刷入工具.bat                         Windows 纯 ASCII 启动器（自检 / 探测 / 刷入 / SD 部署 / 卸载）
├── 01_state8_base/                            [① State 8 Flash 持久化底座（全依赖独立备份）]
│   ├── README.md                              底座清单、离线验证与刷写/回滚命令
│   ├── archive/                               state8 270/270 离线自证归档 + loader/wrapper 权威字节
│   ├── build/                                 _install.py / _fnv8.py / _flashprobe.py / S9PERS.BIN / state0 备份
│   ├── data/                                  flash_layout.json
│   ├── kit/                                   完整 kit.s9mod 运行与仿真工具包
│   ├── res/                                   16 份持久化步骤 blob + loader/wrapper
│   ├── tools/                                 s9_tool.py / selftest_base.py / exit_service.py
│   └── s9.py                                  CLI 入口（hookcheck 等）
├── 02_sd_autostart_packs/                     [② SD 卡独立自启功能包总目录]
│   ├── README.md                              功能包索引与开发规范
│   ├── gyro_ibis_logger/                      [陀螺仪 + IBIS 记录器 v1.7（6K30 / 6KOG / 6K65 已上机）]
│   ├── prores_alli/                           [ProRes + All-Intra 双文件自启包]
│   ├── sd_playback_fix/                       [高速卡回放秒进 + V60 开机直进 UHS-II 单文件包，真机已验证]
│   └── arri_va_fix/                           [ARRI LogC3 实时 Log View Assist 叠加包，已并入 v1.1.0]
├── 03_osd_firmware_pack/                      [③ 通用 5 栏多语言 OSD 固件包（最新 v1.0.9，7 文件含外置字库，22 可见 / 23 载荷）]
│   ├── README.md                              中英双语索引、SHA-256 清单与部署步骤
│   ├── RELEASE_NOTES_1.0.9.md                 v1.0.9 发布说明（T43 取景修复 + Layer0 唤醒守护 + 黑匣子 + 可开关状态码）
│   ├── S9_0210_1.0.9_CN.zip / .json           最新中文 UI 7 文件包 54,489 B + 校验清单
│   ├── S9_0210_1.0.9_EN.zip / .json           最新纯英文 UI 7 文件包 54,636 B + 校验清单
│   ├── RELEASE_NOTES_1.0.6.md                 v1.0.6 历史发布说明（0x0118/0x011B NTSC 起录修复 + 实拍验证）
│   ├── S9_0210_1.0.6_CN.zip / _EN.zip         上一版归档（7 文件，真机验证 NTSC 安全载体）
│   ├── decode_s9log.py                        S9LOG.BIN 解码器（含 0x06/0x2B/0x2C 新事件）
│   ├── S9_0210_1.0.3_CN.zip / _EN.zip         上一版归档（6 文件，内嵌字库）
│   ├── S9_0210_1.0.1_CN.zip / _EN.zip         历史归档（21 可见 / 22 载荷）
│   ├── S9_0210_STABLE_1.0_BETA_*.zip          公测版归档
│   ├── S9_0210_B_RC37.zip / _EN.zip           历史回退包（18 档）
│   └── previews/                              宣传图与 Hesperus 实跑截图（含 v1.0.5 / v1.0.3）
├── 04_osd_developer_docs/                     [④ OSD 开发者文档（2026-12-16 基线镜像：12 份手册）]
└── 05_android_base_flasher/                   [⑤ Android 手机端底座刷写 App（v2.2.1 · 中英双语 · Material Design 3）]
    ├── README.md                              中英双语安装与四步使用指南
    ├── LatentVenus-BaseFlasher-2.2.1.apk      免电脑 USB OTG 底座刷写与串口开关 APK（117,967 B）
    └── android_src/                           零依赖纯 Java Android 工程源码（AGP 8.5.2 / minSdk 24）
```

### 最新版本：`v1.0.9`（`1.0.9_CN` 中文 & `1.0.9_EN` 英文）— 22 可见项（23 载荷）· 5 栏 · **7 文件**

| 语言包 / 组件 | 压缩包 | 核心大小 | Zip SHA-256 |
| --- | --- | ---: | --- |
| **中文界面 · 最新（`v1.0.9`）** | [S9_0210_1.0.9_CN.zip](03_osd_firmware_pack/S9_0210_1.0.9_CN.zip) (`54,489 B`, 7 文件) | `41,228 B`（软余量 **`17,140 B`**） | `b242b2a6f9f0ffa514d902571f5a00a71d7171b8aee215797b0ee9a430aecd7e` |
| **English UI · Latest (`v1.0.9`)** | [S9_0210_1.0.9_EN.zip](03_osd_firmware_pack/S9_0210_1.0.9_EN.zip) (`54,636 B`, 7 文件) | `41,276 B`（软余量 **`17,092 B`**） | `41596c26f681b364f9947174114e49f3d8606d606d24506d9b70153ba77109b8` |
| **上一版归档（`v1.0.6`，7 文件）** | [CN](03_osd_firmware_pack/S9_0210_1.0.6_CN.zip) / [EN](03_osd_firmware_pack/S9_0210_1.0.6_EN.zip) | `38.3 KB` | 修复 `0x0118/0x011B` NTSC 起录（真机已验证 `119.88p`） |
| **Android 手机端底座刷写 App（`v2.2.1` · 双语）** | [LatentVenus-BaseFlasher-2.2.1.apk](05_android_base_flasher/LatentVenus-BaseFlasher-2.2.1.apk) (`117,967 B`) | 内置 `lv-plan/1` + 17 扇区 | `f762d3eec30b01b22fe66f83276c5f05212db1c4307e48a733494d7920e202f5` |

#### `v1.0.6 → v1.0.9` 重点修复与新增（`v1.0.9` 真机轮测 `PENDING`）

- **T43 模式切换后实时取景比例修复（`1.0.8` 合入）**：`__ca_commit_one` 提交后补调原生 `mode_reload`（`0x11C95D990`），切换隐藏档后取景比例立即生效，无需先开录一次。
- **二次开机“假开/无显”防护（`1.0.8` 合入）**：菜单循环内增加 Layer0 失权检测与重配守护、热回放显示同步与 16 ms 假开复检，新增日志事件 **`0x2E OSD_GUARD`**。
- **冷启动黑匣子 `A:\S9LOG_PREV.BIN`**：冷启（`boot_cnt==1`）空闲时先将上次 `S9LOG.BIN` 归档到 `S9LOG_PREV.BIN` 再写新日志，录制/菜单/唤醒忙时严格不写 SD；新增事件 **`0x07 BLACKBOX_PREV`**，`decode_s9log.py` 同步支持解码两个文件。
- **真实状态角标做成可开关项（默认关）**：`扩展设置` 新增第 8 行 **`模式状态码`**（EN **`HEX BADGE`**，`OFF`/`ON`），开启后顶部右侧显示 `active:C5928:kind` 十六进制三元组（`x=684..828` 不压页码）；存于 `M3_EXT_FLAGS` bit8（`0x100`），兼容持久化到 `S9MOD.CFG`（`+0x0C`），旧配置默认关闭。
- **菜单版本号修正**：OSD 标题修正为 **`S9 1.0.9`**（修复旧预览包显示 `S9 1.0.7` 的问题）。完整说明与取证方法见 [RELEASE_NOTES_1.0.9.md](03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md)。
- **保留 `v1.0.6` 真机验证成果**：`0x0118`/`0x011B` 维持 NTSC 安全载体 `0x00FB`（HUD 显示 `FHD 100p` 为预期行为，实拍仍为 `119.88p`）。

#### `v1.0.3 → v1.0.5` 重点更新

- **外置字库架构 `S9F1`（`v1.0.4` 引入）**：中文字库拆至 **`S9FONT.BIN`**（`20,088 B`，193 字形，FNV-1a 校验，256 KiB 池缓冲支持最多 2,520 字形）；`S9CORE.BIN` 释放 **19.1 KiB**（软余量 **`20+ KiB`**），缺字库时静默降级为纯 ASCII；`S9AUTO.BIN` 与 State 8 底座零改动。
- **唤醒链路加固与 10× 提速（`v1.0.5`，8 项优化）**：修复 `OSD_REFRESH` 期间 `plane 6 → 2 → 6` 状态机误复位循环（Hesperus 实测唤醒从 **`72` 拍 / ~900ms 降至 `11` 拍 / ~84ms**）、新增 `M3_PLANE_SENT_AT` 6 拍宽限计时、消除单按 `Q` 空闲 5 槽写入、增加录影态显式拒开门禁、6/12/20ms 三段退避、`S9FONT.BIN` 后台自愈重试（`24×96ms`）、64 B `stp` 帧缓冲清零提速 `2×`，并更新 [decode_s9log.py](03_osd_firmware_pack/decode_s9log.py) 支持 `0x06/0x2B/0x2C`。

#### 继承自 `v1.0.1 → v1.0.3` 的核心功能

- **拍照电子快门 `1/16000s`（`0x011C SS16K`，17 点位根因修复）**：在 `画质解锁` 第 6 行新增独立开关 **`照片快门 1/16000`**；除原 BetterS9 4 处 getter 桩外，定位并补齐真正重写拍照上限全局 `0x10FA773B4` 的 **`UpdateTVLimit@0x11C8D1C20`**（`0x11C8D1C78/CC0`）及 `GetMaxTV_clamp`/AE/TV 范围共 **17 个 P06 代码点位**，Hesperus v0.8.1 实测从 `M 8000` 解锁至 **`M 16000`**（真机开启后请切一次模式拨盘或重启生效；待真机实拍确认 `PENDING_CAPTURE`）。
- **UHS-I SDR104 默认启用（`v1.0.2` 引入）**：集成进 `S9CORE.BIN` 既有 SDFIX 流程，带双签名预检（`dfs 0x421598` / `0x4276D0`），不匹配仅跳过 SDR104；Hesperus 实测 `sdfix_done=1, sdfix_flags=0x103`。
- **菜单与字库完善**：系统页配置数更新为 **`22`**（16 可见视频 + 6 解锁；含隐藏 `S12` 共 23 载荷），标题 **`S9 1.0.3`**，中文有效 UI **0 缺字**、英文 **纯 ASCII**。

#### 继承自 `v1.0-beta → v1.0.1` 的核心修复

- **修复省电唤醒偶发失效与野指针崩溃**：修正 `__hw_osd_display_gate` 中 `str w10, [x8, #0x3EC]` → `[x28, #0x3EC]` 野指针写 bug；修复 `__hm_req_open` 失败误关层、增加 16 次瞬态钩子容错，并统一 `2xBACK` / `2xQ` 看门狗状态。
- **修复关机重启偶发无法继承模式**：同步读卡重试扩至 `96 ms` 并增加冷启后台重试（`32×96 ms`）；热 RAM 回退改为排队重放，Live View 下支持安全热同步并保护重放期间的 `M3_CARRIER_TARGET`。
- **NTSC 高帧载体说明（已于 `v1.0.6` 修正）**：`v1.0.1` 曾将 `0x0118`/`0x011B` NTSC 载体改为 `0x0177`，实机证实会错失 `0x11E3F5910` 劫持行而落回 `vmax=1760` 无法起录；**`v1.0.6` 已将其回退至 `0x00FB`**（NTSC 下 HUD 显示 `FHD 100p` 为预期安全载体行为，实录仍为 `119.88p`）。
- **可开关二进制 SD 环形日志**：`扩展设置 → SD LOG 开关`（默认关，持久化），空闲防抖写入 `2,064 B` 的 `A:\S9LOG.BIN`，配合 [decode_s9log.py](03_osd_firmware_pack/decode_s9log.py) 解码。

#### 继承自 `RC37 → v1.0-beta` 的核心特性

- **`RC38`**：**关机免拔电池**（三钩子同版/跨版 `S9A2` 原地自愈 + 状态机超时看门狗 + 单次错误退避）；**C1/C2/C3 稳锁**（改钩唯一入口 `SetRecQuality@0x11C8B65B0`，免疫 `memcpy` 误撤防 + 同载体两段式 Bounce）；**`S4`/`S5` 真裁切**（补齐全部 16 槽 `LUT_DRV_BASE` 与遗漏 `ISP_CROP` 列）；**Plane `0x15` 硬件半透明主题**（深色半透 `0xB8` / 纯黑实底 `0xFF` / 通透悬浮 `0x68`）。
- **`RC39`**：严格收紧 `__hook_is_ours` 边界与 `body_len <= 0x10000`；对称化 `__hm_wait` 自愈与暖重启防复用；P05 只读表驱动手动帧率保活、跨 `NTSC/PAL/24Hz` 与 `MP4 → MOV` 自动重配、载体失败原子回滚；**OSD 渲染提速 `3.81×`**（`__osd_fill` `5.28×` 加速，像素零差异）。
- **`TEST1–TEST4`**：3K/2.3K 全切 UHD 底座并补齐低帧 HEVC 描述符，`S22` LV 输入契约修正为 16:9→6:5；隐藏重复 `S12`（`0x010C`）仅留原厂 `S6`（`0x0106`）；原生换帧率触发 bit7 强制重建；省电唤醒按键 latch 修复。
- **`TEST5`**：**根治低帧录制 16:9 拉伸/压缩变形 Bug**——实拍对照定位 `calc_crop_wh@0x11CBE9F20` 在 `0x12..0x24` 且 `w2 != 1` 时跳过 `ISP_CROP[blk0]` 硬编码返回 16:9；在 6 个 UHD 配置中追加单指令 **`0x11CBEA9C0: b.ne → nop`**，全帧率恢复准确裁切并在退出时自动还原原厂 `6000×3368`。
- **`RC51–RC52 → v1.0.3`**：**新增 4 档独立 HFR 100/120p 实拍档位**（`0x0118 HFR_OG`、`0x0119 HFR_CS`、`0x011A HFR_US`、`0x011B HFR_65`，IPC 834 码控交换 `0x10AD/0x10AE` 消除伪影，支持无还原键直接互切）；NTSC 统一 `0x0177`（119.88p）、PAL 统一 `0x00FB`（100p），`24Hz` 拒绝防护；**视频菜单按分辨率严格降序重排**；**`v1.0.2–v1.0.3`** 新增 **UHS-I SDR104 默认启用**与 **17 点位拍照电子快门 `1/16000s`（`0x011C`）**（共 16 可见视频 + 6 解锁 = **22 项**）；同步发布**中文版**与**纯 ASCII 英文版**双语包。

#### Android 手机端底座刷写 App（`v2.2.1` · 中英双语 · Material Design 3）

- 免电脑通过 Android USB OTG 直连 **LUMIX DC-S9（FW 0210）**，提供独立 RAM 串口开关（`0x9340` 开/关）与 **State 8 底座刷入 / State 0 还原 / 只读探测与七扇区备份**，详见 [05_android_base_flasher/README.md](05_android_base_flasher/README.md)。

![v1.0.5 Tab 0 BACK+Q 渲染](03_osd_firmware_pack/previews/v105_tab0_backq.png)
![v1.0.5 Tab 1 画质解锁](03_osd_firmware_pack/previews/v105_tab1_backq.png)

### 快速开始

1. 确认相机为 **FW 0210** 且已刷入 **State 8** 底座（电脑端见 [01_state8_base/README.md](01_state8_base/README.md) 或 [S9_一键刷入工具.bat](S9_一键刷入工具.bat)；Android 手机端可使用 [05_android_base_flasher/](05_android_base_flasher/README.md)）。
2. 按需**任选一个**语言包解压：`S9_0210_1.0.9_CN.zip`（中文）或 `S9_0210_1.0.9_EN.zip`（英文）。
3. 将包内全部 **7 个文件**（`S9AUTO.BIN`、`S9CORE.BIN`、`S9MOD.PKG`、`S9MOD.CFG`、`S9GYRO.DAT`、`S9GYRO.CFG`、**`S9FONT.BIN`**）复制到 **SD 卡根目录**；切勿与旧版或其他独立 `S9AUTO.BIN` 混拷。
4. 拔 USB → 关机 → **拆下电池静置 30 秒彻底断电** → 装回电池正常开机。
5. 默认同时按 **`BACK + Q`** 唤醒 5 栏菜单（可在「扩展设置」改为 `单按Q` / `2xBACK` / `2xQ`）。
6. **回滚**：删除 SD 卡根目录 7 个文件并拔电池 30 秒；彻底卸载 Flash State 8 请运行 `S9_一键刷入工具.bat` 菜单 `[6]`。

### 使用须知：关机后菜单无法唤醒的恢复方法

- **可能原因**：理论上可能是相机原厂某项设置抢占了扩展菜单的唤醒入口，目前暂未定位具体是哪一项设置引发冲突。
- **最稳定的恢复步骤**：
  1. 在相机菜单中**恢复默认出厂设置**；
  2. 关机后**断开数据线、拔出内存卡、扣下电池**（建议静置约 30 秒彻底断电）；
  3. 装回电池，**无卡开机启动一次**；
  4. 关机后重新插回内存卡，将模式拨盘切到**视频 M 档**再开机，即可正常唤醒。
- **欢迎反馈**：如果你能复现并确认具体是哪一项原厂设置或模式导致关机后无法唤醒，欢迎提交 Issue 告知。

### 分层组件与状态

| 目录 | 作用 | 状态 |
| --- | --- | --- |
| `01_state8_base/` | State 8 Flash 持久化底座（8 步刷写、断点续传、完整卸载回 State 0） | 离线 270/270 + 62/62；已上机部署 |
| `02_sd_autostart_packs/prores_alli/` | 独立双文件自启包（ProRes + 43 项 All-Intra） | 离线 11/11 彩排通过 |
| `02_sd_autostart_packs/sd_playback_fix/` | 独立单文件自启包（`S9AUTO.BIN` `1,896 B`，修复高速卡回放黑屏卡顿；@JimiZhou · PR #2） | **2026-12-20 真机已验证** |
| `02_sd_autostart_packs/arri_va_fix/` | `v1.0.6` 叠加包（`S9AUTO.BIN` `1,280 B`，两处带校验写入，让 ARRI LogC3 的实时 Log View Assist 生效；@andrewkng · PR #11） | **2026-12-28 真机已验证实时监看；已合入 v1.1.0** |
| `02_sd_autostart_packs/gyro_ibis_logger/` | 独立陀螺仪 + IBIS 记录包 v1.7（`1,384 B` + `33,280 B` + CFG；@yshui1 · PR #5 / PR #12） | `6K30` (1.3)、`6KOG` (1.5)、`6K65` (1.7) **已上机**；`UNIV` 已并入 `v1.1.0` |
| `03_osd_firmware_pack/` | 通用 5 栏多语言 OSD（**`v1.0.9`**，**7 文件**含 `S9FONT.BIN`，22 可见 / 23 载荷，T43 取景修复、Layer0 唤醒守护、`S9LOG_PREV.BIN` 黑匣子、可开关状态码，含 4 档 HFR、SDR104、17 点位 `1/16000s`） | **离线回归全过 / `0x0118/0x011B` 实拍 PASS / v1.0.9 真机验收 PENDING** |
| `04_osd_developer_docs/` | 12 份开发者手册（2026-12-16 基线镜像） | 参考镜像 |
| `05_android_base_flasher/` | Android 手机端底座刷写与串口开关 App（`v2.2.1`，Material Design 3，中英双语，含源码） | 离线构建与载荷 SHA-256 校验通过；真机 OTG 持续适配中 |

### 安全红线

- 严禁写入 EEPROM 禁区 `0x10F810000..0x10F9163FF`（所有补丁站点已自动校验隔离）。
- 严禁覆写原厂 wrapper 控制块 `0x11E5AAA00` 及服务模式非零区 `0x11E5B4000..0x11E5B6000`。
- 写入前校验 `DC-S9 / FW 0210` 指纹与全站点预检；任何不符零字节写入并安全退出。

### 贡献者与致谢

| 贡献者 / 项目 | 内容与引用 | 说明 |
| --- | --- | --- |
| **`@yshui1`** | [`PR #5`](https://github.com/wlxz-v/latent-venus/pull/5)（合入 `c4a8bfa`，MIT） | 贡献 `02_sd_autostart_packs/gyro_ibis_logger/` v1.7；已逐字节集成 `S9GYRO.DAT` 并做内存隔离与默认 `MODE=OFF` |
| **`@blink1xxxx1`** | [`lumix-s9-mod` PR #4](https://github.com/wlxz-v/lumix-s9-mod/pull/4)（`eed6470`） | 贡献**真 14-bit RAW 静态读出**（`S18` / `0x0112`，`画质解锁 → RAW14bit`） |
| **`@JimiZhou`** | [`PR #2`](https://github.com/wlxz-v/latent-venus/pull/2)（`5745124`，由 **`@scope-mobile`** 合并） | 贡献 `02_sd_autostart_packs/sd_playback_fix/`（`S9AUTO.BIN` `1,896 B`），修复高速卡回放黑屏卡顿 |
| **BetterS9 `fw_0210.h`** | 上游 FW `0210` 拍照快门桩参考 | 参考原 4 处 `1/16000s` getter 桩点位；`v1.0.3` 扩展补齐 `UpdateTVLimit@0x11C8D1C20` 等共 17 点位解锁真实拍照上限 |
| **`hesperus-emulator`** | [`hesperus-project/hesperus-emulator`](https://github.com/hesperus-project/hesperus-emulator)（`GPL-3.0-or-later`，`v0.8.1`） | Rust 开源 4 核 LUMIX DC-S9 硬件级仿真器，用于冷启、UI、跨档切换、`sdfix_flags=0x103` 与 `M 8000 → M 16000` DRAM/LCD 验证 |
| **`@wlxz-v`** | 项目维护者 | State 8 底座、`prores_alli`、`v1.0.5`（外置字库 `S9F1`、唤醒 10× 提速与加固、CN/EN 双包、17 点位 `SS16K`、SDR104、SD 日志、四档独立 HFR）及 Android Base Flasher `v2.2.1` |

---

## English

> ⚠️ **Important: requires a full-featured Type-C or USB 3.0 port and a data cable; otherwise flashing will fail.**

See the standalone English overview in **[README_EN.md](README_EN.md)** and the full bilingual **`v1.0.6 → v1.0.9`** changelog & checksums in **[03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md](03_osd_firmware_pack/RELEASE_NOTES_1.0.9.md)**.

- **Latest English UI (`v1.0.9`, 7 files incl. `S9FONT.BIN`, pure ASCII, 22 visible / 23 PKG)**: [`03_osd_firmware_pack/S9_0210_1.0.9_EN.zip`](03_osd_firmware_pack/S9_0210_1.0.9_EN.zip) (`54,636 B`, SHA-256 `41596c26f681b364f9947174114e49f3d8606d606d24506d9b70153ba77109b8`)
- **Latest Chinese UI (`v1.0.9`, 7 files incl. `S9FONT.BIN`, 22 visible / 23 PKG)**: [`03_osd_firmware_pack/S9_0210_1.0.9_CN.zip`](03_osd_firmware_pack/S9_0210_1.0.9_CN.zip) (`54,489 B`, SHA-256 `b242b2a6f9f0ffa514d902571f5a00a71d7171b8aee215797b0ee9a430aecd7e`)
- **Android Base Flasher App (`v2.2.1`, Bilingual CN/EN, Material Design 3)**: [`05_android_base_flasher/LatentVenus-BaseFlasher-2.2.1.apk`](05_android_base_flasher/LatentVenus-BaseFlasher-2.2.1.apk) (`117,967 B`, SHA-256 `f762d3eec30b01b22fe66f83276c5f05212db1c4307e48a733494d7920e202f5`)
- **Portability**: zero absolute paths anywhere in this repository.
