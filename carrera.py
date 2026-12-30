import re, pathlib
p = pathlib.Path("tests/test_windows.py"); t = p.read_text(encoding="utf-8")
a = "    clic(*punto())\n    qtbot.waitUntil(lambda: mini.plegado and mini._abierto == 0)\n"; assert t.count(a) == 1
t = t.replace(a, '''    def quien():
        e = user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(*punto())), windows.GA_ROOT); w = QWidget.find(e)
        n = ctypes.create_unicode_buffer(99); user32.GetWindowTextW(e, n, 99)
        return f"{n.value!r} mio={w is mini} del banco={w is banco.ventana.mini}"
    print("ZZ punto", punto(), "banco mini visible", banco.ventana.mini.isVisible(), v.geometry())
    t0 = time.monotonic()
    for espera in (0, 5, 20, 50, 100, 300, 600): qtbot.wait(espera); print("ZZ", round((time.monotonic() - t0) * 1000), "ms", quien(), "banco", banco.ventana.mini.isVisible())
    clic(*punto()); qtbot.wait(400); print("ZZ tras el clic", mini.plegado, mini._abierto, quien())
''')
p.write_text(t, encoding="utf-8")
