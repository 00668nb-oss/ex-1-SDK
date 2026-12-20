"""גרסה B: אותו סוכן עם Claude Agent SDK.

ה-SDK הוא ה-Harness של Claude Code ארוז כספרייה: הלולאה, הכלים וניהול ההקשר
כבר בפנים. נשארות ההחלטות: אילו כלים, אילו הרשאות, כמה סיבובים.
"""
import asyncio
import os
import re
import sys

from dotenv import load_dotenv
from claude_agent_sdk import (
    AssistantMessage, ClaudeAgentOptions, HookMatcher, ResultMessage,
    TextBlock, ToolUseBlock, query,
)

load_dotenv()  # ANTHROPIC_API_KEY מ-.env, או התחברות קיימת

PROJECT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sample_project")

TASK = (
    "עבור על התיקייה הנוכחית (sample_project), מצא את כל הערות ה-TODO בקוד, "
    "וכתוב קובץ TODO_SUMMARY.md עם רשימה מסודרת לפי קובץ."
)


# ===== Hook מסוג PreToolUse: המקבילה ל-check_permission של גרסה A =====
# רץ בקוד לפני כל הרצת כלי. אם מחזירים deny, הכלי לא רץ.
async def guard(input_data, tool_use_id, context):
    tool = input_data["tool_name"]
    args = input_data["tool_input"]
    reason = None

    if tool == "Bash":
        cmd = args.get("command", "")
        if re.search(r"\b(rm|rmdir|del|rd|Remove-Item)\b", cmd):
            reason = "חסום: אסור למחוק קבצים"
        elif ".env" in cmd:
            reason = "חסום: אסור לגשת לקובצי .env"
    elif tool in ("Read", "Grep", "Glob"):
        target = args.get("file_path") or args.get("path") or args.get("pattern") or ""
        if ".env" in target:
            reason = "חסום: אסור לקרוא קובצי .env"
    elif tool == "Write":
        # נתיב יחסי נפתר ביחס ל-sample_project (cwd של הסוכן), לא ביחס לתהליך
        real = os.path.realpath(os.path.join(PROJECT_DIR, args.get("file_path", "")))
        if not real.startswith(os.path.realpath(PROJECT_DIR) + os.sep):
            reason = "חסום: אסור לכתוב מחוץ ל-sample_project/"

    if reason:
        print(f"[hook] DENY {tool}: {reason}")
        return {"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }}
    return {}  # מותר


async def run_agent(task):
    options = ClaudeAgentOptions(
        model="claude-opus-5-5",
        allowed_tools=["Read", "Glob", "Grep", "Write", "Bash"],
        cwd=PROJECT_DIR,                 # הסוכן עובד בתוך sample_project/
        max_turns=15,
        permission_mode="acceptEdits",   # עריכות קבצים מאושרות, השאר לפי allowed_tools
        hooks={"PreToolUse": [HookMatcher(hooks=[guard])]},  # בלי matcher = כל הכלים
    )

    async for message in query(prompt=task, options=options):
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, ToolUseBlock):
                    print(f"[tool] {block.name}({str(block.input)[:100]})")
                elif isinstance(block, TextBlock):
                    print(block.text)
        elif isinstance(message, ResultMessage):
            print(f"\n--- סיבובים: {message.num_turns} | עלות: ${message.total_cost_usd} "
                  f"| זמן: {message.duration_ms / 1000:.1f} שניות ---")


if __name__ == "__main__":
    asyncio.run(run_agent(sys.argv[1] if len(sys.argv) > 1 else TASK))
