"""Punto de entrada para PyInstaller, que no admite importaciones relativas."""

import sys

# Edge lanza este mismo programa como puente y le pasa el origen de la extensión.
if any(argumento.startswith("chrome-extension://") for argumento in sys.argv[1:]):
    from concentracion.edge.puente import main
else:
    from concentracion.__main__ import main

sys.exit(main())
