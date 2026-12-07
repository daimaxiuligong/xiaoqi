# 给 Cursor / Codex 等编码代理

改代码前先读本文件。目标是让不同代理提交的 diff 能直接合并，而不是各改一套接口。

人类贡献者见 [CONTRIBUTING.md](CONTRIBUTING.md)。架构与演进见 [docs/architecture.md](docs/architecture.md)、[docs/roadmap.md](docs/roadmap.md)。

## 改之前

1. 只改任务点名的目录。不要顺手格式化、重命名或「整理」无关文件。
2. 一次改动只碰一个边界：`robot/src/xiaoqi_motion`、`xiaoqi_agent`、`xiaoqi_vision`、`xiaoqi_msgs`、`clients/`、`docs/` 之中尽量一个。客户端要和消息一起改时，在说明里写清原因。
3. 不要改 `LICENSE` 的许可类型。贡献保持 PolyForm Noncommercial 1.0.0。
4. 不要提交 `scripts/xiaoqi.env`、密钥、模型权重、`build/`、`install/`。

## 不能悄悄改掉的名字

这些是对外契约。要改必须先改 [docs/architecture.md](docs/architecture.md)，并同时改 Web 与 Qt，保留旧名至少一个版本。

- ROS 名：`/xiaoqi/perform_motion`、`stop_motion`、`inject_text`、`start_listen`、`interrupt`、`camera/set_camera_enabled`、`motion_status`、`dialog_state`、`emotion`
- 启动参数：`mem_profile` 的 `core`/`companion`，以及旧名 `1g`/`full`。`adapter_mode` 的 `stub`/`cloud`/`local_voice`
- 动作 id：与 `clients/shared/actions.json` 和 `XiaoqiBody` 保持同一套字符串

不要新增与 `set_camera_enabled` 平行的相机开关。不要在 agent 里写 PWM 或 sysfs。不要把云端 Key 放进 `clients/`。

## 应该加在哪

| 需求 | 落点 |
|------|------|
| 新步态 | `body.py` + `clients/shared/actions.json`（Web/Qt 读这份表） |
| 新舵机驱动 | `servo_backend.py` 的新后端，不占用 I2S 脚 Pin12/35/38/40 |
| 新语音引擎 | 扩展现有适配器；不要新增第五个 `adapter_mode` 枚举值 |
| 新状态字段 | 先加 `xiaoqi_msgs`，再改发布方和两个客户端 |
| 文档 | 只改被行为影响的那一篇，不要重写路线图 |

注释只写约束（例如为何暂停麦克风），不要复述函数在做什么。标识符用英文，文档用中文。

## 改完

在仓库的 `xiaoqi/` 目录执行：

```bash
py -3 scripts/smoke.py
```

输出须包含 `SMOKE_OK`。没有 ROS 或板子时不要声称已经上板验证。

提交说明用完整句子，写为什么改。不要把无关文件放进同一次提交。
