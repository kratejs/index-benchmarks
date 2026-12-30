"""Provide a single entry point for new measurements and published replays."""
import sys

from tools.lab.cli import main

if __name__ == "__main__":
    if sys.argv[1:2] == ["replay"]:
        from .replay import replay

        replay(sys.argv[2:])
    else:
        main()
