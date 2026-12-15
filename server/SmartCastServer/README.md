# SmartCast Server 0.5.0

本包只部署 WebRTC 信令和 STUN/TURN 服务。远程控制需要 Aurora 1.4.0 和 Sìglow 0.13。配对后由手机用户逐次授权，控制通道断开时终止会话。没有网页投屏界面。请勿把安装成功当作跨网投屏已可用。

## 更新已安装的 Debian systemd 版本

从 0.1 的 repair-debian.sh 部署升级时，上传 SmartCastServer-0.5.0.tar.gz 到 /root，空闲时运行以下命令。更新会中断当前信令。无需使用 Docker，保留原来的证书、密钥和 TURN 服务配置。

    cd /root && tar -xzf SmartCastServer-0.5.0.tar.gz && bash SmartCastServer-0.5.0/update-debian.sh

更新前运行信令测试，向本机 coturn 申请带认证的临时 UDP 中继地址并释放。失败时不会替换服务。成功后备份旧文件到 /opt/smartcast/backup-随机字符，切换信令程序并检查 HTTPS 版本。若重启或版本检查失败，自动恢复备份。看到 SmartCast Server 0.5.0 HTTPS OK 表示本地升级完成。公网可达性和跨网视频仍需两端测试。

本地开发时运行 python -m unittest test_server。另装 aiortc 和 aiohttp 后运行 python smoke_video.py，可用两个测试端验证直连视频，不会连接生产服务器。

## 首次部署（Docker）

适用于 Debian 13。请将示例地址 203.0.113.10 替换为服务器公网 IPv4。需要 root、可访问 Debian 软件源、Docker Hub 和 PyPI。上传 SmartCastServer-0.5.0.tar.gz 到 /root，在 OrcaTerm 执行

    cd /root && tar -xzf SmartCastServer-0.5.0.tar.gz && bash SmartCastServer-0.5.0/install.sh 203.0.113.10

脚本会安装缺失的 Docker、Compose、curl 和 OpenSSL，启用 Docker 自启动，创建 /opt/smartcast，生成私有证书和随机密钥，构建服务并执行本机 HTTPS 与 STUN 检查。不会修改 SSH、云防火墙或现有项目。服务启动后在主机上监听端口，部署前请确认云防火墙未放行不必要的端口。Docker 可能影响主机网络转发规则。更新时重新上传并执行同一命令，保留 private 目录。

## 腾讯云轻量服务器防火墙

等客户端就绪后再放行，能限定来源时请限定到自己的网络。请同时检查主机防火墙。不要公开 Docker 管理端口。

|协议|端口|用途|
|---|---|---|
|TCP|8443|HTTPS / WSS|
|UDP 和 TCP|3478|STUN 和 TURN|
|UDP|49160–49179|TURN 媒体中继|

## 验证和维护

安装输出应包含 smartcast、STUN binding OK，两个容器应处于运行状态。以上只检查本机，不代表已完成公网 TURN 分配和视频测试。出现错误时保留最后几行，勿发送密钥。

    cd /opt/smartcast
    docker compose ps
    docker compose logs --tail 30
    docker compose down

最后一行用于停止服务，保留数据。恢复时运行 docker compose up -d。证书有效期 365 天，续签后需同步更新客户端信任的证书。不要分享 private/service.env、server.key、turnserver.conf 或 docker compose config 输出。仅将 server.crt 安全导入自己的客户端，桌面令牌仅供自己的电脑使用，不要内置进分发版。

## 客户端接入约定

客户端严格校验证书和 IP，不允许跳过 TLS 检查。原生桌面端连接 wss://203.0.113.10:8443/v1/desktop，Authorization 使用 Bearer 加空格和 DESKTOP_TOKEN。收到 code 事件后显示六位字符串，120 秒内有效。手机连 /v1/phone，X-Pair-Code 传编号。手机收到 pending，电脑收到 request。两端显示 check 字段中的四位核对码，用户核对一致后电脑发送 {"type":"accept"}，拒绝用 {"type":"reject"}。两端收到 ready 后读取 iceServers。手机发 offer，电脑回 answer，协商一个使用 DTLS 的视频轨道及可选的 WebRTC DataChannel（控制版要求 smartcast-control）。offer 和 answer 带 sdp 字符串，双方在各自发送 SDP 后可交换 candidate（candidate 字符串以 candidate: 开头，含 sdpMid 或 sdpMLineIndex）。消息为 JSON，每条最多 64 KiB。视频不经信令服务，客户端需实现 WebRTC、DTLS-SRTP、连接结束时关闭媒体轨道。每份授权同时只能建立一个桌面会话，按来源 IP 限制每分钟 10 次握手。配对码仅供临时使用，勿发给陌生人。

信令最长 55 分钟，临时 TURN 凭据有效 1 小时，已建立的直连媒体不会因信令断开自动停止。受邀设备视频目标上限 2 Mbps，管理员上限 7.5 Mbps，TURN 配置总带宽预算约 8 Mbps，实际受协议开销和运营商限制。没有月流量自动熔断，请设置腾讯云流量告警。仅支持 IPv4，自签证书，没有域名、公有证书自动续期、TURN TLS 或月流量计费功能。
