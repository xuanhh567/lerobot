# 远程遥操作测试文档

本文用于测试 `lerobot.remote_teleop` 的主臂 server / 从臂 client 链路。

## 1. 预备条件

- 已切到你的个人主分支：`xuan/main`
- 已激活环境：`conda activate lerobot`
- 已安装远程遥操作依赖：`lerobot[remote_teleop]`
- 主臂和从臂都已完成本地标定
- 两台机器能互相访问，建议走 `Tailscale` / `WireGuard`
- gRPC 端口已放通，例如 `9090`

建议先确认脚本可见：

```bash
lerobot-remote-teleop-server --help
lerobot-remote-teleop-client --help
```

如果脚本还没刷新，可用模块方式：

```bash
python -m lerobot.remote_teleop.server --help
python -m lerobot.remote_teleop.robot_client --help
```

## 2. SO101 远程遥操作

### 2.1 主臂 server

在主臂机器上运行：

```bash
lerobot-remote-teleop-server \
  --teleop.type=so101_leader \
  --teleop.port=<LEADER_PORT> \
  --teleop.id=so101_leader \
  --host=0.0.0.0 \
  --port=9090 \
  --fps=30
```

### 2.2 从臂 client

在从臂机器上运行：

```bash
lerobot-remote-teleop-client \
  --robot.type=so101_follower \
  --robot.port=<FOLLOWER_PORT> \
  --robot.id=so101_follower \
  --server_address=<SERVER_IP>:9090 \
  --watchdog_timeout_s=0.5
```

### 2.3 通过标准

- server 能正常启动并保持连接
- client 能连接 server 并开始执行动作
- follower 能跟随 leader 的关节动作
- client 在断流后能触发 watchdog 停止

## 3. StarAI 远程遥操作

### 3.1 主臂 server

在 StarAI violin 机器上运行：

```bash
lerobot-remote-teleop-server \
  --teleop.type=lerobot_teleoperator_violin \
  --teleop.port=<VIOLIN_PORT> \
  --teleop.id=starai_violin \
  --host=0.0.0.0 \
  --port=9090 \
  --fps=30
```

### 3.2 从臂 client

在 StarAI viola 或 cello 机器上运行：

```bash
lerobot-remote-teleop-client \
  --robot.type=lerobot_robot_viola \
  --robot.port=<VIOLA_PORT> \
  --robot.id=starai_viola \
  --server_address=<SERVER_IP>:9090 \
  --watchdog_timeout_s=0.5
```

或：

```bash
lerobot-remote-teleop-client \
  --robot.type=lerobot_robot_cello \
  --robot.port=<CELLO_PORT> \
  --robot.id=starai_cello \
  --server_address=<SERVER_IP>:9090 \
  --watchdog_timeout_s=0.5
```

### 3.3 通过标准

- server 端不会因为未标定而进入交互式标定
- client 端不会因为未标定而进入交互式标定
- 动作能从 violin 流到 viola/cello
- 超过 `watchdog_timeout_s` 后，client 会停止执行新动作
- 远程链路下不会出现旧 StarAI 插件重复注册报错

## 4. 网络测试

### 4.1 局域网

- server 和 client 使用同一局域网 IP
- 动作流稳定，无明显卡顿

### 4.2 5G / 公网

- 不建议裸露 gRPC 端口到公网
- 优先用 `Tailscale` / `WireGuard`
- `server_address` 填 VPN 内网 IP

## 5. 记录模板

| 项目 | 结果 | 备注 |
| --- | --- | --- |
| SO101 server 启动 |  |  |
| SO101 client 连接 |  |  |
| SO101 动作跟随 |  |  |
| SO101 watchdog |  |  |
| StarAI server 启动 |  |  |
| StarAI client 连接 |  |  |
| StarAI 动作跟随 |  |  |
| StarAI watchdog |  |  |

## 6. 常见问题

- 如果 client 连不上 server，先检查 `server_address` 和防火墙。
- 如果脚本找不到，确认环境里安装了 `lerobot[remote_teleop]`。
- 如果动作不更新，先看 leader 端是否还能读到 `get_action()`。

