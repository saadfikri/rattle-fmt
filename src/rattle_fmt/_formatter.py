"""rattle-fmt — Code formatter for the Rattle programming language."""

import sys
import os
import argparse
import difflib
from pathlib import Path

VERSION = "0.2.0"

CONTRACT_KEYWORDS = frozenset([
    "requires", "ensures", "total_if", "panics_only_if", "canceled",
])

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_CONFIG = {
    "indent_size": 4,
    "max_blank_lines": 1,
}


def _parse_simple_toml(text):
    """Minimal key=value TOML reader (no dependencies, Python 3.8+)."""
    cfg = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("["):
            continue
        if "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.split("#")[0].strip()   # strip inline comments
        if val.lstrip("-").isdigit():
            cfg[key] = int(val)
        elif val.lower() in ("true", "false"):
            cfg[key] = val.lower() == "true"
        elif val.startswith('"') and val.endswith('"'):
            cfg[key] = val[1:-1]
    return cfg


def load_config(start_dir=None):
    """Search for .rattle-fmt.toml from start_dir up to root."""
    cfg = dict(DEFAULT_CONFIG)
    p = Path(start_dir or ".").resolve()
    for parent in [p] + list(p.parents):
        candidate = parent / ".rattle-fmt.toml"
        if candidate.exists():
            try:
                cfg.update(_parse_simple_toml(candidate.read_text(encoding="utf-8")))
            except Exception:
                pass
            break
    return cfg


# ---------------------------------------------------------------------------
# Formatter
# ---------------------------------------------------------------------------

def _ensure_space_before(result):
    """Append a space to result if it doesn't end with one."""
    if result and result[-1] not in (" ", "(", "[", "{"):
        result.append(" ")


def format_line(line):
    """Apply formatting rules to a single stripped line."""
    if not line:
        return line

    # Pass through line comments (add space after // if missing)
    if line.startswith("//"):
        if len(line) > 2 and line[2] not in (" ", "!", "/"):
            return "// " + line[2:]
        return line

    # Pass through attribute lines unchanged
    if line.startswith("#[") or line.startswith("#!"):
        return line

    result = []
    i = 0
    in_str = False
    in_block_comment = False

    while i < len(line):
        c = line[i]
        next_c = line[i + 1] if i + 1 < len(line) else ""

        # ── Block comment ──────────────────────────────────────────────────
        if in_block_comment:
            result.append(c)
            if c == "*" and next_c == "/":
                result.append("/")
                i += 2
                in_block_comment = False
            else:
                i += 1
            continue

        if c == "/" and next_c == "*":
            result.append("/*")
            i += 2
            in_block_comment = True
            continue

        # ── String literal ─────────────────────────────────────────────────
        if c == '"':
            if not in_str:
                in_str = True
                result.append(c)
                i += 1
                continue
            else:
                esc = 0
                j = len(result) - 1
                while j >= 0 and result[j] == "\\":
                    esc += 1
                    j -= 1
                if esc % 2 == 0:
                    in_str = False
                result.append(c)
                i += 1
                continue

        if in_str:
            result.append(c)
            i += 1
            continue

        # ── Line comment ───────────────────────────────────────────────────
        if c == "/" and next_c == "/":
            if result and result[-1] != " ":
                result.append(" ")
            rest = line[i:]
            if len(rest) > 2 and rest[2] not in (" ", "!", "/"):
                result.append("// " + rest[2:])
            else:
                result.append(rest)
            break

        # ── Multi-char sequences (order matters) ───────────────────────────

        # -> (return type arrow)
        if c == "-" and next_c == ">":
            _ensure_space_before(result)
            result.append("->")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # => (match arm)
        if c == "=" and next_c == ">":
            _ensure_space_before(result)
            result.append("=>")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # == (equality)
        if c == "=" and next_c == "=":
            _ensure_space_before(result)
            result.append("==")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # != (not equal)
        if c == "!" and next_c == "=":
            _ensure_space_before(result)
            result.append("!=")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # <= (less or equal)
        if c == "<" and next_c == "=":
            _ensure_space_before(result)
            result.append("<=")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # >= (greater or equal)
        if c == ">" and next_c == "=":
            _ensure_space_before(result)
            result.append(">=")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # && (logical and)
        if c == "&" and next_c == "&":
            _ensure_space_before(result)
            result.append("&&")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # || (logical or)
        if c == "|" and next_c == "|":
            _ensure_space_before(result)
            result.append("||")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # Compound assignments: += -= *= /= %= ^= &= |=
        if c in ("+", "-", "*", "/", "%", "^", "&", "|") and next_c == "=":
            _ensure_space_before(result)
            result.append(c + "=")
            i += 2
            if i < len(line) and line[i] != " ":
                result.append(" ")
            continue

        # :: (path separator) — pass through without modification
        if c == ":" and next_c == ":":
            result.append("::")
            i += 2
            continue

        # ── Single-char rules ──────────────────────────────────────────────

        # , — no space before, one space after
        if c == ",":
            while result and result[-1] == " ":
                result.pop()
            result.append(",")
            if next_c not in (" ", "\n", "", ")"):
                result.append(" ")
            i += 1
            continue

        # ; — no space before
        if c == ";":
            while result and result[-1] == " ":
                result.pop()
            result.append(";")
            i += 1
            continue

        # : — type annotation (not :: already handled above)
        if c == ":":
            while result and result[-1] == " ":
                result.pop()
            result.append(":")
            if next_c not in (" ", "\n", "", ":", "<"):
                result.append(" ")
            i += 1
            continue

        # { — ensure space before and after (but not inside empty {})
        if c == "{":
            prev = result[-1] if result else " "
            if prev not in (" ", "(", "[", "{"):
                result.append(" ")
            result.append("{")
            if next_c not in ("}", " ", "\n", ""):
                result.append(" ")
            i += 1
            continue

        # } — ensure space before (but not after empty {})
        if c == "}":
            prev = result[-1] if result else " "
            if prev not in ("{", " "):
                result.append(" ")
            result.append("}")
            i += 1
            continue

        result.append(c)
        i += 1

    return "".join(result)


