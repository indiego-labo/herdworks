# Herdworks

Give a coding task to a Project the way you would message a teammate. Herdworks plans it,
has one agent build it, has a different agent check it really works, and hands you a
ready-for-review pull request with the proof attached. You review and merge.

It runs on your own computer or server, with open-source agents, and needs no cloud account
beyond GitHub.

## Install

On macOS or Linux, paste this into a terminal:

```sh
curl -fsSL https://raw.githubusercontent.com/indiego-labo/herdworks/main/install.sh | bash
```

It installs everything into your home folder (no administrator password), then tells you
the next step:

```sh
hw setup
```

`hw setup` asks a few plain questions: your name for commits, a GitHub sign-in (a code you
type into the browser), which model to use (a free one is offered for a first try), and which
GitHub repository to start with. Run it again any time; it skips what is already done.

Run `hw update` to update Herdworks. Rerunning the install command above does the same
thing and also works with older versions. Both use the installation's repository and
ref by default and keep your config and Projects. Use `hw update REF` to switch to
a different branch, tag or commit.

## Use it

```sh
hw say myapp "The sign-up button does nothing on mobile. Done when tapping it opens the form."
hw read myapp        # the coordinator's replies: questions, progress, the pull request
hw tasks myapp       # every task and its status
hw status            # what is running right now
```

Each message becomes a task with an id like `MY-1`. You can send more while it works.
If a task needs a decision from you, `hw read` shows the question; answer with `hw say`.

Your Bot can propose a green, yellow or red impact with a short reason when it sends a task.
It can report reproduction and confidence separately. `hw tasks` shows the assessment,
and you can correct it with `hw task correct-impact`.
See `hw help agent` for the criteria and commands.

Any repository your GitHub sign-in can push to can become a Project; Herdworks clones it
for you under `~/.herdworks/repos`, so there is nothing to clone by hand:

```sh
hw project add myapp --github owner/myapp
hw say myapp --base release/2 "Backport the sign-up fix. Done when the tests pass."
```

Tasks start from the newest version of their base branch on GitHub, and a `--base` task's
pull request opens against that branch.

## How it works

```
you ──hw say──► coordinator ──► builder      writes the change in its own git worktree
                (one per        ──► verifier     a different agent; runs it, saves proof
                 Project)       ──► evidence reviewer   checks the proof is real
                                ──► gate         a script: verified, or not
                                └──► ready-for-review pull request on GitHub ──► you merge
```

- **Project.** One per repository, with its own coordinator, task list and memory.
- **Coordinator.** An agent that never writes code. It turns your message into a task,
  starts the workers and reports back.
- **Builder, verifier, evidence reviewer.** Separate agents, so the one that checks the work
  is never the one that wrote it.
- **Gate.** A plain script that decides whether a task counts as verified. No agent can
  mark its own work as done.
- **Pull request.** With Project grants, Herdworks opens a ready-for-review PR with inline visual evidence when available. Long command logs stay in Project evidence, with excerpts in the PR. You decide when to merge.
  When a check needs something the machine does not have (a phone simulator, a paid
  account), the title says `[Needs manual verification]` and the body lists the blocked checks.

Agents run in [herdr core](https://github.com/herdrdev/herdr-core) terminals, so they keep
working when you close the window. Watch one live with `hc attach NAME` (`hw status`
prints the names).

Worker cleanup can reclaim eligible worktrees after workers exit. Use `hw tidy PROJECT`
to recover missed cleanup. Task branches, evidence and checkouts with local changes
stay in place. See [Disk space](docs/server.md#disk-space).

`hw help` is the short guide; `hw help TOPIC` covers models, house rules, servers and more.

## Use it from Claude

`hw setup` installs a [Claude Code skill](skills/herdworks/SKILL.md), so you can tell Claude
"give myapp this task" in any Claude Code session on the same machine. Claude sends it with
`hw say`, waits in the background with `hw wait`, relays the coordinator's questions to you and
reports the pull request when it is done. Any other agent (Codex, a ChatGPT dot) can learn
the same steps by running `hw help agent` first.

## House rules

Every worker follows plain Markdown house rules: how to work, how to prove a change, what
counts as evidence. See them with `hw rules`. To change them, copy one and edit it:

```sh
hw rules copy verify                   # for every Project on this machine
hw rules copy build --project myapp    # for one Project only
```

A Project's copy wins over the machine's, which wins over the defaults in [rules/](rules/).
Updates never overwrite your copies.

## Skills

A skill is a folder with a `SKILL.md` that the agents can load. Install them into
`~/.agents/skills`; Herdworks does not install, fetch or edit them. `hw skills` lists the
skills a worker can see, where each one lives and which agents (opencode, Codex) search that
folder, and reports machine house-rule lines that name a skill which is not installed, without
needing `--project`. `hw skills --project myapp` additionally searches the repository's
`.agents/skills` and the Project's own rules. To give a worker a skill per task,
per Project, per machine or per role, see `hw help rules`.

## Models

Herdworks uses [opencode](https://opencode.ai) for its agents. `hw setup` offers a free model
so you can try it with no account, but free models have a small usage limit: in testing, one
small task used it up before its last check finished. For real use, sign in to a provider with
`opencode auth login` (DeepSeek costs cents per task), then run `hw setup` again and pick one.
Settings live in `~/.herdworks/config.json`.

## Run it on a server

A small always-on Linux machine keeps tasks running while your laptop sleeps. Run the same
install command there, over SSH. See [docs/server.md](docs/server.md).

## Update and uninstall

Run the install command again to update. To remove Herdworks:

```sh
rm -rf ~/.local/share/herdworks ~/.local/bin/hw
rm -rf ~/.herdworks    # also deletes your Projects' task history and memory
```

The installer also added uv, herdr core (`hc`), opencode and gh if they were missing; they
are separate tools and stay unless you remove them.

## More

- [docs/reference.md](docs/reference.md): every command, limits, memory, agents and sandboxing.
- [docs/automations.md](docs/automations.md): pick up GitHub issues or run on a schedule.
- [docs/server.md](docs/server.md): running on a Linux server.
- [.agents/skills/verify-herdworks](.agents/skills/verify-herdworks/SKILL.md): how Herdworks itself is tested.

Herdworks is early software. It runs agents with full access to the machine it is installed
on; use a machine or account you are comfortable giving them.

## License

MIT. See [LICENSE](LICENSE).
