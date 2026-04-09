#!/usr/bin/env python3
"""
SmartWait - Claude Code の待ち時間を積みタスク消化に活用するメニューバーアプリ
メニューではなく NSPopover + WKWebView を使用（ボタンクリックで閉じない）
"""
import time
import threading
import objc
import rumps
from Foundation import NSObject
from AppKit import NSStatusBar
from reminders_fetcher import fetch_all_reminders, complete_reminder
from task_store import TaskStore, PRIORITY_LABELS
from claude_detector import ClaudeCodeDetector
from task_popover import TaskPopover, PAGE_SIZE

# アイコン状態
ICON_IDLE    = "⏸"
ICON_WORKING = "⚡"
ICON_DONE    = "✅"
ICON_LOADING = "↻"

# ポーリング間隔（秒）
POLL_INTERVAL = 3


# ── ステータスバーボタンのクリックを受け取る NSObject ───────────────
class ButtonHandler(NSObject):
    app_ref = None

    def handleClick_(self, sender):
        if self.app_ref:
            self.app_ref._on_icon_click()


# ── メインアプリ ────────────────────────────────────────────────────
class SmartWaitApp(rumps.App):

    def __init__(self):
        # rumps の quit_button を使わず、自前でメニューを持たない
        super().__init__(ICON_IDLE, quit_button=None)

        self.task_store  = TaskStore()
        self.detector    = ClaudeCodeDetector()
        self._is_working = False
        self._session_start: float | None = None
        self._tasks: list[dict] = []
        self._page   = 0
        self._popover: TaskPopover | None = None

        # ポーリングタイマー（メインスレッド）
        self._poll_timer = rumps.Timer(self._on_tick, POLL_INTERVAL)
        self._poll_timer.start()

        # run() 後に popover セットアップ
        rumps.Timer(self._setup_popover, 0.2).start()

        # 初回タスク読み込み
        self._start_loading()

    # ── セットアップ ────────────────────────────────────────────────

    def _setup_popover(self, timer):
        timer.stop()
        try:
            nsitem = self._nsapp.nsstatusitem

            # 既存メニューを外してボタンクリックを自前で受け取る
            nsitem.setMenu_(None)
            self._btn_handler = ButtonHandler.alloc().init()
            self._btn_handler.app_ref = self
            btn = nsitem.button()
            btn.setTarget_(self._btn_handler)
            btn.setAction_(objc.selector(
                ButtonHandler.handleClick_,
                selector=b'handleClick:',
                signature=b'v@:@'
            ))

            # ポップオーバー作成
            self._popover = TaskPopover.alloc().init()
            self._popover.set_action_handler(self._on_popover_action)
            self._refresh_popover()
        except Exception as e:
            print(f"[setup_popover] error: {e}", flush=True)

    # ── アイコンクリック ────────────────────────────────────────────

    def _on_icon_click(self):
        if self._popover is None:
            return
        btn = self._nsapp.nsstatusitem.button()
        if self._popover.is_shown():
            self._popover.close()
        else:
            self._refresh_popover()
            self._popover.show_from_button(btn)

    # ── ポップオーバー更新 ──────────────────────────────────────────

    def _refresh_popover(self):
        if self._popover is None:
            return
        elapsed = int(time.time() - self._session_start) if self._session_start else 0
        tasks   = self._get_page_tasks()
        self._popover.load_content(
            tasks=tasks,
            page=self._page,
            total=len(self._tasks),
            is_working=self._is_working,
            elapsed_sec=elapsed,
        )

    def _get_page_tasks(self) -> list[dict]:
        start = self._page * PAGE_SIZE
        return self._tasks[start:start + PAGE_SIZE]

    # ── JS アクション処理 ───────────────────────────────────────────

    def _on_popover_action(self, data: dict):
        action = data.get("action", "")
        rid    = data.get("data", "")

        if action == "complete":
            self._do_complete(rid)
        elif action == "time":
            self._do_set_time(rid)
        elif action == "pri_hi":
            self._do_set_priority(rid, 1)
        elif action == "pri_mid":
            self._do_set_priority(rid, 2)
        elif action == "pri_lo":
            self._do_set_priority(rid, 3)
        elif action == "prev":
            self._page = max(0, int(rid))
            self._refresh_popover()
        elif action == "next":
            max_page = max(0, (len(self._tasks) - 1) // PAGE_SIZE)
            self._page = min(max_page, int(rid))
            self._refresh_popover()

    def _do_complete(self, rid: str):
        task = next((t for t in self._tasks if t["reminder_id"] == rid), None)
        if not task:
            return
        # Swift は時間がかかるのでバックグラウンドで実行
        def _run():
            ok = complete_reminder(rid)
            if ok:
                self.task_store.remove(rid)
                self._tasks = self.task_store.get_tasks()
                max_page = max(0, (len(self._tasks) - 1) // PAGE_SIZE)
                self._page = min(self._page, max_page)
                self._refresh_popover()
                rumps.notification("SmartWait", "タスク完了！",
                                   task["name"][:60], sound=False)
            else:
                rumps.notification("SmartWait", "エラー",
                                   f"完了にできませんでした: {task['name'][:40]}", sound=False)
        threading.Thread(target=_run, daemon=True).start()

    def _do_set_time(self, rid: str):
        task = next((t for t in self._tasks if t["reminder_id"] == rid), None)
        if not task:
            return
        current = task.get("estimated_minutes", 0)
        resp = rumps.Window(
            message=f"「{task['name'][:30]}」\n所要時間（分）を入力",
            title="所要時間を設定",
            default_text=str(current) if current > 0 else "",
            ok="設定", cancel="キャンセル",
            dimensions=(200, 24),
        ).run()
        if resp.clicked and resp.text.strip():
            try:
                self.task_store.set_estimated_minutes(rid, int(resp.text))
                self._tasks = self.task_store.get_tasks()
                self._refresh_popover()
            except ValueError:
                rumps.alert("入力エラー", "数字を入力してください")

    def _do_set_priority(self, rid: str, priority: int):
        self.task_store.set_priority(rid, priority)
        self._tasks = self.task_store.get_tasks()
        self._refresh_popover()

    # ── ポーリング / 状態管理 ───────────────────────────────────────

    def _on_tick(self, _):
        _, working = self.detector.poll()

        if working and not self._is_working:
            self._is_working    = True
            self._session_start = time.time()
            self.title = ICON_WORKING
            self._refresh_popover()
            rumps.notification(
                "SmartWait", "Claude Code が作業を開始しました",
                f"積みタスクが {len(self._tasks)} 件あります。この時間を活用しましょう！",
                sound=False)

        elif not working and self._is_working:
            elapsed = int(time.time() - self._session_start) if self._session_start else 0
            self._is_working = False
            self.title = ICON_DONE
            self._refresh_popover()
            rumps.notification(
                "SmartWait", "Claude Code が完了しました",
                f"作業時間: {elapsed // 60}分{elapsed % 60:02d}秒",
                sound=False)
            threading.Timer(5.0, lambda: setattr(self, 'title', ICON_IDLE)).start()

        elif self._is_working and self._session_start:
            elapsed = int(time.time() - self._session_start)
            self.title = f"{ICON_WORKING}{elapsed // 60}:{elapsed % 60:02d}"

    # ── タスク読み込み ──────────────────────────────────────────────

    def _start_loading(self):
        self.title = ICON_LOADING
        threading.Thread(target=self._load_tasks, daemon=True).start()

    def _load_tasks(self):
        raw = fetch_all_reminders()
        self.task_store.sync(raw)
        self._tasks = self.task_store.get_tasks()
        self.title  = ICON_IDLE if not self._is_working else ICON_WORKING


# ── エントリポイント ────────────────────────────────────────────────
if __name__ == "__main__":
    SmartWaitApp().run()
