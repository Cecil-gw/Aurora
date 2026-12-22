from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QLabel, QLineEdit, QMessageBox
from ui.network_connect_dialog import CredentialWorker, _credential_workers
from ui.components.section import SettingsSection


class RemoteServerSettings(SettingsSection):
    def __init__(self, parent=None):
        super().__init__("远程服务器", "配置远程投屏服务与设备授权；USB 和局域网投屏无需配置。", "server", parent)
        self.pin = None
        self.has_viewer = False
        self._credential_worker = None
        self.active = False
        body = self.body
        self.status = QLabel("正在读取连接设置…")
        self.status.setWordWrap(True)
        body.addWidget(self.status)
        guide = QLabel('<h3>先确认你想实现什么</h3><p> 用法  ·  连接后看到什么  ·  是否需要服务器 </p><p> 电脑 → 手机  ·  Sìglow 显示电脑现有桌面，可使用虚拟鼠标和键盘操作，也可切换电脑已有显示器；不是新增扩展显示器  ·  跨网使用需要 </p><p> 手机 → 电脑  ·  Aurora 打开独立手机画面窗口；手机需允许屏幕共享，反向控制还需按手机提示开启对应权限  ·  跨网使用需要 </p><p> USB / 可互访的局域网投屏  ·  使用各自的 USB 或局域网入口  ·  不需要 </p><p>远程方式不要求手机与电脑连接同一个 Wi-Fi，手机可以使用移动网络。电脑仍须开机、联网并运行 Aurora。服务器负责配对和协商，无法直连时转发媒体；它不会代替你的电脑运行桌面。清晰度和延迟取决于两端性能、网络和实际连接路线，不能保证原画无损或零延迟。电脑投手机支持传输电脑播放的声音，两端需使用支持音频的版本；手机投电脑不要默认认为支持声音。</p><h3>已有人提供服务器：不用自己部署</h3><p>1. 安装 Windows 的 <code>AuroraSetup.exe</code>（或解压 <code>Aurora-Portable.zip</code>），Android 安装 <code>Siglow-版本号.apk</code>。建议从同一发布页面下载配套客户端。</p><p>2. 请服务器管理员在 Aurora 的「设置 → 远程服务器 → 管理授权」生成一次性邀请码。</p><p>3. 在你自己的 Aurora 中打开「设置」，找到 ADB 配置上方的「远程服务器」，点击「使用邀请码」，粘贴<b>完整邀请码串</b>并确定。</p><p>4. 邀请码通常 15 分钟有效，且只能兑换一次。验证成功后显示「已保存服务器和本机授权」，不需要再次点击页面的保存按钮。</p><p>5. 按后面的「开始投屏」操作。邀请码用于授权电脑使用服务器，不是手机连接电脑的六位投屏码。</p><h3>自己部署：准备什么包</h3><p>准备有固定公网 IPv4 的 Debian 13 服务器和 root 终端。推荐原生 systemd 安装，不依赖 Docker 镜像下载。需要系统能访问 Debian 软件源。安装脚本会安装 Python/aiohttp 和 coturn，部署信令服务、生成证书和令牌，并启动 TURN 中继。</p><p>从 <a href="https://github.com/Cecil-gw/Aurora/releases">GitHub 发布页</a> 找到<b>完整服务端包 <code>AuroraServer-0.5.0.tar.gz</code></b>和对应 <code>.sha256</code> 校验文件。旧版完整包也可在 <a href="https://github.com/Cecil-gw/Aurora/releases/tag/v1.4.0">v1.4.0 发布页</a> 查找。不要拿 Windows 安装包或手机 APK 部署到 Linux。</p><p><b><code>AuroraServer-audio.tar.gz</code> 是已有服务器的音频兼容更新包，不是第一次部署用的完整包。</b> 若发布页没有完整包，可从源码仓库下载源代码，进入 <code>server/SmartCastServer</code>，该目录含完整安装脚本；按相同安装方式操作。不要重新安装已有服务。</p><h3>第一次安装服务器</h3><p>1. 在云平台安全组/防火墙，以及服务器已有系统防火墙中放行下面的入站规则。仅服务器本机检查成功，不代表云防火墙已放行。</p><p> 协议  ·  端口  ·  用途 </p><p> TCP  ·  8443  ·  HTTPS 信令、配对与授权 </p><p> TCP 和 UDP  ·  3478  ·  STUN/TURN 连接协商 </p><p> UDP  ·  49160–49179  ·  TURN 媒体中继 </p><p>2. 把完整服务端包和校验文件上传到 <code>/root</code>，再在服务器终端执行：</p><pre>cd /root\nsha256sum -c AuroraServer-0.5.0.tar.gz.sha256\n</pre><p>确认显示 <code>OK</code> 后继续。下面的 <code>203.0.113.10</code> 必须换成<b>你的服务器公网 IPv4</b>，不要填内网地址：</p><pre>tar -xzf AuroraServer-0.5.0.tar.gz\ncd /root/AuroraServer-0.5.0\nbash install.sh 203.0.113.10 systemd\n</pre><p>使用源码目录时，在上传的 <code>server/SmartCastServer</code> 目录运行最后一行即可。脚本会修改 coturn 服务配置，已有其他 coturn 业务的服务器请先检查冲突。首次安装不要运行 <code>update-debian.sh</code>。</p><p>3. 安装完成后检查服务：</p><pre>systemctl is-active smartcast-signal smartcast-turn\n</pre><p>两项都应输出 <code>active</code>。安装日志中的 <code>STUN binding OK</code>、<code>SmartCast local checks passed</code> 表示本机检查通过。服务名和目录保留旧名 SmartCast，这是正常的。</p><h3>获取并填写电脑配置</h3><p>在刚才解压的目录，以 root 身份在私密的交互终端运行：</p><pre>bash client-config.sh\n</pre><p>脚本读取 <code>/opt/smartcast/private</code> 中的配置，输出一整行：</p><pre>公网IPv4|证书SHA256指纹|桌面令牌\n</pre><p>这是格式说明，不能直接粘贴作为真实配置。请复制脚本实际输出的整行，保留两个 <code>|</code> 分隔符，不要复制终端提示符。指纹为 64 位小写十六进制，不带冒号；令牌为 64 位十六进制。<b>只复制密钥不够</b>，电脑还需要地址和证书指纹。</p><p>在 Aurora 打开「设置 → 远程服务器 → 自建服务器」，粘贴整行并确定。程序会验证服务器和授权，成功后立即保存，令牌由当前 Windows 账户加密保存。之后无需每次登录服务器取令牌。证书或服务器地址变更后，需要重新获取配置并更新。管理员配置只用于自己的可信电脑；给别人使用请生成邀请码。</p><h3>开始投屏</h3><p><b>电脑 → 手机：在手机上看和控制电脑</b></p><p>1. 电脑打开「网络连接 → 远程投屏」，选择「电脑 → 手机」。</p><p>2. 点击「生成投屏码」；已配对时按钮可能显示「等待已配对设备连接」。保持独立远程窗口打开。</p><p>3. 手机打开 Sìglow，使用远程连接入口扫描电脑显示的配对二维码，或输入六位投屏码。手机应选择接收电脑桌面的方向。</p><p>4. 首次连接时核对两端的四位核对数字，并在电脑确认。六位码用于找到会话，四位数字用于核对设备，两者不是同一个东西。</p><p>5. 成功后手机显示电脑桌面，可操作虚拟鼠标、键盘及切换已有显示器。Windows 权限隔离、锁屏或安全桌面可能限制控制，不保证所有系统窗口都可操作。</p><p><b>手机 → 电脑：在电脑上看手机</b></p><p>1. 电脑选择「手机 → 电脑」，生成投屏码。</p><p>2. Sìglow 扫码连接，选择共享手机屏幕，并允许 Android 的屏幕捕获提示。</p><p>3. 首次核对设备并确认后，电脑以独立窗口显示手机画面。手机反向控制需按应用提示授予相应权限；仅允许屏幕共享不会自动获得控制权限。Android 屏幕共享确认仍受系统限制。</p><p>若提示「两端都选择了接收」，请检查方向：发送电脑桌面时手机是接收端；发送手机屏幕时手机是共享端。</p><h3>配对后怎样重新连接</h3><p>电脑投手机完成免确认配对后，手机的「连接我的电脑」会按上次连接方式尝试重连。电脑需要保持远程等待窗口运行、联网且不休眠；退出 Aurora、关闭等待窗口、重启电脑后，需先重新打开远程等待连接。当前不是开机自动无人值守，也不能远程唤醒一台已经关机的电脑。</p><p>临时投屏码会过期，未完成可信配对时需要在电脑重新生成。换服务器、清除应用数据、忘记授权或撤销免确认后，也可能需要重新配对。令牌加密绑定当前 Windows 用户，复制公开安装包到另一台电脑不会带上授权。</p><h3>更新服务器与授权管理</h3><p>已有原生部署需要升级完整服务端时，上传并校验完整包、解压后，在新目录执行：</p><pre>bash update-debian.sh\n</pre><p>脚本会检查、备份旧程序并重启信令服务，保留原有证书和令牌，现有投屏可能短暂中断。更新前仍应备份 <code>/opt/smartcast/private</code> 和授权数据库；数据库位置与 Docker 升级步骤见 <a href="https://github.com/Cecil-gw/Aurora/blob/codex/webrtc-server/server/SmartCastServer/README.md">服务端说明</a>。单独音频更新包请按该包随附说明执行，不要把它当完整安装包。</p><p>「设置 → 远程服务器 → 管理授权」中，管理员可生成邀请码、查看和撤销受邀设备（服务器需 0.5 或以上）。「取消设备免确认」清除本机手机信任记录；「忘记本机授权」清除这台电脑保存的服务器授权，受邀用户之后需要新邀请码。修改配置前请关闭远程窗口。</p><h3>常见问题</h3><p> 现象  ·  先检查什么 </p><p> 配置无法保存  ·  是否粘贴完整配置串，公网 IPv4、指纹格式和令牌是否正确 </p><p> 无法连接服务器 / 拿不到投屏码  ·  TCP 8443 是否放行、服务是否 active、地址是否为公网 IPv4 </p><p> 证书指纹不匹配  ·  是否换过证书，重新运行 client-config.sh；不要跳过证书校验 </p><p> 提示邀请码无效  ·  是否过期或已兑换，让管理员重新生成；不要填写六位投屏码 </p><p> 扫码成功但没画面  ·  检查 3478 和 UDP 49160–49179，以及两端网络；本机检查不能代替跨网测试 </p><p> 画面卡或模糊  ·  先降低分辨率/帧率，匹配实际带宽；码率设高并不会提高服务器线路能力 </p><p> 手机连不上休眠的电脑  ·  电脑保持开机联网，重新打开远程等待窗口 </p><p>服务器日志：</p><pre>journalctl -u smartcast-signal -u smartcast-turn -n 50 --no-pager\n</pre><p>最后用手机关闭 Wi-Fi、切移动网络测试，确认能看到并操作目标屏幕，才算跨网连接成功。经中继时会消耗服务器带宽和月流量，两端网络也影响效果。证书默认一年有效，需要安排更换。排查截图请遮住配置串、令牌、邀请码和投屏码。</p>')
        guide.setOpenExternalLinks(True)
        guide.setTextInteractionFlags(Qt.TextBrowserInteraction)
        guide.setWordWrap(True)
        guide.setObjectName("SectionDescription")
        self.guide = guide
        actions = QHBoxLayout()
        self.join_button = QPushButton("使用邀请码")
        self.custom_button = QPushButton("自建服务器")
        self.more = QPushButton("管理授权")
        self.join_button.clicked.connect(lambda: self._services("join"))
        self.custom_button.clicked.connect(lambda: self._services("custom"))
        self.more.clicked.connect(lambda: self._services())
        for button in (self.join_button, self.custom_button, self.more):
            actions.addWidget(button)
        body.addLayout(actions)
        self.revoke = QPushButton(self)
        self.forget = QPushButton(self)
        self.revoke.hide()
        self.forget.hide()
        self.toggle = QPushButton("查看配置与连接说明 ▾")
        self.toggle.setObjectName("GhostButton")
        self.toggle.setCheckable(True)
        body.addWidget(self.toggle)
        body.addWidget(self.guide)
        self.guide.hide()
        self.toggle.toggled.connect(self._expand)

    def _expand(self, expanded):
        self.guide.setVisible(expanded)
        self.toggle.setText("收起配置与连接说明 ▴" if expanded else "查看配置与连接说明 ▾")

    def set_remote_active(self, active):
        self.active = active
        if self._credential_worker is not None:
            return
        for button in (self.join_button, self.custom_button, self.more):
            button.setEnabled(False)
        worker = CredentialWorker()
        self._credential_worker = worker
        _credential_workers.add(worker)
        worker.result.connect(self._credentials_ready)
        worker.finished.connect(lambda: _credential_workers.discard(worker))
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _credentials_ready(self, pin, saved, viewer):
        self._credential_worker = None
        self.pin, self.has_viewer = pin, viewer
        for button in (self.join_button, self.custom_button, self.more):
            button.setEnabled(not self.active)
        self.status.setText("远程窗口运行中，请先关闭远程窗口再修改配置。" if self.active else
                            "已保存服务器和本机授权，可直接到网络连接使用。" if saved else
                            "尚未完成配置，请使用邀请码或自建服务器。")


    def _label_direction(self):
        self.set_remote_active(self.active)

    def _services(self, mode=None):
        if self.active:
            return
        from PySide6.QtWidgets import QInputDialog, QMenu
        from core import remote_config as service, pairing_store
        from PySide6.QtCore import QTimer, QEventLoop
        from concurrent.futures import ThreadPoolExecutor
        import asyncio
        import aiohttp

        def call(coro):
            with ThreadPoolExecutor(1) as pool:
                future = pool.submit(asyncio.run,coro)
                self.setEnabled(False)
                loop = QEventLoop()
                timer = QTimer()
                timer.timeout.connect(lambda: loop.quit() if future.done() else None)
                timer.start(50)
                loop.exec()
                timer.stop()
                self.setEnabled(True)
                return future.result()

        menu = QMenu(self)
        join = menu.addAction("使用邀请码")
        custom = menu.addAction("自建服务器")
        key = pairing_store.read(self.pin) if self.pin else ""
        cfg = service.current() if self.pin else {}
        invite = devices = None
        if mode is None and key and not cfg.get("guest"):
            try:
                release = call(service.version(cfg))
                if release >= (0,5,0):
                    invite = menu.addAction("生成一次性邀请码")
                    devices = menu.addAction("查看与撤销授权")
                else:
                    menu.addAction("当前服务支持扫码投屏 · 邀请管理未启用").setEnabled(False)
            except aiohttp.ServerFingerprintMismatch:
                menu.addAction("证书指纹不匹配").setEnabled(False)
            except Exception:
                menu.addAction("暂时无法连接服务器").setEnabled(False)
        forget = menu.addAction("忘记本机授权") if key else None
        revoke = menu.addAction("取消设备免确认") if self.has_viewer else None
        choice = join if mode == "join" else custom if mode == "custom" else menu.exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))
        if not choice:
            return
        try:
            if choice == forget:
                if QMessageBox.question(self,"忘记本机授权","受邀设备下次需新邀请码，确定忘记？")==QMessageBox.Yes:
                    self._forget()
                return
            if choice == revoke:
                self._revoke()
                return
            if choice in (join,custom):
                value, ok = QInputDialog.getText(self,choice.text(),
                    "粘贴完整邀请码" if choice==join else "粘贴 client-config.sh 输出的完整配置串：\nIPv4 地址|证书 SHA256 指纹（64 位小写、无冒号）|桌面令牌（64 位）",QLineEdit.Password)
                if not ok:
                    return
                call(service.activate(value))
                self.set_remote_active(False)
            elif choice == invite:
                result = call(service.request(cfg,"invite",key))
                code = "|".join([cfg["host"],cfg["sha256"],result["invite"]])
                QInputDialog.getText(self,"一次性邀请码","15 分钟有效，请仅分享给信任的人",text=code)
            elif choice == devices:
                rows = call(service.request(cfg,"list",key))["devices"]
                if not rows:
                    QMessageBox.information(self,"设备授权","暂无受邀设备")
                    return
                items = [f'#{r["id"]}  '+("待使用" if r["pending"] else "在线" if r["online"] else "离线")+
                         f'  {r["sessions"]} 次 · 信令 {r["bytes"]} B' for r in rows]
                item, ok = QInputDialog.getItem(self,"设备授权","选择要撤销的授权",items,0,False)
                if ok and QMessageBox.question(self,"撤销授权","确认撤销并断开该设备？")==QMessageBox.Yes:
                    call(service.request(cfg,"revoke?id="+str(rows[items.index(item)]["id"]),key))
        except aiohttp.ServerFingerprintMismatch:
            QMessageBox.warning(self,"服务设置","服务器证书指纹不匹配，请核对配置")
        except aiohttp.WSServerHandshakeError as exc:
            QMessageBox.warning(self,"服务设置",{401:"桌面令牌无效",409:"已有投屏连接，请先断开"}.get(exc.status,"服务器拒绝连接"))
        except ValueError as exc:
            QMessageBox.warning(self,"服务设置",str(exc))
        except (OSError,aiohttp.ClientError,asyncio.TimeoutError):
            QMessageBox.warning(self,"服务设置","无法连接服务或保存配置，请检查网络及本机权限")

    def _revoke(self):
        from core.pairing_store import viewer_path
        try:
            viewer_path(self.pin).unlink(missing_ok=True)
            self.has_viewer = False
            self.revoke.hide()
            self._label_direction()
        except OSError:
            QMessageBox.warning(self, "远程投屏", "撤销失败，请检查本机文件权限")

    def _forget(self):
        from core.pairing_store import location
        try:
            location(self.pin).unlink(missing_ok=True)
            from core import remote_config, pairing_store
            pairing_store.viewer_path(self.pin).unlink(missing_ok=True)
            remote_config.location().unlink(missing_ok=True)
        except OSError:
            QMessageBox.warning(self, "远程投屏", "无法删除已保存的令牌")
        self.set_remote_active(False)

