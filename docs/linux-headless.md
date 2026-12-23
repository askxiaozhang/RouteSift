# Linux 无桌面端部署与 FlClash 配对指南

适用于没有图形桌面的 Linux 服务器、软路由或树莓派：在后台运行 RouteSift（可选同机运行独立 `mihomo` 内核），通过局域网浏览器查看看板，并与同机内核或局域网中的 FlClash 配套同步分流规则。

## 两种常见架构

### 方案一：Linux 本机 `mihomo` 内核 + RouteSift（推荐）

Linux 机器无桌面运行 `mihomo` 内核（`127.0.0.1:9090`），同机运行 RouteSift 采集连接并托管网页看板；其他电脑/手机直接用浏览器访问 `http://<Linux-IP>:18765`。

1. 安装 `mihomo` 二进制到 `/usr/local/bin/mihomo`，参考 [mihomo-config.example.yaml](../deploy/linux/mihomo-config.example.yaml) 编写 `/etc/mihomo/config.yaml`，开启 `external-controller: 127.0.0.1:9090` 并设置 `secret`。
2. （可选）将 [mihomo.service](../deploy/linux/mihomo.service) 复制到 `/etc/systemd/system/mihomo.service` 并启用。
3. 在 RouteSift 目录运行初始化脚本：

   ```sh
   ./deploy/linux/setup-headless.sh \
     --controller ws://127.0.0.1:9090/connections \
     --secret "你的控制器密钥" \
     --lan-ip auto
   ```

4. 启动后在局域网浏览器打开 `http://<Linux-IP>:18765`，使用用户名 `routesift` 和脚本生成的密码登录。
5. 若同时还有其他设备上的 FlClash 想共用同一套审核规则，打开看板「规则管理 → 局域网配对」，下载「FlClash 局域网脚本」导入该设备即可。

### 方案二：Linux 无桌面 RouteSift + 局域网 FlClash

RouteSift 部署在长期开机的 Linux 服务器上，直接连接局域网内另一台设备（macOS / Windows / Android / Linux）上运行的 FlClash 外部控制器，并在局域网浏览器统一查看与审核。

1. 在 FlClash 打开「外部控制器」，允许局域网连接（确保监听 `<FlClash-IP>:9090`），并务必设置控制器密钥 `secret`。
2. 在 Linux 服务器运行初始化脚本：

   ```sh
   ./deploy/linux/setup-headless.sh \
     --controller ws://192.168.1.20:9090/connections \
     --secret "FlClash控制器密钥" \
     --lan-ip auto
   ```

3. 启动 RouteSift，在局域网浏览器打开 `http://<Linux-IP>:18765` 登录。
4. 在看板「规则管理 → 局域网配对」中下载「FlClash 局域网脚本」（会自动填入 `ROUTESIFT_RULES_TOKEN` 令牌地址，FlClash 可免密拉取只读规则集）。
5. 在 FlClash「工具 → 进阶配置 → 脚本」导入该脚本，并在当前订阅的「覆写 → 脚本」中启用。

## 关键环境变量

| 变量 | 说明 |
| --- | --- |
| `MIHOMO_URL` | 支持回环地址及私有局域网 IP（RFC 1918 / IPv6 ULA），如 `ws://192.168.1.20:9090/connections`。仍拒绝公网地址和域名。 |
| `AUDITOR_LAN_IP` | 填具体私有 IPv4，或填 `auto` 自动探测本机主私有 IPv4。 |
| `AUDITOR_LAN_PASSWORD` | 启用局域网访问时必填，登录用户名为 `routesift`。 |
| `AUDITOR_ALLOWED_HOSTS` | 可选，逗号分隔的额外 `Host` 头（如 `router.local,routesift.lan`），方便用域名打开看板。 |
| `ROUTESIFT_RULES_TOKEN` | 可选，至少 32 位 ASCII 令牌。启用后，`/rules/mihomo/<token>/my-*.yaml` 允许局域网 FlClash / Mihomo 免密 `GET`/`HEAD` 拉取只读规则集；看板与 API 仍需登录。 |

## 系统级 systemd 常驻（无需桌面会话）

与用户级 `flclash-auditor.service` 不同，[routesift.service](../deploy/linux/routesift.service) 使用 `multi-user.target`，在无桌面、未登录 SSH 的服务器上也能开机自启。

```sh
sudo useradd --system --home /opt/RouteSift --shell /usr/sbin/nologin routesift
sudo cp deploy/linux/routesift.service /etc/systemd/system/routesift.service
# 按实际路径修改 WorkingDirectory、ExecStart 和 ReadWritePaths
sudo systemctl daemon-reload
sudo systemctl enable --now routesift.service
```

## 安全说明

- 看板页面、查询 API 和审核写入接口在局域网侧始终要求 Basic Auth。
- `ROUTESIFT_RULES_TOKEN` 仅放行 4 个只读规则集 YAML，不放行看板、流量数据或任何写操作。
- 跨机连接 `MIHOMO_URL`（`ws://`）时，请仅在可信局域网内使用，并为外部控制器配置强 `MIHOMO_SECRET`。
- Docker 部署时，若要连接局域网 FlClash，在 `.env` 设置 `DOCKER_MIHOMO_URL=ws://192.168.1.20:9090/connections`。
