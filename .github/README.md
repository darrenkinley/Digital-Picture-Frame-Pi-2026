# Darren's fork of picframe3

This is my own fork of [picframe3](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026),
Wolfgang Männel's picture frame software for the Raspberry Pi, with a few of my own
must have features. The branch to use is the newer of `my-changes` and `darren-<version>`;
`main` is an untouched copy of Wolfgang's code.


## What my fork adds

| Version | Feature |
|---|---|
| +darren1 | Documentation; this brief README file (.github/README.md), detailed instructions for installing/running/modifying my fork (README_my-changes.md) and the Claude.ai PROMPT files that add these features to a clean copy of the code |
| +darren2 | Per-directory hierarchical configuration settings using local `config.yaml` files |
| +darren3 | Order: "1 of N" show one picture of N at random, repeat until finished, then start over or stop |
| +darren4 | A lite HTML page for operating picframe3 using our phones |
| +darren5 | Short names (folder alias) for much longer folder path names |
| +darren7 | Manage per-directory local settings (next to the global settings) |

A version such as `3.41.0+darren7` means Wolfgang's 3.41.0 with my features up
to +darren7. The number after `+darren` only goes up when I add a feature.


## Read more

- [README_my-changes.md](../README_my-changes.md): instructions to install/run/modify my fork
- [PROMPT-README.txt](../PROMPT-README.txt) and PROMPT-*.txt: Claude.ai prompts to add Darren's must have features
- [README.md](../README.md): Wolfgang's README, the full manual for picframe3
