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
his code moves on. PROMPT-rebuild-all.txt is different: it has Claude Code do
the whole rebuild alone. Each of the others points Claude to the commit in
Darren's fork that adds the feature to Wolfgang's 3.41.0, to use as a guide.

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
     instructions for the next one, and tools/picframe3-shown.py, a small
     script that lists when the frame was showing pictures. No program code
     changes.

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

There is no +darren6: in the old fork that number was used for the prompt
files themselves. In a rebuild they come in with prompt 1 instead, so there is
no separate step for them, and a full rebuild ends at +darren7.


TWO WAYS TO REBUILD
-------------------
Automatic: Claude Code does everything and reports afterwards. Start here.
Step by step: you apply one prompt at a time and test each feature before the
next one. Use this if the automatic way gets stuck, or if you want to follow
along. It is described in the next section.

For the automatic way, start from your newest build branch, with nothing
uncommitted (replace darren-3.46.0 with your newest darren-* branch):

     cd ~/bin/Digital-Picture-Frame-Pi-2026
     git checkout darren-3.46.0
     git status
     claude

and tell Claude:

     Apply PROMPT-rebuild-all.txt

Claude finds Wolfgang's newest release, makes the branch darren-<version>,
carries every feature over, tests and commits each one, and pushes the branch
to your fork. It leaves my-changes, the older darren-* branches and the frame
alone. It makes its best guess on small conflicts, and stops if a feature no
longer fits. Claude may still ask for permission to run commands, and it waits
until you answer, so choose the permission mode before you walk away.

When it's done, read its report, install the branch on the frame and do the
testing it lists. If something is wrong, tell Claude and have the fix committed
on the new branch, so the next rebuild carries it over too.


WHICH REBUILDS HAVE BEEN DONE
-----------------------------
  3.41.0+darren7  my-changes     step by step, each feature tested by Darren
  3.46.0+darren7  darren-3.46.0  automatic, 2026-12-29, without any input from
                                 Darren. All six features came over with a few
                                 small conflicts, and the automated tests
                                 showed no new failures. Darren then did some
                                 testing on the frame, and it appears to work
                                 correctly.


STEP BY STEP: APPLYING THEM TO A NEW RELEASE
--------------------------------------------
From inside ~/bin/Digital-Picture-Frame-Pi-2026:

1. Get Wolfgang's new release and keep main as an untouched copy of his:

     git fetch upstream --tags
     git checkout main
     git merge --ff-only upstream/main
     git push origin main

2. Start a new branch from his release (replace 3.40.0 with his version; if
   he hasn't tagged it, use upstream/main instead of v3.40.0):

     git checkout -b darren-3.40.0 v3.40.0

3. Copy the prompt files and the script in from the previous build branch
   (replace darren-3.46.0 with the last darren-* branch; my-changes doesn't
   have the script):

     git checkout darren-3.46.0 -- PROMPT-README.txt 'PROMPT-*.txt' tools/picframe3-shown.py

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
the improved instructions. An automatic rebuild stops at such a feature and
leaves the decision to you.

To change a feature, or add a new one, edit or add a PROMPT file the same
way. A new feature goes at the end of the list, both here and in
README_my-changes.md, and gets the next number after the last one used.


AFTER A REBUILD: POINTING THE PROMPTS AT THE NEW COMMITS
--------------------------------------------------------
The prompts keep working without this, as long as my-changes stays on GitHub.
Do it only when a rebuild has turned out better than the code the prompts point
to now, for example after a big change by Wolfgang. Tell Claude:

     Update the PROMPT files as PROMPT-README.txt describes

1. When: after every feature is tested, committed and pushed.
2. What to change: the commit IDs, the branch name and Wolfgang's version in
   each prompt's "REFERENCE IMPLEMENTATION", the list below, and notes that
   are no longer true. Check that the functions and files the prompts name
   exist in the new code.
3. What to leave alone: Darren's own edits, what each feature does, and the
   version number. This is not a feature, so +darrenN does not go up.
4. Back up the prompt files first, in ~/bin/BACKUPS. Show Darren every change,
   and commit and push only when he says so.


WHERE THE ORIGINAL CODE IS
--------------------------
The prompts refer to commits on the branch my-changes of Darren's fork on
GitHub: Wolfgang's 3.41.0 with all the features, one commit for each.

  +darren1  e4db6a1cbbc5  README_my-changes and the prompt files
  +darren2  44b305b161c9  per-directory-configs
  +darren3  f5cdf22516e8  Order_1ofN
  +darren4  1505d11ddd0b  HTML-lite
  +darren5  b1fd30de24d3  directory-aliases
  +darren7  959ba7e32d89  per-directory-configs-saving

The same features on Wolfgang's 3.46.0 are on the branch darren-3.46.0. An
automatic rebuild starts from the newest darren-* branch, not from my-changes.

  +darren1  9f72baa77fd2  README_my-changes and the prompt files
  +darren2  ba1594f75b60  per-directory-configs
  +darren3  445adade44ce  Order_1ofN
  +darren4  432c617afa74  HTML-lite
  +darren5  ceef41a9ab77  directory-aliases
  +darren7  d7182ac6fc38  per-directory-configs-saving

They can be read with:

     git fetch origin
     git show <commit>

Leave my-changes as it is: don't delete it, and don't rebase, squash or
force-push it, or the commits the prompts point to are lost. The same goes for
the newest darren-* branch, which the next automatic rebuild starts from.
Rebuilds go on new darren-<version> branches.
