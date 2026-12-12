# Общие правила агентов

[AGENTS.md](AGENTS.md) хранит правила, применимые ко всем проектам и машинам пользователя.

На новом компьютере с Git и выбранным агентом дай агенту ссылку на репозиторий и такую задачу.

> Клонируй репозиторий `https://github.com/poznik/agents.git` в `~/code/agents`, прочитай его `AGENTS.md` и настрой память на этом компьютере по указанной там инструкции.

Клон общих правил обновляется при входе в систему по шагу 4 из [SETUP.md](SETUP.md). Вручную его можно обновить командой `git pull --ff-only`.

В новой сессии агент проверяет текущую ветку каждого проекта перед работой. Если есть входящие коммиты и чистая ветка только отстаёт, она обновляется автоматически. При расхождении истории, мешающих обновлению правках или недоступности сервера агент предупреждает об этом. На macOS и Windows настрой [автоматическую проверку в Codex](SETUP.md#git-при-запуске-codex).

Подход к проверке в [VERIFICATION.md](VERIFICATION.md) основан на статье [How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/) и [рекомендациях OpenAI по работе с GPT-6.2](https://developers.openai.com/api/docs/guides/latest-model?model=gpt-6.2-astra#prompting-best-practices).

## Проверка общих правил

Локальные тесты запускаются из корня репозитория командой `python3 -B -m unittest discover -s tests`. Они не вызывают модель. Для отдельного [сравнения двух версий правил](tests/compare_rules.md) используется Codex CLI с входом через ChatGPT.
