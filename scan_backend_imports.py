import ast
from pathlib import Path

imports = set()
for p in Path(r"D:\ocrllm\backend").rglob("*.py"):
    try:
        tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    imports.add(n.name.split('.')[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module.split('.')[0])
    except Exception as e:
        print(f"Error parsing {p}: {e}")

print("Top-level package imports in backend:")
for i in sorted(imports):
    print(" -", i)
