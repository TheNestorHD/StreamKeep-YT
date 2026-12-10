#define AppName "StreamKeep YT"
#define AppVersion "0.1.0"
[Setup]
AppId={{7E20B978-942F-4FE0-9AF2-69CDB42F134C}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=StreamKeep-YT contributors
AppPublisherURL=https://github.com/TheNestorHD/StreamKeep-YT
DefaultDirName={localappdata}\Programs\StreamKeep-YT
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\out
OutputBaseFilename=StreamKeep-YT-{#AppVersion}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\StreamKeep-YT.exe
CloseApplications=yes
RestartApplications=no
LicenseFile=..\LICENSE
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
Name: "startup"; Description: "Abrir StreamKeep YT al iniciar sesión"; Flags: unchecked
[Files]
Source: "..\build-output\StreamKeep-YT\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\StreamKeep YT"; Filename: "{app}\StreamKeep-YT.exe"
Name: "{group}\{cm:UninstallProgram,StreamKeep YT}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\StreamKeep YT"; Filename: "{app}\StreamKeep-YT.exe"; Tasks: desktopicon
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "StreamKeep-YT"; ValueData: """{app}\StreamKeep-YT.exe"""; Flags: uninsdeletevalue; Tasks: startup
[Run]
Filename: "{app}\StreamKeep-YT.exe"; Description: "{cm:LaunchProgram,StreamKeep YT}"; Flags: nowait postinstall skipifsilent
