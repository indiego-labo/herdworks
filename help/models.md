# Agents and models

Each role (coordinator, builder, verifier, evidence-reviewer) runs one coding agent: opencode
or Codex. Choose per role in `~/.herdworks/config.json`; `hw config` prints what is in effect.

## opencode (default after hw setup)

    {"agents": {"builder": {"agent": "opencode", "model": "deepseek/deepseek-flash"}, ...}}

- `opencode models` lists the names you can use. Free models (`opencode/...-free`) need no
  account but run out quickly; sign in to a provider with `opencode auth login`.
- opencode runs without an operating-system sandbox, so a Project must allow it once:
  `hw project grant PROJECT --unsandboxed` (hw setup does this for the Projects it adds).

## Codex

    {"agents": {"builder": {"agent": "codex"}, ...}}

- Herdworks uses its own Codex home for sessions, settings, and sign-in. The default is
  `~/.herdworks/codex-home`, or `codex-home` under `HW_HOME` if you set it.
  Set `"codex_home": "/path/to/codex-home"` in the machine's `config.json` to choose another
  location. Relative paths start at `HW_HOME`. Run `hw config` to see the resolved path.
- Create that directory and sign in to it once:

  ```sh
  hw_codex_home=$(hw config | python3 -c 'import json, sys; print(json.load(sys.stdin)["codex_home"])')
  mkdir -p -m 700 "$hw_codex_home"
  CODEX_HOME="$hw_codex_home" codex login
  ```

- Use that home's `config.toml` for Codex settings. Set `"model": "NAME"` in the Herdworks
  agent entry to pick a model for that role.
- On macOS, Codex workers run in the operating-system sandbox with write access to their own
  worktree only. On Linux, set `"sandbox": "off"` in the same file.

## Mixing

Any role can use either agent. A cheap model for the coordinator and a stronger one for the
builder and verifier is a common choice. A Project can override roles in its own
`~/.herdworks/projects/PROJECT/project.json` under the same `agents` key. New workers pick up
changes; running ones keep their agent.
