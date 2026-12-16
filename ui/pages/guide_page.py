from __future__ import annotations

from utils.i18n import tr

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ui.icons import icon
from ui.theme import COLORS


def _intro():
    return tr("需要用电脑操控手机、传文件或同时投多台设备？选方式一，开启 USB 调试，无需安装手机软件。") + "\n\n" + tr("只想看手机画面，或不想打开开发者模式？选方式二，安装Sìglow APK。电脑优先使用已授权的 USB 调试，启动失败时会打开Sìglow接收页。")


def _modules():
    return [
    ("home", tr("首页"), tr("投放常用操作的工作台：设备概览、手机控制、屏幕控制、运行概况与快捷入口。")),
    ("devices", tr("设备管理"), tr("所有已连接设备的卡片列表，可开始/停止投屏、查看详情、修改设备投屏设置、断开无线设备，右上角可发起网络连接。")),
    ("monitor", tr("投屏中心"), tr("统一查看每个投屏会话的状态、实时运行时长、编码器/码率/分辨率，可单独停止或全屏。")),
    ("screen", tr("投屏设置"), tr("设置默认投屏参数（编码、分辨率、帧率、码率、音频），保存后应用到已连接设备。")),
    ("folder", tr("媒体管理"), tr("集中管理截图与录屏文件：按设备和类型筛选，打开文件或所在目录，删除记录或文件。")),
    ("export", tr("文件传输"), tr("电脑与手机双向传输文件：可视化浏览手机目录、多文件选择、文件级进度、同名文件冲突处理，并支持把手机文件直接拖到电脑。")),
    ("list", tr("日志"), tr("实时查看运行日志，支持按级别筛选、搜索、清空界面、导出与打开日志目录。")),
    ("settings", tr("设置"), tr("检测内置 ADB、配置 scrcpy 路径、扫描间隔、默认参数、渲染后端，并检查软件更新。")),
]

def _steps_usb():
    return [
        ("01", tr("找到手机版本号"), tr("realme / OPPO 通常在「设置 → 关于本机 → 版本信息 → 版本号」。三星在「关于手机 → 软件信息 → 编译编号」，小米在「我的设备 → 全部参数与信息」中找 OS 或 MIUI 版本。菜单名称随系统版本变化。")),
        ("02", tr("开启开发者模式"), tr("连续点按版本号或编译编号约 7 次，按提示输入锁屏密码，直到出现已进入开发者模式的提示。若提示已处于开发者模式，直接进行下一步。")),
        ("03", tr("打开 USB 调试开关"), tr("返回设置，搜索「开发者选项」。realme 通常在「系统设置」或「其他设置」里。打开页面顶部总开关，找到「调试 → USB 调试」，开启并确认。无需开启无线调试或 OEM 解锁。")),
        ("04", tr("连接并授权这台电脑"), tr("打开 Aurora，解锁手机，用支持数据传输的 USB 线连接。若手机只充电，下拉通知栏点 USB 通知，选择「文件传输」。出现「允许 USB 调试吗？」时，仅对可信电脑点「允许」，无需勾选始终允许。")),
        ("05", tr("在设备管理中开始投屏"), tr("点击「刷新」，找到对应型号，选择「USB 调试投屏」。无需联网。声音通常需要 Android 11 及以上，部分机型还需单独授权键鼠控制。")),
        ("06", tr("没弹出授权提示怎么办？"), tr("保持手机解锁，重插数据线或更换 USB 接口。仍无效时，可在开发者选项中撤销 USB 调试授权再重连，这会清除此前信任的所有电脑。用完可关闭 USB 调试。")),
    ]


