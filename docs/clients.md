# 客户端

小栖板上运行：

- `rosbridge_websocket`：**9090**（控制）
- `camera_node` MJPEG（可选）：**8081**（视频）

客户端 **无需安装 ROS**。

产品页：**操控 / 动作 / 对话 / 诊断**（不是航电 Fly 术语）。默认**浅色**主题，可切深色；界面支持**中文 / English**。

## 各端怎么用

| 端 | 推荐方式 |
|----|----------|
| **Android / iOS** | 浏览器打开 Web；可「添加到主屏幕」当 PWA。原生 Android 可用 Qt Creator Android Kit 编 `clients/qt` |
| **Windows / macOS / Linux** | Web，或 Qt Creator 打开 `clients/qt`（Qt Quick） |
| **平板 / 窄屏** | 自动收侧栏、显示底栏导航 |

连接只需填**板子 IP**（如 `192.168.1.20`）。客户端会自动使用 `ws://IP:9090` 与 `http://IP:8081/stream.mjpg`。手机不要填 `127.0.0.1`。

## 能力

| 功能 | 方式 |
|------|------|
| 运动/对话状态 | 订阅 `/xiaoqi/*_status` 等 |
| 执行动作 | Action `/xiaoqi/perform_motion` |
| 急停 / 听我说 / 文字 / 打断 | 对应 Service |
| 实时视频 | `SetCameraEnabled`，再拉 `http://<IP>:8081/stream.mjpg` |

动作表：[`../clients/shared/actions.json`](../clients/shared/actions.json)

## Web（跨端首选）

```bash
cd clients/web && npm install && npm run dev
```

顶栏可切换 **中文/EN**、**浅色/深色**；设置弹窗也可改。PWA 见 `manifest.webmanifest`。`core` 档无相机时请用 `mem_profile:=companion`。

手机与电脑同一 Wi‑Fi 访问 `http://<电脑IP>:5173`。

## Qt Quick（原生）

见 [`../clients/qt/README.md`](../clients/qt/README.md)。同样支持主题切换与中/英；Desktop / Android / iOS Kit 均可。

## 安全提示

首期无 TLS、无登录。不要把 9090/8081 映射到公网。
