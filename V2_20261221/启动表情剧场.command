#!/bin/zsh
set -e
cd "$(dirname "$0")"
localurl='http://127.0.0.1:8776/'
echo "毛眉齐 · 表情剧场  $localurl"
if curl --max-time 3 --noproxy '*' -fsS "${localurl}status" 2>/dev/null |grep -q '"asrReady"';then
  open "$localurl"
  exit 0
fi
if [[ ! -x .venv/bin/python ]];then
  uv venv --python 3.12 .venv
fi
echo '回车连接实机。输入 0 仅在本机排练。'
read -r mode
if [[ "$mode" == "0" ]];then
  (sleep 1; open "$localurl") &
  exec .venv/bin/python -Bu console.py --preview
fi
echo '按提示登录 RDK X5。请保持终端打开，按 Ctrl+C 退出。'
.venv/bin/python -Bu console.py &
webpid=$!
trap 'kill -TERM "$webpid" 2>/dev/null || true' EXIT
sleep 1
open "$localurl"
ssh -tt -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=3 -L 127.0.0.1:18776:127.0.0.1:18776 sunrise@192.168.8.61 'cd ~/doc/3-motor/bear_theatre && exec bash theatre.sh serve'
