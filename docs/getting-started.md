# 上手与验收

## A. 无硬件冒烟（开发机）

```bash
cd xiaoqi
py -3 scripts/smoke.py
```

## B. ROS 2 工作空间

需要 Ubuntu + ROS 2 Humble（或 Jazzy，包名改发行版即可）。

```bash
cd xiaoqi/robot
source /opt/ros/humble/setup.bash
rosdep install --from-paths src -y --ignore-src || true
colcon build --symlink-install
source install/setup.bash
```

启动：

```bash
# 日常：对话 + 动作，不起相机、不起 rosbridge（旧名 1g）
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=core adapter_mode:=local_voice backend:=onboard

# 电脑遥控，并在客户端打开预览后才出 MJPEG（旧名 full）
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=companion adapter_mode:=local_voice backend:=onboard
```

| 能力 | `core` | `companion` |
|------|--------|-------------|
| 喊「小栖」、走路 | 有 | 有 |
| Qt/Web 遥控 | 需另开 `enable_bridge:=true` | 有 |
| 摄像头 | 无进程 | 待命；打开预览才采集 |

本地模型：`sudo ./scripts/install_board_deps.sh --voice` 然后 `sudo ./scripts/install_local_voice_models.sh`。

视频预览（仅 `companion` 或 `use_camera:=true`，且客户端已打开画面）：

```text
http://<板IP>:8081/stream.mjpg
```

CLI：

```bash
ros2 action send_goal /xiaoqi/perform_motion xiaoqi_msgs/action/PerformMotion \
  "{action: home, steps: 1, speed: 700, direction: 1, amount: 0, arm_swing: 0}"

ros2 service call /xiaoqi/inject_text xiaoqi_msgs/srv/InjectText \
  "{text: '你好，向前走两步', speak: true}"

ros2 service call /xiaoqi/stop_motion std_srvs/srv/Trigger {}
```

## C. 客户端

Web：

```bash
cd clients/web
npm install
npm run dev
```

Qt（推荐用 Qt Creator 打开 `clients/qt/CMakeLists.txt` 或 `xiaoqi_client.pro`）：

```bash
cd clients/qt
cmake -B build -DCMAKE_PREFIX_PATH=<Qt6路径>
cmake --build build
./build/xiaoqi_client   # Windows: build\xiaoqi_client.exe
```

只需 Qt6 Core/Gui/Widgets/Network。连接 `ws://<IP>:9090`。细节见 [clients/qt/README.md](../clients/qt/README.md)。

## D. 实机

1. 按 [pinout.md](pinout.md) 接 **4 路腿脚**到 Pin7/32/36/33，舵机 5V 外供并共地  
2. `sudo orangepi-config` 打开 `pwm0~pwm3`，重启后确认 `/sys/class/pwm/`  
3. `backend:=onboard has_hands:=false`（默认可与 I2S 共存）  
4. 先 home，再 walk  

音频：I2S 接 Pin12/35/38/40；或用 USB 声卡，改 `audio_*_device`。

## E. 云端

```bash
cp scripts/xiaoqi.env.example scripts/xiaoqi.env
# 编辑密钥
export $(grep -v '^#' scripts/xiaoqi.env | xargs)
ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=companion adapter_mode:=cloud backend:=stub
```

## F. 开机自启

```bash
sudo cp scripts/xiaoqi.service /etc/systemd/system/
# 按实际用户与路径修改 service 文件
sudo systemctl daemon-reload
sudo systemctl enable --now xiaoqi.service
```
