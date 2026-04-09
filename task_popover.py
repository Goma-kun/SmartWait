"""
task_popover.py - NSPopover + WKWebView によるタスク一覧 UI
ナビゲーションボタンをクリックしてもポップオーバーが閉じない
"""
import json
import objc
from Foundation import NSObject, NSMakeRect, NSMakeSize
from AppKit import (NSPopover, NSPopoverBehaviorTransient,
                    NSViewController, NSSize)
from WebKit import (WKWebView, WKWebViewConfiguration,
                    WKUserContentController)

PAGE_SIZE = 10


# ── JS → Python メッセージハンドラ ─────────────────────────────────
class _JSBridge(NSObject):
    """WKScriptMessageHandler プロトコルの実装"""
    _callback = None

    def userContentController_didReceiveScriptMessage_(self, controller, message):
        if self._callback:
            try:
                data = json.loads(str(message.body()))
                self._callback(data)
            except Exception as e:
                print(f"[JSBridge] parse error: {e}", flush=True)


# ── ポップオーバー本体 ─────────────────────────────────────────────
class TaskPopover(NSObject):

    def init(self):
        self = objc.super(TaskPopover, self).init()
        if self is None:
            return None

        self._on_action = None   # Python 側コールバック(dict を受け取る)

        # JS ブリッジ
        self._bridge = _JSBridge.alloc().init()
        self._bridge._callback = self._handle_action

        # WKWebView
        config = WKWebViewConfiguration.alloc().init()
        uc = WKUserContentController.alloc().init()
        uc.addScriptMessageHandler_name_(self._bridge, "sw")
        config.setUserContentController_(uc)

        self._webview = WKWebView.alloc().initWithFrame_configuration_(
            NSMakeRect(0, 0, 340, 500), config)
        self._webview.setValue_forKey_(False, "drawsBackground")

        # ViewController / Popover
        vc = NSViewController.alloc().init()
        vc.setView_(self._webview)

        self._popover = NSPopover.alloc().init()
        self._popover.setContentViewController_(vc)
        self._popover.setContentSize_(NSMakeSize(340, 500))
        self._popover.setBehavior_(NSPopoverBehaviorTransient)
        self._popover.setAnimates_(False)

        return self

    # ── 表示制御 ────────────────────────────────────────────────────

    @objc.python_method
    def is_shown(self):
        return bool(self._popover.isShown())

    @objc.python_method
    def close(self):
        self._popover.close()

    @objc.python_method
    def show_from_button(self, button):
        from AppKit import NSMaxYEdge
        self._popover.showRelativeToRect_ofView_preferredEdge_(
            button.bounds(), button, NSMaxYEdge)

    @objc.python_method
    def toggle_from_button(self, button):
        if self.is_shown():
            self.close()
        else:
            self.show_from_button(button)

    # ── コンテンツ更新 ──────────────────────────────────────────────

    @objc.python_method
    def set_action_handler(self, callback):
        self._on_action = callback

    @objc.python_method
    def load_content(self, tasks, page, total, is_working=False, elapsed_sec=0):
        html = _build_html(tasks, page, total, is_working, elapsed_sec)
        self._webview.loadHTMLString_baseURL_(html, None)

    # ── 内部 ────────────────────────────────────────────────────────

    @objc.python_method
    def _handle_action(self, data: dict):
        if self._on_action:
            self._on_action(data)


# ── HTML 生成 ──────────────────────────────────────────────────────