def _steps_apk():
    return [
        ("01", tr("在电脑打开接收页"), tr("在「设备管理」点击设备卡片上的「使用Sìglow APK」。没有卡片也能用，进入「设备管理 → 网络连接设备 → Sìglow APK → 开始接收」。")),
        ("02", tr("首次使用，安装Sìglow"), tr("在接收页点「打开 APK 所在文件夹」。将 Sìglow.apk 通过 USB 文件传输复制到手机的 Download 文件夹，在手机文件管理器中打开并安装。需要 Android 8.0 及以上。若系统要求允许安装未知应用，仅为可信文件管理器临时开启，安装后关闭。")),
        ("03", tr("选择一种连接方式"), tr("用数据线时，在手机设置搜索并手动开启「USB 网络共享」，等待电脑出现新的以太网地址。仅插线无法传送画面，电脑上网可能消耗手机流量。也可以让两端连接允许设备互访的 Wi-Fi，无需插线。")),
        ("04", tr("核对编号，允许共享"), tr("手机打开「Sìglow」，点「重新查找电脑」，选择与电脑显示一致的编号。每次投屏都需在系统弹窗中允许共享。分享前请先收起隐私内容。")),
        ("05", tr("找不到电脑怎么办？"), tr("在手机输入电脑接收页对应网卡的 IPv4 地址，再点「重新查找电脑」。USB 网络共享选新增的以太网地址，Wi-Fi 选 WLAN 地址。若校园网隔离设备或防火墙阻止连接，手动输入也可能无效。")),
        ("06", tr("了解限制并结束投屏"), tr("一次仅接收一台手机的画面，无声音、反向控制、文件管理或熄屏投屏，受保护内容可能黑屏。手机点「停止共享」，电脑点「停止接收」。要切回 USB 调试，按方式一授权并刷新。")),
    ]


def _steps_wifi():
    return [
    ("01", tr("先让手机开启 ADB 网络调试"), tr("最常见方式：USB 连接一次，执行 adb tcpip 5555 后拔线；Android 11+ 也可在开发者选项中开启「无线调试」。")),
    ("02", tr("确认手机与电脑在同一 Wi-Fi"), tr("两者必须处于同一局域网网段，否则无法连接。")),
    ("03", tr("打开设备管理 → 网络连接设备"), tr("点击右上角带 Wi-Fi 图标的「网络连接设备」按钮。")),
    ("04", tr("输入地址并连接"), tr("支持两种格式：完整地址如 192.168.1.23:5555，或只填 IP 再单独填端口（默认 5555）。")),
    ("05", tr("扫描局域网（可选）"), tr("不确定手机 IP 时点「扫描局域网」，自动探测常用端口并优先直连最近连接过的设备。")),
    ("06", tr("开始投屏"), tr("Wi-Fi 设备卡片出现后，点「开始投屏」，与 USB 投屏使用完全相同的设置和编码器。")),
]

def _steps_cast():
    return [
    ("01", tr("开始投屏"), tr("设备管理页的设备卡片上点「开始投屏」；手机画面会实时显示在电脑窗口中，可用鼠标点击、滑动直接操作手机。")),
    ("02", tr("多设备同时投屏"), tr("每台设备各有一张卡片，逐一点「开始投屏」即可同时投出多路画面，互不干扰。")),
    ("03", tr("鼠标操作"), tr("左键点击 = 手指触摸；按住拖动 = 滑动屏幕；滚轮 = 上下滚动页面。")),
    ("04", tr("键盘输入"), tr("点击投屏窗口获得焦点后，可直接用电脑键盘打字输入到手机（中英文均可）；Ctrl+V 粘贴电脑剪贴板内容；Esc = 返回、Home = 主页、PgUp/PgDn = 音量。")),
    ("05", tr("悬浮控制条"), tr("投屏运行时窗口下方出现控制条：返回 / 主页 / 多任务 / 音量+ / 音量- / 静音 / 锁屏 / 电源菜单 / 全屏切换 / 截图 / 录屏 / 亮度与旋转调节，跟随窗口移动。")),
    ("06", tr("熄屏投屏"), tr("卡片上的「熄屏投屏」按钮：手机屏幕关闭省电防误触，电脑画面照常显示与操作。")),
    ("07", tr("选择应用直达投屏"), tr("设备投屏设置 → 「选择应用…」指定一个应用（如微信、视频 App），投屏窗口直接打开该应用，适合看视频、上课等场景；未指定则投出整个系统桌面。")),
    ("08", tr("超清虚拟显示器"), tr("放大窗口发糊时，在设备投屏设置开启「超清虚拟显示器」：手机按所选分辨率（最高 4K）重新渲染画面，放大依然清晰（需 Android 10+）。")),
    ("09", tr("投屏中心统一管理"), tr("侧边栏「投屏中心」查看所有会话的状态、实时运行时长、编码器 / 码率 / 分辨率，可单独停止或全屏。")),
    ("10", tr("每设备独立设置"), tr("每台设备的编码、分辨率、帧率、码率、音频、虚拟显示器均独立保存，互不影响。")),
]

