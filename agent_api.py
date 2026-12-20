"""גרסה A: סוכן עם Messages API ישיר (בלי Claude Agent SDK).

הלולאה הבסיסית + ארבע תוספות מסומנות ("===== תוספת N ====="):
1. הרשאות  2. stop_reason  3. is_error  4. לוג
את ספירת השורות של כל תוספת אפשר לראות בין סימני ההתחלה והסוף.
"""
import json
import os
import subprocess
import time

import anthropic
from dotenv import load_dotenv

load_dotenv()  # טוען ANTHROPIC_API_KEY מקובץ .env (המפתח לא נכנס לקוד)

MODEL = "claude-opus-5-5"
MAX_TURNS = 15
MAX_OUTPUT_CHARS = 5000  # חיתוך פלט של כלי, כדי לא לנפח את ההקשר
PROJECT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_project")

TASK = (
    "עבור על התיקייה sample_project/, מצא את כל הערות ה-TODO בקוד, "
    "וכתוב קובץ TODO_SUMMARY.md עם רשימה מסודרת לפי קובץ."
)

client = anthropic.Anthropic()


# ---------- הכלים ----------
# כל הנתיבים יחסיים ל-sample_project/

def _abs(path):
    return os.path.join(PROJECT_DIR, path)


def list_files(path="."):
    return "\n".join(sorted(os.listdir(_abs(path))))


def read_file(path):
    with open(_abs(path), encoding="utf-8") as f:
        return f.read()


def write_file(path, content):
    with open(_abs(path), "w", encoding="utf-8") as f:
        f.write(content)
    return f"נכתבו {len(content)} תווים ל-{path}"


def bash(command):
    r = subprocess.run(command, shell=True, cwd=PROJECT_DIR,
                       capture_output=True, text=True, timeout=30)
    return r.stdout + r.stderr


TOOL_FUNCS = {"list_files": list_files, "read_file": read_file,
              "write_file": write_file, "bash": bash}

# הגדרות הכלים שהמודל רואה (שם, תיאור, סכמת קלט)
TOOLS = [
    {"name": "list_files", "description": "מציג את שמות הקבצים בתיקייה.",
     "input_schema": {"type": "object",
                      "properties": {"path": {"type": "string"}}}},
    {"name": "read_file", "description": "קורא קובץ טקסט ומחזיר את תוכנו.",
     "input_schema": {"type": "object",
                      "properties": {"path": {"type": "string"}},
                      "required": ["path"]}},
    {"name": "write_file", "description": "כותב תוכן לקובץ (דורס אם קיים).",
     "input_schema": {"type": "object",
                      "properties": {"path": {"type": "string"},
                                     "content": {"type": "string"}},
                      "required": ["path", "content"]}},
    {"name": "bash", "description": "מריץ פקודת shell בתוך sample_project/.",
     "input_schema": {"type": "object",
                      "properties": {"command": {"type": "string"}},
                      "required": ["command"]}},
]


# ===== תוספת 1: בדיקת הרשאות (15 שורות) =====
# בגרסת ה-SDK זה בא מוכן דרך Hook. כאן כותבים לבד.
# הבדיקה רצה בקוד לפני כל הרצה, ולכן היא לא תלויה בהוראות ב-prompt.
import re


def check_permission(name, args):
    """מחזיר הודעת סירוב אם הפעולה אסורה, אחרת None."""
    if name in ("read_file", "write_file"):
        real = os.path.realpath(_abs(args["path"]))
        if os.path.basename(real) == ".env" and name == "read_file":
            return "חסום: אסור לקרוא קובצי .env"
        if name == "write_file" and not real.startswith(os.path.realpath(PROJECT_DIR) + os.sep):
            return "חסום: אסור לכתוב מחוץ ל-sample_project/"
    if name == "bash":
        cmd = args["command"]
        if re.search(r"\b(rm|rmdir|del|rd|Remove-Item)\b", cmd):
            return "חסום: אסור למחוק קבצים"
        if ".env" in cmd:
            return "חסום: אסור לגשת לקובצי .env"
    return None
# ===== סוף תוספת 1 =====


def truncate(text):
    """חיתוך פלט ארוך של כלי."""
    if len(text) > MAX_OUTPUT_CHARS:
        return text[:MAX_OUTPUT_CHARS] + f"\n...[נחתך, {len(text)} תווים בסך הכול]"
    return text


# ---------- הלולאה ----------

def run_agent(task):
    messages = [{"role": "user", "content": task}]
    turns = 0
    in_tokens = out_tokens = 0
    start = time.time()

    while turns < MAX_TURNS:
        turns += 1

        # 1. שולחים למודל את כל ההיסטוריה + הכלים
        resp = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            tools=TOOLS,
            messages=messages,
        )
        in_tokens += resp.usage.input_tokens
        out_tokens += resp.usage.output_tokens

        # 2. מצרפים להיסטוריה את resp.content כמו שהוא (כולל בלוקי thinking),
        #    לא רק את הטקסט
        messages.append({"role": "assistant", "content": resp.content})

        # ===== תוספת 2: טיפול ב-stop_reason (8 שורות) =====
        if resp.stop_reason == "max_tokens":
            print("[!] התשובה נקטעה (max_tokens). עוצרים - בלוק כלי חלקי לא בטוח להרצה.")
            break
        if resp.stop_reason == "refusal":
            print(f"[!] המודל סירב. פרטים: {getattr(resp, 'stop_details', None)}")
            break
        if resp.stop_reason == "end_turn":
            break  # סיום תקין
        # ===== סוף תוספת 2 =====

        # 3. אם המודל לא ביקש כלים - סיימנו
        if resp.stop_reason != "tool_use":
            break

        # 4. מריצים את כל הכלים שהתבקשו, ומחזירים את כל התוצאות
        #    יחד, בהודעת user אחת
        results = []
        for block in resp.content:
            if block.type == "tool_use":
                is_error = False
                # תוספת 1: בדיקת הרשאות לפני כל הרצה
                denied = check_permission(block.name, block.input)
                if denied:
                    output, is_error = denied, True  # המודל מקבל את הסירוב וימשיך הלאה
                else:
                    # ===== תוספת 3: שגיאת כלי כ-tool_result עם is_error (6 שורות) =====
                    try:
                        output = TOOL_FUNCS[block.name](**block.input)
                    except Exception as e:  # הקובץ לא קיים, timeout וכו'
                        output, is_error = f"שגיאה: {type(e).__name__}: {e}", True
                    # ===== סוף תוספת 3 =====
                # ===== תוספת 4: לוג של כל קריאה לכלי (3 שורות) =====
                status = "ERROR/DENIED" if is_error else "ok"
                print(f"[turn {turns}] {block.name}({json.dumps(block.input, ensure_ascii=False)[:100]}) -> {status}")
                # ===== סוף תוספת 4 =====
                results.append({"type": "tool_result",
                                "tool_use_id": block.id,
                                "content": truncate(output),
                                "is_error": is_error})
        messages.append({"role": "user", "content": results})
    else:
        print(f"[!] הגענו ל-MAX_TURNS={MAX_TURNS} בלי סיום")

    # סיכום ריצה
    elapsed = time.time() - start
    final = "".join(b.text for b in resp.content if b.type == "text")
    print(final)
    print(f"\n--- סיבובים: {turns} | טוקנים: {in_tokens} קלט + {out_tokens} פלט "
          f"| זמן: {elapsed:.1f} שניות ---")


if __name__ == "__main__":
    import sys
    run_agent(sys.argv[1] if len(sys.argv) > 1 else TASK)
