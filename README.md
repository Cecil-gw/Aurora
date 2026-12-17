# Aurora

<p align="center">
  <img src="resources/assets/app-icon.png" width="120" alt="Aurora">
</p>

<p align="center">
  一款基于 <b>Python + PySide6 + ADB + scrcpy</b> 的 Windows Android 投屏与设备管理工具
</p>

<p align="center">
  <img alt="platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11-59816F">
  <img alt="python" src="https://img.shields.io/badge/python-3.11%2B-3776AB">
  <img alt="pyside6" src="https://img.shields.io/badge/PySide6-6.7%2B-41CD52">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-green">
</p>

---

## 下载公开版

| 设备 | 下载 | 安装 |
|---|---|---|
| Windows 10/11 x64 | [Aurora 1.5.5 安装包](https://github.com/Cecil-gw/Aurora/releases/download/v1.5.5/AuroraSetup.exe) | 退出旧版后运行 |
| Windows 免安装 | [Aurora 便携版](https://github.com/Cecil-gw/Aurora/releases/download/v1.5.5/Aurora-Portable.zip) | 解压整个目录，运行 Aurora.exe |
| Android 8.0+ | [Sìglow 0.20](https://github.com/Cecil-gw/Aurora/releases/download/v1.5.5/Siglow-0.20.apk) | 在手机或平板打开 APK，按系统提示安装 |
| Debian 13（可选） | [Aurora Server 0.5.0](https://github.com/Cecil-gw/Aurora/releases/download/v1.4.0/AuroraServer-0.5.0.tar.gz) | [自己搭建远程投屏服务](server/SmartCastServer/README.md) |

[更新日志](CHANGELOG.md) · [SHA-256 校验值](https://github.com/Cecil-gw/Aurora/releases/download/v1.5.5/SHA256SUMS.txt)

## 不开 USB 调试的本地投屏

在电脑的「网络连接设备 → Sìglow APK」点击「开始接收」，会打开独立窗口。手机打开 Sìglow 的「本地投屏到电脑」，展开步骤后查找电脑，核对两边编号并允许共享。编号不用填写。

查找不到时，展开手机的「找不到电脑？手动填地址」，填写电脑接收窗口里对应 Wi-Fi 或 USB 网卡的 IPv4 地址。两端需要处于可互访网络，也可以插线后手动开启 USB 网络共享。校园网隔离可能导致发现和连接失败。本地模式只传画面，不含声音和反向控制。

手机投屏窗口保留最小化、最大化和关闭按钮，支持拖动缩放。远程手机投屏时按 Ctrl+P 可调整帧率、画面长边和码率上限，F11 切换全屏。

## 电脑声音

电脑投到手机和平板时，Aurora 会采集连接时 Windows 默认播放设备的声音，手机使用媒体音量调节。需要 Aurora 1.5.5、Sìglow 0.20，以及支持音频协商的服务端。管理员可从本次 Release 下载 AuroraServer-audio.tar.gz，解压后执行其中的 update-debian.sh，保留旧配置和证书。旧服务器会拒绝带音频的连接。

切换电脑耳机或扬声器后请重新连接。手机投电脑和不开 USB 调试的本地投屏暂时只传画面。

## 双向远程投屏

本地投屏不需要账号或服务器。跨网时两端都需联网，优先直连，必要时通过 TURN 中继，可能消耗移动流量。

1. 在 Aurora 打开「设备管理 → 网络连接设备 → 远程投屏」。首次使用粘贴管理员提供的完整邀请码，或选择自建服务器并按提示填写 IPv4、证书指纹和桌面令牌。邀请码 15 分钟内有效，仅能兑换一次。不要分享管理员令牌。
2. 想在手机看电脑，选「电脑 → 手机」。想在电脑操作手机，选「手机 → 电脑」。生成配对码后，在 Sìglow 点「扫描电脑二维码」，允许相机并对准二维码，或长按按钮从相册选择。只确认可信电脑，核对两端四位数字。
3. 电脑投到手机时，单指按住拖动，双指轻点为右键、上下滑动滚动。点「直触」切到触控板模式。电脑共享窗口的「投屏参数」可设置帧率、画面长边和码率上限，默认自动。顶部可切屏、打开键盘和切换画质。阅读小字选「画质优先」，视频选「流畅优先」，默认自动匹配。受屏幕、网络和编码能力影响，无法保证固定帧率或无损画质。
4. 自有设备可勾选「记住此设备」。保持电脑唤醒、联网并打开远程窗口，手机点「连接我的电脑」免码重连。最近记住的一台设备可查看和控制电脑各屏幕。在「服务设置」取消免确认，或关闭远程窗口停止等待。
5. 手机投到电脑时，按提示开启 Sìglow 无障碍服务并允许本次屏幕共享。可在手机停止共享。受保护内容可能黑屏。

服务管理员使用 [服务器说明](server/SmartCastServer/README.md) 配置服务。0.5.0 支持在「服务设置」生成邀请码、查看和撤销设备授权。旧服务可继续使用已有配对功能。

## USB 调试与Sìglow APK

在「设备管理」点击投屏时，Aurora 优先使用手机已授权的 USB 调试。未授权、ADB 离线或只被 Windows 识别时，设备卡片提供「使用Sìglow APK」。USB 调试投屏启动失败后，Aurora 会打开接收页。手机仍需手动选择电脑并授权，不会自动共享屏幕。

| | USB 调试投屏 | Sìglow APK |
| --- | --- | --- |
| 条件 | 支持数据传输的线、开发者选项、USB 调试并授权电脑 | Android 8.0 及以上，安装 Sìglow.apk，允许屏幕共享 |
| 传输 | 通过内置 ADB 走 USB，不需要网络 | 手机手动开启 USB 网络共享，或使用允许互访的局域网 |
| 能力 | 支持反向控制、文件管理和多设备，音频和部分控制受系统版本及厂商限制 | 一次接收一台手机画面，无音频、反向控制、文件管理或熄屏投屏 |

仅插线识别出手机不等于可以接收画面。仅充电模式或部分机型可能不出现在列表，可从「网络连接设备 → Sìglow APK」手动开始接收。接收页提供安装包目录。手机上核对电脑编号后再共享。受保护内容可能黑屏。

USB 网络共享依赖手机系统及电脑网卡驱动，电脑上网可能消耗手机流量。自动发现失败时，输入电脑对应网卡的 IPv4 地址。校园网隔离、防火墙等可能阻止 UDP/TCP 38675 通信，手动输入 IP 也无法绕过隔离。仅在可信网络使用，结束后停止接收。若要切回 USB 调试，请先停止接收，授权 USB 调试并刷新设备列表。

可在 AirCast 目录使用 JDK 21 和 Android SDK 构建。将 API 35 平台目录放在 `android-35`，将含 aapt、zipalign 和 lib 的构建工具目录放在 `android-15`，在 Windows PowerShell 7 运行 `./build.ps1`，首次构建会在当前 Windows 账户下生成本地签名。

打包电脑版前，请在本地准备签名后的 `AirCast/Public.apk`。安装包由 SmartCast.spec 随电脑版分发，签名密钥不要提交到仓库。

## 目录

- [简介](#简介)
- [功能特性](#功能特性)
- [界面预览](#界面预览)
- [快速开始](#快速开始)
- [使用指南](#使用指南)
- [项目结构](#项目结构)
- [技术架构](#技术架构)
- [开发与测试](#开发与测试)
- [打包发布](#打包发布)
- [常见问题](#常见问题)
- [兼容性与限制](#兼容性与限制)
- [致谢](#致谢)
- [许可证](#许可证)

---

## 简介

Aurora 是一个面向 Windows 的 Android 设备投屏与管理工作台。它把 **ADB 设备连接**、**scrcpy 投屏**、**手机控制**、**屏幕调节**、**截图录屏** 整合进同一个界面，并针对多设备场景做了完整隔离：

- 每一台设备都通过 **ADB serial** 独立标识、独立配置、独立投屏；
- USB 与 Wi-Fi（ADB TCP/IP）设备统一管理；
- 所有 ADB 命令在后台线程执行，界面不会卡死。

与直接用命令行跑 `scrcpy` 相比，Aurora 额外提供：设备信息与编码器能力检测、硬件编码器优先的自动参数推荐、多会话状态中心、截图/录屏归档管理，以及一键安装包。

## 功能特性

### 设备连接

- **USB 设备**：插入即自动扫描识别，读取型号、Android 版本、分辨率、DPI。
- **Wi-Fi 设备**：手动输入 `IP:PORT`（支持整段粘贴 `192.168.1.23:5555`），或只填 IP + 端口。
- **局域网扫描**：自动探测本机 /24 子网的常用 ADB 端口（5555–5560），并直连最近连接过的历史地址（可覆盖 Android 11+ 的随机端口）。
- **连接校验**：`adb connect` 返回成功不算数，还会二次核对 `adb devices` 状态并做 shell 探活，才会认定连接成功。
- **精确断开**：只断开指定的 `IP:PORT`，不影响其他 USB / Wi-Fi 设备与正在进行的投屏。
- **状态识别**：`device` / `offline` / `unauthorized` / `disconnected` 分别呈现，未授权、离线、超时、连接被拒绝（10061）、超时（10060）、端口被占用（10013）都有独立提示。

### 投屏

- 按 serial 独立启动 / 停止，支持 **多台 USB + 多台 Wi-Fi 同时投屏**。
- 自动检测设备可用编码器，**硬件编码器优先**，并给出码率建议。
- 每个设备可独立保存编码、分辨率、帧率、码率、音频设置，互不覆盖。
- 支持 **熄屏投屏**（`--turn-screen-off`）：手机屏幕关闭，电脑画面照常。
- 支持 **全屏切换**：直接控制 scrcpy 窗口，不修改手机设置。
- 投屏期间自动放缓设备扫描，减少资源占用。
- 默认以**设备原生分辨率**为基准投屏；OpenGL 渲染自动禁用 mipmap，窗口缩放不发糊；码率按设备与编码器自动抬升下限，动态画面不糊屏。
- **超清虚拟显示器**：放大窗口超过手机原生分辨率时，可让设备按 1920×1080 / 2560×1440 / 3840×2160 重新渲染画面，放大依然锐利（Android 10+）。
  - 虚拟显示器黑屏（ColorOS / realme UI 等桌面不支持副屏）时自动启动兜底应用；
  - 设置中可**图形化选择**要投屏的应用（搜索中文名，列表按设备缓存 10 分钟）；
  - 局限：投屏内容为所选应用窗口，不含系统桌面与任务切换。

### 手机控制

- 一键 **返回 / 主页 / 多任务 / 音量+ / 音量− / 静音 / 锁屏 / 电源菜单 / 唤醒**。
- 所有命令严格携带设备 serial，多设备同时在线也不会串台。
- 投屏窗口下方提供**悬浮控制条**，跟随窗口移动，操作时不会抢走投屏窗口焦点。

### 屏幕控制

- **亮度**：滑块调节、自动亮度开关、一键恢复原始亮度。
- **旋转**：自动旋转 / 强制竖屏 / 强制横屏。
- **常亮**：临时把休眠时间设为无限，并可恢复原始值。
- 所有修改前都会记录设备原始设置（按设备持久化到 `devices.json`），可随时手动恢复。
- 厂商 ROM 拒绝修改时会给出明确错误，而不是静默失败。

### 投屏中心

- 统一展示所有会话：设备名、USB / Wi-Fi 标识、状态、**实时运行时长**、实际使用的编码器 / 码率 / 分辨率 / 帧率。
- 单会话独立停止、全屏，不影响其他会话。
- 会话状态与 ADB 在线状态相互独立（设备离线 ≠ 投屏进程已退出）。

### 媒体管理

- **截图**：通过 `adb exec-out screencap` 获取原始 PNG 字节流，避免文本模式解码损坏图像。
- **录屏**：使用 scrcpy 的 `--no-window --record`，停止时正常收尾保证 mp4 可播放。
- 文件按设备型号分目录存放，型号名经过安全清洗，不会出现非法路径字符。
- **历史记录持久化**，支持按设备 / 类型筛选，打开文件、打开目录、删除记录、删除文件（二次确认，删记录与删文件互不影响）。
- 文件被用户手动删除时，历史记录会标记为“缺失”而不是报错。

### 文件传输

- 侧边栏「文件传输」提供电脑与手机双向多文件传输。
- 发送到手机：真实 ADB 目录浏览、新建文件夹、多文件追加、自动去重、单项移除。
- 从手机取回：跨目录勾选、待选列表保留、全选当前目录、电脑保存目录选择。
- 同名文件支持自动重命名、覆盖、跳过或取消，不会静默覆盖。
- 显示文件数量、大小和文件级进度；成功项移除，失败项保留重试。
- 支持把手机文件直接拖到 Windows 桌面或资源管理器。

### 视觉与背景

- 浅色主题（无边框圆角窗口）、自定义标题栏、右下角缩放。
- **页面动态背景**：每个页面可放一张自己的插画，切换页面自动更换；
  图片缺失自动回退纯色，不影响启动。
- 三种展示模式（全区域 / 右侧装饰 / 水印），支持透明度、位置与浅色遮罩调节。
- 功能面板半透明，插画自然透出，文字对比度保持充足。

### 其他

- 内置“使用指南”页面，覆盖 USB 与 Wi-Fi 两种连接方式。
- 自动检查 GitHub Releases，设置页可手动检查并打开新版本下载页。
- 运行日志页面，支持查看、清空、导出。
- 选项框 / 数字框**禁用鼠标滚轮**，避免浏览页面时误改参数。

## 界面预览

### 首页

![首页](docs/screenshots/home.png)

### 设备管理

![设备管理](docs/screenshots/devices.png)

### 投屏中心 / 媒体管理

<p align="center">
  <img src="docs/screenshots/sessions.png" width="49%" alt="投屏中心">
  <img src="docs/screenshots/media.png" width="49%" alt="媒体管理">
</p>

### 使用指南 / 设置

<p align="center">
  <img src="docs/screenshots/guide.png" width="49%" alt="使用指南">
  <img src="docs/screenshots/settings.png" width="49%" alt="设置">
</p>

## 快速开始

### 方式一：安装包（推荐给普通用户）

1. 下载 `AuroraSetup.exe`；
2. 双击运行，阅读并同意许可协议；
3. 选择安装位置（默认 `C:\Program Files\Aurora`，可勾选仅当前用户免管理员）；
4. 完成后从开始菜单或桌面快捷方式启动。

卸载：Windows「设置 → 应用」中搜索 Aurora 即可卸载，会一并清理快捷方式。

### 方式二：源码运行（开发者）

环境要求：**Windows 10 / 11 64 位**、**Python 3.11+**。

```powershell
git clone https://github.com/Cecil-gw/Aurora.git
cd smartcast

python -m venv .venv
.\.venv\Scripts\activate

pip install -r requirements.txt
python main.py
```

> 项目已内置 `adb.exe` 与 `scrcpy` 运行文件（`resources/`），无需另行安装。
> 如需使用系统自带的 ADB / scrcpy，可在「设置 → 工具路径」中指定。

## 使用指南

### 方式一 · USB 调试投屏（优先）

1. **找到手机版本号**　realme / OPPO 通常在「设置 → 关于本机 → 版本信息 → 版本号」。三星在「关于手机 → 软件信息 → 编译编号」，小米在「我的设备 → 全部参数与信息」中找 OS 或 MIUI 版本。菜单名称随系统版本变化。
2. **开启开发者模式**　连续点按版本号或编译编号约 7 次，按提示输入锁屏密码，直到出现已进入开发者模式的提示。若提示已处于开发者模式，直接进行下一步。
3. **打开 USB 调试开关**　返回设置，搜索「开发者选项」。realme 通常在「系统设置」或「其他设置」里。打开页面顶部总开关，找到「调试 → USB 调试」，开启并确认。无需开启无线调试或 OEM 解锁。
4. **连接并授权这台电脑**　打开 Aurora，解锁手机，用支持数据传输的 USB 线连接。若手机只充电，下拉通知栏点 USB 通知，选择「文件传输」。出现「允许 USB 调试吗？」时，仅对可信电脑点「允许」，无需勾选始终允许。
5. **在设备管理中开始投屏**　点击「刷新」，找到对应型号，选择「USB 调试投屏」。无需联网。声音通常需要 Android 11 及以上，部分机型还需单独授权键鼠控制。
6. **没弹出授权提示怎么办？**　保持手机解锁，重插数据线或更换 USB 接口。仍无效时，可在开发者选项中撤销 USB 调试授权再重连，这会清除此前信任的所有电脑。用完可关闭 USB 调试。

### 方式二 · Sìglow APK（免调试）

1. **在电脑打开接收页**　在「设备管理」点击设备卡片上的「使用Sìglow APK」。没有卡片也能用，进入「设备管理 → 网络连接设备 → Sìglow APK → 开始接收」。
2. **首次使用，安装Sìglow**　在接收页点「打开 APK 所在文件夹」。将 Sìglow.apk 通过 USB 文件传输复制到手机的 Download 文件夹，在手机文件管理器中打开并安装。需要 Android 8.0 及以上。若系统要求允许安装未知应用，仅为可信文件管理器临时开启，安装后关闭。
3. **选择一种连接方式**　用数据线时，在手机设置搜索并手动开启「USB 网络共享」，等待电脑出现新的以太网地址。仅插线无法传送画面，电脑上网可能消耗手机流量。也可以让两端连接允许设备互访的 Wi-Fi，无需插线。
4. **核对编号，允许共享**　手机打开「Sìglow」，点「查找局域网电脑」，选择与电脑显示一致的编号。每次投屏都需在系统弹窗中允许共享。分享前请先收起隐私内容。
5. **找不到电脑怎么办？**　在手机输入电脑接收页对应网卡的 IPv4 地址，再点「查找局域网电脑」。USB 网络共享选新增的以太网地址，Wi-Fi 选 WLAN 地址。若校园网隔离设备或防火墙阻止连接，手动输入也可能无效。
6. **了解限制并结束投屏**　一次仅接收一台手机的画面，无声音、反向控制、文件管理或熄屏投屏，受保护内容可能黑屏。手机点「停止共享」，电脑点「停止接收」。要切回 USB 调试，按方式一授权并刷新。

### Wi-Fi 连接（ADB TCP/IP）

> 注意：`adb connect IP:5555` 适用于**已开启 TCP/IP ADB** 的设备，不等同于 Android 11+ 的「无线调试配对」。

1. 让手机开启 ADB 网络调试。最常见方式：先用 USB 连接一次，执行 `adb tcpip 5555` 后拔线；
2. 确认手机与电脑处于**同一局域网**；
3. 设备管理页点「网络连接设备」；
4. 输入 `192.168.1.23:5555` 这样的完整地址，或只填 IP 再单独填端口；
5. 不确定 IP 时点「扫描局域网」；
6. 连接成功后卡片会以 Wi-Fi 标识出现，点「开始投屏」即可。

Android 11+ 的「无线调试」端口是随机的（如 `39401`），全子网扫描无法发现；但**连接过一次之后地址会被记住**，下次扫描会优先直连，秒级恢复。

### 文件传输

1. 进入侧边栏「文件传输」，选择目标设备；
2. 发送到手机：选择手机目标目录，再选择电脑文件，确认后点「发送到手机」；
3. 从手机取回：点「选择手机文件」跨目录勾选文件，再选择电脑保存目录，点「取回到电脑」；
4. 同名文件可选择自动重命名、覆盖、跳过或取消；
5. 手机文件浏览器中选中文件后，可直接拖到 Windows 桌面或资源管理器。

### 手机控制 / 屏幕控制

- 首页「手机控制」面板：设置当前主设备后可直接发送按键；
- 首页「屏幕控制」面板：亮度、旋转、常亮、恢复；
- 投屏运行后，投屏窗口下方会出现**两行悬浮控制条**（按键 + 屏幕控制）。

### 截图 / 录屏

在首页「屏幕控制」面板或悬浮控制条上：

- 点「截图」→ 保存到 `Aurora/screenshots/设备型号/`；
- 点「录屏」→ 开始无声录制；再点一次「停止录屏」→ 保存到 `Aurora/recordings/设备型号/`；
- 到侧边栏「媒体管理」中查看历史、打开文件或目录。

## 项目结构

```
Aurora/
├── main.py                     # 应用入口
├── SmartCast.iss               # Inno Setup 安装包脚本
├── requirements.txt
├── core/                       # 业务核心（无 UI 依赖）
│   ├── adb_manager.py          # ADB 执行封装（serial 隔离、shell、devices）
│   ├── adb_network_manager.py  # 无线连接 / 断开 / 状态校验 / Server 恢复
│   ├── network_scanner.py      # 局域网多端口扫描 + 历史地址直连
│   ├── device_info.py          # 设备模型与 USB / Wi-Fi 类型识别
│   ├── device_control.py       # 手机按键 + 屏幕控制 + 原始设置备份
│   ├── encoder_detector.py     # 编码器能力检测
│   ├── parameter_optimizer.py  # 码率建议（硬件编码优先）
│   ├── cast_session.py         # 投屏会话模型与时长格式化
│   ├── scrcpy_manager.py       # scrcpy 进程 / 窗口 / 会话生命周期
│   ├── media_manager.py        # 截图、录屏、媒体历史
│   └── file_transfer.py        # ADB push/pull、目录浏览、命名冲突
├── workers/                    # QThread 后台任务
│   ├── device_worker.py        # 定时设备扫描
│   ├── detection_worker.py     # 编码器检测线程
│   ├── control_worker.py       # 手机控制命令
│   ├── screen_worker.py        # 屏幕控制命令
│   ├── media_worker.py         # 截图 / 录屏
│   ├── file_transfer_worker.py # 文件传输与手机目录读取
│   ├── network_worker.py       # 无线连接 / 断开 / 扫描 / ADB Server
│   └── tool_check_worker.py    # 工具可用性检测
├── ui/
│   ├── main_window.py          # 主窗口与信号总线
│   ├── theme.py                # 主题与样式表
│   ├── icons.py                # 内置 SVG 图标
│   ├── components/             # 卡片、标题栏、控制条、面板等复用组件
│   └── pages/                  # 首页 / 设备 / 投屏中心 / 媒体 / 文件传输 / 设置 / 指南 / 日志
├── utils/
│   ├── config_manager.py       # settings.json + devices.json
│   ├── system_utils.py         # 工具路径解析、命令执行
│   └── logger.py
├── resources/
│   ├── adb/                    # 内置 ADB
│   ├── scrcpy/                 # 内置 scrcpy 及依赖
│   └── assets/
│       ├── app-icon.png        # 应用图标
│       └── illustrations/      # 背景插画（用户自行放置）
├── tests/                      # 单元测试 + UI 冒烟测试
└── docs/                       # 使用、架构、开发文档
```

## 自定义页面背景

把图片放到 `resources/assets/illustrations/<页面>/background.png`，重启后切换页面即可看到效果：

```
resources/assets/illustrations/
├── home/background.png       首页
├── devices/background.png    设备管理
├── casting/background.png    投屏中心
├── control/background.png    设备控制（详情页）
├── media/background.png      媒体管理
├── transfer/background.png   文件传输
├── cast_settings/background.png  投屏设置
├── settings/background.png   设置
└── logs/background.png       运行日志
```

- 图片建议 16:9 横图、宽度 1600px 以上，单张 < 5MB；
- 超过 2560px 宽会自动缩小解码以节省内存；
- 图片缺失或损坏时自动回退纯色背景，不会报错；
- 各页面的默认展示模式、透明度、缩放与遮罩集中在 `ui/theme.py` 的 `BACKGROUND_SPECS`；
- 也可在 `settings.json` 中调整 `background_enabled` / `background_opacity` /
  `background_mode`（fill / right / watermark）/ `background_position`（left / center / right）。

详见 [resources/assets/illustrations/README.md](resources/assets/illustrations/README.md)。

## 技术架构

### 分层

```
UI 层 (PySide6 Widgets)
   │  Signal / Slot
   ▼
Worker 层 (QThread)          ← 所有耗时 ADB 操作在这里执行
   │
   ▼
Core 层 (纯 Python)          ← 可直接单元测试，无 Qt 依赖（scrcpy 除外）
   │
   ▼
adb.exe / scrcpy.exe
```

### 关键设计

| 主题 | 做法 |
|---|---|
| 设备标识 | 统一使用 ADB serial（USB 为硬件序列号，Wi-Fi 为 `IP:PORT`），贯穿扫描、配置、投屏、控制、媒体 |
| 命令执行 | 全部经由 `AdbManager.shell(serial, ...)`，**永不**使用不带 `-s` 的全局命令 |
| 线程安全 | 每类操作独立 QThread；同设备同类操作防重入；worker 内部兜底捕获异常，保证信号必达 |
| 配置隔离 | `devices.json` 以 serial 为键，保存每台设备的投屏参数与屏幕原始设置 |
| 窗口控制 | 通过进程 PID 定位 scrcpy 窗口（不依赖窗口类名），实现全屏与悬浮控制条跟随 |
| 二进制处理 | 截图使用 `exec-out screencap -p` 字节流，绕开文本模式解码 |
| 计时 | 会话时长用 `time.monotonic()` 计算，UI 定时器仅刷新显示，不触发任何 ADB 命令 |

## 开发与测试

```powershell
# 全量单元测试
python -m unittest discover tests -p "test_*.py"

# 编译检查
python -m compileall core ui workers utils main.py

# UI 冒烟测试（无头）
$env:QT_QPA_PLATFORM='offscreen'
$env:PYTHONPATH='.;vendor'
python tests\ui_refactor_smoke.py
python tests\home_layout_smoke.py
python tests\main_window_network_smoke.py
```

测试约定：

- 全部使用 mock 隔离真实 ADB / scrcpy，不依赖真机；
- 覆盖正常路径、异常路径、QThread 生命周期、重复操作与设备隔离；
- 不使用降低断言的方式换取通过。

详见 [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)。

## 打包发布

```powershell
# 先准备 Android SDK、JDK、WebRTC 与 ZXing 依赖及本地签名环境
pwsh -File AirCast/build.ps1
python -m PyInstaller --noconfirm SmartCast.spec
& "C:\Program Files\Inno Setup 7\ISCC.exe" SmartCast.iss
```

产物：`dist\AuroraSetup.exe`（含许可协议页、安装路径选择、开始菜单与桌面快捷方式、控制面板卸载入口）。

## 常见问题

**连不上 Wi-Fi 设备？**
依次检查：是否同一局域网 → 手机 ADB 网络调试是否开启 → 端口是否正确 → Windows 防火墙是否拦截（错误码 10013）。

**设备显示「未授权」？**
在手机的开发者选项中「撤销 USB 调试授权」，重新连接并在弹窗中允许。

**设备显示 offline？**
网络抖动或休眠导致。恢复 Wi-Fi 后重新连接即可，设备的独立投屏配置不会丢失。

**亮度调节报错？**
部分 Android 11+ 机型由厂商策略保护 `screen_brightness`，ADB 无法修改，属于系统限制。

**录屏没有声音？**
当前录屏使用 `--no-audio`，仅录制画面，避免各厂商音频权限差异导致录制失败。

## 兼容性与限制

- 仅支持 **Windows**（依赖 `CREATE_NO_WINDOW`、Win32 窗口 API）；
- 内置 **scrcpy 5.0.1**，`--turn-screen-off`、`--record` 等参数以该版本为准；
- 暂不支持 Android 11+ 无线调试的**配对码流程**（`adb pair`）；
- 暂不支持 mDNS 自动发现、USB 一键切换 Wi-Fi；
- 悬浮控制条、全屏切换依赖 Win32 窗口 API，仅在 Windows 下生效；
- 录屏为无声录制，且无法在已有投屏会话中动态开启（scrcpy 版本限制）；
- 不同厂商 ROM 对按键事件、亮度、旋转设置的响应存在差异，操作失败会如实提示。

## 致谢

- [scrcpy](https://github.com/Genymobile/scrcpy) — Apache License 2.0
- [Android Platform Tools (ADB)](https://developer.android.com/tools/releases/platform-tools) — Apache License 2.0
- [PySide6 / Qt](https://www.qt.io/qt-for-python) — LGPL v3

## 许可证

本项目采用 [MIT License](LICENSE) 发布。第三方组件的许可证见各组件目录下的 `LICENSE` / `NOTICE` 文件。
