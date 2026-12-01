---
description: Unattended run. Gets new ideas, then builds approved backlog items on a branch and opens a pull request.
argument-hint: [max items to build, default 5]
---
You are running unattended. Nobody will answer questions during this run, so never stop to ask. When you'd normally ask the owner, make the safest choice, write the question under **Handoff** in BACKLOG.md and carry on with the next item.

Build at most this many items: $ARGUMENTS (if that's empty, use 5).

## 1. Set up
- Read CLAUDE.md and BACKLOG.md. Follow the agent-team workflow in CLAUDE.md (builder builds, checker checks, scout finds).
- Read **Handoff** from the last run and continue where it stopped.
- Check out `main` and pull. Create a branch named `autopilot/<today's date YYYY-MM-DD>`. If it already exists, check it out and continue on it.
- Move any `[-]` ideas to **Rejected**.

## 2. Ideas
If **Ideas** has fewer than 5 unticked (`[ ]`) items, ask the `strategist` to add enough to bring it to 5. Commit: `backlog: new ideas`.

## 3. Build approved items, top to bottom
For each `[x]` idea, until you hit the max or run out:
1. Move it to **In progress** and commit.
2. Plan small tasks, send them to `builder`, then send the result to `checker`. If checker returns FAIL, send the issues back to `builder`, up to 3 rounds.
3. If checker PASSES: move the item to **Done** with a one-line note and commit (`feat: <title>`).
   If it still FAILS after 3 rounds, or the item needs a decision only the owner can make: undo its unfinished changes, put it back in **Ideas** as `[ ]` with a note on what blocked it, write the details under **Handoff**, and commit.
4. Push the branch after every item, so nothing is lost if this run hits its usage limit.

Never build an unticked (`[ ]`) idea. Never break the owner's rules in CLAUDE.md.

## 4. Finish
- Replace **Handoff** with: date, items done, items blocked and why, questions for the owner.
- Push the branch and open (or update) a pull request into `main` titled `Autopilot <date>`. In its description list what was done, what checker said, the questions, and the new ideas waiting for approval.
- Never merge it, never push to `main`, and never deploy. The owner reviews and merges.

## Hard limits
- No secrets or tokens in code, commits or the PR.
- No deleting files or history outside what an item needs. No force-push.
- No spending money, signing up for services or contacting anyone.
- If the project has no code yet, only do step 2 and the PR. Don't invent a codebase without an approved idea that says to.
