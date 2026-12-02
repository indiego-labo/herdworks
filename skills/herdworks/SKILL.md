---
name: herdworks
description: Hand coding tasks to a Herdworks Project and follow them to a ready-for-review pull request. Use when the user asks to give a task to a Project or "send it to Herdworks", asks how a Herdworks task is going, or answers a question from a Project's coordinator. Relies on the `hw` command.
---

# Herdworks as your Bot

Herdworks runs a coordinator per Project (one GitHub repository). It turns a message into a
task, has one agent build it and others verify it, and ends with a ready-for-review pull request. You are
the go-between: pass the user's words in, watch for replies, and report back. You do not
build, verify or merge anything yourself.

## Find where `hw` runs

- `command -v hw` works here: run commands as written below.
- Otherwise the user's Projects live on another machine. Ask which, then prefix every command
  with `ssh HOST` (or `hc exec --on HOST -- bash -lc '...'` if they use herdr core machines).
- Run `hw status` to list registered Projects and see live activity. Run `hw tasks PROJECT` for
  task statuses, and `hw config` for the effective machine settings.
- On the host where `hw` runs, `HW_HOME` selects the data directory. It defaults to
  `~/.herdworks`. Machine settings are in `config.json`. Each registered Project has
  `projects/PROJECT/project.json`. Task metadata and event history are in
  `projects/PROJECT/tasks/TASK_ID/task.json` and `events.jsonl` in the same folder.
- Herdworks builds its status view from these records, saved worker reports and live herdr
  sessions. Use the CLI for current status and the files for task history.

## Give a Project a task

1. Note the newest reply first, so nothing that arrives during sending is missed:
   `last=$(hw read PROJECT --latest)`
2. Send the user's request with their own words. Add a done check only if the user gave one or
   agrees to yours; never add requirements they did not ask for:
   `hw say PROJECT "THE USER'S REQUEST. Done when ..."`
   If they want it based on another branch, add `--base BRANCH`; the pull request opens
   against that branch. Several unrelated tasks can go in separate messages. Each gets an id
   such as `MY-1`.
3. Start waiting in the background (in Claude Code, run it as a background command so you are
   told when it ends, and keep talking to the user meanwhile):
   `hw wait PROJECT --since "$last" --timeout 3600`
4. Tell the user it is handed over and that you will report when the Project replies.

## Propose task impact

When you send a new task, include the impact assessment with the request. Apply the highest
matching impact. Red takes precedence over yellow, and yellow over green.

- **Green** requires a straightforward change and low impact if it goes wrong. A small
  feature, moving a sign-in button, or a local CSS fix for reproduced mobile overflow can qualify.
  For a reported bug, reproduce the symptom before proposing green.
  Changing who is allowed to sign in needs more scrutiny because a mistake can change access.
- **Yellow** covers routine but consequential production data or database changes, such as a
  production migration, and deployments outside existing CI/CD.
- **Red** covers major architectural redesigns and decisions that require Architect or Arena.
- Use **unknown** when missing facts prevent a classification. For an unreproduced password-manager
  symptom, record `unreproduced` and say what still needs investigation. Missing reproduction alone
  does not make a task yellow. Known production migration work can still be yellow while the
  reported symptom remains unresolved, and red takes precedence if its criteria apply.

Keep the reason to one short line and the user's request in the message body. Record reproduction
separately with `--reproduction reproduced|unreproduced|unknown|not-applicable` and confidence
with `--confidence high|medium|low|unknown`. Use `not-applicable` for work without a reported symptom.

```sh
hw say PROJECT "Fix the mobile overflow" --impact green --impact-reason "Local CSS fix with limited impact" --reproduction reproduced --confidence high
```

The assessment appears in `hw tasks PROJECT` and `hw status PROJECT` after the coordinator creates
the task. Report the recorded color, reason, reproduction and confidence to the user.
Existing callers can omit the assessment.

When discovery or scope changes your assessment, run
`hw task impact PROJECT TASK_ID yellow --reason "Discovery showed a production migration is required" --reproduction unreproduced --confidence low`.
For a user's explicit correction, use the owner's shell outside Herdworks sessions to run
`hw task correct-impact PROJECT TASK_ID red --reason "The user confirmed an architecture redesign" --confidence high`.
Both commands keep the previous reproduction and confidence values when omitted. Pass `unknown` to reset either.
The task shows that it is an owner correction. Further changes to that correction use the same owner command.
The impact records an assessment. The existing verification, deployment and merge rules apply at every level.

## When `hw wait` ends

It prints each new reply as its number, then the reply. The first line of each reply is its kind:

| Kind | What to do |
| --- | --- |
| `REPLY` | Progress or an acknowledgement. Summarise it in one line for the user. |
| `QUESTION` | The coordinator needs a decision. Show the user the question and its options in plain words. Send their answer, unchanged, with `hw say PROJECT "..."`. Never answer a product question on the user's behalf. |
| `DONE` | The task finished. Report its status and the pull request address. If it says `needs manual verification`, tell the user exactly what they need to check by hand. |
| `PROBLEM` | Something needs the owner (an automation switched itself off, a limit was hit). Report it as written. |

Then run `hw wait PROJECT --since NEWEST_NUMBER --timeout 3600` again while any task is still
open (`hw tasks PROJECT` shows them). Exit code 2 means the timeout passed with no reply: check
`hw tasks PROJECT`, and wait again if work is still running.

## Checking in

- `hw tasks PROJECT`: each task, its status (`in progress`, `waiting on you`, `escalated`,
  `for review`, `needs manual verification`, `verified`, `stopped`) and its pull request.
  `escalated` means the same check failed on repeated builds and the coordinator's QUESTION
  needs the user's decision before any more work starts.
- `hw read PROJECT --since N`: replies after number N.
- `hw status`: the live agents; `hc attach NAME` lets the user watch one.

## Limits

- Never merge, close or approve pull requests, push to branches, or edit files under
  `~/.herdworks`. The user reviews and merges.
- To stop a task, send the user's request to the coordinator (`hw say PROJECT "Stop MY-1"`).
- How workers build and verify is set by house rules (`hw rules`); suggest the user edits them
  with `hw rules copy NAME [--project PROJECT]` when they want work done differently.
- `hw skills [--project PROJECT]` shows which skills workers can load and flags a house rule that
  names one which is not installed. The user installs skills into `~/.agents/skills`; Herdworks
  does not install them.

For a user who explicitly requests a one-command run, use `hw run -p PROJECT --detach "REQUEST"`
and follow the returned task ID with `hw watch TASK_ID`. Send a task-specific follow-up with
`hw say PROJECT --task TASK_ID "ANSWER"`. See `hw run --help` for the run options.
