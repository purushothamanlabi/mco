#define MyLangVersion "0.1.0"

[Setup]
AppId={{F75594A3-3371-4B8A-9030-99159E6A7B0B}
AppName=MyLang Native Compiler
AppVersion={#MyLangVersion}
AppPublisher=MyLang Contributors
DefaultDirName={autopf}\MyLang Compiler
DefaultGroupName=MyLang Native Compiler
DisableProgramGroupPage=yes
OutputDir=..\release\installer
OutputBaseFilename=MyLangCompiler-Setup-{#MyLangVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=MyLang Native Compiler

[Files]
Source: "..\release\portable\mylangc.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\MyLang Native Compiler"; Filename: "{app}\mylangc.exe"; Parameters: "--help"
Name: "{autoprograms}\MyLang Native Compiler\Uninstall MyLang Native Compiler"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\mylangc.exe"; Parameters: "--help"; Description: "Open MyLang compiler help"; Flags: postinstall nowait skipifsilent
