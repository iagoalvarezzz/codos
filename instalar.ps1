# Instala Codos o lo pone al día. En PowerShell:
#   irm https://raw.githubusercontent.com/iagoalvarezzz/temporizador-concentracion/main/instalar.ps1 | iex
& {
    $ErrorActionPreference = "Stop"
    $ProgressPreference = "SilentlyContinue"  # con la barra, PowerShell descarga mucho más despacio
    $origen = "https://github.com/iagoalvarezzz/temporizador-concentracion/releases/latest/download"
    $instalador = Join-Path $env:TEMP "Codos-instalar.exe"

    Write-Host "Descargando Codos..."
    Invoke-WebRequest "$origen/Codos-instalar.exe" -OutFile $instalador -UseBasicParsing
    Write-Host "Instalando..."
    # Con -Wait esperaría también a que se cierre Codos, que se abre al terminar.
    $proceso = Start-Process $instalador "/SILENT" -PassThru
    $null = $proceso.Handle  # sin esto, Windows PowerShell pierde el código de salida
    $proceso.WaitForExit()
    Remove-Item $instalador -ErrorAction SilentlyContinue
    if ($proceso.ExitCode) {
        Write-Host "No se ha instalado (código $($proceso.ExitCode)). Lo que tenías sigue igual."
    } else {
        Write-Host "Listo. Codos está en el menú Inicio."
    }
}
