# 技术架构

当前实现以本文和 `xiaoqi_msgs` 为准。哪些可以长期保留、哪些只是过渡，见 [roadmap.md](roadmap.md)。上手见 [getting-started.md](getting-started.md)，接线见 [pinout.md](pinout.md)。

## 1. 定位与边界

小栖是**家庭桌面双足伙伴**：听、说、做动作；语音或局域网客户端互动。

| 维度 | 选择 |
|------|------|
| 形态 | 桌面双足；默认 4 路腿脚舵机，手臂可选 |
| 主控 | 香橙派 Zero 3W |
| 中间件 | ROS 2 Humble |
| 节点语言 | Python（rclpy） |
| 舵机 | 板载 PWM（Pin7/32/36/33），可与 I2S 共存 |
| 语音 | `stub` / `cloud` / `local_voice` |
| 客户端 | Qt6 + Web，经 rosbridge，PC 不装 ROS |
| 视频 | V4L2 MJPEG 透传；打开预览才采集 |
| 能力档 | `core`：motion + agent；`companion`：再加 bridge 与待命相机。旧名 `1g` / `full` 等价 |

### 设计原则

1. 语音与动作进程隔离：agent 卡住时，motion 仍可急停。  
2. 板上跨模块只走 ROS 2；agent 不直接开 PWM。  
3. 外置客户端只走网关，不直连舵机。  
4. 语音工具、CLI、Web、Qt 共用 `/xiaoqi/*`。  
5. 运动后端可替换（`stub` / `onboard`），身体模型共用。  
6. 密钥只在板端。  
7. 视频在独立 `camera_node`，禁止塞进舵机控制循环。

### 本阶段不做

导航 / SLAM、公网暴露与账号体系、客户端内嵌云 Key、量产 PCB、OpenCV / RTSP 预览、把 motion/agent 合成单进程。

## 2. 总体架构

```mermaid
flowchart TB
  subgraph L6 [外置人机界面]
    QtApp[Qt6]
    WebApp[Web]
  end
  subgraph L5 [人与云]
    Voice[麦 / 喇叭 / 按键]
    Cloud[ASR / LLM / TTS]
  end
  subgraph L4 [应用节点]
    Bridge[rosbridge :9090]
    Agent[xiaoqi_agent]
    Vision[xiaoqi_vision]
  end
  subgraph L3 [ROS 契约]
    Graph[Action / Service / Topic]
  end
  subgraph L2 [运动]
    Motion[xiaoqi_motion]
  end
  subgraph L1 [电气]
    PWM[板载 PWM]
    Servos[舵机]
  end
  QtApp --> Bridge
  WebApp --> Bridge
  Bridge --> Graph
  Voice --> Agent
  Agent --> Cloud
  Agent --> Graph
  Vision --> Graph
  Graph --> Motion --> PWM --> Servos
  WebApp -.->|MJPEG :8081| Vision
  QtApp -.->|MJPEG :8081| Vision
```

| 包 | 产物 | 职责 |
|----|------|------|
| `xiaoqi_msgs` | action / srv | 契约，无业务 |
| `xiaoqi_motion` | `motion_node` | 动作与舵机 |
| `xiaoqi_agent` | `agent_node` | 唤醒、对话、工具 |
| `xiaoqi_vision` | `camera_node` | 按需采集与 MJPEG |
| `xiaoqi_bringup` | launch / yaml | 一键拉起 |

```mermaid
flowchart LR
  Launch[xiaoqi.launch.py]
  Launch --> M[motion_node]
  Launch --> A[agent_node]
  Launch --> V[camera_node]
  Launch --> B[rosbridge]
  UI[Qt / Web] -->|WS 9090| B
  UI -->|MJPEG 8081| V
```

`mem_profile:=core`（旧名 `1g`）只启动 M + A；`companion`（旧名 `full`）再启 B，V 待命（`enabled:=false`）。

## 3. ROS 接口

命名空间 `/xiaoqi`。

| 名称 | 类型 | 说明 |
|------|------|------|
| `perform_motion` | Action `PerformMotion` | 执行预设动作；新 goal 可抢占 |
| `stop_motion` | Service `std_srvs/Trigger` | 取消并 `home` |
| `get_motion_status` | Service `GetMotionStatus` | 是否忙碌、当前动作 |
| `motion_status` | Topic `std_msgs/String` | `idle` / `running:<action>` |
| `dialog_state` | Topic String | `Idle` / `Listening` / `Thinking` / `Speaking` |
| `emotion` | Topic String | `idle` / `listen` / `think` / `speak` … |
| `inject_text` | Service `InjectText` | 文字对话 |
| `start_listen` | Service `StartListen` | 开一轮麦克风 |
| `interrupt` | Service `Trigger` | 打断并尝试急停 |
| `camera/image/compressed` | Topic `CompressedImage` | 默认不发布 |
| `camera/status` | Topic String | 摄像头状态 |
| `camera/snapshot` | Service `GetCameraSnapshot` | 抓一帧 JPEG |
| `camera/set_camera_enabled` | Service `SetCameraEnabled` | 开/关采集 |
| `http://IP:8081/stream.mjpg` | HTTP | 预览；端口 `0` 关闭 |

### PerformMotion

Goal：`action`、`steps`、`speed`（周期毫秒，越小越快）、`direction`、`amount`、`arm_swing`。  
Result：`ok`、`message`。Feedback：`phase`、`action`、`progress`。

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Running: 接受 goal
  Running --> Running: 新 goal 抢占
  Running --> Cancelling: cancel 或 stop_motion
  Cancelling --> Idle: home 完成
  Running --> Idle: 成功
