#!/bin/zsh
cd "${0:A:h}" || exit 1
export PATH=/opt/homebrew/bin:/usr/local/bin:$PATH
if curl -fsS --max-time 1 http://127.0.0.1:61312/health 2>/dev/null | grep -q gallery; then
 open http://127.0.0.1:61312/
 exit
fi
if [[ ! -x src/.copygif || src/copy.swift -nt src/.copygif ]]; then
 swiftc src/copy.swift -o src/.copygif
fi
if [[ -z "$SSHPASS" ]] && command -v sshpass >/dev/null; then
 read -rs 'SSHPASS?实机复现可输入板端 SSH 密码。只看图或用密钥直接回车   '
 echo
 export SSHPASS
fi
exec python3 src/replay.py
