[Setup]
AppId={{8F3C1D6A-4B7E-4C2A-9E51-7A2D3B6C0F14}
AppName=CellHub
AppVersion=1.2.4
AppVerName=CellHub 1.2.4
AppPublisher=CellHub
AppPublisherURL=https://github.com/cellonty/CellHub
AppSupportURL=https://github.com/cellonty/CellHub/issues
AppUpdatesURL=https://github.com/cellonty/CellHub/releases
VersionInfoVersion=1.2.4.0
VersionInfoProductVersion=1.2.4
VersionInfoProductName=CellHub
VersionInfoCompany=CellHub
VersionInfoDescription=CellHub - Rocket League Map Manager
VersionInfoCopyright=Copyright (c) 2026 CellHub
DefaultDirName={autopf}\CellHub
DefaultGroupName=CellHub
DisableProgramGroupPage=yes
LicenseFile=LICENSE
OutputDir=installer_output
OutputBaseFilename=CellHubSetup-1.2.4
SetupIconFile=assets\logo.ico
UninstallDisplayIcon={app}\CellHub.exe
UninstallDisplayName=CellHub
Compression=lzma2
SolidCompression=yes
WizardStyle=modern dark includetitlebar
ShowLanguageDialog=yes
WizardImageFile=installer_assets\wizard_large.png
WizardSmallImageFile=installer_assets\wizard_small.png
WizardImageBackColor=$0B0D12
WizardSmallImageBackColor=$0F1520
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog commandline
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
UsePreviousGroup=yes
UsePreviousTasks=yes
UsePreviousSetupType=yes
UsePreviousLanguage=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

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
