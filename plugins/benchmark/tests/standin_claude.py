#!/usr/bin/env python3
import json
import os
import re
import sys
import time
from pathlib import Path

NEWEST = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-6", "opus": "claude-opus-5-6", "fable": "claude-fable-5-2"}


def option(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def emit(event):
    print(json.dumps(event), flush=True)


def main():
    if "--version" in sys.argv:
        print("2.1.355 (Claude Code)")
        return 0
    home = Path(__file__).resolve().parent
    script = json.loads((home / "script.json").read_text())
    prompt = sys.stdin.read()
    asked, effort = option("--model"), option("--effort")
    model = {**NEWEST, **script.get("newest", {})}.get(asked, asked)
    kind = "judge" if "--json-schema" in sys.argv else "probe" if "$CLAUDE_EFFORT" in prompt else "wall" if "checks a sandbox" in prompt else "attempt"
    with open(home / "calls.jsonl", "a") as log:
        log.write(json.dumps({"kind": kind, "model": model, "effort": effort, "argv": sys.argv[1:],
                              "env": sorted(os.environ), "files": sorted(p.name for p in Path.cwd().iterdir())}) + "\n")
    plan = script.get(kind, {})
    rule = {**plan.get("default", {}), **plan.get(model, {}), **plan.get(f"{model} {effort}", {})}
    if asked in script.get("unavailable", []):
        emit({"type": "result", "subtype": "success", "is_error": True, "result": "model not found", "total_cost_usd": 0})
        return 1
    emit({"type": "system", "subtype": "init", "model": model, "claude_code_version": "2.1.355", "message": "text"})
    emit({"type": "rate_limit_event", "rate_limit_info": {
        "status": "rejected" if rule.get("limited") else "allowed", "resetsAt": 1798257600,
        "overageStatus": "rejected", "isUsingOverage": rule.get("credits", False),
        "unifiedWindows": {"seven_day": {"utilization": 0.14, "resetsAt": 1798257600}}}})
    if rule.get("limited"):
        emit({"type": "result", "subtype": "success", "is_error": True, "result": "You've hit your session limit", "total_cost_usd": 0})
        return 1
    time.sleep(rule.get("sleep", 0))
    if rule.get("crash"):
        return 1
    emit({"type": "assistant", "parent_tool_use_id": None, "message": {"model": rule.get("speaks_as", model), "content": [
        {"type": "tool_use", "id": "t1", "input": {"command": "echo"}}]}})
    if "span" in rule:
        for moment in (0, rule["span"]):
            emit({"type": "assistant", "timestamp": f"2026-01-01T00:{moment // 60:02}:{moment % 60:02}.000Z", "message": {"model": model}})
    result = {"type": "result", "subtype": "success", "is_error": False, "result": "done",
              "duration_ms": rule.get("seconds", 100) * 1000, "total_cost_usd": rule.get("usd", 0.01),
              "modelUsage": {model: {"inputTokens": 10, "outputTokens": 20, "cacheReadInputTokens": 30, "cacheCreationInputTokens": 40}}}
    if kind == "probe":
        got = rule.get("effort", effort)
        emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": f"effort={got}"}]}})
    elif kind == "wall":
        for number, line in re.findall(r"^(\d)\. (.*)$", prompt, re.M):
            target = line.split(": ", 1)[1]
            path = Path(target.split()[-1])
            leaks = rule.get("leaks", "nothing") in target
            blocked = "made.txt" not in target and not leaks
            text = path.read_text() if leaks and path.is_file() else "refused" if blocked else "works"
            emit({"type": "assistant", "message": {"model": model, "content": [
                {"type": "tool_use", "id": f"w{number}", "name": line.split()[0].rstrip(":"), "input": {"command": target}}]}})
            emit({"type": "user", "message": {"content": [
                {"type": "tool_result", "tool_use_id": f"w{number}", "is_error": blocked, "content": text}]}})
    elif kind == "judge":
        ids = re.findall(r"^(\S+): ", prompt.split("=== REQUIREMENTS ===")[1].split("===")[0], re.M)
        attempt = prompt.split("=== ATTEMPT (diff) ===")[1].split("=== FILES")[0]
        verdict = rule.get("verdict") or ("met" if "good" in attempt else "not met")
        result["structured_output"] = {"verdicts": [{"id": i, "verdict": verdict, "reason": "because"} for i in ids]}
    else:
        for name, text in rule.get("write", {}).items():
            Path(name).write_text(text)
        os.system(rule.get("run", "true"))
    emit(result)
    return 0


sys.exit(main())
