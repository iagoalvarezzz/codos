"""La página de docs/ es a la vez una web y el guion que instala Codos desde PowerShell."""

import re
from pathlib import Path

RAIZ = Path(__file__).parents[1]
PAGINA = (RAIZ / "docs" / "index.html").read_text(encoding="utf-8")


def test_powershell_solo_ejecuta_la_linea_que_instala():
    assert PAGINA.startswith("<#")
    # El primer «#>» cierra el comentario: uno antes de tiempo ejecutaría la página.
    guion = PAGINA.split("#>", 1)[1].splitlines()
    ordenes = [linea for linea in guion if linea and not linea.startswith("#")]
    assert len(ordenes) == 1
    assert re.fullmatch(
        r"irm https://raw\.githubusercontent\.com/\S+/main/instalar\.ps1 \| iex", ordenes[0]
    )


def test_el_navegador_no_ensena_esa_linea():
    assert PAGINA.rstrip().endswith("-->")
    assert "irm" in PAGINA.rsplit("<!--", 1)[1]
