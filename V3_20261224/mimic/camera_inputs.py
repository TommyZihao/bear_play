"""AVFoundation video inputs. Device indices can change after USB hot-plug."""
from collections import Counter
from hashlib import sha256
import re
import subprocess

DEFAULT = 'facetime'

def parse_inputs(log):
    cameras = []
    video = False
    for line in log.splitlines():
        if 'AVFoundation video devices:' in line:
            video = True
        if 'AVFoundation audio devices:' in line:
            break
        match = re.search(r'\[(\d+)\]\s+(.+)$', line) if video else None
        if not match:
            continue
        name = match[2].strip()
        if name and not re.match(r'Capture screen\b',name,re.I):
            cameras.append((int(match[1]),name))
    counts = Counter(name for _,name in cameras)
    seen = Counter()
    result = {}
    for index,name in cameras:
        seen[name] += 1
        label = name if counts[name]==1 else f'{name} ({seen[name]})'
        key = sha256(label.encode()).hexdigest()[:24]
        if 'facetime' in name.lower() and DEFAULT not in result:
            key = DEFAULT
        result[key] = (index,label)
    return result

def inputs():
    # Device listing terminates without a video stream, so ffmpeg returns nonzero.
    result = subprocess.run(['ffmpeg','-hide_banner','-list_devices','true','-f','avfoundation','-i',''],
                            stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=6)
    return parse_inputs(result.stderr)

def resolve(key):
    camera = inputs().get(key)
    if camera is None:
        raise RuntimeError('未找到所选相机，请刷新列表并选择可用相机')
    return camera
