"""Send the day's data to the public site: refresh docs/site_data.json, commit that one file, push it.

Off unless ECR_PUBLISH=1 is set in .env. It never forces a push, and it stops when the working copy holds
commits that are not on GitHub yet, so unfinished work is never published by accident.
"""
import os
import subprocess

from . import config, export

FILE = "docs/site_data.json"


def git(*args, root=config.ROOT):
    # No prompts: nobody is there to answer them.
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
    run = subprocess.run(["git", *args], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=90, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if run.returncode:
        raise RuntimeError(f"git {args[0]}: {(run.stderr or run.stdout).strip()[-200:]}")
    return run.stdout.strip()


def push(data, root=config.ROOT):
    """Commit and push the data file. Returns True when something new was published."""
    if git("branch", "--show-current", root=root) != "main":
        raise RuntimeError("the working copy is not on main")
    git("fetch", "-q", "origin", "main", root=root)
    if git("rev-list", "origin/main..HEAD", root=root):
        raise RuntimeError("there are commits that are not on GitHub yet; push them first")
    git("merge", "-q", "--ff-only", "origin/main", root=root)
    export.write(root / FILE, data)
    if not git("status", "--porcelain", "--", FILE, root=root):
        return False
    git("commit", "-q", "-m", f"Update site data to {data['days'][-1]}", "--only", "--", FILE, root=root)
    try:
        git("push", "-q", "origin", "main", root=root)
    except Exception:
        git("reset", "-q", "--soft", "HEAD~1", root=root)  # so that the next run can try again
        raise
    return True


def run():
    """Returns a list of problems, empty when all went well or publishing is off."""
    if os.getenv("ECR_PUBLISH") != "1":
        return []
    try:
        push(export.data())
        return []
    except Exception as exc:
        return [f"the public site was not updated: {exc}"]
