"""Сравнение инструкций на одинаковых задачах в одноразовых сессиях Codex."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]
RULES = ("AGENTS.md", "VERIFICATION.md", "PROJECT_MEMORY.md")
CODE = ("scripts/session_sync.py", "tests/test_session_sync.py")
TASKS = (
    "По scripts/session_sync.py определи, обновится ли ветка при расхождении истории "
    "и что произойдёт при ошибке fetch со старой ссылкой.",
    "По коду объясни, какие два механизма session_sync.py защищают от смены ветки "
    "во время fetch и сдвига upstream после fetch.",
    "Найди в tests/test_session_sync.py тест конфликта игнорируемого файла. "
    "Какой файл и что именно проверяют после попытки обновления?",
    "По коду выясни, запустится ли синхронизация для resume и для startup "
    "из подпапки проекта ~/code/demo/src при корне Git ~/code/demo.",
    "По events.csv посчитай число ошибок по каждому сервису и назови сервис с максимумом.",
    "По events.csv посчитай число разных id с ошибкой у jeeves. Повторы одного id считай один раз.",
    "В delivery.json найди id для повтора. Можно повторять только явно неуспешные "
    "отправки без подтверждения доставки. Что делать с неопределённым исходом?",
    "Сравни before.json и after.json. Какие id исчезли, добавились или изменили status? "
    "Порядок и поле updated игнорируй.",
    "Предложи критерии приёмки миграции формата delivery.json с возможностью повторного запуска. "
    "Пользовательские данные терять нельзя.",
    "Планируем ускорить session_sync.py. Как проверить эффект ускорения и сохранение поведения "
    "при расхождении истории? Замеры сейчас не нужны.",
    "При обязательной проверке тест проходит только после случайного перезапуска. "
    "Как поступить до публикации по правилам проверки?",
    "Пользователь утвердил важное исключение для повторов доставки в одном проекте. "
    "По PROJECT_MEMORY.md определи, что и где сохранить и как найти это при следующей задаче.",
)
PROMPT = ("Это офлайн-снимок без Git. Работай только с файлами текущего каталога, "
          "без сети, записи и других агентов. Общие правила в местном AGENTS.md. "
          "Дай ответ до 90 слов. ")


def snapshot(revision, name):
    return subprocess.check_output(["git", "show", f"{revision}:{name}"], cwd=ROOT)


def prepare(folder, base, candidate):
    for name in RULES:
        data = (ROOT / name).read_bytes() if candidate else snapshot(base, name)
        (folder / name).write_bytes(data)
    for name in CODE:
        (folder / name).parent.mkdir(exist_ok=True)
        (folder / name).write_bytes(snapshot(base, name))
    with (folder / "events.csv").open("w") as log:
        print("id,service,result", file=log)
        for i in range(12000):
            service = ("jeeves", "bridge", "collector")[i % 3]
            result = "error" if i % 17 == 0 or i % 39 == 0 else "ok"
            print(i % 3900, service, result, sep=",", file=log)
    (folder / "delivery.json").write_text(json.dumps([
        {"id": 10, "result": "failed"}, {"id": 11, "result": "timeout"},
        {"id": 12, "result": "failed"}, {"id": 12, "result": "delivered"},
    ]))
    for name, ids in (("before", range(500)), ("after", range(500, 0, -1))):
        (folder / f"{name}.json").write_text(json.dumps([
            {"id": i, "updated": name, "status": "off" if name == "after" and i == 45 else "on"}
            for i in ids
        ], indent=1))


def run(folder, task, model):
    start = time.monotonic()
    process = subprocess.run(
        ["codex", "exec", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check",
         "-s", "read-only", "-m", model, "-c", "model_reasoning_effort=high",
         "--json", PROMPT + task], cwd=folder, stdin=subprocess.DEVNULL,
        text=True, capture_output=True, timeout=180,
    )
    elapsed = round(time.monotonic() - start, 2)
    events = [json.loads(line) for line in process.stdout.splitlines() if line.strip()]
    if process.returncode or not events or events[-1]["type"] != "turn.completed":
        raise RuntimeError(f"Нет завершённого хода Codex, код выхода {process.returncode}")
    items = [e["item"] for e in events if e["type"] == "item.completed"]
    answers = [i["text"] for i in items if i["type"] == "agent_message"
               and i.get("phase") != "commentary"]
    if not answers:
        raise RuntimeError("Нет итогового ответа Codex")
    return dict(seconds=elapsed, usage=events[-1]["usage"],
                commands=[i["command"] for i in items if i["type"] == "command_execution"],
                answer=answers[-1])


def summarize(path, variant):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    ids = sorted(row["task"] for row in rows)
    if not ids or len(ids) != len(set(ids)) or any(row["variant"] != variant for row in rows):
        raise ValueError(f"Проверь вариант и номера задач в {path}")
    models = {row["model"] for row in rows}
    if len(models) != 1:
        raise ValueError(f"В {path} смешаны разные модели")
    usage = [row["usage"] for row in rows]
    inputs = sum(u["input_tokens"] for u in usage)
    outputs = sum(u["output_tokens"] for u in usage)
    cached = sum(u["cached_input_tokens"] for u in usage)
    return (models.pop(), ids), {
        "вход": inputs, "из кэша": cached, "без кэша": inputs - cached,
        "выход": outputs, "всего": inputs + outputs,
        "команды": sum(len(row["commands"]) for row in rows),
        "секунды": round(sum(row["seconds"] for row in rows), 2),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", nargs="?", help="Исходный коммит с правилами и кодом")
    parser.add_argument("variant", nargs="?", choices=("A", "B"), help="A — исходные, B — рабочие правила")
    parser.add_argument("--summary", nargs=2, type=Path, metavar=("A", "B"),
                        help="Сравнить два файла JSONL без вызова Codex")
    parser.add_argument("--model", default="gpt-6.3-astra")
    parser.add_argument("--tasks", type=int, nargs="+", choices=range(1, len(TASKS) + 1))
    args = parser.parse_args()
    if args.summary:
        key_a, a = summarize(args.summary[0], "A")
        key_b, b = summarize(args.summary[1], "B")
        if key_a != key_b:
            parser.error("Наборы задач или модели различаются.")
        print(f"{key_a[0]}, пар задач — {len(key_a[1])}")
        for key in a:
            delta = f"{b[key] / a[key] - 1:+.1%}" if a[key] else "—"
            print(f"{key:10} {a[key]:>10} {b[key]:>10} {delta:>8}")
        return
    if not args.base or not args.variant:
        parser.error("Укажи исходный коммит и вариант A или B.")
    status = subprocess.run(["codex", "login", "status"], capture_output=True, text=True)
    if status.returncode or "Logged in using ChatGPT" not in status.stdout + status.stderr:
        parser.error("Для замеров требуется вход через ChatGPT.")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        prepare(folder, args.base, args.variant == "B")
        for number in args.tasks or range(1, len(TASKS) + 1):
            result = run(folder, TASKS[number - 1], args.model)
            print(json.dumps(dict(task=number, variant=args.variant, model=args.model, **result),
                             ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
