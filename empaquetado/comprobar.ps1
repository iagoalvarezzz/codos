# Arranca el ejecutable, comprueba que sigue vivo y que crea sus datos, y captura la pantalla.
$ErrorActionPreference = "Stop"
$app = Start-Process "dist\Codos\Codos.exe" -PassThru
Start-Sleep -Seconds 12
if ($app.HasExited) { throw "La aplicación se cerró sola con código $($app.ExitCode)" }

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$imagen = New-Object System.Drawing.Bitmap $area.Width, $area.Height
[System.Drawing.Graphics]::FromImage($imagen).CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
$imagen.Save("$PWD\captura.png")

# Abrirla otra vez debe mostrar la que ya hay, sin mensajes ni segunda ventana.
$segunda = Start-Process "dist\Codos\Codos.exe" -PassThru
if (-not $segunda.WaitForExit(15000)) { throw "La segunda apertura no ha terminado" }
if ($app.HasExited) { throw "La primera se ha cerrado al abrir la segunda" }

$exe = "$PWD\dist\Codos\Codos.exe"
python empaquetado\comprobar_puente.py $exe
if ($LASTEXITCODE) { throw "El ejecutable no hace de puente con la aplicación" }

Stop-Process -Id $app.Id
$app.WaitForExit()
# La carpeta conserva el nombre antiguo: ahí están los datos de quien ya la usaba.
$carpeta = "$env:LOCALAPPDATA\Concentracion"
$datos = "$carpeta\concentracion.db"
if (-not (Test-Path $datos)) { throw "No se ha creado $datos" }
Write-Output "Arranca y crea $datos"

# Con Edge ya conectado, cada arranque debe dejar al día la extensión y el registro.
$clave = "HKCU:\Software\Microsoft\Edge\NativeMessagingHosts\com.concentracion.puente"
Remove-Item $clave -ErrorAction SilentlyContinue
$orden = "INSERT INTO ajuste (clave, valor) VALUES ('edge', '1')"
python -c "import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.execute(sys.argv[2]); c.commit()" $datos $orden
$app = Start-Process $exe -PassThru
Start-Sleep -Seconds 8
Stop-Process -Id $app.Id
$app.WaitForExit()
$manifiesto = Get-Content (Get-ItemPropertyValue $clave "(default)") -Raw -Encoding utf8 | ConvertFrom-Json
if ($manifiesto.path -ne $exe) { throw "El puente apunta a $($manifiesto.path)" }
foreach ($nombre in "manifest.json", "fondo.js", "bloqueada.html", "icono.png") {
    if (-not (Test-Path "$carpeta\extension\$nombre")) { throw "Falta $nombre en la extensión" }
}
Write-Output "Deja preparada la conexión con Edge"
