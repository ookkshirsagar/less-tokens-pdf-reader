#!/usr/bin/env python3
"""Run this eval suite with plain `claude -p`, no early-access features needed.

The cases use the `claude plugin eval` layout (prompt.md + graders/*.md + optional
case.yaml with a scaffold script), so the same files work with
`claude plugin eval .` once that command is available to you.

This runner supports the grader types the suite uses: tool_used, file_exists, regex.

Usage:
  python3 evals/run_local.py [--runs N] [--case NAME] [--model MODEL] [--budget USD]

Each run starts Claude Code in a fresh temporary folder with this plugin loaded via
--plugin-dir, and with Bash, Read, Write, Edit, Glob, Grep and Skill allowed there.
Runs cost tokens on your Claude account. Set LIT_BIN if LiteParse is not on PATH.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EVALS = Path(__file__).resolve().parent
PLUGIN = EVALS.parent
TOOLS = "Bash Read Write Edit Glob Grep Skill"


def frontmatter(path: Path) -> tuple[dict, str]:
    """Parse the small YAML subset used here: key: value, [a, b] lists, quoted strings."""
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text.strip()
    meta = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        key, val = (s.strip() for s in line.split(":", 1))
        if val.startswith("[") and val.endswith("]"):
            meta[key] = [v.strip() for v in val[1:-1].split(",") if v.strip()]
        elif len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            meta[key] = val[1:-1]
        elif val.isdigit():
            meta[key] = int(val)
        else:
            meta[key] = val
    return meta, m.group(2).strip()


def run_agent(prompt: str, workspace: Path, args, timeout: int) -> tuple[list[dict], str, str | None]:
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose",
           "--plugin-dir", str(PLUGIN), "--allowedTools", TOOLS,
           "--max-budget-usd", str(args.budget)]
    if args.model:
        cmd += ["--model", args.model]
    try:
        out = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, encoding="utf-8",
                             stdin=subprocess.DEVNULL, timeout=timeout).stdout
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
    tools, final, error = [], "", None
    for line in out.splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "assistant":
            for block in ev.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    tools.append({"name": block.get("name"), "input": block.get("input", {})})
                elif block.get("type") == "text":
                    final = block.get("text", "")
        elif ev.get("type") == "result":
            final = ev.get("result") or final
            if ev.get("is_error") or ev.get("subtype", "success") != "success":
                error = f"agent ended with {ev.get('subtype')}"
    if re.search(r"Failed to authenticate|OAuth session expired|Invalid API key|Please run /login", final):
        error = "Claude Code is not logged in. Run `claude` once in a terminal and use /login, then retry."
    elif not out.strip():
        error = "no output from `claude -p`"
    return tools, final, error


def grade(grader: dict, tools: list[dict], final: str, created: list[str]) -> bool:
    kind = grader.get("type")
    if kind == "tool_used":
        pat = re.compile(grader.get("input_match", ""))
        n = sum(1 for t in tools if t["name"] == grader["tool"] and pat.search(json.dumps(t["input"])))
        return n >= int(grader.get("min", 1)) and ("max" not in grader or n <= int(grader["max"]))
    if kind == "file_exists":
        pat = grader["path"]
        alts = [pat] + ([pat[3:]] if pat.startswith("**/") else [])
        return any(fnmatch.fnmatch(f, p) for f in created for p in alts)
    if kind == "regex":
        flags = re.I if "i" in str(grader.get("flags", "")) else 0
        found = bool(re.search(grader["pattern"], final, flags))
        return found if grader.get("match", "contains") == "contains" else not found
    raise ValueError(f"unsupported grader type: {kind}")


def files_in(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the skill evals locally with claude -p.")
    ap.add_argument("--runs", type=int, default=1, help="runs per case (default 1)")
    ap.add_argument("--case", help="only run cases whose name matches this glob")
    ap.add_argument("--model", help="model for the agent runs")
    ap.add_argument("--budget", type=float, default=0.50, help="max USD per run (default 0.50)")
    args = ap.parse_args()

    if not shutil.which("claude"):
        sys.exit("Claude Code (`claude`) is not on PATH")

    cases = sorted(p.parent for p in EVALS.glob("*/prompt.md"))
    if args.case:
        cases = [c for c in cases if fnmatch.fnmatch(c.name, args.case)]
    total_pass = total = 0
    for case in cases:
        meta, prompt = frontmatter(case / "prompt.md")
        graders = {g.stem: frontmatter(g)[0] for g in sorted((case / "graders").glob("*.md"))}
        passed_runs = 0
        for i in range(args.runs):
            ws = Path(tempfile.mkdtemp(prefix=f"eval-{case.name}-"))
            try:
                if (case / "scaffold.sh").exists():
                    subprocess.run(["bash", str(case / "scaffold.sh")], cwd=ws, check=True)
                before = files_in(ws)
                tools, final, error = run_agent(prompt, ws, args, int(meta.get("timeout_seconds", 300)))
                if error:
                    sys.exit(f"ERROR {case.name}: {error}")
                created = sorted(files_in(ws) - before)
                results = {name: grade(g, tools, final, created) for name, g in graders.items()}
            finally:
                shutil.rmtree(ws, ignore_errors=True)
            ok = all(results.values())
            passed_runs += ok
            marks = ", ".join(f"{k} {'✓' if v else '✗'}" for k, v in results.items())
            used = sorted({t["input"].get("skill", "?") for t in tools if t["name"] == "Skill"})
            print(f"{'PASS' if ok else 'FAIL'}  {case.name} run {i + 1}: {marks}"
                  f"  [skills used: {', '.join(used) or 'none'}]")
        total_pass += passed_runs
        total += args.runs
    print(f"\n{total_pass}/{total} runs passed")
    return 0 if total_pass == total else 1


if __name__ == "__main__":
    sys.exit(main())
