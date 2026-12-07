# 小栖板端工作区

`robot/` 是板上运行的软件工作区（colcon），内含消息、运动、对话、视觉与 bringup。

```bash
source /opt/ros/humble/setup.bash
cd robot
colcon build --symlink-install
source install/setup.bash
ros2 launch xiaoqi_bringup xiaoqi.launch.py backend:=stub enable_bridge:=true
```
