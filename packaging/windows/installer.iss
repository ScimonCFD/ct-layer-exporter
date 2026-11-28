#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
[Setup]
AppId={{1620D916-69B8-4972-A55A-8D1903F67371}
AppName=CT Layer Exporter
AppVersion={#AppVersion}
AppPublisher=ScimonCFD
AppPublisherURL=https://github.com/ScimonCFD/ct-layer-exporter
AppSupportURL=https://github.com/ScimonCFD/ct-layer-exporter/issues
DefaultDirName={localappdata}\Programs\CT Layer Exporter
DefaultGroupName=CT Layer Exporter
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\..\dist\installer
OutputBaseFilename=CT-Layer-Exporter-{#AppVersion}-Windows-x64-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\CTLayerExporter.exe
CloseApplications=yes
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
[Files]
Source: "..\..\dist\CTLayerExporter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\CT Layer Exporter"; Filename: "{app}\CTLayerExporter.exe"
Name: "{autodesktop}\CT Layer Exporter"; Filename: "{app}\CTLayerExporter.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\CTLayerExporter.exe"; Description: "{cm:LaunchProgram,CT Layer Exporter}"; Flags: nowait postinstall skipifsilent
