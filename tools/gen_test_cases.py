"""Regenerate docs/test-cases.md from the pytest suite:  python tools/gen_test_cases.py"""
import ast, pathlib
root = pathlib.Path(__file__).resolve().parents[1]
out = ["# Test cases", "", "Generated from `backend/tests` by `tools/gen_test_cases.py`. Do not edit by hand.", ""]
for f in sorted((root / "backend/tests").glob("test_*.py")):
    tree = ast.parse(f.read_text())
    out += [f"## {f.stem.removeprefix('test_').replace('_', ' ').title()}", ""]
    doc = ast.get_docstring(tree)
    if doc:
        out += [doc.splitlines()[0], ""]
    for n in tree.body:
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
            d = ast.get_docstring(n)
            out.append(f"- `{n.name}`" + (f": {d.splitlines()[0]}" if d else ""))
    out.append("")
(root / "docs/test-cases.md").write_text("\n".join(out))
print("wrote docs/test-cases.md")
