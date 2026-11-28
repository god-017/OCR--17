import os
import shutil
import subprocess

candidates = [
    shutil.which("iscc"),
    shutil.which("iscc.exe"),
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    os.path.expanduser(r"~\AppData\Local\Programs\Inno Setup 6\ISCC.exe")
]

iscc_path = None
for c in candidates:
    if c and os.path.exists(c):
        iscc_path = c
        break

print("Detected ISCC path:", iscc_path)
if iscc_path:
    res = subprocess.run([iscc_path, "/?"], capture_output=True, text=True)
    print("ISCC Output:\n", res.stdout[:200])
