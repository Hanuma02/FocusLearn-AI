"""
FocusLearn AI - Active Application & Window Activity Monitor
Inspects active desktop window and process on Windows via Win32 API and psutil.
"""
import sys
import time
import re
import psutil

class WindowTracker:
    def __init__(self):
        self.last_window_title = ""
        self.last_process_name = ""
        self.last_switch_time = time.time()
        self.switch_count_recent = 0
        self.recent_switches_window = []

    def get_active_window(self):
        """
        Retrieves active window title and process name safely.
        """
        process_name = "unknown"
        window_title = ""

        if sys.platform == "win32":
            try:
                import win32gui
                import win32process
                
                hwnd = win32gui.GetForegroundWindow()
                if hwnd:
                    window_title = win32gui.GetWindowText(hwnd) or ""
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    if pid > 0:
                        try:
                            proc = psutil.Process(pid)
                            process_name = proc.name()
                        except (psutil.NoSuchProcess, psutil.AccessDenied):
                            process_name = "system"
            except Exception:
                pass
        
        # Detect window switch
        now = time.time()
        is_switch = False
        t_low = window_title.lower()
        last_t_low = self.last_window_title.lower()
        
        is_focuslearn = any(k in t_low for k in ["focuslearn", "focuslearn ai", "127.0.0.1:5000", "localhost:5000", "focus learn"])
        was_focuslearn = any(k in last_t_low for k in ["focuslearn", "focuslearn ai", "127.0.0.1:5000", "localhost:5000", "focus learn"])

        if is_focuslearn and was_focuslearn:
            # User is working inside FocusLearn website - navigation or interaction is NOT an app switch
            is_switch = False
            self.last_process_name = process_name
            self.last_window_title = window_title
        elif process_name != self.last_process_name or (window_title != self.last_window_title and not (is_focuslearn and was_focuslearn)):
            is_switch = True
            self.last_process_name = process_name
            self.last_window_title = window_title
            self.recent_switches_window.append(now)

        # Retain switches within last 30 seconds
        self.recent_switches_window = [t for t in self.recent_switches_window if now - t <= 30.0]

        return {
            "process_name": process_name,
            "window_title": window_title,
            "is_switch": is_switch,
            "switches_in_30s": len(self.recent_switches_window),
            "is_focuslearn": is_focuslearn
        }

    def categorize(self, process_name, window_title, rules=None):
        """
        Categorizes active window based on database rules or robust defaults.
        Categories: 'STUDY', 'POTENTIALLY DISTRACTING', 'COMMUNICATION', 'UTILITY', 'UNKNOWN'
        Returns: (category_name, is_blacklisted)
        """
        p_lower = (process_name or "").lower().strip()
        t_lower = (window_title or "").lower().strip()

        # Helper for fuzzy matching domain and app names (e.g., deadshot.io -> deadshot, DEADSHOT .io -> deadshotio)
        def _clean_str(s):
            if not s:
                return ""
            # Strip common web extensions
            s = re.sub(r'\.(com|io|org|net|app|edu|gov|co|tv|ai)$', '', s.lower().strip())
            # Remove whitespace and punctuation
            return re.sub(r'[\s\.\-_\(\)\/\\:\|]', '', s)

        p_clean = _clean_str(p_lower)
        t_clean = _clean_str(t_lower)

        # 0. Always recognize FocusLearn AI website and local learning interface as primary STUDY platform
        focuslearn_keywords = ["focuslearn", "focuslearnai", "1270015000", "localhost5000", "focuslearn"]
        for fk in focuslearn_keywords:
            if fk in t_clean or fk in p_clean:
                return "STUDY", False

        # Partition user rules: Prioritize specific restrictions over generic container whitelists
        blacklist_rules = []
        whitelist_rules = []
        generic_container_rules = []

        if rules:
            for rule in rules:
                r_proc = (rule.get("process_pattern") or "").lower().strip()
                cat_name = rule.get("category_name", "UNKNOWN")
                is_black = rule.get("is_blacklisted", False) or (cat_name == "POTENTIALLY DISTRACTING")
                
                # Check if it's a generic browser process (e.g. chrome.exe, msedge.exe)
                if r_proc in ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "chrome", "edge"]:
                    generic_container_rules.append(rule)
                elif is_black:
                    blacklist_rules.append(rule)
                else:
                    whitelist_rules.append(rule)

        # 1. Evaluate explicit RESTRICTED / BLACKLIST rules first (e.g., deadshot.io, steam, discord)
        for rule in blacklist_rules:
            r_proc = (rule.get("process_pattern") or "").strip()
            r_title = (rule.get("window_title_pattern") or "").strip()
            r_clean = _clean_str(r_proc)
            
            if r_clean and (r_clean in t_clean or r_clean in p_clean or r_proc.lower() in t_lower or r_proc.lower() in p_lower):
                if not r_title or _clean_str(r_title) in t_clean:
                    return "POTENTIALLY DISTRACTING", True

        # 2. Known built-in distracting apps & games
        distract_keywords = [
            "deadshot", "playio", "whatsapp", "discord", "steam", "spotify", 
            "telegram", "epicgames", "tiktok", "netflix", "twitch", "roblox", "instagram", "reddit"
        ]
        for dk in distract_keywords:
            if dk in t_clean or dk in p_clean:
                return "POTENTIALLY DISTRACTING", True

        # 3. Evaluate explicit STUDY / WHITELIST rules (e.g. antigravity, youtube.com, pycharm)
        for rule in whitelist_rules:
            r_proc = (rule.get("process_pattern") or "").strip()
            r_title = (rule.get("window_title_pattern") or "").strip()
            r_clean = _clean_str(r_proc)
            cat_name = rule.get("category_name", "STUDY")
            
            if r_clean and (r_clean in t_clean or r_clean in p_clean or r_proc.lower() in t_lower or r_proc.lower() in p_lower):
                if not r_title or _clean_str(r_title) in t_clean:
                    return cat_name, False

        # 4. Known built-in study apps & platforms
        study_keywords = [
            "antigravity", "code", "devenv", "pycharm", "idea64", "notion", 
            "obsidian", "anki", "zotero", "coursera", "edx", "arxiv", "scholar", "quizlet"
        ]
        for sk in study_keywords:
            if sk in t_clean or sk in p_clean:
                return "STUDY", False

        # 5. Generic container rules (e.g. chrome.exe without specific title match)
        for rule in generic_container_rules:
            r_proc = (rule.get("process_pattern") or "").lower().strip()
            cat_name = rule.get("category_name", "UNKNOWN")
            is_black = rule.get("is_blacklisted", False) or (cat_name == "POTENTIALLY DISTRACTING")
            if r_proc in p_lower or _clean_str(r_proc) in p_clean:
                return cat_name, is_black

        return "UNKNOWN", False
