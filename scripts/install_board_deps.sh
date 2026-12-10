#!/usr/bin/env bash
# 板端依赖。默认只装基线；--voice 装听说，--vision 只装 v4l-utils。
#   sudo ./scripts/install_board_deps.sh
#   sudo ./scripts/install_board_deps.sh --voice
#   sudo ./scripts/install_board_deps.sh --vision
#
# Ubuntu 22.04→Humble，24.04→Jazzy。自动加 ROS 源；国内镜像 403 / GitHub 被墙时自动换源重试。
# 可选：
#   XIAOQI_UBUNTU_MIRROR=mirrors.aliyun.com
#   XIAOQI_ROS_MIRROR=https://mirrors.aliyun.com/ros2/ubuntu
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
  echo "Please run with sudo." >&2
  exit 1
fi

if [[ ! -f /etc/os-release ]]; then
  echo "Cannot detect OS (/etc/os-release missing)." >&2
  exit 1
fi
# shellcheck source=/dev/null
. /etc/os-release
CODENAME="${UBUNTU_CODENAME:-${VERSION_CODENAME:-}}"

case "$CODENAME" in
  jammy) ROS_DISTRO="${ROS_DISTRO:-humble}" ;;
  noble) ROS_DISTRO="${ROS_DISTRO:-jazzy}" ;;
  *)
    if [[ -n "${ROS_DISTRO:-}" ]]; then
      echo "Unknown Ubuntu codename '$CODENAME'; using ROS_DISTRO=$ROS_DISTRO"
    else
      echo "Unsupported OS codename '$CODENAME' (ID=$ID)." >&2
      echo "Use Ubuntu 22.04 (Humble) or 24.04 (Jazzy), or export ROS_DISTRO=... first." >&2
      exit 1
    fi
    ;;
esac
export ROS_DISTRO

