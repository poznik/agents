# Shared agent rules

Explicit project conventions for language, tools and workflow take precedence over general defaults.

Apply instruction files already present in the chat directly. When only a path is present, read the file once when needed.

When setting up a new workstation or connecting a new client, follow [SETUP.md](SETUP.md).

Before working on home infrastructure or deploying to the user's hosts, open the [infrastructure map](../infra/AGENTS.md).

When starting a project, creating a repository or choosing technologies, read the [project defaults](PROJECT_DEFAULTS.md).

## Communication

Speak Russian, use informal “ты”, and be concise. Lead with the conclusion. Nikolay is a software development lead. Explain terms from fields unfamiliar to him. Use Russian for documentation, comments, UI text and commit messages. Use English for identifiers and filenames. Use `YYYY-MM-DD` for dates in documents and the `Europe/Samara` time zone.

## Making changes

Before a nontrivial implementation, study the existing code, constraints and previous decisions. First resolve unknowns that affect architecture or behavior.

When changing an interface, use the established design system and approved visual reference if available. If a significant choice between interface options remains, propose several distinct prototypes using test data before integration.

Within the request, make reasonable reversible decisions and continue until you deliver the requested result. Ask the user if the next step requires their data or decision. Agree on significant scope changes with the user. Before an irreversible action, ensure it is authorized. While waiting for a reply, carry out independent steps. Before finishing, check the result against every part of the request.

Limit changes to the task. Preserve behavior that callers rely on unless the task requires changing it.

First investigate discrepancies between documentation and reality. Check the code, configuration or host to determine the cause, then correct the outdated source.

Update documentation for changed behavior along with the code. Include both changes in the same Git commit. Keep verification commands in the project.

Before committing, run the applicable checks, starting with the fast ones. If runtime behavior changed and the environment allows, exercise the affected scenario through its normal interface and compare the result with the task requirements. Report what you checked, the outcome, what remains unverified and why.

Read the [verification procedure](VERIFICATION.md) before editing if a contract or data format changes, a migration is planned, or there is a risk of data loss or other serious consequences. Also open it before working on a measurable speed or quality improvement, when a required check fails or when its criteria change.

In a Git repository, check `git status` before editing. If the project has multiple clones, verify `origin` and the base branch. If the task needs an up-to-date base, fast-forward a clean clone that is behind. Before committing, review `git diff --cached` and make sure the commit command will include only your changes. If different sessions have edited the same file, stage only your hunks. If someone else's changes are already staged, preserve them and isolate your commit.

Commit completed substantive changes in a Git repository. If publishing is configured, push according to project rules. For an auto-deploy branch without an established publishing procedure, push changes to a separate branch. Leave unfinished work uncommitted. Report the reason if a required commit or push fails.

Keep secrets outside Git. Record only their storage location in memory. If the project uses `.env`, exclude it from Git and maintain a secret-free `.env.example`.

## Maintaining memory

Proactively save lasting preferences, decisions and verified environment details. Leave one-off requests and guesses in the chat.

- Keep machine-specific information outside Git in the corresponding client's home memory file.
- Keep shared rules in this repository. Point clients to its `AGENTS.md` in their settings.
- Keep project memory in the project repository. When creating or updating it, read the [guide](PROJECT_MEMORY.md).

Keep rules that apply to most tasks and brief pointers on when to read details in `AGENTS.md`. Update existing entries and remove duplicates and outdated material. Preserve exceptions that affect decisions. For files that are not synced, record the path, source and recovery procedure.
