"""Проверка проекта при запуске локальной сессии Codex на macOS."""

import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys


def report(root, message, warning=False):
    context = f"SessionStart Git ({root}): {message}"
    result = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": context}}
    if warning:
        result["systemMessage"] = message
    print(json.dumps(result, ensure_ascii=False))


def git(*args, timeout=5):
    return subprocess.run(
        ["git", "-c", "credential.interactive=false", *args],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        check=True, timeout=timeout, text=True, errors="replace",
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "/usr/bin/false",
             "GIT_SSH_COMMAND": "ssh -o BatchMode=yes", "GCM_INTERACTIVE": "never"},
    ).stdout.rstrip("\n")


def sync(root, git_dir):
    try:
        branch = git("symbolic-ref", "-q", "HEAD")
    except subprocess.CalledProcessError:
        return report(root, "Git не проверен. HEAD не привязан к ветке.", True)
    head = git("rev-parse", "HEAD")
    tracking = git("for-each-ref", "--format=%(upstream) %(upstream:remotename) %(upstream:remoteref)",
                   "--points-at", head, branch)
    upstream, remote, source = tracking.split(" ")
    if not (remote and remote != "." and source.startswith("refs/heads/")
            and upstream.startswith(f"refs/remotes/{remote}/")):
        return report(root, "Git не проверен. У ветки нет удалённой ветки для синхронизации.", True)

    try:
        git("fetch", "--quiet", "--no-tags", "--no-prune", "--no-write-fetch-head",
            "--no-recurse-submodules", "--no-auto-maintenance", "--", remote,
            f"{source}:{upstream}", timeout=12)
    except (subprocess.SubprocessError, OSError):
        return report(root, "Не удалось получить изменения из Git. Актуальность файлов неизвестна.", True)

    target = git("rev-parse", "--verify", upstream)
    ahead, behind = map(int, git("rev-list", "--left-right", "--count", f"{head}...{target}").split())
    operations = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG",
                  "rebase-apply", "rebase-merge", "sequencer", "index.lock")
    if behind and any((git_dir / name).exists() for name in operations):
        return report(root, "Есть входящие коммиты. Дождись завершения текущей операции Git.", True)
    dirty = behind and git("status", "--porcelain", "--untracked-files=normal", "--ignore-submodules=none")
    if git("symbolic-ref", "-q", "HEAD") != branch or git("rev-parse", "HEAD") != head:
        return report(root, "Ветка или HEAD изменились во время проверки Git. Проверь состояние заново.", True)
    if not behind:
        return report(root, "Входящих коммитов нет. Повторный fetch и отчёт не нужны.")
    if ahead:
        return report(root, f"История Git разошлась. Локальных коммитов {ahead}, входящих {behind}.", True)
    if dirty:
        return report(root, f"Входящих коммитов {behind}. Автообновление пропущено из-за локальных правок.", True)

    # Фиксируем проверенный коммит, даже если другой клиент обновит ссылку.
    git("-c", "submodule.recurse=false", "merge", "--ff-only", "--no-autostash",
        "--no-overwrite-ignore", target, timeout=20)
    if git("rev-parse", "HEAD") != target:
        return report(root, "Не удалось подтвердить обновление Git. Проверь состояние проекта.", True)
    report(root, f"Получено коммитов из {upstream[len('refs/remotes/'):]} — {behind} "
           f"({head[:8]} → {target[:8]}). Кратко сообщи об обновлении и перечитай "
           "применимые AGENTS.md и AGENTS.override.md перед работой.")


def main():
    event = json.load(sys.stdin)
    if event.get("hook_event_name") != "SessionStart" or event.get("source") != "startup":
        return
    cwd = Path(event["cwd"]).resolve()
    code = (Path.home() / "code").resolve()
    if cwd != Path.cwd() or code not in cwd.parents:
        return
    root = next((p for p in (cwd, *cwd.parents) if (p / ".git").exists()), None)
    if root is None or root.parent != code:
        return
    os.chdir(root)
    try:
        if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
            return report(root, "Git не проверен. Корень репозитория не совпал с каталогом проекта.", True)
        git_dir = Path(git("rev-parse", "--absolute-git-dir"))
        with (git_dir / "session-sync.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            sync(root, git_dir)
    except BlockingIOError:
        report(root, "Уже идёт синхронизация Git. Проверь результат перед работой.", True)
    except (subprocess.SubprocessError, OSError, ValueError):
        report(root, "Не удалось подтвердить актуальность Git. Проверь ветку, HEAD и состояние файлов.", True)


if __name__ == "__main__":
    main()
