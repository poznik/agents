# Общие правила Codex

Пиши общие для всех машин инструкции в `common.md` и сохраняй изменения в Git. Правила конкретной машины пиши в `AGENTS.local.md` в домашнем каталоге Codex. По умолчанию это `~/.codex` на MBA и `$HOME\.codex` в PowerShell на whitenik. Если задана переменная `CODEX_HOME`, скрипт использует этот каталог.

## Сборка

Понадобится Python 3.8 или новее. На MBA запусти

```sh
python3 ~/code/agents/sync.py
```

На whitenik склонируй этот репозиторий в `$HOME\code\agents` и выполни в PowerShell

```powershell
py -3 "$HOME\code\agents\sync.py"
```

Если Python на Windows доступен командой `python`, используй её вместо `py -3`.

При первом запуске скрипт создаёт пустой `AGENTS.local.md`. В итоговый `AGENTS.md` он записывает сначала общие инструкции, затем локальные. Редактируй исходные файлы. После правки или `git pull` повтори сборку и начни новый чат Codex.
