# 交付说明

## 已交付范围

| 模块 | 状态 |
|------|------|
| 架构与接线文档 | 完成 |
| `xiaoqi_msgs`（Action/Service） | 完成 |
| `xiaoqi_motion` 全动作库 + stub/onboard | 完成 |
| `xiaoqi_agent` 对话状态机 + 录音VAD + 注入文本/听我说/打断 | 完成 |
| stub / OpenAI 兼容云端适配器 | 完成 |
| `local_voice`（KWS「小栖」+ 错峰 ASR/TTS） | 完成 |
| `mem_profile` 1g / full 瘦启动 | 完成 |
| rosbridge 网关 bringup | 完成 |
| Web 控制台（动作/急停/文字对话/听我说/视频） | 完成 |
| Qt6 控制台（同上） | 完成 |
| `xiaoqi_vision` 按需采集 + MJPEG | 完成 |
| 冒烟脚本（无 ROS） | 完成 |
| systemd 部署模板 | 完成 |
| 开发路线图与贡献说明 | 见 [roadmap.md](roadmap.md)、[../CONTRIBUTING.md](../CONTRIBUTING.md) |

## 验收清单

1. `py -3 scripts/smoke.py` → `SMOKE_OK`
2. `colcon build` 成功
3. `backend:=stub` launch 后，`ros2 action send_goal` walk/home 成功
4. Web 或 Qt 连接 `:9090`，按钮触发动作，急停有效
5. `inject_text` 发送「向前走」可触发 tool→动作（stub LLM）
6. 打开 `http://IP:8081/stream.mjpg` 或客户端「打开视频」能看到画面（stub 彩条即可）
7. 实机：`backend:=onboard` home/walk；`mem_profile:=companion` 后在客户端打开预览，MJPEG 出真实画面（摄像头需支持 MJPEG）

## 已知限制

- `local_voice` 用 sherpa 关键词「小栖」。`stub` / `cloud` 默认关唤醒，用按键、`start_listen` 或 `inject_text`。
- 云端 ASR/TTS 依赖兼容 OpenAI 协议的服务；不同厂商字段可能需改适配器。
- Zero 3W 上需自行确认 PWM/音频/摄像头设备树与电源。
- 视频默认不做板端目标检测；多模态「看图回答」可后续接 snapshot。
- Qt 需本机安装 Qt6（Core/Gui/Widgets/Network）才能编译；不要求 WebSockets 组件。用 Creator 请打开 `clients/qt/`，不要打开仓库根。
- rosbridge / MJPEG 无 TLS/鉴权，仅限家庭局域网。

## 不包含

- 导航 / SLAM
- 摄像头视觉栈
- 自制 PCB 与量产模具
