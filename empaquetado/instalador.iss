; Instalador de Codos. Se compila con Inno Setup, después de PyInstaller:
;     ISCC /DVersion=X.Y.Z empaquetado\instalador.iss
; Instala para el usuario, sin permisos de administrador, y sirve también para actualizar.

[Setup]
AppId={{d350b393-5dbd-460f-9329-90896a3454fe}
AppName=Codos
AppVersion={#Version}
AppVerName=Codos {#Version}
DefaultDirName={localappdata}\Programs\Codos
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Nada que elegir: solo sale el botón «Instalar» y al acabar se abre Codos.
DisableWelcomePage=yes
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableFinishedPage=yes
; De cerrar Codos se encarga el código de abajo, que respeta una sesión en marcha.
CloseApplications=no
WizardStyle=modern
SetupIconFile=icono.ico
UninstallDisplayIcon={app}\Codos.exe
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=Codos-instalar

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[InstallDelete]
; Las bibliotecas de la versión anterior.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Codos\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autoprograms}\Codos"; Filename: "{app}\Codos.exe"

[Registry]
; Los escribe la aplicación. Aquí solo se quitan al desinstalar.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Concentracion"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\Codos.exe"; Flags: nowait

[Code]
const
  // Los mismos que en src/concentracion/sistema/windows.py y edge/__init__.py.
  TITULO = 'Concentracion.Receptor';
  WM_CERRAR = $8002;
  PUENTE = 'Software\Microsoft\Edge\NativeMessagingHosts\com.concentracion.puente';

function Abierta: Boolean;
begin
  Result := FindWindowByWindowName(TITULO) <> 0;
end;

function Cerrar: Boolean;
var
  Intentos, Codigo: Integer;
begin
  while Abierta do
  begin
    PostMessage(FindWindowByWindowName(TITULO), WM_CERRAR, 0, 0);
    Intentos := 0;
    while Abierta and (Intentos < 30) do
    begin
      Sleep(100);
      Intentos := Intentos + 1;
    end;
    if Abierta and (SuppressibleMsgBox('Codos está abierto. Si estás estudiando, termina la sesión.' + #13#10 +
      'Para salir: botón derecho en su icono, junto al reloj, y «Salir». Después, pulsa «Reintentar».', mbError, MB_RETRYCANCEL, IDCANCEL) = IDCANCEL) then
    begin
      Result := False;
      Exit;
    end;
  end;
  // Lo que queda son los puentes que lanza Edge, que solo pasan mensajes. Sin esta clave no
  // lanza otro a mitad de la copia. Codos la vuelve a escribir al arrancar.
  RegDeleteKeyIncludingSubkeys(HKCU, PUENTE);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Codos.exe', '', SW_HIDE, ewWaitUntilTerminated, Codigo);
  Result := True;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  if Cerrar then
    Result := ''
  else
    Result := 'Codos sigue abierto. No se ha cambiado nada.';
end;

function InitializeUninstall: Boolean;
begin
  Result := Cerrar;
end;