def _steps_transfer():
    return [
    ("01", tr("选择目标设备"), tr("进入侧边栏「文件传输」，在页面顶部选择当前要接收或提供文件的 USB / Wi-Fi 设备。")),
    ("02", tr("发送到手机"), tr("点「选择目录」浏览手机真实目录，默认使用 /sdcard/Download/SmartCast；可返回上一级、刷新或新建文件夹。")),
    ("03", tr("选择电脑文件"), tr("点「选择文件」可一次多选，也可以连续追加；重复文件会自动去重，列表支持单项移除和清空。")),
    ("04", tr("从手机取回"), tr("点「选择手机文件」浏览真实文件，可跨目录勾选，待选列表会保留已选文件；再选择电脑保存目录后取回。")),
    ("05", tr("处理同名文件"), tr("取回时如果电脑已有同名文件，会明确选择自动重命名、覆盖、跳过或取消，不会静默覆盖。")),
    ("06", tr("查看传输状态"), tr("底部显示当前文件名、文件数量和文件级进度。成功项自动移除，失败项保留以便重试。")),
]

def _tips():
    return [
    (tr("悬浮控制条"), tr("投屏运行时，投屏窗口下方会出现控制条：返回/主页/音量等按键、全屏切换、截图、录屏、亮度与旋转调节，跟随窗口移动。")),
    (tr("投屏中心"), tr("侧边栏「投屏中心」查看所有会话的状态、实时运行时长和投屏参数，可单独停止或全屏。")),
    (tr("媒体管理"), tr("侧边栏「媒体管理」集中管理截图与录屏文件，支持按设备和类型筛选、打开文件或目录、删除。")),
    (tr("文件传输页"), tr("侧边栏「文件传输」支持电脑与手机双向多文件传输；手机目录和文件全部通过可视化浏览选择，不需要手动填写手机路径。")),
    (tr("拖拽手机文件"), tr("在手机文件浏览器中选中文件后，可直接拖到 Windows 桌面或资源管理器；Aurora 会先在后台取回到临时目录，再交给系统拖放。")),
    (tr("同名文件处理"), tr("从手机取回时，Aurora 会在开始前处理同名冲突；选择自动重命名可以完整保留电脑原文件。")),
    (tr("手机目录读取失败"), tr("Android/data、应用私有目录等系统受保护位置可能被 ROM 限制；界面会提示无权限。普通目录读取失败可先点刷新或重新连接设备。")),
    (tr("断开连接"), tr("Wi-Fi 设备卡片上的「断开」按钮只断开该设备，不影响其他设备与正在运行的投屏。")),
    (tr("无线调试端口不固定"), tr("Android 11+ 的「无线调试」端口是随机的（如 39401），扫描无法直接发现，但连接过一次后 Aurora 会记住地址，下次秒连。")),
    (tr("设备未授权"), tr("手机弹出授权时请点允许；已拒绝可在开发者选项中「撤销 USB 调试授权」后重试。")),
    (tr("设备 offline / 掉线"), tr("网络波动后设备会显示 offline，恢复 Wi-Fi 后重新连接即可，独立投屏设置不会丢失。")),
    (tr("连接失败排查"), tr("依次检查：是否同一 Wi-Fi → 手机 ADB 网络调试是否开启 → 端口是否正确 → Windows 防火墙是否拦截（错误 10013）。")),
    (tr("ADB 报 protocol fault / 超时"), tr("通常是多个工具（Android Studio、手机助手等）自带的 adb 互相抢占服务。Aurora 会自动关闭其它 adb 进程并重启服务，无需手动处理。")),
    (tr("投屏黑屏或花屏"), tr("在「设置」中切换渲染后端（OpenGL / Direct3D / software）后重试；也可在设备设置里更换视频编码器。")),
    (tr("亮度 / 旋转改不了"), tr("Android 12+ 可能限制 ADB shell 写入系统设置。遇到 WRITE_SETTINGS 权限错误时，可执行 appops set com.android.shell WRITE_SETTINGS allow 后再试；厂商策略仍可能阻止修改。")),
    (tr("录屏没有声音"), tr("当前录屏为无声录制，避免各厂商音频权限差异导致录制失败。")),
    (tr("窗口位置或大小异常"), tr("Aurora 会记忆上次关闭时的窗口位置与尺寸；若显示器发生变化导致位置越界，会自动回退到默认尺寸。")),
    (tr("软件更新"), tr("设置页可手动检查 GitHub Releases；默认启动后自动检查，并每 6 小时复查一次。发现新版本时可打开下载页，不会静默替换正在运行的程序。")),
]


