# 客户端

小栖板上运行：

- `rosbridge_websocket`：**9090**（控制）
- `camera_node` MJPEG（可选）：**8081**（视频）

Qt / Web **无需安装 ROS**。

## 能力

| 功能 | 方式 |
|------|------|
| 运动/对话状态 | 订阅 `/xiaoqi/*_status` 等 |
| 执行动作 | Action `/xiaoqi/perform_motion` |
| 急停 / 听我说 / 文字 / 打断 | 对应 Service |
| 实时视频 | `SetCameraEnabled`（`/xiaoqi/camera/set_camera_enabled`），再看 `http://<IP>:8081/stream.mjpg` |

动作表：[`../clients/shared/actions.json`](../clients/shared/actions.json)

## Web

```bash
cd clients/web && npm install && npm run dev
```

连接 WS 后点「打开视频」会先打开板端采集，再拉 `http://<主机>:8081/stream.mjpg`。`core` 档没有相机进程，需要 `mem_profile:=companion`。

## Qt

见 [`../clients/qt/README.md`](../clients/qt/README.md)。  
「打开视频」会打开采集并轮询 `http://<主机>:8081/snapshot.jpg`。关闭画面或断开连接时停止采集。

## 安全提示

首期无 TLS、无登录。不要把 9090/8081 映射到公网。
