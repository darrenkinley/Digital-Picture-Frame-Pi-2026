# My picture frame journey

My picture frame journey started two years ago with Geek Toolkit's Dynaframe Pro, a subscribed closed source project built on .NET requiring a 32-bit Raspberry Pi OS Bullseye/Buster.  It had more features than I needed, was missing some that I wanted and the project stalled when a complete rewrite was needed for Raspberry Pi 5 hardware and more modern 64-bit Linux. There was also the issue of an unsightly computer monitor sitting in our living room so my Dynaframe build was moth balled.

[Dynaframe Pro](https://geek-toolkit.com/) is now available for the RPi 5, we have even more photos sitting on a computer that we never look at and more acceptable wall mount frame TVs are now available. It's time to revisit this project but using an open source project that can be tweaked to my liking.

I investigated [Picframe](https://picframe.github.io/) and [PictureFrame powered by pi3d](https://github.com/helgeerbe/picframe) before discovering Wolfgang Männel's amazing [picframe3](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026) rewrite.

My fork of Wolfgang's project has the following must have features for my collection;

  - README_my-changes.md (this file)
  - Per-folder hierarchical configuration settings using local `config.yaml` files
  - View/modify global and per-folder configuration settings
  - Use of friendly folder aliases to replace (longer) folder path names
  - Order: "1 of N" with repeat/stop options afterwards
  - HTML lite interface
  - PROMPT-README.txt and the PROMPT-*.txt files that rebuild the fork on a new release

So, 99% Wolfgang's work and 1% mine to add these missing features.

# My changes

| Version | Prompt file | What it adds |
|---|---|---|
| +darren1 | [PROMPT-document-my-changes.txt](PROMPT-document-my-changes.txt) | This README, the prompt files and the script [tools/picframe3-shown.py](tools/picframe3-shown.py) |
| +darren2 | [PROMPT-per-directory-configs.txt](PROMPT-per-directory-configs.txt) | A `config.yaml` in a picture folder changes the settings for the pictures in it |
| +darren3 | [PROMPT-Order_1ofN.txt](PROMPT-Order_1ofN.txt) | "1 of N" order: one picture at random from every N, repeat, go back to normal or stop when done |
| +darren4 | [PROMPT-HTML-lite.txt](PROMPT-HTML-lite.txt) | A simple page for phones at `/lite/` |
| +darren5 | [PROMPT-directory-aliases.txt](PROMPT-directory-aliases.txt) | Short names (aliases) for long folder names |
| +darren7 | [PROMPT-per-directory-configs-saving.txt](PROMPT-per-directory-configs-saving.txt) | Save a folder's (or folder alias's) own settings from the Settings page |

The version number is `<Wolfgang's version>+darrenN`, where N is the last fork feature included. For example, `3.41.0+darren3` is Wolfgang's 3.41.0 with my features up to "1 of N". N only goes up when I add a feature, never for a new release of Wolfgang's.

There is no +darren6 step in a rebuild. That number was used for the prompt files, which now come in with +darren1.

# Installing and running my fork

The easiest way to install/run my fork is as follows;

  1. clone my github.com repo
     ```
     darrenk@frame:~ $ gh repo clone darrenkinley/Digital-Picture-Frame-Pi-2026
     Cloning into 'Digital-Picture-Frame-Pi-2026'...
     remote: Enumerating objects: 2287, done.
     remote: Counting objects: 100% (382/382), done.
     remote: Compressing objects: 100% (105/105), done.
     remote: Total 2287 (delta 303), reused 312 (delta 270), pack-reused 1905 (from 1)
     Receiving objects: 100% (2287/2287), 5.40 MiB | 7.76 MiB/s, done.
     Resolving deltas: 100% (1620/1620), done.
     remote: Enumerating objects: 74, done.
     remote: Counting objects: 100% (74/74), done.
     remote: Compressing objects: 100% (20/20), done.
     remote: Total 74 (delta 53), reused 71 (delta 50), pack-reused 0 (from 0)
     Unpacking objects: 100% (74/74), 28.21 KiB | 272.00 KiB/s, done.
     From github.com:sapnho/Digital-Picture-Frame-Pi-2026
      * [new branch]      main       -> upstream/main
      * [new tag]         v3.38.0    -> v3.38.0
      * [new tag]         v3.39.0    -> v3.39.0
      * [new tag]         v3.41.0    -> v3.41.0
      * [new tag]         v3.39.1    -> v3.39.1
      * [new tag]         v3.39.2    -> v3.39.2
      * [new tag]         v3.40.0    -> v3.40.0
     ! Repository sapnho/Digital-Picture-Frame-Pi-2026 set as the default repository. To learn more about the default repository, run: gh repo set-default --help

     darrenk@frame:~ $ cd Digital-Picture-Frame-Pi-2026/
     darrenk@frame:~/Digital-Picture-Frame-Pi-2026 $ 
     ```
  1. run the installer (requires sudo/root privs)

     A fresh clone starts on `darren-3.46.0`, my newest branch with all the features. In an older clone, switch to it first:

     ```
     git fetch origin
     git checkout darren-3.46.0
     ```

     Then run the installer.
     I've already got it installed, re-running the installer is safe and tries to update it.

     ```
     darrenk@frame:~/Digital-Picture-Frame-Pi-2026 $ bash packaging/install.sh 
     picframe3 updater
        installed  picframe3 3.39.0+darren7
        updating from this source tree (/home/darrenk/Digital-Picture-Frame-Pi-2026)
        for user   darrenk
     
        The whole install can take several minutes on a Pi. Each slow step
        shows what it is doing and how long it has been at it.
     
     1/6  System packages
        ✓ finishing any interrupted package installs (0:01)
        ✓ refreshing the package lists (0:05)
        ✓ installing 20 system packages (0:03)
     
     2/6  Permissions
        ✓ darrenk is in video, render and input
     
     3/6  picframe3
        ✓ updating pip (0:03)
        ✓ installing picframe3 and its Python packages (0:10)
        ✓ picframe3 3.39.0+darren7 installed, 'picframe3' on your PATH
     
     4/6  Keeping your settings
        ✓ refreshing the service, permissions and date languages (0:07)
        ✓ /home/darrenk/.config/picframe3/config.yaml untouched
        Run 'picframe3 setup' to change any of your answers.
     
     5/6  The running frame
        restarting the frame…
        ✓ restarted picframe3@darrenk
     
     6/6  Checking
     picframe3 3.39.0+darren7  ·  python 3.13.5
     
      ✓ configuration  /home/darrenk/.config/picframe3/config.yaml
        /dev/dri/card1: HDMI-A-1 1920x1080@60.00Hz
      ✓ DRM display  1 connected output(s)
      ✓ access to /dev/dri/card0
      ✓ access to /dev/dri/card1
      ✓ access to /dev/dri/renderD128
      ✓ OpenGL ES  OpenGL ES 3.1 Mesa 26.2.8-1~bpo13+0~rpt1 on V3D 4.2.14.0
      ✓ image decoding  Pillow 12.3.0, libjpeg_turbo, webp, raqm
      ✓ HEIC/HEIF support
      ✓ video playback  GStreamer
          → this board plays video up to 1080p; 4K stutters (no 4K H.264 decoder, and not enough memory bandwidth for a 33 MB frame thirty times a second). 4K wants a Pi 5.
      ✓ fonts
      ✓ fonts for CJK, Thai and Indic captions  none installed: those scripts would show as empty boxes
      ✓ picture folder ~/Pictures_Shared
      ✓ photo index  39878 files, 39588 KiB at /home/darrenk/.local/share/picframe3/library.db3
      ✓ CPU temperature  54.0 °C
      ✓ power supply  no undervoltage recorded
      ✓ free space on /home/darrenk/Pictures_Shared  7.2 GiB free (97% used)
      ✓ network  192.168.1.254 via eth0
      ✓ may mend its own connection  polkit rule installed and polkit knows the action
      ✓ may restart the Pi  polkit allows it
      ✓ journal kept across restarts  on disk
      ✓ may power the Pi off  polkit rule installed and polkit knows the action
      ✓ keyboard and touch devices  4 of 4 readable
      ✓ web interface
      ✓ MQTT / Home Assistant
      ✓ keyboard & touch input
      ✓ GPIO buttons
     
     All good.
     
     Updated: picframe3 3.39.0+darren7 → picframe3 3.39.0+darren7
     
        picframe3 scan                    index your pictures
        sudo systemctl start picframe3@darrenk
        journalctl -u picframe3@darrenk -f    watch what it is doing
     
        Re-run this installer any time to update.
        picframe3 setup       change the answers
        picframe3 uninstall   stop and remove the service (keeps your pictures)
     ```

  1. Check the version and that it's running.

     ```
     darrenk@frame:~/Digital-Picture-Frame-Pi-2026 $ picframe3 --version
     picframe3 3.39.0+darren7
     
     darrenk@frame:~/Digital-Picture-Frame-Pi-2026 $ sudo systemctl status picframe3@darrenk.service
     ● picframe3@darrenk.service - picframe3 digital picture frame
          Loaded: loaded (/etc/systemd/system/picframe3@.service; enabled; preset: enabled)
          Active: active (running) since Thu 2026-12-24 20:56:24 MST; 5min ago
      Invocation: df46c1c0806140d59b2dfd3d052ce663
            Docs: https://github.com/sapnho/Digital-Picture-Frame-Pi-2026
         Process: 6652 ExecStartPre=/usr/local/lib/picframe3/update-helper --recover darrenk (code=exited, status=0/SUCCESS)
        Main PID: 6658 (picframe3)
           Tasks: 7 (limit: 8795)
             CPU: 20.373s
          CGroup: /system.slice/system-picframe3.slice/picframe3@darrenk.service
                  └─6658 /home/darrenk/.local/share/picframe3/venv/bin/python3 /home/darrenk/.local/share/picframe3/venv/bin/picframe3 run
     
     Dec 24 20:57:27 frame picframe3[6658]: picframe3.slideshow: 1 of N has finished; switching the screen off
     Dec 24 20:57:27 frame picframe3[6658]: picframe3.app: display off
     ```

  1. Configure picframe3

     Point your laptop/workstation web browser at the picframe3 HTML interface, http://frame:9000/, to view/manage all picframe3 configuration settings.
     Use the lite HTML interface, http://frame:9000/lite/, to control what is being displayed using your phone.

  1. Security

     Hardening of the Raspberry Pi OS is beyond the scope of these instructions but should not be overlooked. 
     picframe3 itself should be setup to use https:// and and require a login, at the very least,
     and the version of Linux that you've chosen to run on your RPi should be hardening as per
     it's [CIS Benchmark, Debian Linux](https://www.cisecurity.org/benchmark/debian_linux) in my case.

# Modifying picframe3

I am not a programmer so Claude Opus 5.5 is doing the heavy lifting under my guidance;
I have a subscription for Claude Pro and I've installed Claude Code.

You first need to checkout and run either of [Wolfgang's picframe3](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026)
or [my own fork of it](https://github.com/darrenkinley/Digital-Picture-Frame-Pi-2026) as described above. Installing/running
Wolfgang's original code follows the same setup procedure as my fork.

Once you have it running and have played with it for a while you may want to add a new feature or tweak the behavior in some way.
To do that simply launch Claude Code and tell it what you want; describe a new feature, describe a change or ask a question.

```
darrenk@frame:~/Digital-Picture-Frame-Pi-2026 $ claude

 Claude Code v2.1.358
  Opus 5.6 with medium effort · Claude Pro
  ~/bin/Digital-Picture-Frame-Pi-2026

  ✉ You've got mail · a letter from the Claude Code team · /letter to open

❯ I want an HTML lite interface suitable for viewing on a phone. It should show the photo/video currently
  on display; have buttons Previous, Pause and Next; have a pull down menu allowing a different folder
  to be displayed; buttons to turn captions ON/OFF and the screen ON/OFF; buttons to Restart picframe3
  or Shutdown the system; it also needs limited Pacing settings including "Seconds per picture",
  "Transitions", "Transition length (s)", "Order"; a link back to the full settings page.
❯ Modify the HTML lite interface giving the buttons rounded edges like in the full HTML interface.
...
... Claude will go off to make the change and summarize what was done
...
❯ quit
```

"vibe programming" is that easy and while this is a very simple example, it is possible to have Claude
build much larger and more complicated projects that would take an entire team of programmers to write.

For each of my must have features; I created a new git branch, described what I wanted and let Claude
build it, installed and tested the new feature, told Claude about more needed changes and
repeated until I was satisfied; and finally told Claude to merge the branch into my active branch,
my-changes. When there was a ``git merge`` conflict Claude provided options to resolve the conflict
with it's own recommendation and let me choose which one to apply. I did start on one feature that
I later had second thoughts about and simply told Claude to delete the branch and return to my
my-changes branch.

While I was adding my own must have features, Wolfgang was also making changes of his own. In order to
bring in Wolfgang's latest fixes/features; I created a merge/upstream-<#.#.#> branch, had Claude merge
in Wolfgangs latest git commits letting him resolve conflicts, installed/tested and had Claude make
changes until I was happy; and only then merge the merge/upstream-<#.#.#> branch back into my own
my-changes branch.

With my changes finished and an unknown number of fixes/features Wolfgang may add, it occured to me
that it might be easier to re-apply my own changes to Wolfgang's latest release. I asked Claude
to look at our conversation history as well as the code itself and write a prompt for each of my features.

PROMPT-README.txt explains what the prompt files do, how to apply them to a checked out copy of 
Wolfgang's code, the order to apply them in, and the commands for each step of a rebuild.

  * PROMPT-README.txt
  * PROMPT-rebuild-all.txt (has Claude do the whole rebuild on its own)
  * PROMPT-document-my-changes.txt
  * PROMPT-per-directory-configs.txt
  * PROMPT-per-directory-configs-saving.txt
  * PROMPT-directory-aliases.txt
  * PROMPT-Order_1ofN.txt
  * PROMPT-HTML-lite.txt

Rebuilding picframe3 with my must have features using Claude's reverse engineering prompts
is an exercise for anyone curious enough with time to spare.

# Rebuilding the fork on a new release of Wolfgang's code

Start from a clean copy of Wolfgang's release, then have Claude Code add my features back, one prompt file at a time. [PROMPT-README.txt](PROMPT-README.txt) explains what the prompt files do, the order to apply them in, and the commands for each step of a rebuild.

`main` should stay an untouched copy of Wolfgang's `main`. Never commit to it.

There are two ways to do it: let Claude do the whole rebuild, or go step by step and test each feature as it is added.

## Automatic: Claude does the whole rebuild

An automated rebuild works. On 2026-12-29 Claude rebuilt my fork on Wolfgang's 3.46.0 without any input from me: all six features came over, and the automated tests showed no new failures. I have since tested it on the frame, and it appears to work correctly.

Start from the newest build branch (here `darren-3.46.0`) with nothing uncommitted:

```bash
cd ~/bin/Digital-Picture-Frame-Pi-2026
git checkout darren-3.46.0
git status
claude
```

Then tell Claude:

```
Apply PROMPT-rebuild-all.txt
```

Claude finds Wolfgang's newest release, makes a new `darren-<version>` branch, carries each feature over from the last build, tests and commits it, and pushes the branch to my fork. It doesn't touch the frame. At the end it reports any problems, the decisions it made and what to test. Then install the new branch on the frame (step 6 below) and do that testing.

## Step by step: one feature at a time

1. Get Wolfgang's new release, and bring `main` up to date:

   ```bash
   cd ~/bin/Digital-Picture-Frame-Pi-2026
   git fetch upstream --tags
   git checkout main
   git merge --ff-only upstream/main
   git push origin main
   ```

   `--ff-only` is a safety check: it refuses if your `main` has commits of its own.

2. Start a new build branch from his release. Replace `3.42.0` with his version number:

   ```bash
   git checkout -b darren-3.42.0 v3.42.0
   ```

   If he hasn't tagged the release, use `upstream/main` instead of `v3.42.0`.

3. Copy the prompt files and the script in from the previous build branch. Replace `darren-3.46.0` with your last `darren-<version>` branch (`my-changes` doesn't have the script):

   ```bash
   git checkout darren-3.46.0 -- PROMPT-README.txt 'PROMPT-*.txt' tools/picframe3-shown.py
   ```

4. Start Claude Code and give it one prompt file per run, in the order of the table above. For example:

   ```
   apply PROMPT-document-my-changes.txt
   ```

   Read Claude response, test out the new feature and optionally make changes, commit only when you are satisfied.

   ```bash
   git log --oneline -3
   grep '^version' pyproject.toml
   ```

5. Back the build branch up to your fork:

   ```bash
   git push -u origin darren-3.42.0
   ```

6. Install it on the frame. If you did the rebuild on another computer, first get the branch onto the frame, from inside the clone there:

   ```bash
   git fetch origin
   git checkout darren-3.42.0
   ```

   Then run the installer:

   ```bash
   bash packaging/install.sh
   ```

If a prompt no longer fits because Wolfgang changed something big, Claude should say so and ask rather than guess. Work out the new approach together, then have Claude update the prompt file and commit it on the build branch, so it's right for next time.

# Remotes

| Remote | Repository |
|---|---|
| `origin` | `darrenkinley/Digital-Picture-Frame-Pi-2026` (your fork) |
| `upstream` | `sapnho/Digital-Picture-Frame-Pi-2026` (Wolfgang's original) |

Wolfgang's repo is never affected by any of this. Your branches exist only here and in your fork.

When a release changes something in `.github/workflows`, `git push` to GitHub needs a token with the `workflow` scope. If git refuses the push and mentions that scope, run this once and push again:

```bash
gh auth refresh -h github.com -s workflow
```

# Installing picframe3 from a build branch

It goes to the same place as the current install, and you launch it the same way. Running `bash packaging/install.sh` from the clone, with your build branch checked out, replaces the installed version. It doesn't install a second copy alongside.

## Where it's installed

The script sees a `pyproject.toml` one folder above itself, so it installs from the clone rather than from GitHub. It finds a working install already there and treats this as an update:

- **The installed code:** `~/.local/share/picframe3/venv/lib/python3.13/site-packages/picframe3/`, in the same virtual environment as before.
- **Your settings:** `~/.config/picframe3/config.yaml` is kept, and the setup questions aren't asked again.

pip copies the code into the virtual environment. The frame runs that copy, not the files in the clone. If you edit the clone later, re-run the installer to put the changes on the frame.

## How to launch it

- **The command:** `picframe3`, which is on your PATH. It's a link at `/usr/local/bin/picframe3` pointing to `~/.local/share/picframe3/venv/bin/picframe3`.
- **The frame service:** `picframe3@darrenk`, managed with `sudo systemctl start|stop|restart picframe3@darrenk`. It runs `~/.local/share/picframe3/venv/bin/picframe3 run`.

## What happens when you run the installer

- **The running frame:** if the service is running, the installer restarts it and the frame switches to your build branch's code straight away.
- **The version number:** each prompt sets it, so `picframe3 --version` shows whether you're running a fork build (`+darren`) or Wolfgang's code.
- **The lite page:** in a build that has it (+darren4 or later), the frame serves it from `~/.config/picframe3/lite`. The installer puts the page there the first time, then leaves it alone so your own edits there are kept. When a branch changes the page in `src/picframe3/lite/`, copy it over yourself, after keeping the old one:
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

# The installed version: a "+darren" suffix means it's built from a fork branch
picframe3 --version
```

The version is set in two places, and both need the same `+darren` suffix:

- `version` in `pyproject.toml`
- `__version__` in `src/picframe3/__init__.py` (this is what `picframe3 --version` prints)

# How to check when the frame was showing pictures

Run this on the frame, from inside the clone. It lists how many pictures were last shown in each hour, and only reads the frame's library.

```bash
# The last day
python3 tools/picframe3-shown.py

# The last 3 days, including the hours with no pictures
python3 tools/picframe3-shown.py -d 3 -e
```

The frame only remembers the last time each picture was shown. A picture that has been shown again since counts only in the later hour, so older hours can look emptier than they were.
