#!/usr/bin/env bash
# 板端依赖。默认只装 1GB 基线；--voice 装听说，--vision 只装 v4l-utils。
#   sudo ./scripts/install_board_deps.sh
#   sudo ./scripts/install_board_deps.sh --voice
#   sudo ./scripts/install_board_deps.sh --vision
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VOICE=0
VISION=0
for arg in "$@"; do
  case "$arg" in
    --voice) VOICE=1 ;;
    --vision) VISION=1 ;;
    -h|--help)
      echo "usage: sudo $0 [--voice] [--vision]"
      exit 0
      ;;
    *) echo "unknown arg: $arg" >&2; exit 2 ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run with sudo for apt packages, or edit this script."
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y \
  python3-pip python3-venv \
  ros-${ROS_DISTRO:-humble}-ros-base \
  ros-${ROS_DISTRO:-humble}-rosbridge-suite \
  ros-${ROS_DISTRO:-humble}-std-srvs \
  ros-${ROS_DISTRO:-humble}-launch-ros || true

python3 -m pip install -r "$ROOT/requirements.txt"

if [[ "$VOICE" -eq 1 ]]; then
  apt-get install -y portaudio19-dev libasound2-dev || true
  python3 -m pip install -r "$ROOT/requirements-voice.txt"
fi

if [[ "$VISION" -eq 1 ]]; then
  apt-get install -y v4l-utils || true
  echo "Vision extras: v4l-utils only. Preview uses V4L2 MJPEG, not OpenCV."
fi

echo "Board deps install attempted."
echo "Enable onboard PWM (legs/feet on Pin7/32/36/33, keeps I2S free):"
echo "  sudo orangepi-config  # System → Hardware → pwm0 pwm1 pwm2 pwm3 → reboot"
echo "Local voice models (optional):"
echo "  sudo ./scripts/install_local_voice_models.sh"
echo "Build workspace next:"
echo "  cd $ROOT/robot && source /opt/ros/\${ROS_DISTRO:-humble}/setup.bash && colcon build --symlink-install"
echo "  ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=core adapter_mode:=local_voice backend:=onboard"
