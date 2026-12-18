"""Validate the stable v9 application, media detector, VPN and transfer code."""
from argparse import ArgumentParser
from pathlib import Path
from verify_black8 import verify

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--cert")
    args = parser.parse_args()
    verify(args.apk, args.cert, version=9)
