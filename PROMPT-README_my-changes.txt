PROMPT: README_my-changes.md and the prompt files (fork feature +darren1)
=================================================================

You are working in a git clone of picframe3, Wolfgang Männel's digital picture
frame (https://github.com/sapnho/Digital-Picture-Frame-Pi-2026), checked out at
one of his releases. This is the first of Darren's fork features. It adds no
code, only Darren's notes about his fork and the prompts that rebuild it.

Order of the fork's features. Apply them one per run, in this order, each as
its own commit:
  1. README_my-changes   (+darren1)   <- this prompt
  2. Per-directory-configs (+darren2)
  3. Order_1ofN          (+darren3)
  4. HTML-lite           (+darren4)
  5. directory-aliases   (+darren5)
  6. per-directory-configs-saving (+darren7)


BACKGROUND
----------
Darren used to keep his features on a long-lived branch (my-changes) and merge
each new upstream release into it. Wolfgang declined to take the features
upstream, and the merges kept getting harder (for example, his 3.33.0 rewrite
of the settings page). So the fork is now rebuilt on each new upstream release
instead: start from a clean copy of his release, then apply one prompt file per
feature, in order. This README explains that, and the five PROMPT-*.txt files
travel with it.

Darren is not a programmer. Write for him: plain words, short steps,
commands he can paste.


WHERE TO GET THE CURRENT TEXT
-----------------------------
  git remote add darren https://github.com/darrenkinley/Digital-Picture-Frame-Pi-2026.git
  git fetch darren
  git show darren/my-changes:README_my-changes.md

Also take the five prompt files from the newest branch that has them. Look on
darren/my-changes first, then on the newest darren-* build branch:
PROMPT-README_my-changes.txt, PROMPT-Per-directory-configs.txt,
PROMPT-Order_1ofN.txt, PROMPT-HTML-lite.txt, PROMPT-directory-aliases.txt,
and README-PROMPT.txt, which explains them. If Darren has given you newer copies in the working folder, use those.


WHAT TO DO
----------
1. Put the five PROMPT-*.txt files and README-PROMPT.txt in the repository
   root, unchanged.

2. Write README_my-changes.md in the repository root, starting from the
   current text. It must have these parts, in this order:

   a. "My picture frame journey": keep Darren's own introduction word for word
      (Dynaframe Pro, Picframe, discovering Wolfgang's rewrite, "I am not a
      programmer so Claude ... is doing the work under my guidance"). If a
      sentence names a Claude model, keep the model name as written.

   b. "My changes": a table of the fork's features, one row each: the version
      suffix (+darren1 to +darren5, then +darren7), a one-line plain description, and the
      prompt file that adds it:
        +darren1  this README and the prompt files      PROMPT-README_my-changes.txt
        +darren2  a config.yaml in a picture folder changes the settings for
                  the pictures in it                     PROMPT-Per-directory-configs.txt
        +darren3  "1 of N" order: one picture at random from every N, then
                  repeat, go back to normal, or stop     PROMPT-Order_1ofN.txt
        +darren4  a simple page for phones at /lite/      PROMPT-HTML-lite.txt
        +darren5  short names (aliases) for long folders PROMPT-directory-aliases.txt
        +darren7  save a folder's (or folder alias's) own
                  settings from the Settings page        PROMPT-per-directory-configs-saving.txt
      Then say what the version number means: <Wolfgang's version>+darrenN,
      where N is the last fork feature included. N only goes up when Darren
      adds a feature, never for a new upstream release.

   c. "Rebuilding the fork on a new release of Wolfgang's code": the routine.
        git fetch upstream --tags
        git checkout -b darren-<version> v<version>      # e.g. darren-3.40.0
            (or upstream/main if he hasn't tagged it)
        # copy the PROMPT-*.txt files in from the previous build branch:
        git checkout <previous build branch> -- README-PROMPT.txt 'PROMPT-*.txt'
      Then give Claude Code each prompt file in turn ("apply
      PROMPT-Per-directory-configs.txt"), one per run, in the order in the
      table. Check each one's commit, the test results and the version
      number. Then:
        git push -u origin darren-<version>
        bash packaging/install.sh
      Mention that `main` should stay an untouched copy of Wolfgang's main,
      updated with `git merge --ff-only upstream/main` and pushed to origin.
      Note that if a prompt no longer fits because Wolfgang changed something
      big, Claude should say so and ask rather than guess, and the prompt file
      should then be updated and committed for next time.
      Link to README-PROMPT.txt here ([README-PROMPT.txt](README-PROMPT.txt))
      and say that it explains what the prompt files do, the order to apply
      them in, and the commands for each step of a rebuild.

   d. "Remotes": the table of origin (darrenkinley/...) and upstream
      (sapnho/...). Keep the note that Wolfgang's repo is never affected, and
      that `git push` to GitHub needs a token with the workflow scope when a
      release changes .github/workflows (gh auth refresh -h github.com -s workflow).

   e. "Installing picframe3 from a build branch": keep the current section's
      content (where it installs, the service picframe3@<user>, that the
      installer replaces the running install and restarts the service, going
      back by checking out main and re-running the installer). Replace
      "my-changes" with "your build branch". If the lite page is in this
      build, mention that the installer puts it in ~/.config/picframe3/lite
      the first time, and that edits there are kept.

   f. "How to check which picframe3 is running": keep the current commands,
      and say a "+darren" suffix in `picframe3 --version` means it's built
      from a fork branch. Keep the note that the version is set in both
      pyproject.toml and src/picframe3/__init__.py.

   g. A short "History" note: until 3.39.0 the features lived on my-changes
      and were merged with each release. The last merged build is
      darren/my-changes at 3.39.0+darren5, which is also where the prompts'
      reference implementations live.

   Use the actual user name and paths from the current text. Don't invent
   any.

   Also write .github/README.md, the page GitHub shows for the fork in place
   of Wolfgang's README.md (GitHub prefers .github/README.md; his README.md
   stays as it is). Keep it short: what the fork is, the table of features
   from b, what the version suffix means, and links to ../README_my-changes.md,
   ../README-PROMPT.txt and ../README.md. Start from the current copy:
     git show darren/my-changes:.github/README.md

3. Version: set <upstream version>+darren1 in both pyproject.toml and
   src/picframe3/__init__.py (for example 3.40.0+darren1).

4. Check: README_my-changes.md renders as clean GitHub Markdown, every command
   in it is correct for this repository, and `pytest -q` still runs (nothing
   in the code changed, so nothing should newly fail).

5. Commit as one commit: "README_my-changes and the prompts that rebuild the
   fork (+darren1)".
