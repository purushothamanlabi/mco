# MyLang Language Specification

> This defines what your programming language looks like. This is your source of truth.

---

## 📛 Language Name

**MyLang** - files use the `.mco` extension.

---

## 🔤 Data Types (MVP — 3 only)

| Keyword | What it is | Example value |
|---------|-----------|---------------|
| `int`   | Whole number | `10`, `-3`, `0` |
| `float` | Decimal number | `3.14`, `-0.5` |
| `str`   | Text string | `"hello"` |

---

## 📝 Variable Declaration

Use the `let` keyword followed by the type, name, `=`, and value.

**Syntax:**
```
let <type> <name> = <value>
```

**Examples:**
```
let int age = 25
let float pi = 3.14
let str name = "Purushothaman"
```

**Rules:**
- Every variable **must** have a type (no type inference in MVP)
- Variable names: letters and underscores only, no numbers at start
- No semicolons needed (newline ends the statement)

---

## ➕ Math Operations

Supported operators: `+`, `-`, `*`, `/`

**You can use expressions in assignments:**
```
let int x = 10
let int y = 5
let int result = x + y
let float area = 3.14 * 10.0
```

**Rules:**
- Operations only between same types (int op int, float op float)
- No operator precedence in MVP — use left-to-right evaluation
- Parentheses **not** supported in MVP (keep it simple)

---

## 🖨️ Logging (Print to Console)

Use `log(...)` to print a value or variable.

**Syntax:**
```
log(<variable_or_value>)
```

**Examples:**
```
log(age)
log(result)
log(name)
log(3.14)
log("Hello World")
```

**Rules:**
- Only one argument per `log()` call in MVP
- Prints the value followed by a newline automatically

---

## 📄 Full Example Program

Here's a complete valid MyLang program:

```
let int a = 10
let int b = 20
let int sum = a + b
let float pi = 3.14
let float radius = 5.0
let float area = pi * radius
let str greeting = "Hello from MyLang!"

log(greeting)
log(sum)
log(area)
```

**Expected Output:**
```
Hello from MyLang!
30
15.700000
```

---

## ❌ Things NOT Supported in MVP

Keep these out — they'll be in v2:
- `if`, `else`, conditionals
- Loops (`for`, `while`)
- Functions / procedures
- Arrays or lists
- Mixed-type math (`int + float`)
- Comments (no `//` or `#` yet)
- Parentheses in expressions

---

## 🔑 Keywords (Reserved Words)

```
let  int  float  str  log
```

These cannot be used as variable names.
