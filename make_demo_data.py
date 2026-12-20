"""סופר שורות קוד בשתי הגרסאות ובכל תוספת של גרסה A, וכותב demo_data.js
עבור demo.html. מריצים: python make_demo_data.py
"""
import json
import re
from pathlib import Path

here = Path(__file__).parent


def count(path):
    """שורות קוד: בלי שורות ריקות ובלי שורות שהן הערה בלבד."""
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            n += 1
    return n


api_text = (here / "agent_api.py").read_text(encoding="utf-8")
additions = {}
for m in re.finditer(r"# ===== תוספת (\d+): (.*?)(?: \(.*?\))? =====\n(.*?)# ===== סוף תוספת \1 =====",
                     api_text, re.S):
    body = [l for l in m.group(3).splitlines() if l.strip() and not l.strip().startswith("#")]
    additions[f"תוספת {m.group(1)}: {m.group(2)}"] = len(body)

data = {
    "api_lines": count(here / "agent_api.py"),
    "sdk_lines": count(here / "agent_sdk.py") if (here / "agent_sdk.py").exists() else None,
    "additions": additions,
}
(here / "demo_data.js").write_text("window.DEMO_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n",
                                   encoding="utf-8")
print(data)