def format_source(source, config=None):
    """Format a Rattle source string and return the formatted result."""
    if config is None:
        config = DEFAULT_CONFIG

    indent_unit = " " * config.get("indent_size", 4)
    max_blank = config.get("max_blank_lines", 1)

    lines = source.split("\n")
    result = []

    depth = 0
    blank_run = 0
    prev_was_block_end = False

    for line_idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()

        # Empty line
        if not stripped:
            blank_run += 1
            if blank_run <= max_blank:
                result.append("")
            prev_was_block_end = False
            continue

        blank_run = 0

        # Count braces (outside strings/comments) to manage indent depth
        opens = closes = 0
        in_str = in_cmt = False
        for ci, ch in enumerate(stripped):
            if in_cmt:
                break
            if ch == '"' and not in_str:
                in_str = True
                continue
            if ch == '"' and in_str:
                esc = 0
                j = ci - 1
                while j >= 0 and stripped[j] == "\\":
                    esc += 1
                    j -= 1
                if esc % 2 == 0:
                    in_str = False
                continue
            if in_str:
                continue
            if ch == "/" and ci + 1 < len(stripped) and stripped[ci + 1] == "/":
                in_cmt = True
                continue
            if ch == "{":
                opens += 1
            elif ch == "}":
                closes += 1

        raw_first = stripped.split()[0] if stripped.split() else ""
        first_word = raw_first.split("{")[0].split("(")[0]
        starts_with_close = stripped.startswith("}")
        is_contract = first_word in CONTRACT_KEYWORDS

        if starts_with_close:
            depth = max(0, depth - closes)
            indent = indent_unit * depth
            depth += opens
        elif is_contract:
            indent = indent_unit * (depth + 1)
            depth = max(0, depth + opens - closes)
        else:
            indent = indent_unit * depth
            depth = max(0, depth + opens - closes)

        # Blank line before top-level declarations
        if line_idx > 0 and not prev_was_block_end and not is_contract:
            if first_word in ("fn", "pub", "struct", "enum", "trait", "impl",
                              "mod", "type", "const", "static", "async",
                              "unsafe", "extern", "#[test]"):
                if result and result[-1] != "" and not result[-1].strip().startswith("#["):
                    result.append("")

        prev_was_block_end = stripped.startswith("}")

        result.append(indent + format_line(stripped))

    # Single trailing newline
    while result and result[-1] == "":
        result.pop()
    result.append("")

    return "\n".join(result)


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------

