#!/bin/bash
set -e
cd "$(dirname "$0")"
source /opt/ros/humble/setup.bash
source "$HOME/doc/4-robot/q1-sdk-v1.1.8.0/install/setup.bash"
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOCALHOST_ONLY=0
exec python3 -Bu stage.py "$@"
