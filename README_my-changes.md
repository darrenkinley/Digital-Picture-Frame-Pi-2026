# My picture frame journey

I started my picture frame journey in December 2024 with Geek Toolkit's Dynaframe Pro, a subscribed closed source project built on .NET that required 32-bit Raspberry Pi OS Bullseye/Buster.  It had more features than I needed, was missing some that I wanted and the project stalled when a complete rewrite was needed for Raspberry Pi 5 hardware and more modern 64-bit Linux. There was also the issue of an unsightly computer monitor sitting in our living room so my Dynaframe build was moth balled.

Dynaframe Pro is now available for the RPi 5, we have even more photos sitting on a computer that we never look at and more acceptable wall mount frame TVs are now available. It's time to revisit this project but using something open source that can be tweaked to my liking.

I investigated [Picframe](https://picframe.github.io/) and [PictureFrame powered by pi3d](https://github.com/helgeerbe/picframe) before discovering [sapnho Wolfgang Männel's amazing picframe rewrite](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026).

My fork of Wolfgang's project has the following changes, to my liking;

  - per directory configuration settings

I am not a programmer so Claude Opus 5.5 is doing the work under my guidance.

# Keeping a fork of Wolfgang's picframe3 up to date

Keep your `main` as an untouched copy of Wolfgang's `main`, and make all your own changes on separate branches. Then bringing in his updates is always the same two steps: update `main`, then bring `main` into your branch.

| Remote | Repository |
|---|---|
| `origin` | `darrenkinley/Digital-Picture-Frame-Pi-2026` (your fork) |
| `upstream` | `sapnho/Digital-Picture-Frame-Pi-2026` (Wolfgang's original) |

## Getting Wolfgang's updates into your fork and onto this Pi

From inside `~/bin/Digital-Picture-Frame-Pi-2026`:

```bash
git checkout main
git fetch upstream                  # download Wolfgang's new commits
git merge --ff-only upstream/main   # move your main forward to match his
git push origin main                # update your fork on GitHub
```

`--ff-only` is a safety check: it refuses to merge if your `main` has its own commits. As long as you never commit to `main`, it just moves your `main` forward to match his.

You can also do the GitHub side in one step, then pull it here:

```bash
gh repo sync darrenkinley/Digital-Picture-Frame-Pi-2026   # or the "Sync fork" button on GitHub
git pull
```

Either way, both your fork and this clone end up current.

Updating the clone doesn't change the frame that's running. To install the new code, also run:

```bash
bash packaging/install.sh
```

Run from the clone, it installs whatever is in the clone: whichever branch you have checked out.

## Your own branch

```bash
git checkout main
git checkout -b my-changes          # create the branch and switch to it
# ...edit, then:
git add -A && git commit -m "..."
git push -u origin my-changes       # back it up to your fork
```

Wolfgang's repo is never affected by any of this. Your branch exists only here and in your fork.

## Bringing Wolfgang's updates into your branch

First update `main` as above, then bring it into your branch. You can do this in two ways.

### Merge (simplest, and safe once the branch is pushed)

```bash
git checkout my-changes
git merge main
git push
```

This adds a "merge" commit to your branch. Your history stays as it was, with the merge recorded on top.

### Rebase (cleaner history)

```bash
git checkout my-changes
git rebase main
git push --force-with-lease
```

This replays your commits on top of his latest code, so it looks as if you started from his newest version. It rewrites your branch's history, which is why it needs a force push. Rebase is fine on a branch only you use.

### Conflicts

If you and Wolfgang changed the same lines, git stops and marks those spots in the files. You edit them to what you want, then `git add` the files and run `git merge --continue` (or `git rebase --continue`). Keeping your changes small and focused makes conflicts rarer.

## The routine

1. `git fetch upstream`, then fast-forward `main` and push it to your fork.
2. Merge (or rebase) `main` into your branch and test.
3. Run `bash packaging/install.sh` with your branch checked out to put it on the frame.

## Sending a change back to Wolfgang

If you'd like Wolfgang to take one of your changes, push the branch to your fork. Then open a pull request against his repo:

```bash
gh pr create --repo sapnho/Digital-Picture-Frame-Pi-2026
```
