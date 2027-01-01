#!/usr/bin/env python3
"""Native entrypoint for the grouped-disclosure structural alternative."""

import sys

sys.dont_write_bytecode = True

import native


if __name__ == "__main__":
    native.main(["--variant", "grouped-disclosure", *sys.argv[1:]])
