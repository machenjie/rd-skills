#!/usr/bin/env python3
"""Refresh or check the tracked npx skills add distribution after scripts/build.py."""

import argparse
import sys

from skills_distribution import check_distribution, publish_distribution


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without writing")
    args = parser.parse_args()
    try:
        if args.check:
            check_distribution()
        else:
            publish_distribution()
    except (OSError, ValueError) as exc:
        print(f"sync-skills: ERROR: {exc}", file=sys.stderr)
        return 1
    print("sync-skills: skills/ matches the universal Runtime")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
