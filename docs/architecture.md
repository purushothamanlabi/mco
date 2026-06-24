# MyLang Compiler Architecture

## Target

The MVP targets Windows x64 only. A successful compilation produces a valid
PE32+ executable with no dependency on the compiler process, Python, GCC, or a
C runtime.

## Pipeline

1. The lexer converts source text into typed tokens.
2. The parser builds the MyLang AST and preserves left-to-right expressions.
3. Semantic analysis validates declarations, names, and types.
4. Native lowering assigns every variable an eight-byte stack slot and attaches
   resolved expression types to output operations.
5. The x86-64 backend emits machine code directly into a `.text` section.
6. The PE writer builds `.text`, `.rdata`, `.data`, and `.idata` sections, PE32+
   headers, and a `Kernel32.dll` import table.

## Native Runtime

Generated programs use a minimal embedded runtime:

- `WriteFile` writes bytes to the standard output handle returned by
  `GetStdHandle`.
- Signed 64-bit integers are converted to decimal in machine code.
- MyLang floats use IEEE-754 double arithmetic and print with six digits after
  the decimal point.
- Strings are UTF-8, NUL-terminated data stored in `.rdata`.
- The entry point exits through `ExitProcess(0)`.

## Calling Convention

The backend follows the Windows x64 calling convention at imported function
boundaries: integer arguments use `RCX`, `RDX`, `R8`, and `R9`; floating-point
values use XMM registers; calls reserve 32 bytes of shadow space; and stack
frames are 16-byte aligned.
