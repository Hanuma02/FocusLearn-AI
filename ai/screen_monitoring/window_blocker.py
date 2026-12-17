"""
FocusLearn AI - Hard Desktop Application Blocker
Enforces Deep Focus boundaries by automatically suppressing and minimizing
all external desktop applications and websites on Windows.
"""
import sys
import time
import threading
import psutil

class DesktopAppBlocker:
    def __init__(self):
        self.is_blocking_active = False
        self.last_blocked_time = 0
        self.blocked_history = []
        self.focuslearn_hwnd = None
        self.deep_focus_expires_at = 0.0
        self._watchdog_thread = None
        self._lock = threading.Lock()

    def set_deep_focus_active(self, active: bool):
        """
        Activates or deactivates the 250ms strict Deep Focus watchdog thread.
        Uses a 5-second heartbeat timeout so blocking automatically releases
        if the sprint ends or the browser closes.
        """
        with self._lock:
            if active:
                was_inactive = time.time() >= self.deep_focus_expires_at
                self.deep_focus_expires_at = time.time() + 5.0
                if was_inactive:
                    self.minimize_all_other_windows()
                if self._watchdog_thread is None or not self._watchdog_thread.is_alive():
                    self._watchdog_thread = threading.Thread(
                        target=self._deep_focus_watchdog_loop,
                        daemon=True
                    )
                    self._watchdog_thread.start()
            else:
                self.deep_focus_expires_at = 0.0

    def minimize_all_other_windows(self):
        """Minimizes all currently open external application windows when Deep Focus starts."""
        if sys.platform != "win32":
            return
        try:
            import win32gui
            import win32con
            import win32process

            ignored_classes = {"Shell_TrayWnd", "Progman", "WorkerW", "Windows.UI.Core.CoreWindow"}

            def enum_cb(h, extra):
                if not win32gui.IsWindowVisible(h) or win32gui.IsIconic(h):
                    return True
                cls_name = win32gui.GetClassName(h)
                if cls_name in ignored_classes:
                    return True
                title = (win32gui.GetWindowText(h) or "").strip()
                if not title:
                    return True
                t_low = title.lower()
                if h == self.focuslearn_hwnd or any(k in t_low for k in ["focuslearn", "127.0.0.1:5000", "localhost:5000"]):
                    self.focuslearn_hwnd = h
                    return True
                # Skip minimizing system/hidden tool windows
                ex_style = win32gui.GetWindowLong(h, win32con.GWL_EXSTYLE)
                if ex_style & win32con.WS_EX_TOOLWINDOW:
                    return True
                self._force_minimize(h)
                return True

            win32gui.EnumWindows(enum_cb, None)
            if self.focuslearn_hwnd:
                self._force_foreground(self.focuslearn_hwnd)
        except Exception:
            pass

    @staticmethod
    def _switch_back_to_focuslearn_tab(hwnd):
        """Cycles browser tabs via Ctrl+Tab until the FocusLearn AI tab is active again."""
        try:
            import win32gui
            import win32api
            import win32con

            # Do not send Ctrl+Tab if Alt is currently held down
            if win32api.GetAsyncKeyState(win32con.VK_MENU) & 0x8000:
                return

            VK_CONTROL = 0x11
            VK_TAB = 0x09
            for _ in range(12):
                if win32gui.GetForegroundWindow() != hwnd:
                    break
                title = (win32gui.GetWindowText(hwnd) or "").lower()
                if any(k in title for k in ["focuslearn", "127.0.0.1:5000", "localhost:5000"]):
                    break
                win32api.keybd_event(VK_CONTROL, 0, 0, 0)
                win32api.keybd_event(VK_TAB, 0, 0, 0)
                win32api.keybd_event(VK_TAB, 0, win32con.KEYEVENTF_KEYUP, 0)
                win32api.keybd_event(VK_CONTROL, 0, win32con.KEYEVENTF_KEYUP, 0)
                time.sleep(0.05)
        except Exception:
            pass

    def _deep_focus_watchdog_loop(self):
        while time.time() < self.deep_focus_expires_at:
            try:
                self.block_if_restricted(strict_deep_focus=True)
            except Exception:
                pass
            time.sleep(0.25)

    @staticmethod
    def is_process_restricted(process_name, window_title="", restricted_list=None):
        if not restricted_list:
            restricted_list = [
                "discord", "steam", "spotify", "telegram", "whatsapp", "netflix",
                "deadshot", "play.io", "epicgameslauncher", "riotclientservices", "tiktok"
            ]
        p_lower = (process_name or "").lower()
        t_lower = (window_title or "").lower()

        if "focuslearn" in t_lower or "5000" in t_lower:
            return False

        for pat in restricted_list:
            pat_clean = (pat or "").lower().strip()
            if pat_clean and (pat_clean in p_lower or pat_clean in t_lower):
                return True
        return False

    @staticmethod
    def _force_minimize(hwnd):
        try:
            import win32gui
            import win32con
            win32gui.ShowWindowAsync(hwnd, win32con.SW_MINIMIZE)
            win32gui.PostMessage(hwnd, win32con.WM_SYSCOMMAND, win32con.SC_MINIMIZE, 0)
        except Exception:
            pass

    @staticmethod
    def _force_foreground(target_hwnd):
        try:
            import win32gui
            import win32con
            import win32process
            import win32api

            if not target_hwnd or not win32gui.IsWindow(target_hwnd):
                return False

            if win32gui.IsIconic(target_hwnd):
                win32gui.ShowWindowAsync(target_hwnd, win32con.SW_RESTORE)

            fg_hwnd = win32gui.GetForegroundWindow()
            cur_tid = win32api.GetCurrentThreadId()
            fg_tid = win32process.GetWindowThreadProcessId(fg_hwnd)[0] if fg_hwnd else 0
            target_tid = win32process.GetWindowThreadProcessId(target_hwnd)[0]

            attached_fg = False
            attached_target = False
            try:
                if fg_tid and fg_tid != cur_tid:
                    win32process.AttachThreadInput(cur_tid, fg_tid, True)
                    attached_fg = True
                if target_tid and target_tid != cur_tid:
                    win32process.AttachThreadInput(cur_tid, target_tid, True)
                    attached_target = True

                win32gui.BringWindowToTop(target_hwnd)
                win32gui.SetForegroundWindow(target_hwnd)
            finally:
                if attached_fg:
                    win32process.AttachThreadInput(cur_tid, fg_tid, False)
                if attached_target:
                    win32process.AttachThreadInput(cur_tid, target_tid, False)
            return True
        except Exception:
            return False

    def block_if_restricted(self, restricted_process_patterns=None, strict_deep_focus=False):
        """
        Inspects active window on Windows. If strict_deep_focus is True, blocks ALL
        external apps and websites, keeping the student locked into FocusLearn AI.
        """
        if sys.platform != "win32":
            return {"was_blocked": False}

        try:
            import win32gui
            import win32process

            hwnd = win32gui.GetForegroundWindow()
            if not hwnd:
                return {"was_blocked": False}

            window_title = win32gui.GetWindowText(hwnd) or ""
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process_name = ""
            if pid > 0:
                try:
                    proc = psutil.Process(pid)
                    process_name = proc.name().lower()
                except Exception:
                    pass

            p_lower = process_name.lower()
            t_lower = window_title.lower()

            # Guard: Never block FocusLearn AI itself, and remember its window handle
            is_focuslearn = any(k in t_lower for k in ["focuslearn", "127.0.0.1:5000", "localhost:5000", "focus learn"])
            if is_focuslearn:
                self.focuslearn_hwnd = hwnd
                return {"was_blocked": False}

            is_match = False
            matched_pattern = ""

            if strict_deep_focus:
                is_match = True
                matched_pattern = window_title if window_title else process_name
            else:
                if not restricted_process_patterns:
                    restricted_process_patterns = [
                        "discord", "steam", "spotify", "telegram", "whatsapp", "netflix",
                        "deadshot", "play.io", "epicgameslauncher", "riotclientservices", "tiktok"
                    ]
                for pat in restricted_process_patterns:
                    pat_clean = pat.lower().strip()
                    if pat_clean and (pat_clean in p_lower or pat_clean in t_lower):
                        is_match = True
                        matched_pattern = pat_clean
                        break

            if is_match:
                if hwnd != self.focuslearn_hwnd:
                    # External app (WhatsApp, Discord, Explorer, etc.) or separate window: minimize immediately!
                    self._force_minimize(hwnd)

                    restored = False
                    if self.focuslearn_hwnd and win32gui.IsWindow(self.focuslearn_hwnd):
                        restored = self._force_foreground(self.focuslearn_hwnd)

                    if not restored:
                        def enum_windows_callback(h, extra):
                            title = win32gui.GetWindowText(h)
                            if any(k in title.lower() for k in ["focuslearn", "127.0.0.1:5000", "localhost:5000"]):
                                self.focuslearn_hwnd = h
                                self._force_foreground(h)
                            return True
                        try:
                            win32gui.EnumWindows(enum_windows_callback, None)
                        except Exception:
                            pass
                elif strict_deep_focus and any(b in p_lower for b in ["chrome", "msedge", "brave", "firefox", "opera"]):
                    # User switched to another tab inside the same browser window: switch right back to FocusLearn tab
                    self._switch_back_to_focuslearn_tab(hwnd)

                self.blocked_history.append({"process": process_name, "title": window_title})
                reason = f"Deep Focus: Blocked external window [{matched_pattern}]. Stay on FocusLearn AI!" if strict_deep_focus else f"Restricted app '{matched_pattern}' automatically minimized by Blocker."
                return {
                    "was_blocked": True,
                    "process_name": process_name,
                    "window_title": window_title,
                    "reason": reason
                }

        except Exception:
            pass

        return {"was_blocked": False}

app_blocker = DesktopAppBlocker()
