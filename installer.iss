[Setup]
AppId={{8F3C1D6A-4B7E-4C2A-9E51-7A2D3B6C0F14}
AppName=CellHub
AppVersion=1.2.3
AppVerName=CellHub 1.2.3
AppPublisher=CellHub
AppPublisherURL=https://github.com/cellonty/CellHub
AppSupportURL=https://github.com/cellonty/CellHub/issues
AppUpdatesURL=https://github.com/cellonty/CellHub/releases
DefaultDirName={autopf}\CellHub
DefaultGroupName=CellHub
DisableProgramGroupPage=yes
LicenseFile=LICENSE
OutputDir=installer_output
OutputBaseFilename=CellHubSetup-1.2.3
SetupIconFile=assets\logo.ico
UninstallDisplayIcon={app}\CellHub.exe
UninstallDisplayName=CellHub
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\CellHub\CellHub.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\CellHub\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\CellHub"; Filename: "{app}\CellHub.exe"
Name: "{group}\{cm:UninstallProgram,CellHub}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CellHub"; Filename: "{app}\CellHub.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CellHub.exe"; Description: "{cm:LaunchProgram,CellHub}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

