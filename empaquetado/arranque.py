"""Punto de entrada para PyInstaller, que no admite importaciones relativas."""

import sys

from concentracion.__main__ import main

sys.exit(main())
