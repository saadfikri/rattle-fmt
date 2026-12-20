"""rattle-fmt — Code formatter for the Rattle programming language."""

import sys
import os
import argparse
import difflib
from pathlib import Path

VERSION = "0.1.0"


# --- Formatter ---

CONTRACT_KEYWORDS = frozenset([
    "requires", "ensures", "total_if", "panics_only_if", "canceled",
])

def format_source(source):
    """Format a Rattle source string and return the formatted result."""
    lines = source.split("\n")
    result = []

    depth = 0
    prev_was_blank = False
    prev_was_block_end = False

    for line_idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()

        # Empty line handling
        if not stripped:
            if prev_was_blank:
                continue  # max 1 consecutive blank line
            prev_was_blank = True
            prev_was_block_end = False
            result.append("")
            continue

        prev_was_blank = False

        # Count braces to adjust depth BEFORE indenting for closing braces
        opens = 0
        closes = 0
        in_str = False
        in_comment = False
        for ci, ch in enumerate(stripped):
            if in_comment:
                break
            if ch == '"' and not in_str:
                in_str = True
                continue
            if ch == '"' and in_str:
                # Check for escape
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
                in_comment = True
                continue
            if ch == "{":
                opens += 1
            elif ch == "}":
                closes += 1

        # Determine indent for this line
        # If line starts with }, reduce depth first
        raw_first = stripped.split()[0] if stripped.split() else ""
        first_word = raw_first.split("{")[0].split("(")[0]
        starts_with_close = stripped.startswith("}")
        is_contract = first_word in CONTRACT_KEYWORDS

        if starts_with_close:
            depth = max(0, depth - closes)
            indent = "    " * depth
            # Re-add opens
            depth += opens
        elif is_contract:
            # Contract clauses indent one level deeper than their fn
            indent = "    " * (depth + 1)
            depth = max(0, depth + opens - closes)
        else:
            indent = "    " * depth
            depth = max(0, depth + opens - closes)

        # Blank line before top-level declarations (fn, struct, etc.)
        if line_idx > 0 and not prev_was_block_end and not is_contract:
            if first_word in ("fn", "pub", "struct", "enum", "trait", "impl",
                              "mod", "type", "const", "static", "async",
                              "unsafe", "extern", "#[test]"):
                # Check if prev line is blank or attribute
                if result and result[-1] != "" and not result[-1].strip().startswith("#["):
                    result.append("")

        prev_was_block_end = stripped.startswith("}")

        # Apply formatting rules to the stripped line
        formatted = format_line(stripped)

        result.append(indent + formatted)

    # Ensure single trailing newline
    while result and result[-1] == "":
        result.pop()
    result.append("")

    return "\n".join(result)


def format_line(line):
    """Apply formatting rules to a single line (already stripped)."""
    if not line:
        return line

    # Don't modify comments
    if line.startswith("//"):
        # Ensure space after // (but not for //! or ///)
        if len(line) > 2 and line[2] not in (" ", "!", "/"):
            return "// " + line[2:]
        return line

    # Don't modify string-only lines
    if line.startswith('"') and line.endswith('"'):
        return line

    # Don't modify attribute lines
    if line.startswith("#[") or line.startswith("#!"):
        return line

    result = []
    i = 0
    in_str = False
    in_block_comment = False

    while i < len(line):
        c = line[i]

        # Block comment — pass through unchanged
        if in_block_comment:
            result.append(c)
            if c == "*" and i + 1 < len(line) and line[i + 1] == "/":
                result.append("/")
                i += 2
                in_block_comment = False
            else:
                i += 1
            continue

        if c == "/" and i + 1 < len(line) and line[i + 1] == "*":
            result.append("/*")
            i += 2
            in_block_comment = True
            continue

        # String literal — pass through unchanged
        if c == '"':
            if not in_str:
                in_str = True
                result.append(c)
                i += 1
                continue
            else:
                # Check escape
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

        # Line comment — pass through rest
        if c == "/" and i + 1 < len(line) and line[i + 1] == "/":
            # Ensure space before comment if not at start
            if result and result[-1] != " ":
                result.append(" ")
            rest = line[i:]
            if len(rest) > 2 and rest[2] not in (" ", "!", "/"):
                result.append("// " + rest[2:])
            else:
                result.append(rest)
            break

        # Comma: ensure space after, no space before
        if c == ",":
            # Remove trailing space
            while result and result[-1] == " ":
                result.pop()
            result.append(",")
            if i + 1 < len(line) and line[i + 1] not in (" ", "\n"):
                result.append(" ")
            i += 1
            continue

        # Semicolon: no space before
        if c == ";":
            while result and result[-1] == " ":
                result.pop()
            result.append(";")
            i += 1
            continue

        result.append(c)
        i += 1

    return "".join(result)


# --- CLI ---

def find_rt_files(paths):
    """Find all .rt files in the given paths."""
    files = []
    for p in paths:
        path = Path(p)
        if path.is_file() and path.suffix == ".rt":
            files.append(path)
        elif path.is_dir():
            files.extend(sorted(path.rglob("*.rt")))
    return files


def colored(text, color):
    """Add ANSI color if stdout is a terminal."""
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    colors = {"red": "31", "green": "32", "yellow": "33", "blue": "34", "bold": "1"}
    code = colors.get(color, "0")
    return f"\033[{code}m{text}\033[0m"


def main():
    parser = argparse.ArgumentParser(
        prog="rattle-fmt",
        description="Code formatter for the Rattle programming language.",
    )
    parser.add_argument("paths", nargs="*", default=["."],
                        help="Files or directories to format (default: .)")
    parser.add_argument("--check", action="store_true",
                        help="Check if files are formatted (exit 1 if not)")
    parser.add_argument("--diff", action="store_true",
                        help="Show diff of formatting changes")
    parser.add_argument("--write", "-w", action="store_true",
                        help="Write formatted output back to files (default)")
    parser.add_argument("--stdin", action="store_true",
                        help="Read from stdin, write to stdout")
    parser.add_argument("--version", "-V", action="version",
                        version=f"rattle-fmt {VERSION}")

    args = parser.parse_args()

    # stdin mode
    if args.stdin:
        source = sys.stdin.read()
        formatted = format_source(source)
        if args.check:
            sys.exit(0 if source == formatted else 1)
        if args.diff:
            diff = difflib.unified_diff(
                source.splitlines(keepends=True),
                formatted.splitlines(keepends=True),
                fromfile="stdin",
                tofile="stdin (formatted)",
            )
            sys.stdout.writelines(diff)
            sys.exit(0 if source == formatted else 1)
        sys.stdout.write(formatted)
        return

    files = find_rt_files(args.paths)

    if not files:
        print(colored("No .rt files found", "yellow"), file=sys.stderr)
        sys.exit(0)

    unformatted = 0
    formatted_count = 0
    errors = 0

    for filepath in files:
        try:
            source = filepath.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            print(colored(f"error: {filepath}: {e}", "red"), file=sys.stderr)
            errors += 1
            continue

        formatted = format_source(source)

        if source == formatted:
            formatted_count += 1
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

    # Summary
    total = formatted_count + unformatted + errors
    if args.check:
        if unformatted > 0:
            print(f"\n{unformatted} file(s) need formatting", file=sys.stderr)
            sys.exit(1)
        else:
            print(colored(f"All {total} file(s) formatted correctly", "green"))
            sys.exit(0)
    else:
        if unformatted > 0:
            print(f"\n{unformatted} file(s) formatted, {formatted_count} already clean")
        elif not args.diff:
            print(colored(f"All {total} file(s) already formatted", "green"))

    if errors > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