```

急停不在半步冻结：双足半蹲扭力大，统一回正姿。

### 关节

逻辑角 **0–180°**，90° 中立；板载 PWM 约 **500–2500µs**（可标定）。

| index | 常量 | 关节 | 默认 40Pin |
|------|------|------|------------|
| 0 | `LEFT_LEG` | 左腿 | 7 |
| 1 | `RIGHT_LEG` | 右腿 | 32 |
| 2 | `LEFT_FOOT` | 左脚 | 36 |
| 3 | `RIGHT_FOOT` | 右脚 | 33 |
| 4 | `LEFT_HAND` | 左手（可选） | — |
| 5 | `RIGHT_HAND` | 右手（可选） | — |

## 4. 运动子系统

```
xiaoqi_motion/
├── motion_node.py   # ActionServer / 急停 / 状态
├── body.py          # XiaoqiBody 步态与动作库
├── servo_backend.py # stub / onboard
└── constants.py
```

- `move_servos`：ease-out cubic 插值  
- `execute`：`angle = 90 + offset + amplitude * sin(ωt + phase)`  
- `execute2`：绝对中心角振荡（挥手等）  
- `perform`：动作名入口；未知动作失败  

完整列表：`clients/shared/actions.json` 与 `body.KNOWN_ACTIONS`。无 ROS 验收：`scripts/smoke.py`。

## 5. 对话子系统

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Listening: 按键 / KWS / start_listen
  Idle --> Thinking: inject_text
  Listening --> Thinking: ASR 完成
  Listening --> Idle: 空结果或 interrupt
  Thinking --> Speaking: 需播报
  Thinking --> Idle: 无播报
  Speaking --> Idle: TTS 结束或 interrupt
```

同一时刻只跑一轮。忙时忽略新唤醒。

| 工具 | ROS |
|------|-----|
| `self.xiaoqi.action` | `PerformMotion` |
| `self.xiaoqi.stop` | `stop_motion` |
| `self.xiaoqi.get_status` | `get_motion_status` |

| 模式 | ASR | LLM | TTS |
|------|-----|-----|-----|
| `stub` | 固定句 | 关键词触发工具 | 短 WAV |
| `cloud` | OpenAI 兼容转写 | chat completions | speech |
| `local_voice` | sherpa zipformer-small（用完释放） | 同 cloud；无密钥则 stub | Piper huayan x_low（用完释放） |

`local_voice` 常开关键词「小栖」；对话期间暂停麦克风。`sounddevice` 第一次听/说才导入。环境变量见 `scripts/xiaoqi.env.example`。

## 6. 视频子系统

```
xiaoqi_vision/
├── camera_node.py
├── camera_source.py   # stub JPEG / V4L2 MJPEG
└── mjpeg_server.py
```

预览主路径是 HTTP MJPEG。客户端打开画面时调用 `set_camera_enabled`，关闭时关掉采集。默认分辨率 320×240 @ 8fps。

## 7. 客户端

家庭 PC 常为 Windows，装 ROS 2 成本高。rosbridge 把 Action/Service/Topic 编成 **JSON over WebSocket**，Qt 与 Web 协议一致。

能力：连接、动作按钮、急停、听我说、文字对话、打断、状态订阅、按需视频。动作表：`clients/shared/actions.json`。

首期无 TLS、无登录。不要把 9090/8081 映射到公网。细节见 [clients.md](clients.md)。

## 8. 硬件归属

| 硬件 | 软件 | 说明 |
|------|------|------|
| 板载 PWM + 舵机 | 仅 `motion_node` | 腿脚 Pin7/32/36/33 |
| 麦 / 喇叭 | 仅 `agent_node` | USB 或 I2S |
| 按键 | `WakeGate` | `button_gpio` |
| 摄像头 | 仅 `camera_node` | 与舵机隔离 |
| 表情屏 | 契约补齐后再做 `display_node` | 只订类型化情绪，不解析自由字符串 |

舵机 5V 与逻辑电隔离、共地。接线见 [pinout.md](pinout.md)。

## 9. 源码地图

| 想理解… | 先读 |
|---------|------|
| 整机怎么拼 | `xiaoqi_bringup/launch/xiaoqi.launch.py` |
| 动作怎么做 | `xiaoqi_motion/body.py`、`motion_node.py` |
| 对话怎么跑 | `xiaoqi_agent/agent_node.py` |
| 云端怎么接 | `xiaoqi_agent/adapters/base.py`、`local_voice.py` |
| 视频怎么采 | `xiaoqi_vision/camera_node.py` |
| 客户端 JSON | `clients/web/src/main.ts`、`clients/qt/src/RosbridgeClient.cpp` |
| 接口字段 | `xiaoqi_msgs/action|srv/*` |
| 下一步做什么 | [roadmap.md](roadmap.md) |

## 10. 过渡与长期形状

下面是今天的代码，不是最终契约。演进顺序以路线图为准。

| 今天 | 长期 |
|------|------|
| `adapter_mode` 三选一 | 同一预设，但 ASR / LLM / TTS / 唤醒可单独覆盖 |
| `motion_status` 等为字符串 | 类型化消息；字符串镜像保留一个版本 |
| 工具名 `self.xiaoqi.*` | 保留别名；稳定名为 `xiaoqi.motion` / `stop` / `status` |
| 4 路板载 PWM | 默认身体 `legs4`；更多关节用外接驱动后端 |
| `has_hands` | 仅当后端真有第 5、6 路时才为真 |

新增协议时遵守路线图里的演进规则：先加后弃、不占用 I2S 引脚、不把鉴权写进业务节点。