def find_rt_files(paths):
    files = []
    for p in paths:
        path = Path(p)
        if path.is_file() and path.suffix == ".rt":
            files.append(path)
        elif path.is_dir():
            files.extend(sorted(path.rglob("*.rt")))
    return files


def colored(text, color):
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    codes = {"red": "31", "green": "32", "yellow": "33", "blue": "34", "bold": "1"}
    code = codes.get(color, "0")
    return f"\033[{code}m{text}\033[0m"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        prog="rattle-fmt",
        description="Code formatter for the Rattle programming language.",
    )
    parser.add_argument("paths", nargs="*", default=["."],
                        help="Files or directories to format (default: .)")
    parser.add_argument("--check", action="store_true",
                        help="Check formatting without modifying files (exit 1 if unformatted)")
    parser.add_argument("--diff", action="store_true",
                        help="Show unified diff of formatting changes")
    parser.add_argument("--write", "-w", action="store_true",
                        help="Write formatted output back to files (default behavior)")
    parser.add_argument("--stdin", action="store_true",
                        help="Read from stdin, write formatted output to stdout")
    parser.add_argument("--stdin-filename", default="<stdin>", metavar="FILE",
                        help="Filename label used when formatting stdin (for display/errors)")
    parser.add_argument("--config", default=None, metavar="FILE",
                        help="Path to .rattle-fmt.toml config file")
    parser.add_argument("--version", "-V", action="version",
                        version=f"rattle-fmt {VERSION}")

    args = parser.parse_args()

    # Load config
    if args.config:
        cfg_path = Path(args.config)
        if not cfg_path.exists():
            print(colored(f"error: config file not found: {args.config}", "red"),
                  file=sys.stderr)
            sys.exit(2)
        config = dict(DEFAULT_CONFIG)
        config.update(_parse_simple_toml(cfg_path.read_text(encoding="utf-8")))
    else:
        config = load_config()

    # ── stdin mode ─────────────────────────────────────────────────────────
    if args.stdin:
        source = sys.stdin.read()
        formatted = format_source(source, config)
        if args.check:
            sys.exit(0 if source == formatted else 1)
        if args.diff:
            diff = list(difflib.unified_diff(
                source.splitlines(keepends=True),
                formatted.splitlines(keepends=True),
                fromfile=args.stdin_filename,
                tofile=args.stdin_filename + " (formatted)",
            ))
            sys.stdout.writelines(diff)
            sys.exit(0 if not diff else 1)
        sys.stdout.write(formatted)
        return

    # ── file mode ──────────────────────────────────────────────────────────
    # Check explicitly named paths exist (not the default ".")
    if args.paths != ["."]:
        for p in args.paths:
            if not Path(p).exists():
                print(colored(f"error: path not found: {p}", "red"), file=sys.stderr)
                sys.exit(2)

    files = find_rt_files(args.paths)

    if not files:
        print(colored("No .rt files found", "yellow"), file=sys.stderr)
        sys.exit(0)

    unformatted = 0
    already_clean = 0
    errors = 0

    for filepath in files:
        try:
            source = filepath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(colored(f"error: {filepath}: {e}", "red"), file=sys.stderr)
            errors += 1
            continue

        formatted = format_source(source, config)

        if source == formatted:
            already_clean += 1
            continue

        unformatted += 1

        if args.check:
            print(colored(f"  unformatted  {filepath}", "red"))
            continue

        if args.diff:
            diff = difflib.unified_diff(
                source.splitlines(keepends=True),
                formatted.splitlines(keepends=True),
                fromfile=str(filepath),
                tofile=str(filepath) + " (formatted)",
            )
            sys.stdout.writelines(diff)
            continue

        # Default: write back
        filepath.write_text(formatted, encoding="utf-8")
        print(colored(f"  formatted  {filepath}", "green"))

    total = already_clean + unformatted + errors

    if args.check:
        if unformatted > 0:
            print(f"\n{unformatted} file(s) need formatting", file=sys.stderr)
            sys.exit(1)
        else:
            print(colored(f"All {total} file(s) formatted correctly", "green"))
            sys.exit(0)

    if not args.diff:
        if unformatted > 0:
            print(f"\n{unformatted} file(s) formatted, {already_clean} already clean")
        else:
            print(colored(f"All {total} file(s) already formatted", "green"))

    if errors > 0:
        sys.exit(2)


if __name__ == "__main__":
    main()
