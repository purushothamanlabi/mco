# MyLang Native Compiler

MyLang compiles `.mco` files directly into 64-bit Windows PE executables. The
generated programs do not require Python, GCC, an assembler, a linker, or a C
runtime.

## User Installation

Download the release installer named `MyLangCompiler-Setup-<version>.exe` and
run it. The installer places `mylangc.exe` in the selected installation folder
and creates a Start Menu shortcut.

Run the compiler from the installation directory, or add that directory to your
user `PATH` and then compile a program with:

```powershell
& "${env:ProgramFiles}\MyLang Compiler\mylangc.exe" C:\path\to\program.mco
```

The compiler writes `program.exe` beside `program.mco`.

## Developer Setup

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
python -m mylang examples\hello.mco
```

## Release Build

```powershell
.\scripts\build_release.ps1
```

This produces `release\portable\mylangc.exe`. To also produce the Windows
installer, install Inno Setup 6 and run:

```powershell
.\scripts\build_release.ps1 -Installer
```

## Supported Language

The MVP supports typed `int`, `float`, and `str` declarations, left-to-right
numeric arithmetic, and `log(...)`. See [the language specification](docs/language-spec.md).

## Release Requirements

- Build releases on Windows x64.
- Test the installer on a clean Windows x64 machine before publishing.
- Choose and add an explicit software license before public release.
