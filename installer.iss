; Inno Setup Script for Advanced Download Manager Pro
; Compiles the PyInstaller distribution in dist\adm_pro into a professional installer setup.

[Setup]
AppName=Advanced Download Manager Pro
AppVerName=Advanced Download Manager Pro v1.2
AppVersion=1.2
DefaultDirName={autopf}\ADM Pro
DefaultGroupName=Advanced Download Manager Pro
UninstallDisplayIcon={app}\adm_pro.exe
Compression=lzma2/max
SolidCompression=yes
OutputDir=.
OutputBaseFilename=ADM_Pro_Setup_v1.2
SetupIconFile=icon.ico
WizardStyle=modern
PrivilegesRequired=admin

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "arabic"; MessagesFile: "compiler:Languages\Arabic.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\ADM_Pro\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Advanced Download Manager Pro"; Filename: "{app}\ADM_Pro.exe"
Name: "{autodesktop}\Advanced Download Manager Pro"; Filename: "{app}\ADM_Pro.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\ADM_Pro.exe"; Description: "{cm:LaunchProgram,Advanced Download Manager Pro}"; Flags: nowait postinstall skipifsilent