class GuidePage(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        page = QWidget()
        scroll.setWidget(page)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(20, 16, 20, 16)
        page_layout.setSpacing(14)

        title_column = QVBoxLayout()
        title_column.setSpacing(3)
        title = QLabel(tr("使用指南"))
        title.setObjectName("PageTitle")
        subtitle = QLabel(tr("先选择投屏方式，再按步骤设置手机和电脑"))
        subtitle.setObjectName("PageSubtitle")
        title_column.addWidget(title)
        title_column.addWidget(subtitle)
        page_layout.addLayout(title_column)

        content = QWidget()
        content.setMaximumWidth(900)
        content.setMinimumWidth(560)
        content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        layout.addWidget(self._intro_card())
        layout.addWidget(self._section(tr("方式一 · USB 调试投屏（优先）"), "phone", _steps_usb()))
        layout.addWidget(self._section(tr("方式二 · Sìglow APK（免调试）"), "screen", _steps_apk()))
        layout.addWidget(self._section(tr("远程投屏 · 实验功能"), "wifi", [
            ("01", tr("启用远程投屏"), tr("在设备管理 → 网络连接设备 → 远程投屏使用邀请码，或设置自己的服务器。USB 与局域网投屏无需配置。")),
            ("02", tr("扫码配对"), tr("电脑选择投屏方向，手机打开Sìglow 0.15 扫码配对。长按扫码可从相册选图。核对两端数字后再授权。")),
            ("03", tr("电脑 → 手机"), tr("在电脑共享窗口点「投屏参数」可调整目标帧率、画面长边和码率上限，默认自动。手机顶部可切换自动匹配、画质优先和流畅优先。连接后可在电脑或平板点「切换屏幕」，手机点「接收电脑画面」。顶部点「直触」切换触控板。直触时单指按住可拖动，触控板模式滑动移鼠标、长按后拖动。双指轻点右键，双指上下滚动。未显示模式按钮时为旧版手势。无需开启无障碍。Sìglow双向版 0.9 首次核对后勾选「记住此设备」，更新服务器至 0.4.0 后，保持电脑远程窗口打开，手机点「连接我的电脑」免码重连。关闭窗口停止等待。仅保留最近记住的一台，可在远程投屏页撤销。共享前关闭敏感窗口。点断开或关闭电脑投屏窗口即可停止。")),
            ("04", tr("手机 → 电脑"), tr("双方均需联网。开启Sìglow无障碍服务并允许本次控制。左键点击、拖动，右键返回，滚轮滑动。连接后可在首页控制远程手机的导航、媒体音量、全屏和截图。截图按收到的视频分辨率保存。一次一台，最长 55 分钟。优先直连，必要时使用中继。目标上限 5 Mbps，移动网络会产生流量。结束时请停止共享。")),
        ]))
        layout.addWidget(self._section(tr("Wi-Fi 网络连接（ADB TCP/IP）"), "wifi", _steps_wifi()))
        layout.addWidget(self._modules_card())
        layout.addWidget(self._section(tr("投屏操作"), "screen", _steps_cast()))
        layout.addWidget(self._section(tr("文件传输（电脑 ↔ 手机）"), "export", _steps_transfer()))
        layout.addWidget(self._tips_card())
        layout.addStretch(1)

        page_layout.addWidget(content)
        page_layout.addStretch(1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "content"):
            self.content.setMaximumWidth(max(460, int(self.width() * 0.7)))

    def _intro_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("bolt", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("我该选哪种投屏方式？"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        text = QLabel(_intro())
        text.setObjectName("SectionDescription")
        text.setWordWrap(True)
        layout.addWidget(text)
        return card

    def _modules_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("list", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("功能模块"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for icon_name, name, description in _modules():
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel()
            badge.setFixedSize(30, 30)
            badge.setAlignment(Qt.AlignCenter)
            badge.setPixmap(icon(icon_name, COLORS["accent_hover"], 18).pixmap(18, 18))
            row.addWidget(badge, 0, Qt.AlignTop)
            text_column = QVBoxLayout()
            text_column.setSpacing(2)
            name_label = QLabel(name)
            name_label.setObjectName("InfoValue")
            desc_label = QLabel(description)
            desc_label.setObjectName("Caption")
            desc_label.setWordWrap(True)
            text_column.addWidget(name_label)
            text_column.addWidget(desc_label)
            row.addLayout(text_column, 1)
            layout.addLayout(row)
        return card

    def _section(self, title: str, icon_name: str, steps) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon(icon_name, COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(title)
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for number, heading, detail in steps:
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel(number)
            badge.setFixedSize(26, 26)
            badge.setAlignment(Qt.AlignCenter)
            badge.setObjectName("StepBadge")
            row.addWidget(badge, 0, Qt.AlignTop)
            text_column = QVBoxLayout()
            text_column.setSpacing(2)
            heading_label = QLabel(heading)
            heading_label.setObjectName("InfoValue")
            detail_label = QLabel(detail)
            detail_label.setObjectName("SectionDescription")
            detail_label.setWordWrap(True)
            text_column.addWidget(heading_label)
            text_column.addWidget(detail_label)
            row.addLayout(text_column, 1)
            layout.addLayout(row)
        return card

    def _tips_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("SettingsSection")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(9)
        head_icon = QLabel()
        head_icon.setPixmap(icon("help", COLORS["accent_hover"], 20).pixmap(20, 20))
        head.addWidget(head_icon)
        head_label = QLabel(tr("常见问题与技巧"))
        head_label.setObjectName("GuideSectionTitle")
        head.addWidget(head_label)
        head.addStretch()
        layout.addLayout(head)

        for heading, detail in _tips():
            row = QVBoxLayout()
            row.setSpacing(2)
            heading_label = QLabel(f"· {heading}")
            heading_label.setObjectName("InfoValue")
            detail_label = QLabel(detail)
            detail_label.setObjectName("SectionDescription")
            detail_label.setWordWrap(True)
            row.addWidget(heading_label)
            row.addWidget(detail_label)
            layout.addLayout(row)
        return card
