"""Проверка замеров без обращения к модели."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import compare_rules


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_summary(self):
        rows = [dict(variant="A", model="test", task=i, seconds=0.25, commands=["a", "b"],
                     usage=dict(input_tokens=20, cached_input_tokens=15, output_tokens=3))
                for i in [3, 1]]
        path = self.folder / "result.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in rows))
        key, totals = compare_rules.summarize(path, "A")
        self.assertEqual(key, ("test", [1, 3]))
        self.assertEqual(totals["всего"], 46)
        self.assertEqual(totals["из кэша"], 30)
        self.assertEqual(totals["без кэша"], 10)
        self.assertEqual(totals["секунды"], 0.5)
        self.assertEqual(totals["команды"], 4)
        with self.assertRaises(ValueError):
            compare_rules.summarize(path, "B")
        path.write_text(path.read_text() * 2)
        with self.assertRaises(ValueError):
            compare_rules.summarize(path, "A")

    @patch("scripts.compare_rules.subprocess.run")
    def test_complete_turn(self, process):
        process.return_value.returncode = 0
        events = [
            dict(type="item.completed", item=dict(type="agent_message", phase="commentary", text="Начал")),
            dict(type="item.started", item=dict(type="command_execution", command="pwd")),
            dict(type="item.completed", item=dict(type="command_execution", command="pwd")),
            dict(type="item.completed", item=dict(type="agent_message", phase="final_answer", text="Готово")),
            dict(type="turn.completed", usage=dict(input_tokens=15, output_tokens=3)),
        ]
        process.return_value.stdout = "\n".join(map(json.dumps, events))
        result = compare_rules.run(self.folder, "проверка", "test")
        self.assertEqual(result["answer"], "Готово")
        self.assertEqual(result["commands"], ["pwd"])
        args = process.call_args.args[0]
        self.assertIn("--ephemeral", args)
        self.assertEqual(args[args.index("-s") + 1], "read-only")
        process.return_value.stdout = "\n".join(map(json.dumps, events[:-1]))
        with self.assertRaises(RuntimeError):
            compare_rules.run(self.folder, "проверка", "test")
