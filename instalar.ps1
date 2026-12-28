# Instala Codos o lo pone al día. En PowerShell:
#   irm https://iagoalvarezzz.github.io/codos | iex
& {
    $ErrorActionPreference = "Stop"
    $ProgressPreference = "SilentlyContinue"  # con la barra, PowerShell descarga mucho más despacio
    $origen = "https://github.com/iagoalvarezzz/codos/releases/latest/download"
    $instalador = Join-Path $env:TEMP "Codos-instalar.exe"
    # La escribe el instalador. Quien use el zip no la tiene: para Windows, no está instalado.
    $ficha = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{d350b393-5dbd-460f-9329-90896a3454fe}_is1"
    function Version { (Get-ItemProperty $ficha -ErrorAction SilentlyContinue).DisplayVersion }

    $antes = Version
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
        return
    }
    $ahora = Version
    if (-not $antes) {
        Write-Host "Listo. Codos $ahora está instalado. Lo tienes en el menú Inicio."
    } elseif ($antes -ne $ahora) {
        Write-Host "Listo. Codos se ha actualizado de la $antes a la $ahora."
    } else {
        Write-Host "Codos ya estaba al día: tienes la $ahora, la última versión."
    }
}
