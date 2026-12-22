import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def banco(qtbot, tmp_path):
    from banco import Banco

    banco = Banco(qtbot, tmp_path / "prueba.db")
    yield banco
    banco.almacen.cerrar()
