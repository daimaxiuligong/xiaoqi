# -*- coding: utf-8 -*-
"""小栖一键启动。

mem_profile 按能力命名，旧名字仍可用：
- core（别名 1g，默认）：只起 motion + agent
- companion（别名 full）：再开 rosbridge；相机进程待命，打开预览才采集

use_camera / enable_bridge 默认 auto，跟随该档；显式 true/false 可单独覆盖。
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _as_bool(raw: str, *, auto_when: bool) -> bool:
    text = (raw or "").strip().lower()
    if text in ("true", "1", "yes"):
        return True
    if text in ("false", "0", "no"):
        return False
    return auto_when


def _launch_setup(context, *args, **kwargs):
    def cfg(name: str) -> str:
        return LaunchConfiguration(name).perform(context).strip()

    # 能力档。1g/full 是旧名，和 core/companion 等价，避免以后换板还叫「1g」。
    profile = {
        "": "core",
        "1g": "core",
        "core": "core",
        "full": "companion",
        "companion": "companion",
    }.get(cfg("mem_profile").lower(), "core")
    full = profile == "companion"
    use_camera = _as_bool(cfg("use_camera"), auto_when=full)
    enable_bridge = _as_bool(cfg("enable_bridge"), auto_when=full)
    use_agent = _as_bool(cfg("use_agent"), auto_when=True)
    adapter_mode = cfg("adapter_mode") or "stub"
    use_keyword = _as_bool(cfg("use_keyword_wake"), auto_when=adapter_mode == "local_voice")

    nodes = [
        Node(
            package="xiaoqi_motion",
            executable="motion_node",
            name="motion_node",
            output="screen",
            parameters=[
                {
                    "backend": cfg("backend") or "stub",
                    "has_hands": ParameterValue(cfg("has_hands"), value_type=bool),
                }
            ],
        )
    ]

    if use_agent:
        nodes.append(
            Node(
                package="xiaoqi_agent",
                executable="agent_node",
                name="agent_node",
                output="screen",
                parameters=[
                    {
                        "adapter_mode": adapter_mode,
                        "auto_demo": ParameterValue(cfg("auto_demo"), value_type=bool),
                        "button_gpio": ParameterValue(cfg("button_gpio"), value_type=int),
                        "use_keyword_wake": use_keyword,
                        "kws_model_dir": cfg("kws_model_dir"),
                        "asr_model_dir": cfg("asr_model_dir"),
                        "tts_model_path": cfg("tts_model_path"),
                        "kws_keywords_file": cfg("kws_keywords_file"),
                        "kws_score_threshold": ParameterValue(cfg("kws_score_threshold"), value_type=float),
                        "kws_cooldown_ms": ParameterValue(cfg("kws_cooldown_ms"), value_type=int),
                    }
                ],
            )
        )

    if use_camera:
        nodes.append(
            Node(
                package="xiaoqi_vision",
                executable="camera_node",
                name="camera_node",
                output="screen",
                parameters=[
                    {
                        "backend": cfg("camera_backend") or "v4l2_mjpeg",
                        "device": cfg("camera_device") or "0",
                        "width": ParameterValue(cfg("camera_width"), value_type=int),
                        "height": ParameterValue(cfg("camera_height"), value_type=int),
                        "fps": ParameterValue(cfg("camera_fps"), value_type=float),
                        "enabled": False,
                        "publish_ros_image": False,
                        "mjpeg_http_port": ParameterValue(cfg("mjpeg_http_port"), value_type=int),
                    }
                ],
            )
        )

    if enable_bridge:
        nodes.append(
            Node(
                package="rosbridge_server",
                executable="rosbridge_websocket",
                name="rosbridge_websocket",
                output="screen",
                parameters=[{"port": ParameterValue(cfg("bridge_port"), value_type=int)}],
            )
        )
    return nodes


def generate_launch_description() -> LaunchDescription:
    return LaunchDescription(
        [
            DeclareLaunchArgument(
                "mem_profile",
                default_value="core",
                description="core|companion，旧名 1g|full 仍接受",
            ),
            DeclareLaunchArgument("backend", default_value="stub", description="舵机后端 stub|onboard"),
            DeclareLaunchArgument(
                "enable_bridge",
                default_value="auto",
                description="auto 跟随 mem_profile；或 true|false",
            ),
            DeclareLaunchArgument("use_agent", default_value="true", description="是否启动对话节点"),
            DeclareLaunchArgument(
                "use_camera",
                default_value="auto",
                description="auto 跟随 mem_profile；或 true|false",
            ),
            DeclareLaunchArgument("has_hands", default_value="false", description="是否有手臂舵机"),
            DeclareLaunchArgument(
                "adapter_mode",
                default_value="stub",
                description="stub|cloud|local_voice",
            ),
            DeclareLaunchArgument("auto_demo", default_value="false", description="启动后自动演示一轮"),
            DeclareLaunchArgument("bridge_port", default_value="9090", description="rosbridge 端口"),
            DeclareLaunchArgument("button_gpio", default_value="-1", description="唤醒按键 GPIO，-1 禁用"),
            DeclareLaunchArgument(
                "use_keyword_wake",
                default_value="auto",
                description="auto：local_voice 时打开；或 true|false",
            ),
            DeclareLaunchArgument(
                "kws_model_dir",
                default_value="/opt/xiaoqi/models/kws-wenetspeech-3.3M-mobile",
            ),
            DeclareLaunchArgument(
                "asr_model_dir",
                default_value="/opt/xiaoqi/models/zipformer-small-ctc-zh-int8",
            ),
            DeclareLaunchArgument(
                "tts_model_path",
                default_value="/opt/xiaoqi/models/piper/zh_CN-huayan-x_low.onnx",
            ),
            DeclareLaunchArgument("kws_keywords_file", default_value=""),
            DeclareLaunchArgument("kws_score_threshold", default_value="1.5"),
            DeclareLaunchArgument("kws_cooldown_ms", default_value="1500"),
            DeclareLaunchArgument(
                "camera_backend",
                default_value="v4l2_mjpeg",
                description="v4l2_mjpeg|stub",
            ),
            DeclareLaunchArgument("camera_device", default_value="0"),
            DeclareLaunchArgument("camera_width", default_value="320"),
            DeclareLaunchArgument("camera_height", default_value="240"),
            DeclareLaunchArgument("camera_fps", default_value="8.0"),
            DeclareLaunchArgument("mjpeg_http_port", default_value="8081", description="MJPEG HTTP 端口，0 关闭"),
            OpaqueFunction(function=_launch_setup),
        ]
    )
