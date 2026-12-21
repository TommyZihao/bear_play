"""Let the existing arm-look script finish its current frame before yielding."""
from pathlib import Path
import os,sys,shutil,subprocess
p=Path(sys.argv[1])
old=p.read_text()
if 'wake_is_speaking' in old:sys.exit(0)
if old.count('move() {')!=1 or 'trap release_head EXIT' not in old or 'move "$POSE_MS" H:90 P:90 G:100 F:100 S:100 W:100 E:110 X:70 M:135' not in old:
 raise SystemExit('Unsupported arm look version')
s=old.replace('move() {','''wake_is_speaking() {
    [[ $DRY == 0 && $TRANSPORT == http ]] || return 1
    curl --noproxy '*' -fsS -m 0.12 http://127.0.0.1:8083/status 2>/dev/null |
        grep -Eq '"speaking"[[:space:]]*:[[:space:]]*true'
}
# Never interrupt a frame already sent. On a reply, go straight to the
# script's existing final pose and release its reservation through EXIT.
move() {
    if wake_is_speaking; then
        if ((HOLD_APPLIED)); then
            send_look_frame "$POSE_MS" H:90 P:90 G:100 F:100 S:100 W:100 E:110 X:70 M:135
        fi
        exit 0
    fi
    send_look_frame "$@"
}

send_look_frame() {''')
tmp=p.with_suffix('.wake.tmp')
tmp.write_text(s)
shutil.copymode(p,tmp)
subprocess.run(['bash','-n',str(tmp)],check=True)
backup=p.with_suffix('.sh.before-wake-v2')
if not backup.exists():shutil.copy2(p,backup)
os.replace(tmp,p)
