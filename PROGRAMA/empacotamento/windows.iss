#define MyAppName "ESCRIBA"
#define MyAppVersion "2.1.0"
#define MyAppPublisher "Douglas Corrêa Cavasso"
[Setup]
AppId={{DD7F92D2-E375-482A-9B3D-085AC93AA2B7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/douglascorreacavasso/ESCRIBA
DefaultDirName={localappdata}\Programs\ESCRIBA
DefaultGroupName=ESCRIBA
DisableProgramGroupPage=yes
OutputDir=..\dist\installer
OutputBaseFilename=ESCRIBA-Setup-Windows-x64
SetupIconFile=escriba.ico
UninstallDisplayIcon={app}\ESCRIBA.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"
[Files]
Source: "..\dist\ESCRIBA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\ESCRIBA"; Filename: "{app}\ESCRIBA.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ESCRIBA"; Filename: "{app}\ESCRIBA.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\ESCRIBA.exe"; Description: "Abrir ESCRIBA"; Flags: nowait postinstall skipifsilent
