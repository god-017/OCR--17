"""
Verify OpenNotebookAI.exe responds with HTTP 200 on API endpoints.
"""
import subprocess
import time
import urllib.request
import json
from pathlib import Path

exe_path = Path(r"D:\ocrllm\dist\OpenNotebookAI\OpenNotebookAI.exe")

proc = subprocess.Popen([str(exe_path), "--no-browser"])
time.sleep(3.5)

success = False
try:
    req = urllib.request.Request("http://127.0.0.1:8765/api/models", headers={"User-Agent": "Test"})
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        print("HTTP Status:", resp.status)
        data = json.loads(resp.read().decode("utf-8"))
        print("Backend response current model:", data.get("current_model"))
        success = (resp.status == 200)
except Exception as e:
    print("Error querying backend:", e)

# Terminate
try:
    proc.terminate()
    proc.wait(timeout=5)
except Exception:
    proc.kill()

print("Verification Result:", "SUCCESS" if success else "FAILED")
if not success:
    exit(1)
