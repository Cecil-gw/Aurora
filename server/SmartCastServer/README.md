# Aurora Server 0.5.0

如果你只在家里用 USB 或同一个 Wi-Fi 投屏，装好客户端就够了。想在外面用手机看家里的电脑，手上又没有朋友发的邀请码，再往下看。

服务器负责帮两台设备找到彼此。能直连时，画面直接在电脑和手机之间传输。直连失败时，服务器会帮忙转发，这时才更吃服务器带宽。家里的电脑要保持开机，Aurora 也要处于等待连接的状态。

完整的客户端方向选择、手机配对与重连步骤见 [远程投屏使用指南](../../docs/USAGE.md#远程投屏从部署到连接)。`AuroraServer-audio.tar.gz` 仅用于已有服务的更新，首次部署请使用下述完整服务端包。

## 第一次搭建

准备一台有固定公网 IPv4 的 Debian 13 服务器。下面用 root 操作，默认这台机器没有运行其他 coturn 服务。原生安装会禁用系统自带的 coturn 默认实例，改由 smartcast-turn 管理。

先在云平台防火墙和系统防火墙放行以下入站端口。

|用途|协议|端口|
|---|---|---|
|配对和设备授权|TCP|8443|
|建立连接|TCP 和 UDP|3478|
|转发画面|UDP|49160–49179|

下载 [服务端压缩包](https://github.com/Cecil-gw/smartcast/releases/download/v1.4.0/AuroraServer-0.5.0.tar.gz) 和 [校验文件](https://github.com/Cecil-gw/smartcast/releases/download/v1.4.0/AuroraServer-0.5.0.tar.gz.sha256)，把两个文件都传到服务器的 /root 目录。下面的 203.0.113.10 要换成你自己的公网 IPv4。

    cd /root
    sha256sum -c AuroraServer-0.5.0.tar.gz.sha256
    tar -xzf AuroraServer-0.5.0.tar.gz
    cd AuroraServer-0.5.0
    bash install.sh 203.0.113.10 systemd

校验显示 OK 后再解压。推荐上面的原生安装方式，不用下载 Docker 镜像。习惯用 Docker 的话，最后一行换成 `bash install.sh 203.0.113.10 docker`，两种方式选一种就行。

看到 STUN binding OK 和 SmartCast local checks passed，说明原生服务在本机启动成功。Docker 版最后会显示 Signal health OK。日志里保留了 SmartCast 这个旧名字，方便老用户沿用原来的目录和命令。

## 让电脑和手机连上

在刚才解压的目录里，找个没人能看到终端的地方运行下面这条命令。

    bash client-config.sh

把输出的整行复制到电脑的「设置 → 远程服务器 → 自建服务器」。这行里有管理员令牌，只给自己的电脑用。安装脚本会自动生成密钥，service.env.example 只用来对照字段。

想在手机上看电脑，就在 Aurora 选「电脑 → 手机」，用 Sìglow 扫描配对二维码，核对两边的四位数字。试着关掉手机 Wi-Fi，用移动网络连一次，能看到桌面并操作才算跨网测试成功。

朋友想用这台服务器，在「设置 → 远程服务器 → 管理授权」生成邀请码发给他就行。每个码只能用一次，15 分钟内有效。以后也能在这里撤销设备授权。

## 已经装过的怎么升级

如果你已经在用 0.5.0，设备授权也正常，就不用重装。升级前备份 /opt/smartcast/private 和授权数据，复制数据库时先停信令服务或使用 SQLite 在线备份。原生版数据在 /var/lib/smartcast-access，Docker 版在 /opt/smartcast/state。升级会短暂断开连接。

**原生版**按上面的步骤校验、解压，进入新目录后只运行下面这一行。

    bash update-debian.sh

脚本会测试信令和 TURN，备份旧程序，再重启信令服务。看到 SmartCast Server 0.5.0 HTTPS OK 就完成了。旧证书和令牌会保留。

**Docker 版**在新解压的目录运行以下命令，保留原来的 private 目录。

    cd /root/AuroraServer-0.5.0
    test -s /opt/smartcast/private/service.env && test ! -f /etc/systemd/system/smartcast-signal.service || exit 1
    install -d -o 65534 -g 65534 -m 700 /opt/smartcast/state
    install -m 644 Dockerfile .dockerignore compose.yaml server.py /opt/smartcast/
    cd /opt/smartcast
    docker compose config -q && docker compose up -d --build
    docker compose ps

## 连不上时先看哪里

- 电脑拿不到配对码，先核对公网地址和 TCP 8443。换过证书的话，重新运行 client-config.sh 更新电脑配置。
- 能扫码却一直没画面，先检查 3478 和 UDP 49160–49179。安装时的本机检查无法验证云防火墙是否已放行。
- 原生版用 `journalctl -u smartcast-signal -u smartcast-turn -n 30` 查看日志。Docker 版在 /opt/smartcast 运行 `docker compose logs --tail 30`。排查时别把管理员配置、私钥或令牌贴出来。
- 自签证书有效期 365 天，请提前安排更换。服务设置中的信令字节数不包含完整视频流量，实际用量以云平台账单为准，建议开通流量告警。

## 客户端接入约定

客户端严格校验证书和 IP，不允许跳过 TLS 检查。原生桌面端连接 wss://203.0.113.10:8443/v1/desktop，Authorization 使用 Bearer 加空格和 DESKTOP_TOKEN。收到 code 事件后显示六位字符串，120 秒内有效。手机连 /v1/phone，X-Pair-Code 传编号。手机收到 pending，电脑收到 request。两端显示 check 字段中的四位核对码，用户核对一致后电脑发送 {"type":"accept"}，拒绝用 {"type":"reject"}。两端收到 ready 后读取 iceServers。手机发 offer，电脑回 answer，协商一个使用 DTLS 的视频轨道及可选的 WebRTC DataChannel（控制版要求 smartcast-control）。offer 和 answer 带 sdp 字符串，双方在各自发送 SDP 后可交换 candidate（candidate 字符串以 candidate: 开头，含 sdpMid 或 sdpMLineIndex）。消息为 JSON，每条最多 64 KiB。视频不经信令服务，客户端需实现 WebRTC、DTLS-SRTP、连接结束时关闭媒体轨道。每份授权同时只能建立一个桌面会话，按来源 IP 限制每分钟 10 次握手。配对码仅供临时使用，勿发给陌生人。

信令最长 55 分钟，临时 TURN 凭据有效 1 小时，已建立的直连媒体不会因信令断开自动停止。受邀设备视频目标上限 2 Mbps，管理员上限 7.5 Mbps，TURN 配置总带宽预算约 8 Mbps，实际受协议开销和运营商限制。没有月流量自动熔断，请设置腾讯云流量告警。仅支持 IPv4，自签证书，没有域名、公有证书自动续期、TURN TLS 或月流量计费功能。
