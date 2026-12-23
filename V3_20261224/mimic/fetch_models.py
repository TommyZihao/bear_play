"""Install the exact MediaPipe task files used in rehearsal. Python 3.12."""
import hashlib
from pathlib import Path
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent / "models"
TASKS = {
    "gesture": "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482",
    "face": "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    "hand": "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1",
}

def install(directory=ROOT):
    directory.mkdir(exist_ok=True)
    for part, expected in TASKS.items():
        target = directory / (part + ".task")
        if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
            continue
        model = "gesture_recognizer" if part == "gesture" else part + "_landmarker"
        url = f"https://storage.googleapis.com/mediapipe-models/{model}/{model}/float16/1/{model}.task"
        print("下载并校验", model, flush=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            temp = Path(tmp) / target.name
            with urlopen(url, timeout=45) as response:
                data = response.read(16 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"{model} 校验失败，保留原文件")
            temp.write_bytes(data)
            temp.replace(target)

if __name__ == "__main__":
    install()
