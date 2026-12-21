#!/usr/bin/env python3
"""Tests for rattle-fmt."""

import subprocess
import sys
import os
import tempfile
from pathlib import Path

RATTLE_FMT = str(Path(__file__).parent.parent / "bin" / "rattle-fmt")
FIXTURES = Path(__file__).parent / "fixtures"


def run_fmt(*args, stdin=None):
    """Run rattle-fmt and return (exit_code, stdout, stderr)."""
    result = subprocess.run(
        [sys.executable, RATTLE_FMT, *args],
        capture_output=True, text=True, input=stdin,
    )
    return result.returncode, result.stdout, result.stderr


# --- CLI tests ---

def test_version():
    rc, out, _ = run_fmt("--version")
    assert rc == 0
    assert "0.2.0" in out

def test_help():
    rc, out, _ = run_fmt("--help")
    assert rc == 0
    assert "rattle-fmt" in out

def test_no_files():
    with tempfile.TemporaryDirectory() as d:
        rc, _, err = run_fmt(d)
        assert rc == 0
        assert "No .rt files" in err

def test_check_clean_file():
    rc, out, _ = run_fmt("--check", str(FIXTURES / "already-clean.rt"))
    assert rc == 0
    assert "formatted correctly" in out

def test_check_messy_file():
    rc, out, _ = run_fmt("--check", str(FIXTURES / "messy.rt"))
    assert rc == 1
    assert "unformatted" in out

def test_diff_messy_file():
    rc, out, _ = run_fmt("--diff", str(FIXTURES / "messy.rt"))
    assert rc == 0
    assert "---" in out
    assert "+++" in out

def test_diff_clean_file():
    rc, out, _ = run_fmt("--diff", str(FIXTURES / "already-clean.rt"))
    assert rc == 0
    assert "---" not in out

def test_stdin_mode():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo( ){\n1\n}\n")
    assert rc == 0
    assert "    1" in out

def test_stdin_check_clean():
    rc, _, _ = run_fmt("--stdin", "--check", stdin="fn foo() {\n    1\n}\n")
    assert rc == 0

def test_stdin_check_messy():
    rc, _, _ = run_fmt("--stdin", "--check", stdin="fn foo( ){\n1\n}\n")
    assert rc == 1


# --- Formatting rules ---

def test_indentation():
    src = "fn foo() {\nx + 1\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "    x + 1" in out

def test_trailing_whitespace():
    src = "fn foo() {   \n    x\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "fn foo() {" in out
    assert "{   " not in out

def test_max_blank_lines():
    src = "fn a() {}\n\n\n\nfn b() {}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    lines = out.split("\n")
    # Should not have more than 1 consecutive blank line
    consecutive = 0
    max_consecutive = 0
    for line in lines:
        if line.strip() == "":
            consecutive += 1
            max_consecutive = max(max_consecutive, consecutive)
        else:
            consecutive = 0
    assert max_consecutive <= 1

def test_trailing_newline():
    src = "fn foo() {}\n\n\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert out.endswith("\n")
    assert not out.endswith("\n\n")

def test_comment_space():
    src = "//bad comment\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "// bad comment" in out

def test_doc_comment_preserved():
    src = "/// Good doc comment\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "/// Good doc comment" in out

def test_bang_comment_preserved():
    src = "//! Module doc\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "//! Module doc" in out

def test_comma_spacing():
    src = "fn foo(a:u32,b:u32) {}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert ", " in out

def test_semicolon_no_space_before():
    src = "let x = 1 ;\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "1;" in out

def test_contract_indentation_top_level():
    src = "fn foo(x: u8) -> u8\n    requires { x > 0 }\n    ensures { result > x }\n{\n    x + 1\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    lines = out.split("\n")
    assert lines[1] == "    requires { x > 0 }"
    assert lines[2] == "    ensures { result > x }"

def test_contract_indentation_in_impl():
    src = "impl Foo {\n    fn bar(x: u8) -> u8\n        requires { x > 0 }\n    {\n        x + 1\n    }\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    lines = out.split("\n")
    req_line = [l for l in lines if "requires" in l][0]
    assert req_line.startswith("        ")  # 8 spaces (depth 2)

def test_contract_no_space():
    src = "fn foo(x: u8) -> u8\n    requires{x > 0}\n{\n    x\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    lines = out.split("\n")
    assert lines[1].startswith("    ")  # indented

def test_string_braces_preserved():
    src = 'fn foo() {\n    let s = "has { braces }";\n}\n'
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert '"has { braces }"' in out

def test_blank_line_before_fn():
    src = "use std::ops;\nfn foo() {}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    lines = out.split("\n")
    fn_idx = next(i for i, l in enumerate(lines) if l.startswith("fn"))
    assert lines[fn_idx - 1] == ""  # blank line before fn

def test_idempotence():
    src = open(FIXTURES / "messy.rt").read()
    rc1, pass1, _ = run_fmt("--stdin", stdin=src)
    rc2, pass2, _ = run_fmt("--stdin", stdin=pass1)
    assert pass1 == pass2, "Formatter is not idempotent"

def test_write_mode():
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "test.rt"
        f.write_text("fn foo(){\n1\n}\n")
        rc, out, _ = run_fmt("-w", str(f))
        assert rc == 0
        result = f.read_text()
        assert "    1" in result


# --- Level 1: new formatting rules ---

def test_type_annotation_colon():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(a:u32, b:u32) {}\n")
    assert "a: u32" in out
    assert "b: u32" in out

def test_type_annotation_colon_idempotent():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(a: u32, b: u32) {}\n")
    assert "a: u32" in out
    assert "fn foo(a:  u32" not in out  # no double space

def test_path_separator_preserved():
    rc, out, _ = run_fmt("--stdin", stdin="use std::ops::Add;\n")
    assert "std::ops::Add" in out

def test_return_type_arrow():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(x: u32)->u32 {\n    x\n}\n")
    assert "-> u32" in out

def test_return_type_arrow_already_spaced():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(x: u32) -> u32 {\n    x\n}\n")
    assert "-> u32" in out
    # Should not produce double spaces
    assert "->  u32" not in out

def test_brace_space_before_fn_body():
    rc, out, _ = run_fmt("--stdin", stdin="fn main() -> u8{\n    0\n}\n")
    assert "u8 {" in out

def test_brace_space_contract():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(x: u8) -> u8\n    requires{x > 0}\n{\n    x\n}\n")
    assert "requires {" in out

def test_brace_space_inside_contract():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo(x: u8) -> u8\n    requires{x > 0}\n{\n    x\n}\n")
    assert "requires { x > 0 }" in out

def test_empty_brace_no_space():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {}\n")
    assert "{}" in out  # empty braces: no space added inside

def test_equality_operator():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a==b;\n}\n")
    assert "a == b" in out

