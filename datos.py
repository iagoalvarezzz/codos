import sqlite3
import sys

c = sqlite3.connect(sys.argv[1])
if len(sys.argv) > 2:
    c.execute("insert into asignatura (nombre, clave) values ('Fisica', 'fisica')")
    c.execute("insert into ajuste (clave, valor) values ('edge', '1')")
    c.commit()
else:
    print("ZZ asignaturas:", c.execute("select nombre from asignatura").fetchall(),
          "edge:", c.execute("select valor from ajuste where clave = 'edge'").fetchall())
