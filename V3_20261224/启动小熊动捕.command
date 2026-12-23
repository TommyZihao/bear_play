#!/bin/zsh
set -e
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")/mimic"
url='http://127.0.0.1:61311/'
if curl --noproxy '*' -fsS --max-time 2 "${url}health" 2>/dev/null | grep -q 'mmq-mirror-1'; then
 open "$url"
 exit 0
fi
if [[ ! -x .venv/bin/python ]]; then
 uv venv --python 3.12 .venv
 uv pip install --python .venv/bin/python -r requirements.txt
fi
.venv/bin/python fetch_models.py
echo '毛眉齐 · 镜像排练室。保持本窗口打开，按 Ctrl+C 退出。'
if [[ -z "$SSHPASS" ]]; then
 read -rs 'SSHPASS?板端 SSH 密码（仅本次使用，回车可先预览）> '
 echo
 export SSHPASS
fi
exec .venv/bin/python -Bu app.py --fixed
