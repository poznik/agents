"""Два клона и локальный сервер Git, без сети и пользовательской конфигурации."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from scripts.session_sync import acquire_lock


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "session_sync.py"


class SessionSync(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name).resolve()
        self.env = dict(HOME=str(home), USERPROFILE=str(home), PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1",
                        GIT_AUTHOR_NAME="Test", GIT_COMMITTER_NAME="Test",
                        GIT_AUTHOR_EMAIL="test@example.org", GIT_COMMITTER_EMAIL="test@example.org")
        if os.name == "nt":
            self.env["SystemRoot"] = os.environ["SystemRoot"]
        self.pc = home / "pc"
        self.mac = home / "code" / "проект with spaces"
        self.mac.parent.mkdir()
        self.git(home, "init", "-b", "main", "pc")
        (self.pc / ".gitignore").write_text(".env\n")
        self.commit(self.pc, "base")
        self.git(home, "clone", str(self.pc), str(self.mac))
        self.base = self.git(self.mac, "rev-parse", "HEAD")

    def git(self, repo, *args):
        return subprocess.run(["git", *args], cwd=repo, env=self.env, check=True,
                              capture_output=True, encoding="utf-8").stdout.strip()

    def commit(self, repo, text):
        (repo / "AGENTS.md").write_text(text)
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-m", text)

    def invoke(self, cwd=None, source="startup"):
        cwd = cwd or self.mac
        event = dict(hook_event_name="SessionStart", source=source, cwd=str(cwd))
        result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(SCRIPT)], cwd=cwd, env=self.env,
                                input=json.dumps(event, ensure_ascii=False), check=True,
                                capture_output=True, encoding="utf-8")
        return json.loads(result.stdout) if result.stdout else {}

    def blocked(self):
        self.assertIn("systemMessage", self.invoke())
        self.assertEqual(self.git(self.mac, "rev-parse", "HEAD"), self.base)
        self.assertEqual(self.git(self.mac, "stash", "list"), "")

    def test_feature_branch_and_repeat(self):
        self.git(self.pc, "switch", "-c", "topic/test")
        self.git(self.mac, "fetch")
        self.git(self.mac, "switch", "-c", "local", "--track", "origin/topic/test")
        self.commit(self.pc, "first")
        self.commit(self.pc, "second")
        sub = self.mac / "sub"
        sub.mkdir()
        output = self.invoke(sub)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("origin/topic/test — 2", output)
        self.assertIn("перечитай", output)
        self.assertEqual((self.mac / "AGENTS.md").read_text(), "second")
        self.assertEqual(self.git(self.mac, "branch", "--show-current"), "local")
        self.assertIn("Входящих коммитов нет", self.invoke()["hookSpecificOutput"]["additionalContext"])

    def test_local_changes(self):
        self.commit(self.pc, "new")
        self.git(self.mac, "config", "merge.autoStash", "true")
        (self.mac / "draft").write_text("local")
        self.blocked()
        self.git(self.mac, "add", "draft")
        self.blocked()
        (self.mac / "AGENTS.md").write_text("edited")
        self.blocked()
        self.assertEqual((self.mac / "AGENTS.md").read_text(), "edited")
        self.assertEqual(self.git(self.mac, "show", ":draft"), "local")

    @unittest.skipUnless(os.name == "nt", "Поиск git.exe в Windows")
    def test_project_executable_is_ignored(self):
        (self.mac / "git.exe").write_bytes(b"")
        context = self.invoke()["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Входящих коммитов нет", context)

    def test_ignored_collision(self):
        (self.mac / ".env").write_text("local")
        (self.pc / ".env").write_text("remote")
        self.git(self.pc, "add", "-f", ".env")
        self.commit(self.pc, "incoming")
        self.blocked()
        self.assertEqual((self.mac / ".env").read_text(), "local")

    def test_ahead_then_diverged(self):
        self.commit(self.mac, "local")
        self.base = self.git(self.mac, "rev-parse", "HEAD")
        self.assertNotIn("systemMessage", self.invoke())
        self.commit(self.pc, "remote")
        self.assertIn("разошлась", self.invoke()["systemMessage"])
        self.blocked()

    def test_unavailable_remote_with_stale_tracking_ref(self):
        self.commit(self.pc, "incoming")
        self.git(self.mac, "fetch")
        self.pc.rename(self.pc.with_name("offline"))
        self.blocked()

    def test_detached_and_missing_upstream(self):
        self.commit(self.pc, "incoming")
        self.git(self.mac, "switch", "--detach")
        self.blocked()
        self.git(self.mac, "switch", "-c", "local")
        self.blocked()

    def test_in_progress_and_parallel(self):
        self.commit(self.pc, "incoming")
        with (self.mac / ".git" / "session-sync.lock").open("ab") as lock:
            acquire_lock(lock)
            self.assertIn("Уже идёт", self.invoke()["systemMessage"])
            self.blocked()
        (self.mac / ".git" / "MERGE_HEAD").write_text(self.base + "\n")
        self.blocked()

    def test_scope_and_events(self):
        self.commit(self.pc, "incoming")
        for source in ("resume", "compact", "clear", "fork"):
            self.assertEqual(self.invoke(source=source), {})
        self.assertEqual(self.invoke(self.pc), {})
        self.assertEqual(self.invoke(self.mac.parent), {})
        self.assertEqual(self.git(self.mac, "rev-parse", "HEAD"), self.base)
