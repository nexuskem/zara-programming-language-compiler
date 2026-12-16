"""Regenerate docs/architecture.svg (run by .github/workflows/update-diagram.yml)."""
import os

BOXES = [("Source", "*.zara"), ("Lexer", "lexer.py"), ("Grammar", "grammar.py"),
         ("SLR(1) Table", "lr_table.py"), ("Shift-Reduce\nDriver", "parser.py"), ("AST", "ast_nodes.py")]
W, H, GAP, X0, Y = 130, 70, 28, 20, 50

parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{X0*2 + len(BOXES)*(W+GAP) - GAP}" height="170" '
         f'font-family="Arial, sans-serif" font-size="13">',
         '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
         '<path d="M0,0 L8,4 L0,8 z" fill="#555"/></marker></defs>',
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         '<text x="20" y="28" font-size="16" font-weight="bold">Zara compiler - bottom-up syntax analysis</text>']
for i, (title, sub) in enumerate(BOXES):
    x = X0 + i * (W + GAP)
    parts.append(f'<rect x="{x}" y="{Y}" width="{W}" height="{H}" rx="8" fill="#e8f0fe" stroke="#3b6fd4"/>')
    lines = title.split("\n")
    for j, t in enumerate(lines):
        parts.append(f'<text x="{x+W/2}" y="{Y+26+j*16}" text-anchor="middle" font-weight="bold">{t}</text>')
    parts.append(f'<text x="{x+W/2}" y="{Y+H-10}" text-anchor="middle" fill="#555" font-size="11">{sub}</text>')
    if i < len(BOXES) - 1:
        parts.append(f'<line x1="{x+W}" y1="{Y+H/2}" x2="{x+W+GAP-2}" y2="{Y+H/2}" stroke="#555" marker-end="url(#a)"/>')
parts.append(f'<text x="20" y="{Y+H+45}" fill="#555">Conflicts (shift/reduce, reduce/reduce) are detected in the table '
             f'builder and resolved with %left / %right / %nonassoc precedence.</text>')
parts.append("</svg>")

out = os.path.join(os.path.dirname(__file__), "..", "docs", "architecture.svg")
with open(out, "w", encoding="utf-8") as f:
    f.write("\n".join(parts))
print("wrote", os.path.normpath(out))