def test_inequality_operator():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a!=b;\n}\n")
    assert "a != b" in out

def test_lte_operator():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a<=b;\n}\n")
    assert "a <= b" in out

def test_gte_operator():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a>=b;\n}\n")
    assert "a >= b" in out

def test_logical_and():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a&&b;\n}\n")
    assert "a && b" in out

def test_logical_or():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    let x = a||b;\n}\n")
    assert "a || b" in out

def test_compound_add_assign():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    x+=1;\n}\n")
    assert "x += 1" in out

def test_compound_sub_assign():
    rc, out, _ = run_fmt("--stdin", stdin="fn foo() {\n    x-=1;\n}\n")
    assert "x -= 1" in out

def test_operators_already_spaced_idempotent():
    src = "fn foo() {\n    let x = a == b && c != d;\n}\n"
    rc1, out1, _ = run_fmt("--stdin", stdin=src)
    rc2, out2, _ = run_fmt("--stdin", stdin=out1)
    assert out1 == out2

def test_full_function_formatting():
    src = "fn safe_add(a:u32,b:u32)->u32\nrequires{a<=0xFFFF_FFFF-b}\nensures{result==a+b}\n{\n    a+b\n}\n"
    rc, out, _ = run_fmt("--stdin", stdin=src)
    assert "a: u32, b: u32" in out
    assert "-> u32" in out
    assert "requires {" in out
    assert "a <=" in out

# --- Level 2: enterprise features ---

def test_exit_code_error_on_bad_file():
    # Pass a non-existent explicit .rt file path to trigger error code 2
    with tempfile.NamedTemporaryFile(suffix=".rt", delete=False) as f:
        fname = f.name
    os.unlink(fname)  # remove so it doesn't exist
    rc, _, err = run_fmt("--check", fname)
    assert rc == 2  # error exit code (file not found)

def test_stdin_filename_in_diff():
    src = "fn foo(){\n    1\n}\n"
    rc, out, _ = run_fmt("--stdin", "--diff", "--stdin-filename", "myfile.rt", stdin=src)
    assert "myfile.rt" in out

def test_config_file_indent_size():
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / ".rattle-fmt.toml"
        cfg.write_text("indent_size = 2\n")
        rc, out, _ = run_fmt("--config", str(cfg), "--stdin", stdin="fn foo() {\nx\n}\n")
        assert rc == 0
        assert "  x" in out   # 2-space indent

def test_config_file_max_blank_lines():
    with tempfile.TemporaryDirectory() as d:
        cfg = Path(d) / ".rattle-fmt.toml"
        cfg.write_text("max_blank_lines = 1\n")
        src = "fn a() {}\n\n\n\nfn b() {}\n"
        rc, out, _ = run_fmt("--config", str(cfg), "--stdin", stdin=src)
        lines = out.split("\n")
        consecutive = max_consec = 0
        for line in lines:
            if line.strip() == "":
                consecutive += 1
                max_consec = max(max_consec, consecutive)
            else:
                consecutive = 0
        assert max_consec <= 1

def test_idempotence_full_rules():
    src = "fn safe_add(a:u32,b:u32)->u32\nrequires{a<=0xFFFF_FFFF-b}\n{\n    a+b\n}\n"
    _, pass1, _ = run_fmt("--stdin", stdin=src)
    _, pass2, _ = run_fmt("--stdin", stdin=pass1)
    assert pass1 == pass2, f"Not idempotent:\npass1:\n{pass1}\npass2:\n{pass2}"

# --- Run all tests ---

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed = 0
    failed = 0
    for test in tests:
        name = test.__name__
        try:
            test()
            print(f"  \033[32mpass\033[0m  {name}")
            passed += 1
        except AssertionError as e:
            print(f"  \033[31mFAIL\033[0m  {name}: {e}")
            failed += 1
        except Exception as e:
            print(f"  \033[31mERROR\033[0m {name}: {e}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)
