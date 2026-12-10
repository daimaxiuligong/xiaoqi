# 小栖 Xiaoqi

家庭伙伴型**桌面双足机器人**软件栈：能听、能说、会做动作；家人可用语音，或用局域网 Web / Qt 控制。

| | |
|--|--|
| 主控 | 香橙派 Zero 3W（1GB 推荐 `mem_profile:=core`） |
| 中间件 | ROS 2 Humble |
| 运动 | 4 路腿脚板载 PWM（可与 I2S 共存）/ stub |
| 对话 | `stub` / `cloud` / `local_voice`（喊「小栖」；ASR+Piper 错峰，LLM 云端） |
| 客户端 | Web + Qt6 → rosbridge `:9090`（`companion` 档默认打开） |
| 视频 | V4L2 MJPEG `:8081`，打开预览才采集，不用 OpenCV |

**开发计划与里程碑** → [docs/roadmap.md](docs/roadmap.md)  
**技术架构** → [docs/architecture.md](docs/architecture.md)

## 仓库结构

```
xiaoqi/
├── docs/                 # 架构、路线图、接线、上手、FAQ…
├── hardware/bom.md       # 物料清单
├── clients/web|qt|shared # 局域网控制台
├── robot/src/            # msgs | motion | agent | vision | bringup
├── scripts/              # 冒烟、装依赖、systemd / env
└── CONTRIBUTING.md
```

## 5 分钟验收（无需 ROS / 无需板子）

```bash
py -3 scripts/smoke.py
```

期望输出含 `SMOKE_OK`。

## 板端快速启动

```bash
sudo ./scripts/install_board_deps.sh   # 自动加 ROS 源，并装 ros/colcon/编译工具（22.04→Humble / 24.04→Jazzy；装过可跳过）

cd robot
source /opt/ros/humble/setup.bash   # 加载系统 ROS 2（24.04 则改为 jazzy）
colcon build --symlink-install     # 编译本仓库 robot 包（由上一步安装 colcon；代码未改可跳过）
source install/setup.bash          # 加载刚编好的本仓库包（新开终端都要再 source）

# 无硬件联调客户端（旧名 full 仍可用）
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=companion backend:=stub adapter_mode:=stub

# 实机：4 路腿脚 + 本地语音（旧名 1g 仍可用；先按 docs/pinout.md 打开 pwm0~pwm3）
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=core backend:=onboard has_hands:=false adapter_mode:=local_voice
```

试动作：

```bash
ros2 action send_goal /xiaoqi/perform_motion xiaoqi_msgs/action/PerformMotion \
  "{action: walk, steps: 2, speed: 900, direction: 1, amount: 0, arm_swing: 40}"
```

Web（Win/Mac/Android/iOS 浏览器与 PWA；浅色默认可切深色；中/英）：  
`cd clients/web && npm install && npm run dev`，手机与电脑同一 Wi‑Fi 访问开发机，连 `ws://<板IP>:9090`。

Qt Quick（原生 Desktop / Android / iOS，同上主题与语言）：Creator 打开 `clients/qt/CMakeLists.txt`。详见 [docs/clients.md](docs/clients.md)。

开机自启见 `scripts/xiaoqi.service`，密钥见 `scripts/xiaoqi.env.example`。更完整步骤：[docs/getting-started.md](docs/getting-started.md)。

## 文档

| 文档 | 内容 |
|------|------|
| [docs/roadmap.md](docs/roadmap.md) | **开发计划、里程碑、后续方向** |
| [docs/architecture.md](docs/architecture.md) | 分层、接口、状态机、源码地图 |
| [docs/getting-started.md](docs/getting-started.md) | 上手与验收 |
| [docs/pinout.md](docs/pinout.md) | Zero 3W 接线 |
| [docs/clients.md](docs/clients.md) | Qt / Web |
| [docs/delivery.md](docs/delivery.md) | 交付范围与已知限制 |
| [docs/faq.md](docs/faq.md) | 常见问题 |
| [hardware/bom.md](hardware/bom.md) | 物料清单 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 如何参与 |
| [AGENTS.md](AGENTS.md) | 给 Cursor / Codex 等代理的合并约束 |

## 当前进度（摘要）

已能用：动作、对话、Web/Qt、按需视频、本地唤醒。启动档按能力分为 `core` 与 `companion`（旧名 `1g` / `full` 仍可用）。

下一步先收契约（类型化状态、语音四轴、工具别名），再做表情屏和看图。长期规则见路线图，避免以后每加一个功能就换一套接口。

## 参与

欢迎 Issue / PR。请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。编码代理请按 [AGENTS.md](AGENTS.md) 改，避免同一次提交改散接口。
