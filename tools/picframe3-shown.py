#!/usr/bin/env python3
"""Was the frame showing photos?  Run this on the frame.

Lists, hour by hour, how many pictures were last shown in that hour.

    python3 tools/picframe3-shown.py         the last day
    python3 tools/picframe3-shown.py -d 3    the last 3 days
    python3 tools/picframe3-shown.py -e      also list the hours with no pictures

The frame only remembers the LAST time each picture was shown.  A picture that
has been shown again since counts only in the later hour, so older hours can
look emptier than they were.  It only reads the library, never changes it.
"""
import argparse
import os
import sqlite3
import sys
import time
from collections import Counter

DATABASE = "~/.local/share/picframe3/library.db3"
HOUR = "%a %Y-%m-%d %H:00"


def days(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if not 1 <= value <= 3650:
        raise argparse.ArgumentTypeError("give a whole number of days, 1 to 3650")
    return value


def main():
    parser = argparse.ArgumentParser(
        description="List how many pictures were last shown in each hour.",
        epilog="A picture shown again since counts only in the later hour.")
    parser.add_argument("-d", "--days", type=days, default=1, metavar="N",
                        help="how many days to look back (default: 1)")
    parser.add_argument("-e", "--empty", action="store_true",
                        help="also list the hours with no pictures")
    parser.add_argument("--db", default=DATABASE, metavar="FILE",
                        help="the frame's library (default: %(default)s)")
    args = parser.parse_args()

    path = os.path.abspath(os.path.expanduser(args.db))
    if not os.path.isfile(path):
        sys.exit(f"No library at {path}. Is this the frame?")

    now = time.time()
    start = now - args.days * 86400
    try:
        db = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=10)
        rows = db.execute("SELECT last_played FROM files WHERE last_played BETWEEN ? AND ?",
                          (start, now)).fetchall()
        db.close()
    except sqlite3.Error as err:
        sys.exit(f"Could not read {path}: {err}")

    shown = Counter(time.strftime(HOUR, time.localtime(when)) for (when,) in rows)

    # Walk through every hour; the empty ones are listed only with --empty.
    moment, previous = start, None
    while True:
        hour = time.strftime(HOUR, time.localtime(min(moment, now)))
        if hour != previous:
            count = shown[hour]
            if count:
                print(f"{hour}  {count:5d}")
            elif args.empty:
                print(f"{hour}      -")
            previous = hour
        if moment >= now:
            break
        moment += 900
    print(f"\n{len(rows)} pictures last shown in the last {args.days} day(s).")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:             # piped into head
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