apt_sources_files() {
  local f
  [[ -f /etc/apt/sources.list ]] && printf '%s\n' /etc/apt/sources.list
  shopt -s nullglob
  for f in /etc/apt/sources.list.d/*.list; do
    printf '%s\n' "$f"
  done
  shopt -u nullglob
}

curl_ok() {
  curl -fsSIL --connect-timeout 5 --max-time 15 "$1" >/dev/null 2>&1
}

# 探测能打开 InRelease 的 Ubuntu 镜像主机
pick_ubuntu_mirror_host() {
  if [[ -n "${XIAOQI_UBUNTU_MIRROR:-}" ]]; then
    printf '%s\n' "${XIAOQI_UBUNTU_MIRROR}"
    return
  fi
  local host path
  # 优先国内常见源；避免 tuna（你这台机对 tuna/cn.archive 都 403 到同一 IP）
  for host in mirrors.aliyun.com mirrors.cloud.tencent.com mirrors.huaweicloud.com mirrors.ustc.edu.cn archive.ubuntu.com; do
    path="https://${host}/ubuntu/dists/${CODENAME}/InRelease"
    echo "Probing Ubuntu mirror: $path" >&2
    if curl_ok "$path"; then
      printf '%s\n' "$host"
      return
    fi
  done
  echo "No reachable Ubuntu mirror found." >&2
  return 1
}

rewrite_ubuntu_sources_to() {
  local host="$1"
  local f
  echo "Rewriting Ubuntu apt sources → https://${host}/ubuntu ..."
  while IFS= read -r f; do
    [[ -f "$f" ]] || continue
    # 统一把各类 Ubuntu 源改到选定镜像（含被 DNS 指到清华的 cn.archive）
    sed -i -E \
      -e "s#https?://([^/]+)/ubuntu-ports#https://${host}/ubuntu-ports#g" \
      -e "s#https?://([^/]+)/ubuntu#https://${host}/ubuntu#g" \
      "$f"
    # security.ubuntu.com 也并到同一镜像的 -security 口袋，减少混源
    sed -i -E \
      -e "s#https?://security\.ubuntu\.com/ubuntu#https://${host}/ubuntu#g" \
      "$f"
  done < <(apt_sources_files)
}

fix_ubuntu_mirrors() {
  local host
  host="$(pick_ubuntu_mirror_host)" || exit 1
  rewrite_ubuntu_sources_to "$host"
  apt-get update
}

pick_ros_mirror() {
  if [[ -n "${XIAOQI_ROS_MIRROR:-}" ]]; then
    printf '%s\n' "${XIAOQI_ROS_MIRROR}"
    return
  fi
  local base
  for base in \
    https://mirrors.aliyun.com/ros2/ubuntu \
    https://mirrors.tuna.tsinghua.edu.cn/ros2/ubuntu \
    https://mirrors.ustc.edu.cn/ros2/ubuntu \
    http://packages.ros.org/ros2/ubuntu
  do
    echo "Probing ROS mirror: ${base}/dists/${CODENAME}/InRelease" >&2
    if curl_ok "${base}/dists/${CODENAME}/InRelease"; then
      printf '%s\n' "$base"
      return
    fi
  done
  echo "No reachable ROS 2 apt mirror found." >&2
  return 1
}

download_ros_key() {
  local dest=/usr/share/keyrings/ros-archive-keyring.gpg
  install -d /usr/share/keyrings
  if [[ -f "$dest" ]]; then
    return 0
  fi
  local url
  echo "Downloading ROS apt key..."
  for url in \
    https://mirrors.aliyun.com/rosdistro/ros.key \
    https://mirrors.tuna.tsinghua.edu.cn/rosdistro/ros.key \
    https://mirrors.ustc.edu.cn/rosdistro/ros.key \
    https://raw.githubusercontent.com/ros/rosdistro/master/ros.key
  do
    echo "  try $url"
    if curl -fsSL --connect-timeout 8 --max-time 30 "$url" -o "$dest"; then
      return 0
    fi
  done
  echo "Failed to download ROS apt key from all mirrors." >&2
  exit 1
}

apt_install() {
  if apt-get install -y "$@"; then
    return 0
  fi
  echo "apt install failed; re-probing Ubuntu mirrors and retrying..." >&2
  fix_ubuntu_mirrors
  apt-get install -y "$@"
}

ensure_ros_apt() {
  export DEBIAN_FRONTEND=noninteractive
  apt_install curl ca-certificates gnupg lsb-release software-properties-common
  if command -v add-apt-repository >/dev/null 2>&1; then
    add-apt-repository -y universe || true
  fi
  download_ros_key
  local list=/etc/apt/sources.list.d/ros2.list
  local base
  base="$(pick_ros_mirror)" || exit 1
  local line="deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] ${base} ${CODENAME} main"
  echo "Configuring ROS 2 apt source: ${base} ($CODENAME / $ROS_DISTRO)"
  printf '%s\n' "$line" > "$list"
  apt-get update
  if ! apt-cache show "ros-${ROS_DISTRO}-ros-base" >/dev/null 2>&1; then
    echo "Cannot find ros-${ROS_DISTRO}-ros-base after configuring ROS apt (${base})." >&2
    exit 1
  fi
}

export DEBIAN_FRONTEND=noninteractive
# 先装 curl（若系统源已坏，尽量用已有 curl；没有则提示先修源）
if ! command -v curl >/dev/null 2>&1; then
  apt-get update || true
  apt-get install -y curl ca-certificates || {
    echo "curl missing and apt broken. Manually set a working mirror, e.g.:" >&2
    echo "  sudo sed -i 's|http://mirrors.tuna.tsinghua.edu.cn/ubuntu|https://mirrors.aliyun.com/ubuntu|g' /etc/apt/sources.list" >&2
    echo "  sudo sed -i 's|http://cn.archive.ubuntu.com/ubuntu|https://mirrors.aliyun.com/ubuntu|g' /etc/apt/sources.list" >&2
    echo "  sudo apt-get update && sudo apt-get install -y curl" >&2
    exit 1
  }
fi

fix_ubuntu_mirrors
apt_install python3-pip python3-venv curl ca-certificates

ensure_ros_apt

apt_install \
  build-essential \
  python3-colcon-common-extensions \
  "ros-${ROS_DISTRO}-ros-base" \
  "ros-${ROS_DISTRO}-rosbridge-suite" \
  "ros-${ROS_DISTRO}-std-srvs" \
  "ros-${ROS_DISTRO}-launch-ros"

if ! python3 -m pip --version >/dev/null 2>&1; then
  apt_install python3-pip
fi
python3 -m pip install -r "$ROOT/requirements.txt"

if [[ "$VOICE" -eq 1 ]]; then
  apt_install portaudio19-dev libasound2-dev || true
  python3 -m pip install -r "$ROOT/requirements-voice.txt"
fi

if [[ "$VISION" -eq 1 ]]; then
  apt_install v4l-utils || true
  echo "Vision extras: v4l-utils only. Preview uses V4L2 MJPEG, not OpenCV."
fi

echo "Board deps install OK (ROS_DISTRO=$ROS_DISTRO)."
echo "Enable onboard PWM (legs/feet on Pin7/32/36/33, keeps I2S free):"
echo "  sudo orangepi-config  # System → Hardware → pwm0 pwm1 pwm2 pwm3 → reboot"
echo "Local voice models (optional):"
echo "  sudo ./scripts/install_local_voice_models.sh"
echo "Build workspace next:"
echo "  cd $ROOT/robot && source /opt/ros/${ROS_DISTRO}/setup.bash && colcon build --symlink-install"
echo "  ros2 launch xiaoqi_bringup xiaoqi.launch.py mem_profile:=core adapter_mode:=local_voice backend:=onboard"
