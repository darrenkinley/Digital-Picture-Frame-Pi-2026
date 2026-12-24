# My picture frame journey

I started my picture frame journey in December 2024 with Geek Toolkit's Dynaframe Pro, a subscribed closed source project built on .NET that required 32-bit Raspberry Pi OS Bullseye/Buster.  It had more features than I needed, was missing some that I wanted and the project stalled when a complete rewrite was needed for Raspberry Pi 5 hardware and more modern 64-bit Linux. There was also the issue of an unsightly computer monitor sitting in our living room so my Dynaframe build was moth balled.

Dynaframe Pro is now available for the RPi 5, we have even more photos sitting on a computer that we never look at and more acceptable wall mount frame TVs are now available. It's time to revisit this project but using something open source that can be tweaked to my liking.

I investigated [Picframe](https://picframe.github.io/) and [PictureFrame powered by pi3d](https://github.com/helgeerbe/picframe) before discovering [sapnho Wolfgang Männel's](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026) amazing picframe rewrite.

My fork of Wolfgang's project has the following changes, to my liking;

  - per directory configuration settings
  - Order: "1 of N" with repeat/stop following set
  - directory aliases, which can also be written in the caption ("2019 Maui / Darrens phone")
  - HTML lite interface
  - README_my-changes.md
  - README-PROMPT.txt and the PROMPT-*.txt files that rebuild the fork on a new release (+darren6)
  - saving a folder's (or folder alias's) own settings from the Settings page, next to the global ones (+darren7)

I am not a programmer so Claude Opus 5.5 is doing the work under my guidance and helping me to apply Wolfgang's updates.

## Rebuilding the fork with the prompt files

From 3.39.0 on, the fork is no longer kept up to date by merging each new release of Wolfgang's code into `my-changes`. Instead, it is rebuilt on a clean copy of his release, one feature at a time. Each feature has a `PROMPT-*.txt` file of instructions for Claude Code.

[README-PROMPT.txt](README-PROMPT.txt) explains what the prompt files do, the order to apply them in, and the commands for each step of a rebuild. The sections below describe the older way, merging into `my-changes`.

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

# Installing picframe3 from the `my-changes` branch

It goes to the same place as the current install, and you launch it the same way. Running `bash packaging/install.sh` from the clone, with `my-changes` checked out, replaces the installed version. It doesn't install a second copy alongside.

## Where it's installed

The script sees a `pyproject.toml` one folder above itself, so it installs from the clone rather than from GitHub. It finds a working install already there and treats this as an update:

- **The installed code:** `~/.local/share/picframe3/venv/lib/python3.13/site-packages/picframe3/`, in the same virtual environment as before.
- **Your settings:** `~/.config/picframe3/config.yaml` is kept, and the setup questions aren't asked again.

pip copies the code into the virtual environment. The frame runs that copy, not the files in the clone. If you edit the clone later, re-run the installer to put the changes on the frame.

## How to launch it

- **The command:** `picframe3`, which is on your PATH. It's a link at `/usr/local/bin/picframe3` pointing to `~/.local/share/picframe3/venv/bin/picframe3`.
- **The frame service:** `picframe3@darrenk`, managed with `sudo systemctl start|stop|restart picframe3@darrenk`. It runs `~/.local/share/picframe3/venv/bin/picframe3 run`.

## What happens when you run the installer

- **The running frame:** if the service is running, the installer restarts it and the frame switches to the `my-changes` code straight away.
- **The version number:** stays the same unless you change it in `pyproject.toml`, so `picframe3 --version` won't show whether you're running your branch or Wolfgang's code.
- **The lite page:** the frame serves it from `~/.config/picframe3/lite`, which the installer leaves alone so your own edits there are kept. When a branch changes the page in `src/picframe3/lite/`, copy it over yourself, after keeping the old one:
  ```bash
  cp -a ~/.config/picframe3/lite ~/.config/picframe3/lite.$(date +%F)
  cp src/picframe3/lite/* ~/.config/picframe3/lite/
  ```
- **Going back:** check out `main` and run the installer again. Running `~/bin/install.sh` also goes back to Wolfgang's code, because it downloads his GitHub version.

# How to check which picframe3 is running

```bash
# Where the installed copy came from (your clone, or a /tmp download from GitHub)
cat ~/.local/share/picframe3/venv/lib/python3.13/site-packages/picframe3-*.dist-info/direct_url.json

# Which branch and commit the clone is on
git -C ~/bin/Digital-Picture-Frame-Pi-2026 log --oneline -1 --decorate

# When the frame last started (it should be after the install)
systemctl status picframe3@darrenk

# The installed version: a "+darren" suffix means it's built from my-changes
picframe3 --version
```

The version is set in two places, and both need the same `+darren` suffix:

- `version` in `pyproject.toml`
- `__version__` in `src/picframe3/__init__.py` (this is what `picframe3 --version` prints)
