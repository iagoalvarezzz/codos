# Arranca el ejecutable, comprueba que sigue vivo y que crea sus datos, y captura la pantalla.
$ErrorActionPreference = "Stop"
$app = Start-Process "dist\Concentracion\Concentracion.exe" -PassThru
Start-Sleep -Seconds 12
if ($app.HasExited) { throw "La aplicación se cerró sola con código $($app.ExitCode)" }

Add-Type -AssemblyName System.Windows.Forms, System.Drawing
$area = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
$imagen = New-Object System.Drawing.Bitmap $area.Width, $area.Height
[System.Drawing.Graphics]::FromImage($imagen).CopyFromScreen($area.Location, [System.Drawing.Point]::Empty, $area.Size)
$imagen.Save("$PWD\captura.png")

Stop-Process -Id $app.Id
$datos = "$env:LOCALAPPDATA\Concentracion\concentracion.db"
if (-not (Test-Path $datos)) { throw "No se ha creado $datos" }
Write-Output "Arranca y crea $datos"
