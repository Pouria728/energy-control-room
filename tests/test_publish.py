import json

import pytest

from ecr import publish


@pytest.fixture
def copy(tmp_path):
    """A working copy whose GitHub is an empty folder on this computer."""
    remote, root = tmp_path / "remote.git", tmp_path / "copy"
    publish.git("init", "-q", "--bare", "-b", "main", str(remote), root=tmp_path)
    publish.git("clone", "-q", str(remote), str(root), root=tmp_path)
    for name, value in (("user.name", "test"), ("user.email", "test@example.com"), ("core.autocrlf", "false")):
        publish.git("config", name, value, root=root)
    publish.git("checkout", "-q", "-B", "main", root=root)
    (root / "docs").mkdir()
    (root / publish.FILE).write_text("{}\n")
    (root / "code.py").write_text("old\n")
    publish.git("add", "-A", root=root)
    publish.git("commit", "-q", "-m", "start", root=root)
    publish.git("push", "-q", "origin", "main", root=root)
    return root


def published(root):
    return json.loads(publish.git("show", "origin/main:" + publish.FILE, root=root))


def test_only_the_data_file_is_published_and_only_when_it_changed(copy):
    (copy / "code.py").write_text("unfinished\n")
    publish.git("add", "code.py", root=copy)
    data = {"days": ["2026-12-29"]}
    assert publish.push(data, copy) is True
    assert published(copy) == data
    assert publish.git("show", "origin/main:code.py", root=copy) == "old"
    assert (copy / "code.py").read_text() == "unfinished\n"
    assert publish.push(data, copy) is False


def test_unpublished_commits_stop_it(copy):
    publish.git("commit", "-q", "--allow-empty", "-m", "private work", root=copy)
    with pytest.raises(RuntimeError, match="not on GitHub"):
        publish.push({"days": ["2026-12-29"]}, copy)
    assert published(copy) == {}


def test_a_failed_push_can_be_tried_again(copy):
    hook = copy.parent / "remote.git" / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n", newline="\n")
    hook.chmod(0o755)
    data = {"days": ["2026-12-29"]}
    with pytest.raises(RuntimeError, match="git push"):
        publish.push(data, copy)
    hook.unlink()
    assert publish.push(data, copy) is True
    assert published(copy) == data


def test_it_is_off_by_default(monkeypatch):
    monkeypatch.delenv("ECR_PUBLISH", raising=False)
    monkeypatch.setattr(publish, "push", lambda *_: pytest.fail("must not publish"))
    assert publish.run() == []
