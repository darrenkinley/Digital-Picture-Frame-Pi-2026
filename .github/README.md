# Darren's fork of picframe3

This is my own copy of [picframe3](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026),
Wolfgang Männel's picture frame software for the Raspberry Pi, with a few of my own
must have features. The branch to use is **`my-changes`**; `main` is
an untouched copy of Wolfgang's code.


## What my fork adds

| Version | Feature |
|---|---|
| +darren1 | Adds this file (.github/README.md) and instructions for running [picframe3](https://github.com/sapnho/Digital-Picture-Frame-Pi-2026) with my changes (README_my-changes.md) |
| +darren2 | A `config.yaml` in a picture folder changes the settings for the pictures in it |
| +darren3 | "1 of N" order: one picture at random from every N, then repeat, go back to normal, or stop |
| +darren4 | A simple page for phones at `/lite/` |
| +darren5 | Short names (aliases) for long folder names, also written in the caption |
| +darren6 | Claude.ai PROMPT files that rebuild teh fork |
| +darren7 | Saving a folder's own settings from the Settings page, next to the global ones |

A version such as `3.39.0+darren7` means Wolfgang's 3.39.0 with my features up
to +darren7.

## Read more

- [README_my-changes.md](../README_my-changes.md): my notes on the fork, how I
  keep it up to date, and how to install it on the frame
- [README-PROMPT.txt](../README-PROMPT.txt): how the fork is rebuilt on each
  new release of Wolfgang's code
- [README.md](../README.md): Wolfgang's own README, the full manual for
  picframe3
