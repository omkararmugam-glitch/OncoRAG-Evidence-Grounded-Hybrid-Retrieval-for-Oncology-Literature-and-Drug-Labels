"""Task 39 Part 6: run the full suites once and record the result lines in
evaluation/results/final_test_run.json (read by scripts/final_report.py)."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def line(cmd, cwd=ROOT, shell=False):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=1500, shell=shell, encoding="utf-8", errors="replace")
    out = re.sub(chr(27) + r"\[[0-9;]*m", "", (r.stdout or "") + (r.stderr or ""))
    hit = [l for l in out.splitlines() if re.search(r"\d+ passed|\d+ failed|Tests\s+\d+", l)]
    return (re.sub(r"=+", "", hit[-1]).strip() if hit else "no result"), r.returncode

py, c1 = line([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"])
con, c2 = line([sys.executable, "-m", "pytest", "tests/console", "-q", "--no-header", "-p", "no:cacheprovider"])
web, c3 = line("npm test --silent", cwd=ROOT / "web", shell=True)
res = {"pytest": py, "console": con, "web": web, "exit_codes": {"pytest": c1, "console": c2, "web": c3}}
(ROOT / "evaluation/results/final_test_run.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res, indent=1))
sys.exit(1 if any((c1, c2, c3)) else 0)