def _build_html(tasks, page, total, is_working, elapsed_sec):
    start = page * PAGE_SIZE + 1
    end   = min((page + 1) * PAGE_SIZE, total)

    # ステータスバー
    if is_working:
        m, s = elapsed_sec // 60, elapsed_sec % 60
        status_html = f'<div class="status working">⚡ Claude Code 作業中&ensp;{m}:{s:02d}</div>'
    else:
        status_html = '<div class="status idle">⏸ Claude Code 待機中</div>'

    # タスク行
    rows_html = ""
    for task in tasks:
        name     = task["name"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        rid      = task["reminder_id"].replace('"', '\\"').replace("'", "\\'")
        priority = task.get("priority", 0)
        est      = task.get("estimated_minutes", 0)
        lname    = task.get("list_name", "").replace("<", "&lt;")
        p_emoji  = {1: "🔴", 2: "🟡", 3: "🟢"}.get(priority, "○")
        t_label  = f"{est}分" if est > 0 else "─"

        rows_html += f"""
<div class="row" onclick="toggle(this)">
  <div class="name-preview">{name[:52]}{"…" if len(name) > 52 else ""}</div>
  <div class="name-full" style="display:none">{name}</div>
  <div class="meta">{lname}&ensp;{p_emoji}&ensp;⏱{t_label}</div>
  <div class="actions" onclick="event.stopPropagation()">
    <button class="btn-done"  onclick="sw('complete','{rid}')">✅ 完了にする</button>
    <button class="btn-time"  onclick="sw('time','{rid}')">⏱ 時間設定</button>
    <button class="btn-hi"    onclick="sw('pri_hi','{rid}')">🔴 高</button>
    <button class="btn-mid"   onclick="sw('pri_mid','{rid}')">🟡 中</button>
    <button class="btn-lo"    onclick="sw('pri_lo','{rid}')">🟢 低</button>
  </div>
</div>"""

    # ページナビ
    prev_html = (f'<button class="nav" onclick="sw(\'prev\',\'{page-1}\')">'
                 f'◀ 前の{PAGE_SIZE}件</button>') if page > 0 else '<span></span>'
    next_html = (f'<button class="nav" onclick="sw(\'next\',\'{page+1}\')">'
                 f'次の{PAGE_SIZE}件 ▶</button>') if end < total else '<span></span>'
    page_info = f"{start}〜{end} / {total}件"

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0;font-family:-apple-system,sans-serif;font-size:13px}}
html,body{{height:100%;background:transparent}}
body{{display:flex;flex-direction:column;height:100%;background:#242424;color:#e8e8e8;border-radius:8px;overflow:hidden}}
.status{{padding:9px 14px;font-size:12px;border-bottom:1px solid #333;flex-shrink:0}}
.status.working{{color:#ffd60a}}.status.idle{{color:#888}}
.page-info{{padding:5px 14px;font-size:11px;color:#666;border-bottom:1px solid #333;flex-shrink:0}}
.scroll{{flex:1;overflow-y:auto}}
.row{{padding:7px 12px;border-bottom:1px solid #2e2e2e;cursor:pointer}}
.row:hover{{background:#2e2e2e}}
.name-preview{{font-size:13px;line-height:1.3;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.name-full{{font-size:13px;line-height:1.5;white-space:normal;word-break:break-all;padding-bottom:3px}}
.row.open .name-preview{{display:none}}
.row.open .name-full{{display:block!important}}
.meta{{font-size:10px;color:#666;margin-top:2px}}
.actions{{display:none;gap:5px;padding-top:7px;flex-wrap:wrap}}
.row.open .actions{{display:flex}}
.actions button{{background:#333;border:1px solid #555;border-radius:5px;color:#ddd;cursor:pointer;padding:3px 7px;font-size:11px}}
.actions button:hover{{background:#444}}
.btn-done{{color:#4caf50!important}}
.footer{{display:flex;justify-content:space-between;align-items:center;padding:7px 10px;border-top:1px solid #333;background:#1e1e1e;flex-shrink:0}}
button.nav{{background:#333;border:1px solid #555;border-radius:6px;color:#ddd;padding:5px 11px;font-size:11px;cursor:pointer}}
button.nav:hover{{background:#444}}
</style></head><body>
{status_html}
<div class="page-info">{page_info}</div>
<div class="scroll">{rows_html}</div>
<div class="footer">{prev_html}{next_html}</div>
<script>
function sw(action, data){{window.webkit.messageHandlers.sw.postMessage(JSON.stringify({{action,data}}))}}
function toggle(el){{el.classList.toggle('open')}}
</script>
</body></html>"""
