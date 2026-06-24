#define McoVersion "0.1.0"

[Setup]
AppId={{F75594A3-3371-4B8A-9030-99159E6A7B0B}
AppName=MCO Native Compiler
AppVersion={#McoVersion}
AppPublisher=MCO Contributors
DefaultDirName={autopf}\MCO Compiler
DefaultGroupName=MCO Native Compiler
DisableProgramGroupPage=yes
OutputDir=..\release\installer
OutputBaseFilename=MCOCompiler-Setup-{#McoVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=MCO Native Compiler

[Files]
Source: "..\release\portable\mco.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\MCO Native Compiler"; Filename: "{app}\mco.exe"; Parameters: "--help"
Name: "{autoprograms}\MCO Native Compiler\Uninstall MCO Native Compiler"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\mco.exe"; Parameters: "--help"; Description: "Open MCO compiler help"; Flags: postinstall nowait skipifsilent
