#!/bin/zsh
set -eu
url='http://127.0.0.1:18776/'
ready() {
  curl --noproxy '*' -fsS --max-time 2 "${url}status" 2>/dev/null | grep -q '"castState"'
}
if ready; then
  open "$url"
  exit 0
fi
echo '毛眉齐 · 表情剧场 18776'
echo '按提示登录小熊。剧场打开后请保留此窗口，演出结束后按 Ctrl+C 退出。'
(
  for i in {1..100}; do
    if ready; then open "$url"; exit 0; fi
    sleep 0.6
  done
  echo '还没有收到 18776 剧场状态，请检查 SSH 输出。'
) &
watcher=$!
trap 'kill "$watcher" 2>/dev/null || true' EXIT
ssh -T -o ExitOnForwardFailure=yes -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -o ConnectTimeout=6 -L 127.0.0.1:18776:127.0.0.1:18776 sunrise@192.168.8.61 'bash -s' <<'REMOTE'
if curl -fsS --max-time 2 http://127.0.0.1:18776/status 2>/dev/null | grep -q '"castState"'; then
  echo '已接入板端正在运行的毛眉齐剧场。'
  while curl -fsS --max-time 3 http://127.0.0.1:18776/status >/dev/null; do sleep 10; done
  exit 0
fi
cd ~/doc/3-motor/bear_theatre && source /opt/ros/humble/setup.bash && source "$HOME/doc/4-robot/q1-sdk-v1.1.8.0/install/setup.bash" && export RMW_IMPLEMENTATION=rmw_fastrtps_cpp ROS_LOCALHOST_ONLY=0 && exec python3 -Bu - serve <<'PY'
from pathlib import Path
__file__=str(Path('stage.py').resolve())
s=Path(__file__).read_text().replace('0.0.0.0','127.0.0.1')
exec(compile(s,__file__,'exec'))
PY
REMOTE
