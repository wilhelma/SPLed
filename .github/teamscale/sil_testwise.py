"""Testwise coverage of the SIL tests (test/sil) for Teamscale.

Runs every SIL scenario (pytest, test/sil/scenarios/sil_*.py) ON ITS OWN against the variant's SIL
library, wiping all .gcda files before each scenario, and records which product lines it executed.
Writes Teamscale's TESTWISE_COVERAGE JSON (one report per variant, partition "SIL Tests <Variant>").

The SIL library must be built with coverage: configure the variant's test build with
CFLAGS/CXXFLAGS/LDFLAGS=--coverage, then build the target spled_sil.

Test uniform paths: <Variant>/sil/<module>/<test function>, e.g.
    Sleep/sil/sil_spled/test_power_button_toggles_light
sourcePath is the scenario file, so Teamscale can link the execution to the test in the code.

Usage (from the repo root):
    python .github/teamscale/sil_testwise.py --variant Sleep --build-dir build/Sleep/test/Debug \
        --output build/teamscale/testwise-sil-Sleep.json

Exit code 1 if any scenario failed (the report is written anyway).
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from testwise import covered_lines, ranges, wipe_gcda  # noqa: E402

SCENARIOS = "test/sil/scenarios"
# -o addopts= drops the project's '-vv --capture=tee-sys' so --collect-only prints plain node ids.
PYTEST = [sys.executable, "-m", "pytest", "-o", "python_files=sil_*.py", "-o", "addopts=", "-p", "no:cacheprovider"]


def scenarios(env: dict) -> list[str]:
    out = subprocess.run([*PYTEST, SCENARIOS, "--collect-only", "-q"], env=env, check=True,
                         capture_output=True, text=True).stdout
    return [line.strip() for line in out.splitlines() if "::" in line]


def run_one(node: str, env: dict) -> tuple[str, float, str]:
    with tempfile.TemporaryDirectory() as tmp:
        junit = Path(tmp) / "junit.xml"
        start = time.monotonic()
        proc = subprocess.run([*PYTEST, node, f"--junitxml={junit}"], env=env, capture_output=True, text=True)
        duration = time.monotonic() - start
        result, message = ("PASSED" if proc.returncode == 0 else "ERROR"), ""
        if junit.exists():
            case = ET.parse(junit).getroot().find(".//testcase")
            if case is not None:
                duration = float(case.get("time") or duration)
                bad = case.find("failure") if case.find("failure") is not None else case.find("error")
                if bad is not None:
                    result = "FAILURE" if bad.tag == "failure" else "ERROR"
                    message = (bad.get("message") or "") + "\n" + (bad.text or "")
                elif case.find("skipped") is not None:
                    result = "SKIPPED"
                else:
                    result = "PASSED"
        if result == "ERROR" and not message:
            message = proc.stdout[-2000:] + proc.stderr[-2000:]
    return result, duration, message.strip()[-4000:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--build-dir", required=True, type=Path)
    ap.add_argument("--repo", default=Path("."), type=Path)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    repo, build = args.repo.resolve(), args.build_dir.resolve()
    library = next(build.glob("test/sil/*spled_sil.*"), None)
    if library is None:
        sys.exit(f"no SIL library in {build}/test/sil (build the target spled_sil)")
    env = {**os.environ, "SPLED_SIL_LIBRARY": str(library),
           "SPLED_SIL_AUTOCONF_JSON": str(build / "kconfig" / "autoconf.json")}

    tests, failed = [], 0
    for node in scenarios(env):
        path, _, function = node.partition("::")
        wipe_gcda(build)
        result, duration, message = run_one(node, env)
        failed += result in ("FAILURE", "ERROR")
        by_dir: dict[str, list[dict]] = {}
        for file, hit in covered_lines(build, repo).items():
            directory, _, name = file.rpartition("/")
            by_dir.setdefault(directory, []).append({"fileName": name, "coveredLines": ranges(hit)})
        tests.append({
            "uniformPath": f"{args.variant}/sil/{Path(path).stem}/{function}",
            "sourcePath": path,
            "content": None,
            "duration": round(duration, 4),
            "result": result,
            "message": message or None,
            "paths": [{"path": d, "files": fs} for d, fs in sorted(by_dir.items())],
        })
        print(f"{result:8} {duration:7.3f}s {len(by_dir):3} dirs  {tests[-1]['uniformPath']}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    json.dump({"partial": False, "tests": tests}, open(args.output, "w"), indent=1)
    print(f"{len(tests)} SIL tests, {failed} failed -> {args.output}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
