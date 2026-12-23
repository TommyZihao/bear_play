#!/usr/bin/env bash
# 机器人主控的 PlayTts，单次调用，不写入问候列表。
set -eo pipefail
cd "$(dirname "$0")"
if [[ -z "$1" ]]; then
  printf '请输入一句台词\n'
  read -r line
else
  line="$1"
fi
source /opt/ros/humble/setup.bash
source "$HOME/doc/4-robot/q1-sdk-v1.1.8.0/install/setup.bash"
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOCALHOST_ONLY=0
printf '%s\n' "$line" | python3 -Bu speak.py
