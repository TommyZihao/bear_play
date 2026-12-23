#!/bin/zsh
set -eu
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$(dirname "$0")"
export REAL="$PWD"
export APP="$PWD/../毛眉齐表情剧场"
cd src
exec /opt/homebrew/bin/python3 -Bu run.py
