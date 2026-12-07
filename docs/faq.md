# 常见问题

## 没有香橙派也能玩吗？

可以。在开发机跑：

```bash
py -3 scripts/smoke.py
```

或在装有 ROS 2 的 Ubuntu 上用 `backend:=stub adapter_mode:=stub` launch，再用 Web 连本机 `:9090`。

## 启动档怎么选？

档位表示开哪些进程，不表示板子必须是 1GB。旧名 `1g` / `full` 仍然有效。

| 场景 | 建议 |
|------|------|
| 日常喊「小栖」、走路 | `mem_profile:=core` |
| 电脑 / 手机遥控、看视频 | `mem_profile:=companion` |

`core` 默认不起 rosbridge 和相机进程。只想遥控、不要相机时，也可 `core` 再加 `enable_bridge:=true`。1GB 的 Zero 3W 适合长期停在 `core`。

## 为什么听不到唤醒？

- `adapter_mode` 需为 `local_voice`，并装好模型（`install_local_voice_models.sh`）。  
- `stub` / `cloud` 默认不开关键词，请用按键、`start_listen` 或 `inject_text`。  
- 对话进行时会暂停 KWS，说完才恢复。

## 舵机不动或乱动？

1. `orangepi-config` 打开 `pwm0~pwm3` 并重启。  
2. 看 `/sys/class/pwm/` 序号是否与 yaml 里 `pwm_chips` 一致。  
3. 舵机 5V 必须外供并与板子共地，不要从 GPIO 取大电流。  
4. 先 `home`，再小步数 `walk`。

## 视频黑屏？

- 需要 `mem_profile:=companion`（或显式 `use_camera:=true`）。  
- 客户端要点「打开视频」，才会 `set_camera_enabled`。  
- 摄像头需支持 MJPEG；预览地址 `http://板IP:8081/stream.mjpg`。

## 云端 Key 配在哪？

复制 `scripts/xiaoqi.env.example` 为 `xiaoqi.env`，在板上导出。不要写进 Web / Qt 客户端，也不要提交到 Git。

## 和路线图冲突的功能会收吗？

大改向（例如整屋导航）请先开 Issue 讨论。小改进先对照 [roadmap.md](roadmap.md) 的演进规则：先加后弃，不要另起一套接口。
