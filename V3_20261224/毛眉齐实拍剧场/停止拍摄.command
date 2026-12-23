#!/bin/zsh
cd "$(dirname "$0")" || exit 1
touch STOP
echo '已请求停止本批拍摄。若机器人仍在动作，请现场立即停机。'
