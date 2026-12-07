# 香橙派 Zero 3W 接线

逻辑电平均为 3.3V。舵机电源与主板电源隔离，**共地**。

## 板载 PWM 舵机（默认身体 `legs4`）

产品默认 **4 路腿脚**，直接用 Zero 3W 硬件 PWM，**可与 I2S 同时使用**。

更多关节不要改接到 Pin12/35/38/40（那是 I2S）。以后的手臂走外接舵机驱动，作为另一个运动后端；逻辑关节号仍然是 4 和 5。在驱动接上之前保持 `has_hands:=false`。

| 关节 | 40Pin | PWM（手册） | orangepi-config 叠加 |
|------|-------|-------------|----------------------|
| 左腿 | 7 | PWM0-0 | `pwm0` |
| 右腿 | 32 | PWM0-1 | `pwm1` |
| 左脚 | 36 | PWM0-2 | `pwm2` |
| 右脚 | 33 | PWM0-3 | `pwm3` |

说明：

1. 官方手册另有 Pin35=`PWM0-8`、Pin40=`PWM0-9`，但这两脚给 **I2S** 用，**不要**拿去驱舵机。  
2. 备用 Pin37=`PWM0-4` 可作第 5 路；本机默认不接手，故不用。  
3. 舵机信号线接上表 Pin；舵机 **5V 动力电外供**，与板子 **共地**，禁止从 GPIO 取大电流。  
4. 使能叠加并重启后，检查 `/sys/class/pwm/`。芯片序号若与默认 `0,1,2,3` 不符，在 launch/yaml 里改 `pwm_chips` 或直接设 `pwm_paths`。

```bash
# 示例：打开 pwm0~pwm3（具体菜单以当前镜像为准）
sudo orangepi-config   # System → Hardware → 勾选 pwm0 pwm1 pwm2 pwm3 → 保存重启
ls /sys/class/pwm/
```

启动实机运动：

```bash
ros2 launch xiaoqi_bringup xiaoqi.launch.py backend:=onboard has_hands:=false enable_bridge:=true
```

## I2S 音频（可与板载 PWM 共存）

| 信号 | 40Pin |
|------|-------|
| BCLK | 12 |
| LRCK | 35 |
| DOUT | 38 |
| DIN | 40 |

这 4 脚与上表 4 路舵机 PWM **无冲突**。首期也可用 USB 声卡，在参数里改 `audio.input_device` / `audio.output_device`。

## 显示屏（二期）

SPI3：MOSI 19、MISO 21、CLK 23、CS0 24；另选空闲 GPIO 作 DC / RST / 背光。  
注意：部分 HAT 会占用 Pin7 作复位；若与左腿 PWM 冲突，改把左腿换到空闲 PWM 脚或改 HAT 复位脚。

## 按键

任选空闲 GPIO，上拉输入；短按唤醒，长按打断。具体脚位在 `xiaoqi.yaml` 的 `button.gpio` 配置。

## 摄像头

- **推荐**：USB UVC 摄像头，插入后一般为 `/dev/video0`（参数 `camera_device:=0`）。
- CSI 需确认香橙派镜像的设备树与驱动后，再以 V4L2 设备节点打开。
- 视频与舵机/I2S 无强制共脚冲突，但 USB 带宽与 CPU 占用需控制：`fps` 建议 8–12。

## 网络服务端口

| 端口 | 服务 | 说明 |
|------|------|------|
| 9090 | rosbridge WebSocket | Qt/Web 控制 |
| 8081 | MJPEG HTTP | 视频预览（可关） |

仅建议在家庭局域网使用。
