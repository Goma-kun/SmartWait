import psutil


# Claude Codeが「作業中」と判定するための子プロセス名
WORKER_PROCESS_NAMES = {
    "bash", "sh", "zsh", "node", "python", "python3",
    "git", "npm", "npx", "cargo", "go", "ruby", "java",
    "make", "cmake", "gcc", "clang", "tsc", "eslint",
}


def _find_claude_processes() -> list[psutil.Process]:
    """実行中の claude プロセスをすべて返す"""
    result = []
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            name = proc.info["name"] or ""
            cmdline = proc.info["cmdline"] or []
            cmdline_str = " ".join(cmdline).lower()
            if name.lower() == "claude" or "claude" in cmdline_str:
                result.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return result


def _has_worker_children(proc: psutil.Process) -> bool:
    """プロセスが作業用の子プロセスを持つか確認する"""
    try:
        children = proc.children(recursive=True)
        for child in children:
            try:
                cname = child.name().lower()
                if any(w in cname for w in WORKER_PROCESS_NAMES):
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except (psutil.NoSuchProcess, psutil.AccessDenied):
        pass
    return False


class ClaudeCodeDetector:
    def __init__(self):
        self._last_state = False

    def is_running(self) -> bool:
        """Claude Codeが起動しているか"""
        return len(_find_claude_processes()) > 0

    def is_working(self) -> bool:
        """Claude Codeが何かツールを実行中か（子プロセスあり）"""
        procs = _find_claude_processes()
        if not procs:
            return False
        return any(_has_worker_children(p) for p in procs)

    def poll(self) -> tuple[bool, bool]:
        """
        現在の状態をポーリングし (is_running, is_working) を返す。
        状態変化の検知に使う。
        """
        running = self.is_running()
        working = self.is_working() if running else False
        return running, working
