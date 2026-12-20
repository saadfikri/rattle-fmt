# rattle-fmt

[![PyPI](https://img.shields.io/pypi/v/rattle-fmt)](https://pypi.org/project/rattle-fmt/)
[![License](https://img.shields.io/badge/license-Apache_2.0-blue)](LICENSE)

Code formatter for the [Rattle](https://github.com/anthropics/rattle) programming language. Zero dependencies, Python 3 only.

The first formatter for Rattle.

## Install

```bash
pip install rattle-fmt
```

Or clone and run directly (zero dependencies):

```bash
git clone https://github.com/saadfikri/rattle-fmt
cd rattle-fmt
bin/rattle-fmt src/
```

## Quick Start

```bash
# Format files in place
rattle-fmt src/

# Check without modifying (for CI)
rattle-fmt --check src/

# Show diff
rattle-fmt --diff src/

# Format stdin
cat file.rt | rattle-fmt --stdin
```

## What It Does

| Rule | Before | After |
|------|--------|-------|
| Indentation | Mixed tabs/spaces | 4 spaces |
| Contract clauses | `requires{x > 0}` at wrong level | Indented under `fn` |
| Trailing whitespace | `let x = 1;···` | `let x = 1;` |
| Blank lines | 3+ consecutive | Max 1 between items |
| Comment spacing | `//comment` | `// comment` |
| Comma spacing | `fn(a:u32,b:u32)` | `fn(a:u32, b:u32)` |
| Semicolons | `let x = 1 ;` | `let x = 1;` |
| EOF | Missing/extra newlines | Single trailing newline |

## Formatting Rules

### Contract Indentation

Contract clauses (`requires`, `ensures`, `total_if`, `panics_only_if`, `canceled`) are indented one level deeper than their function:

```rattle
fn add(x: u32, y: u32) -> u32
    requires { x < 1000 }
    ensures { result == x + y }
{
    x + y
}
```

Inside `impl` blocks:

```rattle
impl Calculator {
    fn divide(a: u32, b: u32) -> u32
        requires { b > 0 }
        ensures { result * b <= a }
    {
        a / b
    }
}
```

### String Safety

Braces inside string literals are never counted as nesting:

```rattle
let msg = "has { braces } inside";  // preserved exactly
```

### Idempotence

Running `rattle-fmt` twice produces the same output as running it once. Always.

## CLI Reference

```
rattle-fmt [OPTIONS] [PATHS...]
```

| Flag | Description |
|------|-------------|
| `--check` | Exit 1 if any file needs formatting (for CI) |
| `--diff` | Show unified diff of changes |
| `-w, --write` | Write formatted output back to files (default) |
| `--stdin` | Read from stdin, write to stdout |
| `-V, --version` | Show version |

## CI Integration

### GitHub Actions

```yaml
- name: Check formatting
  run: python3 bin/rattle-fmt --check src/
```

### Pre-commit Hook

```bash
#!/bin/bash
git diff --cached --name-only --diff-filter=ACM -z -- '*.rt' | xargs -0 rattle-fmt --check
```

## Requirements

- Python 3.8+
- No external dependencies

## Related Projects

- [rattle-mac](https://github.com/saadfikri/rattle-mac) — Rattle on macOS Apple Silicon
- [rattle-vscode](https://marketplace.visualstudio.com/items?itemName=saadfikri.rattle-mac) — VS Code extension for Rattle
- [rattle-proof-coverage](https://github.com/saadfikri/rattle-proof-coverage) — Proof coverage badges
- [Rattle](https://github.com/anthropics/rattle) — The Rattle programming language by Anthropic

## License

Apache 2.0
