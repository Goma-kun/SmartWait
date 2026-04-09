import json
import os
from datetime import datetime

STORE_PATH = os.path.expanduser("~/.smartwait_tasks.json")

PRIORITY_LABELS = {1: "🔴 高", 2: "🟡 中", 3: "🟢 低", 0: "未設定"}
PRIORITY_ORDER = {1: 0, 2: 1, 3: 2, 0: 3}


class TaskStore:
    def __init__(self):
        self._data: dict[str, dict] = {}
        self._load()

    def _load(self):
        if os.path.exists(STORE_PATH):
            try:
                with open(STORE_PATH, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception:
                self._data = {}

    def _save(self):
        with open(STORE_PATH, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def sync(self, remote_tasks: list[dict]):
        """Remindersから取得したタスクとローカルメタデータをマージする"""
        current_ids = {t["reminder_id"] for t in remote_tasks}

        # 完了済み・削除済みを除去
        self._data = {k: v for k, v in self._data.items() if k in current_ids}

        # 新規タスクを追加（既存のメタデータは保持）
        for task in remote_tasks:
            rid = task["reminder_id"]
            if rid not in self._data:
                self._data[rid] = {
                    "reminder_id": rid,
                    "name": task["name"],
                    "list_name": task["list_name"],
                    "due_date": task["due_date"],
                    "note": task["note"],
                    "priority": 0,       # 0=未設定, 1=高, 2=中, 3=低
                    "estimated_minutes": 0,  # 0=未設定
                    "added_at": datetime.now().isoformat(),
                }
            else:
                # Reminders側の変更を反映（名前・メモ・期日）
                self._data[rid]["name"] = task["name"]
                self._data[rid]["list_name"] = task["list_name"]
                self._data[rid]["due_date"] = task["due_date"]
                self._data[rid]["note"] = task["note"]

        self._save()

    def get_tasks(self, sort=True) -> list[dict]:
        tasks = list(self._data.values())
        if sort:
            tasks.sort(key=lambda t: (
                PRIORITY_ORDER.get(t["priority"], 3),
                t["name"]
            ))
        return tasks

    def get_suggested_tasks(self, available_minutes: int, max_count: int = 5) -> list[dict]:
        """待ち時間に合ったタスクを提案する"""
        tasks = self.get_tasks()
        suggested = []
        remaining = available_minutes

        # 優先度高 + 時間が合うものを先に
        for task in tasks:
            est = task["estimated_minutes"]
            if est > 0 and est <= remaining:
                suggested.append(task)
                remaining -= est
                if len(suggested) >= max_count:
                    break

        # 時間未設定のものを補充
        if len(suggested) < max_count:
            for task in tasks:
                if task not in suggested and task["estimated_minutes"] == 0:
                    suggested.append(task)
                    if len(suggested) >= max_count:
                        break

        return suggested

    def set_priority(self, reminder_id: str, priority: int):
        if reminder_id in self._data:
            self._data[reminder_id]["priority"] = priority
            self._save()

    def set_estimated_minutes(self, reminder_id: str, minutes: int):
        if reminder_id in self._data:
            self._data[reminder_id]["estimated_minutes"] = minutes
            self._save()

    def remove(self, reminder_id: str):
        if reminder_id in self._data:
            del self._data[reminder_id]
            self._save()

    def count(self) -> int:
        return len(self._data)
