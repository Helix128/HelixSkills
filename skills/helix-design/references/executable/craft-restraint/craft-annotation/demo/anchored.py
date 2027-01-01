#!/usr/bin/env python3
"""Start the same original annotation shell in its anchored-editor arrangement."""

import sys

sys.dont_write_bytecode = True

import native


if __name__ == "__main__":
    native.main(default_variant="anchored-editor")
