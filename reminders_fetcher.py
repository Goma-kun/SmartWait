import subprocess
import os

SWIFT_SCRIPT          = os.path.join(os.path.dirname(__file__), "fetch_reminders.swift")
SWIFT_COMPLETE_SCRIPT = os.path.join(os.path.dirname(__file__), "complete_reminder.swift")


def fetch_all_reminders() -> list[dict]:
    """EventKit (Swift) 経由で未完了タスクをすべて取得する"""
    result = subprocess.run(
        ["swift", SWIFT_SCRIPT],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        print(f"Swift error: {result.stderr[:500]}")
        return []

    tasks = []
    for line in result.stdout.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("||")
        if len(parts) >= 3:
            tasks.append({
                "list_name": parts[0].strip(),
                "name": parts[1].strip(),
                "reminder_id": parts[2].strip(),
                "due_date": "",
                "note": "",
            })
    return tasks


def complete_reminder(reminder_id: str) -> bool:
    """指定IDのリマインダーを完了にする（Swift/EventKit）"""
    result = subprocess.run(
        ["swift", SWIFT_COMPLETE_SCRIPT, reminder_id],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.returncode == 0 and result.stdout.strip() == "OK"
