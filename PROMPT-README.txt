PROMPT-README.txt: the prompts that rebuild Darren's fork of picframe3
======================================================================

WHAT THE PROMPTS ARE FOR
------------------------
picframe3 is Wolfgang Männel's picture frame software
(https://github.com/sapnho/Digital-Picture-Frame-Pi-2026). Darren's fork
(https://github.com/darrenkinley/Digital-Picture-Frame-Pi-2026) adds a few
features that Wolfgang decided not to take into his own code.

Each PROMPT-*.txt is a set of instructions for Claude Code that adds one of
Darren's features to a clean copy of Wolfgang's latest release. They describe
what the feature does, not which lines to change, so they keep working when
his code moves on. Each one points Claude to the commits in Darren's fork
where the feature first appeared, to use as a guide.

THE PROMPTS, IN THE ORDER TO APPLY THEM
---------------------------------------
Each one ends by setting the version to <Wolfgang's version>+darrenN, for
example 3.40.0+darren3, and making one commit once Darren has
tested it.

  1. PROMPT-document-my-changes.txt  -> +darren1
     Adds README_my-changes.md: Darren's notes on the fork, the list of his
     features, how to rebuild the fork on a new release, how to install it on
     the frame, and how to check which version is running. It also brings
     along the prompt files themselves, so every build carries the
     instructions for the next one. No program code changes.

  2. PROMPT-per-directory-configs.txt  -> +darren2
     A config.yaml placed in a picture folder changes the settings for the
     pictures in that folder and the folders below it, for example a shorter
     interval or another mat style for one holiday. The deepest file wins. The
     playlist order follows the folder selected in "Show only this subfolder".
     The Settings page shows which file set a value. The frame never writes
     into picture folders (until feature 6).

  3. PROMPT-Order_1ofN.txt  -> +darren3
     A new picture order, "1 of N". The pictures are sorted by folder and
     name, and one is picked at random from every N in a row. At the end of
     the list the frame can start again (1_of_N_repeat), go back to the
     normal settings, or say so and switch the screen off (1_of_N_then_stop)
     until something else is picked. Works best with feature 2 applied
     first, so a folder's config.yaml can ask for it.

  4. PROMPT-HTML-lite.txt  -> +darren4
     A simple web page for phones at /lite/: the picture, Previous / Pause /
     Next, the folder, brightness, caption, screen off, Restart, Shutdown and
     the Pacing settings. Phones opening the frame's address are sent there
     automatically. The page lives in ~/.config/picframe3/lite so it can be
     edited without reinstalling. /index.html is always the full page.

  5. PROMPT-directory-aliases.txt  -> +darren5
     Short names for long folder names ("Maui" for "2024/20241102 - Maui").
     Picking an alias from a menu selects that folder. Aliases are edited in
     the Library settings, and the menu is on the full page and, if feature 4
     is there, on the lite page. A "Folder alias" caption element writes the
     alias holding the picture, optionally with its sub-folder path
     ("2019 Maui / Darrens phone").

  6. PROMPT-per-directory-configs-saving.txt  -> +darren7
     The Settings page can save a folder's own config.yaml. On the Pacing,
     Framing (their "More" settings included), Captions, Video and Screen
     pages, every setting a folder may change gets two columns: the global
     value (the main config.yaml) and the local one, for the selected
     folder or, with "Use only Folder Aliases" on, the selected folder
     alias. The two memory limits for large pictures stay global. "Save
     global settings" and "Save folder settings" write one or the other. A
     setting set deeper down, in a sub-folder's own file, is pointed out.
     Needs feature 2.

Apply them in this order. Features 3 to 6 check whether the earlier ones
are present and skip the parts that need them, but the full set is only
tested in order.

On my-changes the prompt files themselves were added as +darren6 (version
3.39.0+darren6), before feature 6. In a rebuild they come in with prompt 1
instead, so there is no separate step for them, and a full rebuild ends at
+darren7.


HOW TO APPLY THEM TO A NEW RELEASE OF WOLFGANG'S CODE
-----------------------------------------------------
From inside ~/bin/Digital-Picture-Frame-Pi-2026:

1. Get Wolfgang's new release and keep main as an untouched copy of his:

     git fetch upstream --tags
     git checkout main
     git merge --ff-only upstream/main
     git push origin main

2. Start a new branch from his release (replace 3.40.0 with his version; if
   he hasn't tagged it, use upstream/main instead of v3.40.0):

     git checkout -b darren-3.40.0 v3.40.0

3. Copy the prompt files in from the previous build branch (my-changes, or
   the last darren-* branch):

     git checkout my-changes -- PROMPT-README.txt 'PROMPT-*.txt'

4. Start Claude Code in this folder and give it one prompt at a time, in
   order. For example:

     Apply PROMPT-document-my-changes.txt

   Wait for it to finish, then check its report:
     - did it list the testing needed, and leave the changes uncommitted?
     - did the tests pass (or did it explain failures that also happen in
       Wolfgang's own code)?
     - is the version right?  grep version pyproject.toml
   Do the testing it lists. If something is wrong, tell Claude and test
   again. When you're satisfied, tell Claude that testing is complete, so it
   can make the commit. Then do the next one:

     Apply PROMPT-per-directory-configs.txt
     Apply PROMPT-Order_1ofN.txt
     Apply PROMPT-HTML-lite.txt
     Apply PROMPT-directory-aliases.txt
     Apply PROMPT-per-directory-configs-saving.txt

   A fresh Claude Code session (or /clear) for each prompt keeps it focused.

5. Back the branch up to your fork, and put it on the frame:

     git push -u origin darren-3.40.0
     bash packaging/install.sh

   picframe3 --version should now say 3.40.0+darren7.

If git refuses the push with a message about the "workflow" scope, Wolfgang
changed a file in .github/workflows. Run this once and push again:

     gh auth refresh -h github.com -s workflow


WHEN A PROMPT NO LONGER FITS
----------------------------
If Wolfgang has changed something big (as he did with the Settings page in
3.33.0), Claude may not be able to fit a feature in the same way. The prompts
tell it to say so and ask rather than guess. When that happens, work out the
new approach with Claude, then have it update the PROMPT file to match, and
commit the updated file on the build branch. The next build then starts from
the improved instructions.

To change a feature, or add a new one, edit or add a PROMPT file the same
way. A new feature goes at the end of the list, both here and in
README_my-changes.md, and gets the next number after the last one used.


WHERE THE ORIGINAL CODE IS
--------------------------
The prompts refer to commits in Darren's fork. They can be read with:

The first/bootstrap rebuild of Darren's fork using this revised procedure is
identified by having only a main branch, Wolfgang's upstream, and a single
my-changes branch.

The first/bootstrap rebuild should use

  git remote add darren /home/darrenk/bin/Digital-Picture-Frame-Pi-2026-COMPLETE

and subsequent rebuilds should use

  git remote add darren https://github.com/darrenkinley/Digital-Picture-Frame-Pi-2026.git
  
and both the first/bootstrap rebuild and subsequent rebuilds use

     git fetch darren
     git show <commit>

The last merged version of all the features is the branch my-changes at
3.41.0+darren7 (commit 094c1b3), in the local folder
~/bin/Digital-Picture-Frame-Pi-2026-COMPLETE. Keep that folder: the prompts
use it as their reference, and it is no longer on GitHub.
