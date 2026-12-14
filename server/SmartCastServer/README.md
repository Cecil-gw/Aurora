# SmartCast Server 0.1（单会话测试版）

本包只部署 WebRTC 信令和 STUN/TURN 服务。现有 SmartCast 和轻投屏 0.2 仍使用局域网协议，尚不能接入。没有网页投屏界面。请勿把安装成功当作跨网投屏已可用。

## 部署

适用于 Debian 13。请将示例地址 203.0.113.10 替换为服务器公网 IPv4。需要 root、可访问 Debian 软件源、Docker Hub 和 PyPI。上传 SmartCastServer.tar.gz 到 /root，在 OrcaTerm 执行

    cd /root && tar -xzf SmartCastServer.tar.gz && bash SmartCastServer/install.sh 203.0.113.10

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

客户端严格校验证书和 IP，不允许跳过 TLS 检查。原生桌面端连接 wss://203.0.113.10:8443/v1/desktop，Authorization 使用 Bearer 加空格和 DESKTOP_TOKEN。收到 code 事件后显示六位字符串，120 秒内有效。手机连 /v1/phone，X-Pair-Code 传编号。电脑收到 request 后经用户确认发送 {"type":"accept"}，拒绝用 {"type":"reject"}。两端收到 ready 后读取 iceServers。手机发 offer，电脑回 answer，双方交换 candidate。消息为 JSON，每条最多 64 KiB。视频不经信令服务，客户端需实现 WebRTC、DTLS-SRTP、连接结束时关闭媒体轨道。当前每台服务器一次一组配对，按来源 IP 限制每分钟 10 次握手。配对码仅供临时使用，勿发给陌生人。

信令最长 55 分钟，临时 TURN 凭据有效 1 小时，已建立的直连媒体不会因信令断开自动停止。客户端目标码率 5 Mbps，TURN 配置总带宽预算约 8 Mbps，实际受协议开销和运营商限制。没有月流量自动熔断，请设置腾讯云流量告警。仅支持 IPv4，自签证书，没有域名、公有证书自动续期、TURN TLS 或月流量计费功能。
