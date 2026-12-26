# openwrt-ucode-mijia-ctl

https://github.com/RIVER0531/openwrt-ucode-mijia-ctl

**中文** | [English](#english)

## 中文

### 这是什么

一个约 17 KB 的米家（Mi Home）云端命令行控制工具，专为 OpenWrt 路由器编写：只用 OpenWrt 原生的 `ucode` 解释器和系统自带的 `curl`。

- **零依赖**：不需要 Python、不需要 Go/Rust 二进制、不需要 `opkg` / `apk` 安装任何软件包，非常适合 4 MB–16 MB 闪存的小路由器。
- **不依赖电脑开机**：脚本跑在路由器上，路由器 24 小时在线，局域网内或经远程 SSH 的其他设备 / AI 助手都可以直接调用。
- **覆盖新旧协议**：新版 MIoT 规范接口（`get` / `set` / `action`）和老设备的 miIO RPC 接口（`rpc`），以及米家手动场景。
- **扫码登录**：用米家 App 扫二维码授权，不需要输入小米账号密码。

### 功能命令

| 命令 | 说明 |
|---|---|
| `selftest` | 离线加密自测（SHA-1/SHA-256、Base64、signed_nonce、RC4-drop1024、签名），不联网 |
| `list` | 列出账号下所有家庭及共享设备（DID、名称、型号、在线状态、局域网 IP） |
| `get <did> <siid> <piid>` | 读取 MIoT 属性 |
| `set <did> <siid> <piid> <value>` | 写入 MIoT 属性（`value` 自动识别 true/false、整数、小数、JSON 或字符串） |
| `action <did> <siid> <aiid> [in_json_array]` | 调用 MIoT 动作 |
| `rpc <did> <method> [params_json]` | 老设备 miIO RPC 调用 |
| `scenes [home_id]` | 列出米家手动场景 |
| `run-scene <scene_id> [home_id]` | 执行米家手动场景 |
| `spec <model>` | 从 miot-spec.org 查询某型号的服务 / 属性 / 动作编号（siid / piid / aiid） |
| `help` | 显示帮助 |

### 快速开始

1. 把 `mijia-ctl` 复制到路由器并赋予执行权限：

   ```sh
   scp mijia-ctl root@<router>:/root/mijia-ctl
   ssh root@<router> 'chmod +x /root/mijia-ctl && /root/mijia-ctl selftest'
   ```

   `selftest` 最后一行应输出 `SELFTEST PASS`。

2. 在电脑上运行扫码登录助手（需要 Python 3 和 `requests`），用米家 App 右上角「+」→「扫一扫」扫码，凭据会直接写入路由器的 `/root/.mijia-auth.json`（权限 600），本机不留副本：

   ```sh
   pip install requests
   ./mijia-qr-login.py --ssh-host root@<router> --run-list
   ```

   也可以只保存到本机，再自行拷贝到路由器：

   ```sh
   ./mijia-qr-login.py --output-auth ./.mijia-auth.json
   scp ./.mijia-auth.json root@<router>:/root/.mijia-auth.json
   ssh root@<router> 'chmod 600 /root/.mijia-auth.json'
   ```

   二维码约 5 分钟有效；`--ssh-key`、`--ssh-port`、`--remote-auth`、`--timeout`、`--check-only` 等参数见 `./mijia-qr-login.py --help`。

3. 在路由器上控制设备：

   ```sh
   /root/mijia-ctl list
   /root/mijia-ctl spec <model>                 # 查 siid / piid
   /root/mijia-ctl get <did> <siid> <piid>
   /root/mijia-ctl set <did> <siid> <piid> <value>
   ```

### 安全说明

- `/root/.mijia-auth.json` 里的 `serviceToken` / `ssecurity` 等同于一次已登录的米家会话，务必保持 `chmod 600`，不要提交到 Git、不要发给别人。
- 登录过程只通过米家 App 扫码完成，本工具不接触、也不保存你的小米账号密码。
- 请求参数通过权限 600 的临时 curl 配置文件传递，不会出现在进程命令行里；临时文件用完即删。
- 卸载 / 回滚：

  ```sh
  rm -f /root/mijia-ctl /root/.mijia-auth.json
  ```

  如需让已签发的会话彻底失效，可在小米账号的登录设备管理中退出对应会话。

### 免责声明

本项目是非官方的第三方客户端，与小米公司无关联，也未获得其认可。接口为非公开协议，可能随时变更而失效。请仅用于控制你自己账号下的设备，使用风险自负。协议实现参考了公开项目 Squachen/micloud、PiotrMachowski/Xiaomi-cloud-tokens-extractor 与 Do1e/mijia-api。

### 许可证

[MIT](LICENSE)

---

## English

### What it is

A ~17 KB command-line client for the Mi Home (Xiaomi MIoT) cloud, written for OpenWrt routers using only OpenWrt's native `ucode` interpreter and the system `curl`.

- **Zero dependencies**: no Python, no bulky Go/Rust binaries, no `opkg` / `apk` packages — a good fit for routers with 4–16 MB of flash.
- **No PC required**: it runs on the router, which stays online 24/7, so other devices or AI assistants can call it over LAN or remote SSH.
- **New and legacy protocols**: MIoT spec calls (`get` / `set` / `action`), legacy miIO RPC (`rpc`), and Mi Home manual scenes.
- **QR login**: authorize by scanning a QR code in the Mi Home app; your Xiaomi password is never needed.

### Commands

| Command | Description |
|---|---|
| `selftest` | Offline crypto self-test (SHA-1/SHA-256, Base64, signed_nonce, RC4-drop1024, signatures); no network |
| `list` | List all devices in your homes and shared with you (DID, name, model, online state, LAN IP) |
| `get <did> <siid> <piid>` | Read a MIoT property |
| `set <did> <siid> <piid> <value>` | Write a MIoT property (`value` is parsed as true/false, integer, float, JSON, or string) |
| `action <did> <siid> <aiid> [in_json_array]` | Invoke a MIoT action |
| `rpc <did> <method> [params_json]` | Legacy miIO RPC call |
| `scenes [home_id]` | List Mi Home manual scenes |
| `run-scene <scene_id> [home_id]` | Run a Mi Home manual scene |
| `spec <model>` | Look up a model's services / properties / actions (siid / piid / aiid) on miot-spec.org |
| `help` | Show help |

### Quick start

1. Copy `mijia-ctl` to the router and make it executable:

   ```sh
   scp mijia-ctl root@<router>:/root/mijia-ctl
   ssh root@<router> 'chmod +x /root/mijia-ctl && /root/mijia-ctl selftest'
   ```

   The last line of `selftest` should be `SELFTEST PASS`.

2. On your computer, run the QR login helper (Python 3 + `requests`) and scan the code with the Mi Home app ("+" → Scan). The credentials are written straight to `/root/.mijia-auth.json` on the router (mode 600); no local copy is kept:

   ```sh
   pip install requests
   ./mijia-qr-login.py --ssh-host root@<router> --run-list
   ```

   Or save locally and copy it over yourself:

   ```sh
   ./mijia-qr-login.py --output-auth ./.mijia-auth.json
   scp ./.mijia-auth.json root@<router>:/root/.mijia-auth.json
   ssh root@<router> 'chmod 600 /root/.mijia-auth.json'
   ```

   The QR code is valid for about 5 minutes. See `./mijia-qr-login.py --help` for `--ssh-key`, `--ssh-port`, `--remote-auth`, `--timeout`, `--check-only`, etc.

3. Control devices from the router:

   ```sh
   /root/mijia-ctl list
   /root/mijia-ctl spec <model>                 # find siid / piid
   /root/mijia-ctl get <did> <siid> <piid>
   /root/mijia-ctl set <did> <siid> <piid> <value>
   ```

### Security notes

- `serviceToken` / `ssecurity` in `/root/.mijia-auth.json` are equivalent to a logged-in Mi Home session. Keep the file at `chmod 600`; never commit it to git or share it.
- Login happens by scanning a QR code in the Mi Home app; this tool never sees or stores your Xiaomi password.
- Request credentials are passed to curl through a temporary config file with mode 600, not on the process command line, and the file is deleted right after use.
- Uninstall / rollback:

  ```sh
  rm -f /root/mijia-ctl /root/.mijia-auth.json
  ```

  To fully invalidate the issued session, sign it out from the device management page of your Xiaomi account.

### Disclaimer

This is an unofficial third-party client, not affiliated with or endorsed by Xiaomi. It relies on undocumented cloud APIs that may change without notice. Use it only with devices on your own account, at your own risk. The protocol implementation references the public projects Squachen/micloud, PiotrMachowski/Xiaomi-cloud-tokens-extractor and Do1e/mijia-api.

### License

[MIT](LICENSE)
