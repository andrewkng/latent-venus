# Latent Venus `v1.0.9` 发布说明 / Release Notes（CN & EN）

[中文](#中文) · [English](#english)

> **Latest Official Dual-Language Release**: `S9_0210_1.0.9_CN.zip`（中文）/ `S9_0210_1.0.9_EN.zip`（English pure ASCII）
> 100% RAM-only runtime modulation. Requires FW 0210 with State 8 base installed. 7 files per archive (including external `S9FONT.BIN`).

---

## 中文

### 1. 本版修复与新增内容（`v1.0.6 → v1.0.9`，含 `v1.0.7` / `v1.0.8` 迭代合入）

- **菜单标题版本号修正**：`text.title` 更正为 **`S9 1.0.9`**（此前预览包 `1.0.8` 曾误显示 `S9 1.0.7`），CN/EN 字符串池均已二进制核验。
- **T43 模式切换后实时取景比例异常修复**（继承自 `1.0.8`）：OSD 提交画质/模式（`__ca_commit_one`）在刷新描述符后补调原生 `mode_reload`（`0x11C95D990`）链，使切换隐藏模式（如 `0x106` / `0x109` / `0x118`）后实时取景比例立即生效，不再依赖“开始录制一次才恢复比例”；原生非载体回退路径幂等。
- **第二次开机菜单“软件已开、屏幕无显”防护 + 遥测**（继承自 `1.0.8`，针对激活 `0x117` 后热回放再开机的反馈）：
  - 菜单循环内增加 Layer0 失权守护：周期性复检平面槽位与 Layer0 关键属性，被原生显示抢占时重配 `LAYER_CONFIG` / `LAYER_SET_BUF` / `LAYER_ENABLE` 并刷新；持续异常超时安全退出，记新日志事件 **`0x2E OSD_GUARD`**。
  - 热回放（`REPLAY_WARM_OK`）路径补齐显示设置同步，16 ms 假开检查防止盲等。
- **冷启动黑匣子（前次日志自动归档 `A:\S9LOG_PREV.BIN`）**：冷启动（日志头 `boot_cnt == 1`）且非录制、非菜单占用的空闲窗口，在覆盖前把 SD 卡上已有的 `A:\S9LOG.BIN` 归档写入 **`A:\S9LOG_PREV.BIN`**（同样 `2,064 B`、`S9LG` 格式，开机延迟等待 SD 稳定后执行并带重试；只在 RAM 中暂存，禁止在录制/菜单打开/唤醒忙时写 SD）。成功归档记录纯内存事件 **`0x07 BLACKBOX_PREV`**（需开启 `SD LOG 开关` 才会写入新日志）。
- **真实状态十六进制角标（并入 `扩展设置` 可开关项，默认关闭）**：
  - 在 **`扩展设置`（Tab 3）** 末尾新增第 8 行开关：中文 **`模式状态码`**（desc `上栏显示模式与画质码`）、英文 **`HEX BADGE`**（`OFF` / `ON`）。
  - 开启后在菜单顶部右侧显示 `active:C5928:kind` 实时十六进制三元组（激活空闲绿色 / 不一致或异常琥珀色），位置 `x=684..828` 避开右上角页码（`x=840`）。
  - 开关使用 `M3_EXT_FLAGS` **bit8（`0x100`）**（行索引 7，`shift=8, mask=1`），持久化到 `S9MOD.CFG`（`+0x0C` 32 位字，与旧版 28 B 格式及 XOR 校验完全兼容）。默认 `OFF`（从 1.0.6/1.0.8 升级时旧 `S9MOD.CFG` 自然默认关闭），原有 `0..6` 行索引不变，Tab 3 自动按每页 6 行分两页显示。
- **随附 `decode_s9log.py` 同步更新**：支持解码 `0x07 BLACKBOX_PREV`、`0x2E OSD_GUARD`（以及既有 `0x06/0x2B/0x2C` 等），可直接解码 `S9LOG.BIN` 与 `S9LOG_PREV.BIN`。

### 2. 黑匣子取证用法（复现“第二次开机无法唤醒”时）

1. 进入菜单 `扩展设置 → SD LOG 开关` 设为 **`开启`**（首次归档不依赖当前内存开关，但写入新日志事件需开启它）。
2. 复现异常关机/第二次开机无法唤醒后，**彻底断电或拔电池 30 秒**，再冷启动一次相机并保持空闲数秒（让黑匣子完成 SD 归档）。
3. 关机取卡，根目录下 **`S9LOG_PREV.BIN`** 为上一开机周期的完整日志，**`S9LOG.BIN`** 为本次日志。用随附解码器解码：
   `python decode_s9log.py S9LOG_PREV.BIN` 与 `python decode_s9log.py S9LOG.BIN`，连同是否开启 `模式状态码` 后看到的 `active:C5928:kind` 数值一并反馈。

### 3. 构建产物与校验和（`python` == `python -O` 确定性一致）

| 语言包 | 大小（7 文件） | `S9CORE.BIN` | 软余量 | Zip SHA-256 |
| --- | ---: | ---: | ---: | --- |
| **`S9_0210_1.0.9_CN.zip`** | `54,489 B` | `41,228 B` | `17,140 B` | `b242b2a6f9f0ffa514d902571f5a00a71d7171b8aee215797b0ee9a430aecd7e` |
| **`S9_0210_1.0.9_EN.zip`** | `54,636 B` | `41,276 B` | `17,092 B` | `41596c26f681b364f9947174114e49f3d8606d606d24506d9b70153ba77109b8` |

- 两包均为 **7 个文件**：`S9AUTO.BIN`、`S9CORE.BIN`、`S9MOD.PKG`、`S9MOD.CFG`、`S9GYRO.DAT`、`S9GYRO.CFG`、`S9FONT.BIN`。除 `S9CORE.BIN` 外，其余 6 个文件与 `v1.0.8` 逐字节相同（`S9MOD.PKG` SHA-256 保持 `18a25e63ea55616cb1cd2e0b05cab9df451c8bb42e76ee2b68597795883d7bd4`，23 载荷 / 22 可见项不变）。
- 23 档 `S9MOD.PKG`、四档 HFR、NTSC 安全载体（`0x0118`/`0x011B` 在 NTSC 下 HUD 显示 `FHD 100p` 为预期行为，实录仍为 `119.88p`）原样继承自 `v1.0.6` 并持续保留。

### 4. 离线回归验证与真机验收边界

- **Unicorn 验证（CN/EN 双包均通过，0 次 EEPROM 写入）**：`S9MOD.PKG` 结构/清单一致（`__pkg_structure_guard` 通过）；黑匣子 B1–B4（冷启归档成功与落盘校验、录制中/菜单忙/唤醒忙拒绝写卡与延迟重试、失败重试、热启 `boot_cnt>=2` 不归档）全过；角标 G0–G3（bit8=0 零绘制、bit8=1 字符串与配色准确且不压页码、`__menu_draw` 内调用存在、Tab 3 行 7 `__m3_ext_toggle` 切换并写穿 `S9MOD.CFG` `+0x0C`）全过；既有 `verify_test6`（9/9）、`verify_test7_fixes`（9/9）、`verify_test8_log`（8/8）、`test_v107_wakefix`（8/8）全过。
- **T43 离线仿真**：此前在 Hesperus v0.8.1 隔离环境对 `MOV → S6_32 → S9_52 → HFR_OG → 非载体` 链验证 `mode_reload` 修复后实时取景相关状态按目标更新；本包编译后的 `S9CORE.BIN` 已在 Unicorn 中核验调用链与补丁完整性。
- **真机验收状态（`PENDING`，请上机确认）**：① 模式切换后 Live View 比例是否立即正常；② 激活后二次开机唤醒（20/10/10 轮）及 `0x2E OSD_GUARD` 事件触发情况；③ `扩展设置 → 模式状态码 / HEX BADGE` 开启后的实机显示效果与重启保持；④ 黑匣子复现时 `S9LOG_PREV.BIN` 的实际捕获内容。

### 5. 使用须知（关机后菜单无法唤醒的恢复方法）

- **可能原因**：原厂某项设置或原生显示平面抢占可能干扰扩展菜单唤醒；`v1.0.9` 已内置 Layer0 失权守护并附黑匣子取证能力，若仍偶发失败可按下面步骤恢复并反馈日志。
- **最稳定的恢复步骤**：
  1. 在相机菜单中**恢复默认出厂设置**；
  2. 关机后**断开数据线、拔出内存卡、扣下电池**（建议静置约 30 秒彻底断电）；
  3. 装回电池，**无卡开机启动一次**；
  4. 关机后重新插回内存卡，将模式拨盘切到**视频 M 档**再开机。
- 若开启 **`模式状态码`** 时能看到顶部十六进制三元组（说明菜单 Layer0 已上屏），请把该数值连同 `S9LOG.BIN` / `S9LOG_PREV.BIN` 一起提交 Issue。

---

## English

### 1. What's Fixed & New (`v1.0.6 → v1.0.9`, incorporating `v1.0.7` / `v1.0.8`)

- **OSD menu version title fix**: `text.title` now reads **`S9 1.0.9`** (the interim preview zip had shown `S9 1.0.7`). Verified in both CN and EN string pools.
- **T43 mode-switch live-view aspect-ratio fix** (from `1.0.8`): `__ca_commit_one` now calls native `mode_reload` (`0x11C95D990`) after descriptor refresh when committing a quality/mode change in OSD, so Live View geometry updates immediately upon switching hidden profiles instead of only after starting a recording.
- **Second-boot menu “open in software, blank on screen” guard & telemetry** (from `1.0.8`): periodic Layer0 ownership/attribute guard inside the menu loop reconfigures `LAYER_CONFIG` / `LAYER_SET_BUF` / `LAYER_ENABLE` + refresh if native display steals the layer (closing safely with new event **`0x2E OSD_GUARD`** if unrecoverable); warm-replay (`REPLAY_WARM_OK`) display sync and 16 ms fake-open check added.
- **Cold-boot black box (`A:\S9LOG_PREV.BIN`)**: On a cold boot (`boot_cnt == 1`), during an idle window (not recording, menu closed, wake not busy), the previous SD `A:\S9LOG.BIN` is archived to **`A:\S9LOG_PREV.BIN`** before the new log overwrites it (2,064 B `S9LG` ring format, post-init delay + retries, SD writes strictly gated off while recording/menu/busy). Emits pure-RAM event **`0x07 BLACKBOX_PREV`** on success (only persisted when `SD LOG` is ON).
- **Real-status hex badge as a toggleable setting (default OFF)**:
  - Added as row 8 of **`SETUP` (Tab 3)** (`MENU_EXT_COUNT` 7 → 8, auto-paged 6 rows per page): English **`HEX BADGE`** (`OFF` / `ON`), Chinese **`模式状态码`** (`关闭` / `开启`).
  - When ON, draws `active:C5928:kind` at the top-right (`x=684..828`, clear of the `x=840` page number) in green (active idle match) or amber (mismatch/transition).
  - Stored in `M3_EXT_FLAGS` **bit 8 (`0x100`)**, persisted into `S9MOD.CFG` at offset `+0x0C` (32-bit word, 100% backward/forward compatible with existing 28 B files and XOR checksum). Default is **OFF** (existing `S9MOD.CFG` loads with bit8=0); original rows `0..6` keep their indices.
- **Bundled `decode_s9log.py` updated**: Decodes `0x07 BLACKBOX_PREV`, `0x2E OSD_GUARD`, and earlier event IDs; works on both `S9LOG.BIN` and `S9LOG_PREV.BIN`.

### 2. Artifacts & Checksums (`python` == `python -O` reproducible)

| Archive | Size (7 files) | `S9CORE.BIN` | Soft Free | Zip SHA-256 |
| --- | ---: | ---: | ---: | --- |
| **`S9_0210_1.0.9_CN.zip`** | `54,489 B` | `41,228 B` | `17,140 B` | `b242b2a6f9f0ffa514d902571f5a00a71d7171b8aee215797b0ee9a430aecd7e` |
| **`S9_0210_1.0.9_EN.zip`** | `54,636 B` | `41,276 B` | `17,092 B` | `41596c26f681b364f9947174114e49f3d8606d606d24506d9b70153ba77109b8` |

- All 7 files per archive. Six non-code files are byte-identical to `v1.0.8` (`S9MOD.PKG` unchanged: 23 PKG profiles / 22 visible items). Includes `v1.0.6` NTSC safe-carrier fix (`0x0118`/`0x011B` showing `FHD 100p` HUD in NTSC is expected safe-carrier behavior; clips still record `119.88p`).
- Enable `SD LOG` and `HEX BADGE` (`SETUP` page 2) when testing. If the second-boot wake issue occurs, pull the battery (or full power cycle), cold-boot once idle for a few seconds, then read `S9LOG_PREV.BIN` with `decode_s9log.py` and report it along with the top-right hex badge value.

### 3. Offline Verification & Real-Camera Status (`PENDING`)

- **Unicorn (CN & EN, 0 EEPROM writes)**: `S9MOD.PKG` guard PASS; black box B1–B4 PASS (cold archive, recording/menu/wake-busy write suppression, retries, warm `boot_cnt>=2` skip); badge G0–G3 PASS (OFF draws nothing, ON renders accurate text/colors/position, `__menu_draw` call site present, row 7 toggle persists bit8 in `S9MOD.CFG` without touching bits 0–7); legacy `verify_test6` (9/9), `verify_test7_fixes` (9/9), `verify_test8_log` (8/8), `test_v107_wakefix` (8/8) all PASS.
- **Real-camera acceptance (`PENDING`)**: post-switch Live View geometry, 20/10/10 second-boot wake cycles & `0x2E` guard counters, badge legibility/persistence, and real `S9LOG_PREV.BIN` capture are to be verified on camera.
