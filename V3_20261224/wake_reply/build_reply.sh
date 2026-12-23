#!/bin/bash
# Standalone, receive-only raw subscriptions. Do not source in the motor process.
set -eo pipefail
source /opt/ros/humble/setup.bash
cd "$HOME"
mkdir -p mmq_reply_ws/src/aimdk_msgs/msg
cd mmq_reply_ws
cp ~/tts_msgs_ws/src/aimdk_msgs/package.xml src/aimdk_msgs/
cp ~/tts_msgs_ws/src/aimdk_msgs/msg/TtsStatus.msg src/aimdk_msgs/msg/
# This is only the ROS type name for raw=True, never a typed decoder.
printf 'uint8[65536] blob\n' > src/aimdk_msgs/msg/TtsResult.msg
sed 's@"msg/TtsStatus.msg"@"msg/TtsStatus.msg" "msg/TtsResult.msg"@' ~/tts_msgs_ws/src/aimdk_msgs/CMakeLists.txt >src/aimdk_msgs/CMakeLists.txt
MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 colcon build --packages-select aimdk_msgs --executor sequential
