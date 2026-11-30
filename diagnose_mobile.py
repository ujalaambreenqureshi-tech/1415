import re
import os

workspace = r"C:\Users\User\.gemini\antigravity\scratch\heritage-ecommerce"
css_path = os.path.join(workspace, "static", "css", "style.css")
with open(css_path, "r", encoding="utf-8") as f:
    css = f.read()

print("CSS Total Length:", len(css))

# Check viewport in base.html
base_path = os.path.join(workspace, "templates", "base.html")
with open(base_path, "r", encoding="utf-8") as f:
    base_html = f.read()

for line in base_html.splitlines():
    if "viewport" in line:
        print("Viewport meta:", line.strip())

# Check all selectors in css with fixed width
rules = re.findall(r"([^{}]+)\{([^{}]+)\}", css)
print(f"Total CSS rule blocks: {len(rules)}")

problematic = []
for sel, body in rules:
    sel = sel.strip()
    if "@media" in sel or "keyframe" in sel:
        continue
    # find width: XXXpx or min-width: XXXpx
    matches = re.findall(r"(?:^|;|\s)(min-width|width)\s*:\s*([0-9]+)px", body)
    for prop, val in matches:
        if int(val) > 360:
            problematic.append((sel, prop, int(val)))

print(f"Found {len(problematic)} rules with fixed width > 360px:")
for sel, prop, val in problematic:
    print(f"  {prop}: {val}px -> {sel[:80]}")

