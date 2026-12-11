#!/usr/bin/env python3
"""Start PyMathPad:  python main.py [fil.mpad|.sm|.xmcd|.mcdx]"""
import sys
from mathpad.gui import main

if __name__ == '__main__':
    sys.exit(main())
