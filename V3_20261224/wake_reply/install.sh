#!/bin/bash
# Run on X5 as sunrise, after building the receive-only overlay.
set -eo pipefail
src="$HOME/mmq_reply_ws"
dest="$HOME/doc/4-robot/custom/mouth_talk"
cd "$dest"
test -s "$src/install/setup.bash"
test -f mouth_talk.py
test -s "$src/test_wake.py"
PYTHONPATH="$dest" python3 -B "$src/test_wake.py"
if ! test -f start.sh.before-wake-v2; then
 cp -p start.sh start.sh.before-wake-v2
fi
for file in reply_source.py wake_reply.py speech.py;do
 install -m 644 "$src/$file" ".$file.new"
 mv ".$file.new" "$file"
done
sed -e 's@/tts_msgs_ws/install/setup.bash@/mmq_reply_ws/install/setup.bash@g' -e 's@HERE/mouth_talk.py@HERE/wake_reply.py@g' start.sh.before-wake-v2 > .start.sh.new
grep -q 'HERE/wake_reply.py' .start.sh.new
grep -q 'mmq_reply_ws/install' .start.sh.new
bash -n .start.sh.new
# --help must exit before creating threads or opening servo links.
bash .start.sh.new --help >/dev/null
mv .start.sh.new start.sh
python3 "$src/coordinate.py" "$HOME/doc/4-robot/custom/arm_look/curious_look.sh"
echo 'wake v2 staged for next start'
