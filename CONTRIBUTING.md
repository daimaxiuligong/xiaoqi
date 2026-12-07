# 参与贡献

感谢关注小栖。提 Issue / PR 前请先看 [docs/roadmap.md](docs/roadmap.md) 和 [docs/architecture.md](docs/architecture.md)。

使用 Cursor、Codex 或其他编码代理时，先让它阅读 [AGENTS.md](AGENTS.md)。这样生成的 diff 会守住现有接口，方便后来合并。

## 开发环境

**无板子也可以贡献：**

```bash
py -3 scripts/smoke.py
```

期望输出含 `SMOKE_OK`。这覆盖运动库、对话 stub、视觉 stub。

**板上 / Ubuntu（ROS 2 Humble）：**

```bash
sudo ./scripts/install_board_deps.sh
cd robot
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=companion backend:=stub adapter_mode:=stub
```

完整步骤见 [docs/getting-started.md](docs/getting-started.md)。

## 建议工作流

1. Fork 后开分支，命名例如 `fix/…`、`docs/…`、`fix/…`。  
2. 改接口先动 `xiaoqi_msgs` 与架构文档，再改节点和客户端。  
3. 影响内存的改动，请说明在 `mem_profile:=core` 下是否仍合理。  
4. 提交前至少跑通 `scripts/smoke.py`。  
5. PR 描述写清：动机、改动面、如何验证。

## 代码约定

- 板上业务目前是 **Python + rclpy**；重推理用现成库（sherpa / Piper）。换语言不能改 ROS 接口。
- 加能力遵守 [docs/roadmap.md](docs/roadmap.md) 的演进规则：先加后弃，语音按轴扩展，舵机不占用 I2S 脚。  
- agent 只通过 ROS 调动作，不要在 agent 里写 PWM / sysfs。  
- 客户端只走 rosbridge / MJPEG，不要塞云端 Key。  
- 动作名与 UI 文案用小栖自有命名；共享动作表在 `clients/shared/actions.json`。  
- 注释写「为什么」，少复述「做什么」。

## Issue 类型

| 类型 | 说明 |
|------|------|
| bug | 复现步骤、期望/实际、硬件与 `mem_profile` / `adapter_mode` |
| feature | 对照路线图属于哪一档；是否破坏 1GB 约束 |
| docs | 文档错误或缺失 |
| question | 接线、模型、镜像相关 |

安全相关漏洞请不要公开贴密钥或可利用细节；可在 Issue 中标明「安全」并脱敏描述。

## 许可

贡献代码默认按仓库 [LICENSE](LICENSE)（PolyForm Noncommercial 1.0.0）授权。该许可只允许非商业用途。
