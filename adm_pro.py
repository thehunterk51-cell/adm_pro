#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Advanced Download Manager Pro
Features: Internal Browser, URL/Media Sniffer (yt-dlp), Live Network Flow,
          Settings Panel, Clipboard Monitor, Speed Limiter,
          Download Queue & Scheduler, Auto-Categorization, Modern UI, System Tray.
"""
import sys
import os
import json
import re
import uuid
import shutil
import subprocess
import importlib
import mimetypes
import threading
import winreg
from datetime import datetime, time as dtime
from urllib.parse import urlparse, unquote


# --- Auto-Installer ---
def ensure_dependencies():
    required = {
        "PyQt5": "PyQt5",
        "PyQtWebEngine": "PyQt5.QtWebEngineWidgets",
        "requests": "requests",
        "urllib3": "urllib3",
        "yt-dlp": "yt_dlp",
        "imageio-ffmpeg": "imageio_ffmpeg",
    }
    missing = []
    for pip_name, module_name in required.items():
        try:
            importlib.import_module(module_name)
        except ImportError:
            missing.append(pip_name)
    if missing:
        print(f"Installing missing libraries: {', '.join(missing)} ...")
        for pkg in missing:
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", "--upgrade", pkg])
                print(f"Successfully installed {pkg}")
            except Exception as e:
                print(f"Failed to install {pkg}: {e}")
                sys.exit(1)


def ffmpeg_path():
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def ffmpeg_available():
    return ffmpeg_path() is not None


ensure_dependencies()


# --- Imports ---
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLineEdit, QLabel,
                             QProgressBar, QFileDialog, QMessageBox, QStackedWidget,
                             QTableWidget, QTableWidgetItem, QHeaderView,
                             QComboBox, QScrollArea, QFrame, QGraphicsDropShadowEffect,
                             QSystemTrayIcon, QMenu, QAction, QCheckBox,
                             QSpinBox, QTimeEdit, QGroupBox, QFormLayout,
                             QSizePolicy, QDialog, QDialogButtonBox)
from PyQt5.QtCore import (QThread, pyqtSignal, QTimer, Qt, QUrl,
                          QMutex, QWaitCondition, QTime, QPoint)
from PyQt5.QtGui import QColor, QIcon, QPixmap, QFont
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import urllib3
from PyQt5.QtWebEngineWidgets import QWebEngineView, QWebEngineProfile, QWebEnginePage, QWebEngineScript
from PyQt5.QtWebEngineCore import QWebEngineUrlRequestInterceptor
import yt_dlp

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# --- Constants ---
MEDIA_SITE_HINTS = (
    'youtube.com', 'youtu.be', 'vimeo.com', 'dailymotion.com',
    'twitch.tv', 'tiktok.com', 'twitter.com', 'x.com',
    'facebook.com', 'instagram.com', 'soundcloud.com',
    'ok.ru', 'odnoklassniki.ru', 'vk.com', 'vkvideo.ru', 'vk.ru',
)
STREAM_HINTS = ('.m3u8', '.mpd', 'videoplayback')
DIRECT_EXTENSIONS = ('mp4', 'mkv', 'avi', 'mov', 'mp3', 'wav', 'flac',
                     'zip', 'rar', '7z', 'exe', 'pdf', 'doc', 'docx', 'iso', 'apk')

# Auto-Categorization map
CATEGORY_MAP = {
    'Videos':    ('mp4', 'mkv', 'avi', 'mov', 'wmv', 'flv', 'webm', 'ts', 'm4v'),
    'Audio':     ('mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a', 'wma'),
    'Documents': ('pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'epub', 'mobi', 'txt', 'odt'),
    'Programs':  ('exe', 'msi', 'zip', 'rar', '7z', 'iso', 'apk', 'dmg', 'tar', 'gz', 'bz2'),
}

# Clipboard-monitored extensions
CLIPBOARD_EXTENSIONS = (
    'zip', 'rar', '7z', 'exe', 'pdf', 'doc', 'docx', 'mp4', 'mkv',
    'avi', 'mov', 'mp3', 'wav', 'flac', 'iso', 'apk', 'tar', 'gz',
    'bz2', 'msi', 'dmg', 'epub', 'xls', 'xlsx', 'ppt', 'pptx', 'm4a',
    'ogg', 'webm', 'ts', 'wmv', 'flv',
)


# --- Helpers ---
def is_media_url(url):
    low = url.lower()
    if any(h in low for h in MEDIA_SITE_HINTS):
        return True
    if any(h in low for h in STREAM_HINTS):
        return True
    return False


def safe_filename_from_url(url):
    path = urlparse(url).path
    name = unquote(os.path.basename(path)) or "downloaded_file"
    return re.sub(r'[<>:"/\\|?*]', '_', name)


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


def format_size(num_bytes):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.2f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f} PB"


def format_speed(speed):
    if speed > 1024 * 1024:
        return f"{speed / 1024 / 1024:.2f} MB/s"
    elif speed > 1024:
        return f"{speed / 1024:.2f} KB/s"
    return f"{speed:.0f} B/s"


def get_default_download_dir():
    if sys.platform.startswith("win"):
        try:
            sub_key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, sub_key) as key:
                path = winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
                os.makedirs(path, exist_ok=True)
                return path
        except Exception:
            pass
    path = os.path.join(os.path.expanduser("~"), "Downloads")
    os.makedirs(path, exist_ok=True)
    return path


def config_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    path = os.path.join(base, "ADMPro")
    os.makedirs(path, exist_ok=True)
    return path


def categorize_file(filename, base_dir):
    """Return the appropriate subfolder path based on file extension."""
    _, ext = os.path.splitext(filename)
    ext = ext.lstrip('.').lower()
    for category, extensions in CATEGORY_MAP.items():
        if ext in extensions:
            return os.path.join(base_dir, category)
    return base_dir  # uncategorized → base dir


def unique_path(target_path):
    """Return a unique path by appending (N) if file already exists."""
    if not os.path.exists(target_path):
        return target_path
    base, ext = os.path.splitext(target_path)
    counter = 2
    while True:
        candidate = f"{base} ({counter}){ext}"
        if not os.path.exists(candidate):
            return candidate
        counter += 1


# ============================================================
# Settings Store
# ============================================================
class SettingsStore:
    """Reads/writes user settings from settings.json with atomic writes."""

    DEFAULTS = {
        "download_dir": "",          # populated at runtime
        "ad_blocker_enabled": True,
        "proxy_host": "",
        "proxy_port": "",
        "run_on_startup": False,
        "clipboard_monitor": True,
        "speed_limit_bytes": 0,      # 0 = unlimited
        "queue_sequential": False,
        "scheduler_enabled": False,
        "scheduler_start": "02:00",
        "scheduler_stop": "07:00",
        "auto_categorize": True,
        "segments": 8,
        "verify_ssl": True,
    }

    def __init__(self):
        self.path = os.path.join(config_dir(), "settings.json")
        self._data = dict(self.DEFAULTS)
        self._data["download_dir"] = get_default_download_dir()
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                saved = json.load(f)
                for k, v in saved.items():
                    if k in self._data:
                        self._data[k] = v
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self.save()   # create with defaults on first run

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def get(self, key, default=None):
        return self._data.get(key, default)

    def set(self, key, value):
        self._data[key] = value

    def set_startup(self, enabled):
        """Add/remove Windows startup registry entry."""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE)
            if enabled:
                exe = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(sys.argv[0])
                winreg.SetValueEx(key, "ADMPro", 0, winreg.REG_SZ, f'"{exe}"')
            else:
                try:
                    winreg.DeleteValue(key, "ADMPro")
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
        except Exception as e:
            print(f"Startup registry error: {e}")

    def build_proxy_dict(self):
        host = self._data.get("proxy_host", "").strip()
        port = self._data.get("proxy_port", "").strip()
        if host and port:
            proxy_url = f"http://{host}:{port}"
            return {"http": proxy_url, "https": proxy_url}
        return None


# ============================================================
# Task Store
# ============================================================
class TaskStore:
    def __init__(self, filename="tasks.json"):
        self.path = os.path.join(config_dir(), filename)
        self.tasks = {}
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self.tasks = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            self.tasks = {}

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.tasks, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def upsert(self, task_id, **fields):
        entry = self.tasks.get(task_id, {})
        entry.update(fields)
        entry["id"] = task_id
        self.tasks[task_id] = entry
        self.save()

    def remove(self, task_id):
        if task_id in self.tasks:
            del self.tasks[task_id]
            self.save()

    def unfinished(self):
        return [t for t in self.tasks.values() if t.get("status") != "completed"]


# ============================================================
# Speed Limiter Token Bucket
# ============================================================
class SpeedLimiter:
    """Token-bucket rate limiter shared across all active download threads."""

    def __init__(self, limit_bytes=0):
        self._limit = limit_bytes   # 0 = unlimited
        self._lock = threading.Lock()
        self._tokens = float(limit_bytes) if limit_bytes > 0 else 0.0
        self._last_refill = datetime.now()

    def set_limit(self, limit_bytes):
        with self._lock:
            self._limit = limit_bytes
            self._tokens = float(limit_bytes) if limit_bytes > 0 else 0.0
            self._last_refill = datetime.now()

    def consume(self, num_bytes):
        """Block until tokens are available, then consume them.
        Call this before writing each chunk in a download thread.
        """
        if self._limit <= 0:
            return   # unlimited
        while True:
            with self._lock:
                now = datetime.now()
                dt = (now - self._last_refill).total_seconds()
                self._last_refill = now
                self._tokens += dt * self._limit
                if self._tokens > self._limit:
                    self._tokens = float(self._limit)
                if self._tokens >= num_bytes:
                    self._tokens -= num_bytes
                    return
            threading.Event().wait(0.01)   # sleep 10ms then retry


# ============================================================
# Global Stylesheet
# ============================================================
GLOBAL_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0A0F1F;
    color: #EEF2FF;
    font-family: 'Segoe UI Variable', 'Segoe UI', 'Inter', 'Arial', sans-serif;
    font-size: 13px;
}
QLabel { color: #CBD5F5; background: transparent; }

QPushButton {
    background-color: #1B2440;
    color: #E7ECFF;
    border: 1px solid #2E3A5E;
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 600;
    font-size: 13px;
}
QPushButton:hover { background-color: #243055; border: 1px solid #22D3EE; color: #E0F2FE; }
QPushButton:pressed { background-color: #141C36; }
QPushButton:disabled { color: #4B5678; border: 1px solid #232C4A; background-color: #161E38; }

QPushButton#SidebarBtn {
    background-color: transparent; border: none; text-align: left;
    padding: 14px 18px; font-size: 15px; font-weight: 600;
    border-radius: 12px; color: #98A2C8;
}
QPushButton#SidebarBtn:hover { background-color: #1A2342; color: #D9E2FF; }
QPushButton#SidebarBtn:checked, QPushButton#SidebarBtn[active="true"] {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #4338CA, stop:0.55 #6D28D9, stop:1 #86198F);
    color: #E9D5FF; border-left: 3px solid #F472B6;
}

QPushButton#AccentBtn {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #6366F1, stop:0.45 #8B5CF6, stop:1 #D946EF);
    color: #FFFFFF; border: none; font-weight: 700;
}
QPushButton#AccentBtn:hover {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #4F46E5, stop:0.45 #7C3AED, stop:1 #C026D3);
}
QPushButton#AccentBtn:pressed {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #4338CA, stop:1 #A21CAF);
}

QLineEdit, QComboBox, QSpinBox, QTimeEdit {
    background-color: #101832; color: #EEF2FF; border: 1px solid #2C3860;
    border-radius: 10px; padding: 9px 12px; font-size: 13px;
    selection-background-color: #7C3AED;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {
    border: 2px solid #22D3EE; background-color: #141E3E;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background-color: #1B2440; color: #EEF2FF; border: 1px solid #2E3A5E;
    border-radius: 8px; selection-background-color: #7C3AED; outline: none;
}
QSpinBox::up-button, QSpinBox::down-button { background: #1B2440; border: none; }
QTimeEdit::up-button, QTimeEdit::down-button { background: #1B2440; border: none; }

QCheckBox { color: #CBD5F5; spacing: 8px; }
QCheckBox::indicator { width: 18px; height: 18px; border: 2px solid #33406E; border-radius: 5px; background: #101832; }
QCheckBox::indicator:hover { border-color: #22D3EE; }
QCheckBox::indicator:checked { background: #8B5CF6; border-color: #A78BFA; }

QGroupBox {
    border: 1px solid #2E3A5E; border-radius: 12px;
    margin-top: 14px; padding: 12px;
    color: #A5B4FC; font-weight: bold;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 6px; }

QProgressBar {
    border: none; background-color: #131B36; border-radius: 7px;
    text-align: center; color: #EEF2FF; font-weight: bold;
}
QProgressBar::chunk {
    background-color: qlineargradient(x1:0,y1:0,x2:1,y2:0,
        stop:0 #22D3EE, stop:0.35 #6366F1, stop:0.7 #A855F7, stop:1 #EC4899);
    border-radius: 7px;
}

QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #2E3A5E; border-radius: 5px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #6366F1; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: #2E3A5E; border-radius: 5px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QTableWidget {
    background-color: #101832; color: #EEF2FF; border: 1px solid #2C3860;
    border-radius: 10px; gridline-color: #232C4A; selection-background-color: #4338CA;
}
QTableWidget::item { padding: 6px; }
QTableWidget::item:selected { color: #FFFFFF; }
QHeaderView::section {
    background-color: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #131B36, stop:1 #0E1530);
    color: #22D3EE; padding: 10px;
    border: none; border-bottom: 2px solid #2E3A5E; font-weight: bold;
}

QMenu {
    background-color: #1B2440; color: #EEF2FF; border: 1px solid #2E3A5E;
    border-radius: 10px; padding: 6px;
}
QMenu::item { padding: 9px 22px; border-radius: 6px; }
QMenu::item:selected { background-color: #4C1D95; color: #E9D5FF; }
QMenu::separator { height: 1px; background: #2E3A5E; margin: 6px 8px; }

QToolTip {
    background-color: #101832; color: #E0F2FE; border: 1px solid #6366F1;
    border-radius: 6px; padding: 6px 8px;
}
QMessageBox { background-color: #0A0F1F; }
"""


# ============================================================
# Download Thread (Direct – single connection)
# ============================================================
class DownloadThread(QThread):
    progress = pyqtSignal(int, int, int)
    status   = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, url, save_path, start_byte=0, verify_ssl=True,
                 proxies=None, speed_limiter=None):
        super().__init__()
        self.url = url
        self.save_path = save_path
        self.start_byte = start_byte
        self.verify_ssl = verify_ssl
        self.proxies = proxies
        self.speed_limiter = speed_limiter
        self._is_running = True
        self._paused = False
        self.downloaded = start_byte
        self._mutex = QMutex()
        self._pause_cond = QWaitCondition()

    def run(self):
        try:
            session = requests.Session()
            retry = Retry(total=3, backoff_factor=1,
                          status_forcelist=[429, 500, 502, 503, 504])
            adapter = HTTPAdapter(max_retries=retry)
            session.mount("http://", adapter)
            session.mount("https://", adapter)
            if self.proxies:
                session.proxies.update(self.proxies)

            headers = {"Range": f"bytes={self.start_byte}-"} if self.start_byte > 0 else {}
            resp = session.get(self.url, headers=headers, stream=True,
                               timeout=30, verify=self.verify_ssl)
            resp.raise_for_status()
            if self.start_byte > 0 and resp.status_code != 206:
                self.start_byte = 0
                self.downloaded = 0

            total = int(resp.headers.get('content-length', 0)) + self.start_byte
            mode = 'ab' if self.start_byte > 0 else 'wb'
            os.makedirs(os.path.dirname(os.path.abspath(self.save_path)), exist_ok=True)
            last_time = datetime.now()
            last_bytes = self.downloaded

            with open(self.save_path, mode) as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not self._is_running:
                        self.finished.emit(False, "Cancelled")
                        return
                    self._mutex.lock()
                    while self._paused and self._is_running:
                        self._pause_cond.wait(self._mutex, 200)
                    self._mutex.unlock()
                    if not self._is_running:
                        self.finished.emit(False, "Cancelled")
                        return
                    if chunk:
                        if self.speed_limiter:
                            self.speed_limiter.consume(len(chunk))
                        f.write(chunk)
                        self.downloaded += len(chunk)
                        now = datetime.now()
                        dt = (now - last_time).total_seconds()
                        if dt >= 0.5:
                            speed = int((self.downloaded - last_bytes) / dt)
                            percent = int(self.downloaded / total * 100) if total > 0 else 0
                            self.progress.emit(percent, speed, self.downloaded)
                            last_time, last_bytes = now, self.downloaded

            self.progress.emit(100, 0, self.downloaded)
            self.status.emit("Completed")
            self.finished.emit(True, "Success")
        except Exception as e:
            self.status.emit(f"Error: {e}")
            self.finished.emit(False, str(e))

    def stop(self):
        self._is_running = False
        self._pause_cond.wakeAll()

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False
        self._pause_cond.wakeAll()


# ============================================================
# Multi-Segment Download Thread
# ============================================================
class MultiSegmentDownloadThread(QThread):
    progress          = pyqtSignal(int, int, int)
    status            = pyqtSignal(str)
    finished          = pyqtSignal(bool, str)
    filename_resolved = pyqtSignal(str, str)

    def __init__(self, url, save_path, segments=1, verify_ssl=True,
                 proxies=None, speed_limiter=None):
        super().__init__()
        self.url = url
        self.save_path = save_path
        self.segments = max(1, segments)
        self.verify_ssl = verify_ssl
        self.proxies = proxies
        self.speed_limiter = speed_limiter
        self._is_running = True
        self._paused = False
        self.downloaded = 0
        self._mutex = QMutex()
        self._pause_cond = QWaitCondition()
        self._seg_done = []
        self._seg_err = []

    def _session(self):
        s = requests.Session()
        retry = Retry(total=3, backoff_factor=1,
                      status_forcelist=[429, 500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry,
                              pool_connections=self.segments,
                              pool_maxsize=self.segments)
        s.mount("http://", adapter)
        s.mount("https://", adapter)
        if self.proxies:
            s.proxies.update(self.proxies)
        return s

    def _probe(self):
        s = self._session()
        try:
            r = s.head(self.url, timeout=20, verify=self.verify_ssl, allow_redirects=True)
            resp_to_use = r
            size = int(r.headers.get('content-length', 0))
            ranges = r.headers.get('accept-ranges', '').lower() == 'bytes'
            if not size:
                r2 = s.get(self.url, headers={"Range": "bytes=0-0"}, stream=True,
                           timeout=20, verify=self.verify_ssl)
                resp_to_use = r2
                ranges = r2.status_code == 206
                cr = r2.headers.get('content-range', '')
                if '/' in cr:
                    size = int(cr.split('/')[-1])
                r2.close()
            if os.path.isdir(self.save_path):
                resolved_name = None
                cd = resp_to_use.headers.get("content-disposition", "")
                if cd:
                    m = re.findall(r'filename\*?=(?:utf-8\'\')?([^;\n"]+)', cd, re.IGNORECASE)
                    if m:
                        resolved_name = unquote(m[0].strip(' "'))
                        resolved_name = re.sub(r'[<>:"/\\|?*]', '_', resolved_name)
                if not resolved_name:
                    resolved_name = safe_filename_from_url(resp_to_use.url)
                _, ext = os.path.splitext(resolved_name)
                if not ext or ext.lower() == '.html':
                    ct = resp_to_use.headers.get("content-type", "").split(";")[0].strip()
                    guessed_ext = mimetypes.guess_extension(ct)
                    if guessed_ext and guessed_ext != '.html':
                        if ext.lower() == '.html':
                            resolved_name = os.path.splitext(resolved_name)[0] + guessed_ext
                        else:
                            resolved_name += guessed_ext
                full_path = unique_path(os.path.join(self.save_path, resolved_name))
                resolved_name = os.path.basename(full_path)
                self.save_path = full_path
                self.filename_resolved.emit(resolved_name, full_path)
            return size, ranges
        except Exception:
            if os.path.isdir(self.save_path):
                fallback = safe_filename_from_url(self.url)
                full_path = unique_path(os.path.join(self.save_path, fallback))
                self.save_path = full_path
                self.filename_resolved.emit(os.path.basename(full_path), full_path)
            return 0, False

    def _download_segment(self, idx, start, end):
        """Download byte range [start, end] into .partN file.

        On resume we skip bytes already on disk, counting them toward
        global progress exactly once at the top of this call.
        """
        part_path = f"{self.save_path}.part{idx}"
        expected  = end - start + 1   # total bytes this segment must contain

        # ── Validate / clean up any leftover part from a previous run ────────
        on_disk = os.path.getsize(part_path) if os.path.exists(part_path) else 0
        if on_disk > expected:
            try:
                os.remove(part_path)
            except OSError:
                pass
            on_disk = 0

        # Count already-downloaded bytes toward global progress (once only).
        if on_disk > 0:
            self._mutex.lock()
            self.downloaded += on_disk
            self._mutex.unlock()

        # Already complete — nothing to do.
        if on_disk == expected:
            self._seg_done[idx] = True
            return

        # ── Download loop with retries ───────────────────────────────────────
        for attempt in range(1, 6):          # up to 5 attempts
            if not self._is_running:
                return

            # How many bytes are already in the part file right now?
            already = os.path.getsize(part_path) if os.path.exists(part_path) else 0
            seg_start = start + already      # first byte we still need

            if seg_start > end:
                # Part is complete.
                break

            session = self._session()
            try:
                r = session.get(
                    self.url,
                    headers={"Range": f"bytes={seg_start}-{end}"},
                    stream=True, timeout=30, verify=self.verify_ssl)

                if r.status_code == 416:
                    # Server says range not satisfiable – part may already be complete.
                    r.close()
                    break

                if r.status_code not in (206, 200):
                    r.close()
                    raise IOError(f"HTTP {r.status_code}")

                if r.status_code == 200 and already > 0:
                    # Server ignored the Range header and sent the whole file.
                    # Discard the part and restart from byte 0 of this segment.
                    r.close()
                    self._mutex.lock()
                    self.downloaded -= already
                    self._mutex.unlock()
                    try:
                        os.remove(part_path)
                    except OSError:
                        pass
                    already    = 0
                    seg_start  = start

                    r = session.get(
                        self.url,
                        headers={"Range": f"bytes={seg_start}-{end}"},
                        stream=True, timeout=30, verify=self.verify_ssl)
                    if r.status_code not in (206, 200):
                        r.close()
                        raise IOError(f"HTTP {r.status_code} on retry")

                # Write chunks, appending to part file.
                with open(part_path, 'ab') as fh:
                    for chunk in r.iter_content(chunk_size=65536):
                        if not self._is_running:
                            r.close()
                            return
                        # Pause support
                        self._mutex.lock()
                        while self._paused and self._is_running:
                            self._pause_cond.wait(self._mutex, 200)
                        self._mutex.unlock()
                        if not self._is_running:
                            r.close()
                            return
                        if chunk:
                            if self.speed_limiter:
                                self.speed_limiter.consume(len(chunk))
                            fh.write(chunk)
                            self._mutex.lock()
                            self.downloaded += len(chunk)
                            self._mutex.unlock()
                r.close()

            except Exception as exc:
                self._seg_err[idx] = str(exc)
                # Back off before retrying.
                wait_ticks = attempt * 10      # 1s, 2s, 3s, 4s, 5s
                for _ in range(wait_ticks):
                    if not self._is_running:
                        return
                    self.msleep(100)
                continue

            # ── Validate part size ───────────────────────────────────────────
            done_bytes = os.path.getsize(part_path) if os.path.exists(part_path) else 0
            if done_bytes >= expected:
                self._seg_done[idx] = True
                self._seg_err[idx]  = None
                return
            # Short read — loop will resume from where we left off.

        # Check one final time (handles the seg_start > end break above).
        done_bytes = os.path.getsize(part_path) if os.path.exists(part_path) else 0
        if done_bytes >= expected:
            self._seg_done[idx] = True
            self._seg_err[idx]  = None
        else:
            self._seg_done[idx] = False
            if not self._seg_err[idx]:
                self._seg_err[idx] = f"incomplete: {done_bytes}/{expected} bytes"

    def _merge_parts(self, count):
        """Concatenate .partN files into the final file in order."""
        # Sanity-check every part exists before touching the output file.
        for i in range(count):
            p = f"{self.save_path}.part{i}"
            if not os.path.exists(p):
                raise IOError(f"Part file missing before merge: {p}")

        # Write parts in order, then delete them.
        tmp_out = self.save_path + ".merging"
        try:
            with open(tmp_out, 'wb') as out:
                for i in range(count):
                    p = f"{self.save_path}.part{i}"
                    with open(p, 'rb') as fh:
                        shutil.copyfileobj(fh, out, length=2 * 1024 * 1024)
            # Atomic rename so a crash mid-merge doesn't corrupt the output.
            if os.path.exists(self.save_path):
                os.remove(self.save_path)
            os.rename(tmp_out, self.save_path)
        except Exception:
            # Clean up the temp file if something went wrong.
            try:
                os.remove(tmp_out)
            except OSError:
                pass
            raise

        # Remove part files only after a successful merge.
        for i in range(count):
            try:
                os.remove(f"{self.save_path}.part{i}")
            except OSError:
                pass

    def _single_connection(self, total_hint):
        s = self._session()
        start_byte = os.path.getsize(self.save_path) if os.path.exists(self.save_path) else 0
        headers = {"Range": f"bytes={start_byte}-"} if start_byte > 0 else {}
        r = s.get(self.url, headers=headers, stream=True, timeout=30, verify=self.verify_ssl)
        r.raise_for_status()
        if start_byte > 0 and r.status_code != 206:
            start_byte = 0
        total = int(r.headers.get('content-length', 0)) + start_byte
        self.downloaded = start_byte
        mode = 'ab' if start_byte > 0 else 'wb'
        last_time = datetime.now()
        last_bytes = self.downloaded
        with open(self.save_path, mode) as f:
            for chunk in r.iter_content(chunk_size=65536):
                if not self._is_running:
                    self.finished.emit(False, "Cancelled"); return
                self._mutex.lock()
                while self._paused and self._is_running:
                    self._pause_cond.wait(self._mutex, 200)
                self._mutex.unlock()
                if not self._is_running:
                    self.finished.emit(False, "Cancelled"); return
                if chunk:
                    if self.speed_limiter:
                        self.speed_limiter.consume(len(chunk))
                    f.write(chunk)
                    self.downloaded += len(chunk)
                    now = datetime.now()
                    dt = (now - last_time).total_seconds()
                    if dt >= 0.5:
                        speed = int((self.downloaded - last_bytes) / dt)
                        percent = int(self.downloaded / total * 100) if total else 0
                        self.progress.emit(percent, speed, self.downloaded)
                        last_time, last_bytes = now, self.downloaded
        self.progress.emit(100, 0, self.downloaded)
        self.status.emit("Completed")
        self.finished.emit(True, "Success")

    def run(self):
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.save_path)), exist_ok=True)
            total, ranges = self._probe()
            if not ranges or total <= 0 or self.segments == 1:
                self.status.emit("Downloading (single connection)...")
                self._single_connection(total)
                return

            self.status.emit(f"Downloading with {self.segments} connections...")

            # Calculate byte ranges for each segment.
            part = total // self.segments
            bounds = []
            for i in range(self.segments):
                start = i * part
                end   = total - 1 if i == self.segments - 1 else (start + part - 1)
                bounds.append((start, end))

            # Reset counters — _download_segment will add already-on-disk bytes.
            self.downloaded   = 0
            self._seg_done    = [False] * self.segments
            self._seg_err     = [None]  * self.segments

            seg_threads = []
            for i, (start, end) in enumerate(bounds):
                t = threading.Thread(target=self._download_segment,
                                     args=(i, start, end), daemon=True)
                t.start()
                seg_threads.append(t)

            last_time  = datetime.now()
            last_bytes = 0
            while any(t.is_alive() for t in seg_threads):
                self.msleep(400)
                if not self._is_running:
                    break
                now = datetime.now()
                dt  = (now - last_time).total_seconds()
                if dt >= 0.5:
                    speed   = int((self.downloaded - last_bytes) / dt)
                    percent = int(self.downloaded / total * 100) if total else 0
                    self.progress.emit(percent, speed, self.downloaded)
                    last_time, last_bytes = now, self.downloaded

            for t in seg_threads:
                t.join()

            if not self._is_running:
                self.finished.emit(False, "Cancelled")
                return

            if not all(self._seg_done):
                reason = next((e for e in self._seg_err if e), "unknown error")
                failed = [i for i, d in enumerate(self._seg_done) if not d]
                self.finished.emit(
                    False,
                    f"Segment(s) {failed} failed: {reason}. Press Retry to try again.")
                return

            # Verify each part has the expected number of bytes before merging.
            bad_parts = []
            for i, (start, end) in enumerate(bounds):
                expected  = end - start + 1
                part_path = f"{self.save_path}.part{i}"
                actual    = os.path.getsize(part_path) if os.path.exists(part_path) else 0
                if actual != expected:
                    bad_parts.append(f"part{i}: {actual}/{expected}")
            if bad_parts:
                self.finished.emit(
                    False,
                    f"Part size mismatch before merge: {', '.join(bad_parts)}. Press Retry.")
                return

            self.status.emit("Merging parts...")
            self._merge_parts(self.segments)

            # Verify merged file size.
            final_size = os.path.getsize(self.save_path) if os.path.exists(self.save_path) else 0
            if total and final_size != total:
                self.finished.emit(
                    False,
                    f"Merged size mismatch ({final_size}/{total} bytes). Press Retry.")
                return

            self.progress.emit(100, 0, self.downloaded)
            self.status.emit("Completed")
            self.finished.emit(True, "Success")

        except Exception as e:
            self.finished.emit(False, str(e))

    def stop(self):
        self._is_running = False
        self._pause_cond.wakeAll()

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False
        self._pause_cond.wakeAll()


# ============================================================
# Media Download Thread (yt-dlp)
# ============================================================
class MediaDownloadThread(QThread):
    progress = pyqtSignal(int, int, int)
    status   = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, url, save_dir, fmt=None, proxies=None, quality_label=None):
        super().__init__()
        self.url = url
        self.save_dir = save_dir
        self.fmt = fmt
        self.proxies = proxies
        self.quality_label = quality_label   # e.g. "720p", "1080p", "Best"
        self._cancel = False
        self.downloaded = 0

    def _hook(self, d):
        if self._cancel:
            raise Exception("Cancelled by user")
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            self.downloaded = d.get('downloaded_bytes', 0)
            speed = int(d.get('speed') or 0)
            percent = int(self.downloaded / total * 100) if total else 0
            frag_idx = d.get('fragment_index')
            frag_count = d.get('fragment_count')
            if frag_count:
                self.status.emit(f"Downloading parts {frag_idx}/{frag_count}")
            self.progress.emit(percent, speed, self.downloaded)
        elif d['status'] == 'finished':
            self.status.emit("All parts done, merging...")

    def _post_hook(self, d):
        if d.get('status') == 'started':
            self.status.emit("Merging / finalizing...")

    def run(self):
        try:
            # Build output template — append quality label when provided
            if self.quality_label:
                # Sanitize label for use in filename (strip ⭐ and spaces)
                safe_q = re.sub(r'[^\w\-\.]', '_', self.quality_label).strip('_')
                tmpl = os.path.join(self.save_dir, f'%(title)s [{safe_q}].%(ext)s')
            else:
                tmpl = os.path.join(self.save_dir, '%(title)s.%(ext)s')
            opts = {
                'outtmpl': tmpl,
                'progress_hooks': [self._hook],
                'postprocessor_hooks': [self._post_hook],
                'noprogress': True, 'quiet': True, 'no_warnings': True,
                'format': self.fmt or 'bestvideo+bestaudio/best',
                'merge_output_format': 'mp4/mkv',
                'ignoreerrors': False,
                'concurrent_fragment_downloads': 4,
                'fragment_retries': 10, 'retries': 10,
                'skip_unavailable_fragments': False,
                'continuedl': True, 'keepvideo': False,
            }
            if self.proxies:
                proxy_url = self.proxies.get("https") or self.proxies.get("http", "")
                if proxy_url:
                    opts['proxy'] = proxy_url
            ff = ffmpeg_path()
            if ff:
                opts['ffmpeg_location'] = ff
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])
            self.progress.emit(100, 0, self.downloaded)
            self.status.emit("Completed")
            self.finished.emit(True, "Success")
        except Exception as e:
            self.finished.emit(False, str(e))

    def stop(self):
        self._cancel = True

    def pause(self):
        pass

    def resume(self):
        pass

    @property
    def _paused(self):
        return False


# ============================================================
# Video Extractor Thread
# ============================================================
class VideoExtractThread(QThread):
    url_ready = pyqtSignal(str)
    error     = pyqtSignal(str)

    def __init__(self, page_url):
        super().__init__()
        self.page_url = page_url

    def run(self):
        try:
            opts = {'quiet': True, 'no_warnings': True, 'format': 'best[ext=mp4]/best'}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.page_url, download=False)
                url = info.get('url') or ''
                if not url and info.get('formats'):
                    url = info['formats'][-1].get('url', '')
                if url:
                    self.url_ready.emit(url)
                else:
                    self.error.emit("No playable video URL found")
        except Exception as e:
            self.error.emit(str(e))


# ============================================================
# Ad Blocker
# ============================================================
class AdBlockUpdateThread(QThread):
    updated = pyqtSignal(int)

    def __init__(self, ad_blocker):
        super().__init__()
        self.ad_blocker = ad_blocker

    def run(self):
        try:
            count = self.ad_blocker.update_from_remote()
            self.updated.emit(count)
        except Exception:
            self.updated.emit(len(self.ad_blocker.domains))


class AdBlocker:
    BUILTIN_DOMAINS = (
        'doubleclick.net', 'googlesyndication.com', 'googleadservices.com',
        'google-analytics.com', 'googletagmanager.com', 'googletagservices.com',
        'adservice.google.com', 'pagead2.googlesyndication.com',
        'adnxs.com', 'adsystem.com', 'amazon-adsystem.com',
        'ads.yahoo.com', 'advertising.com', 'adcolony.com',
        'scorecardresearch.com', 'quantserve.com', 'quantcount.com',
        'taboola.com', 'outbrain.com', 'criteo.com', 'criteo.net',
        'rubiconproject.com', 'pubmatic.com', 'openx.net', 'casalemedia.com',
        'moatads.com', 'adsrvr.org', 'mathtag.com', 'bidswitch.net',
        'zedo.com', 'sharethrough.com', 'smartadserver.com', 'teads.tv',
        'facebook.net', 'connect.facebook.net', 'analytics.twitter.com',
        'ads-twitter.com', 'hotjar.com', 'mixpanel.com', 'segment.com',
        'segment.io', 'branch.io', 'appsflyer.com', 'adjust.com',
        'chartbeat.com', 'newrelic.com', 'nr-data.net', 'bugsnag.com',
        'optimizely.com', 'crazyegg.com', 'mouseflow.com', 'fullstory.com',
        'yandex.ru/metrika', 'mc.yandex.ru', 'adform.net', 'adroll.com',
        'media.net', 'revcontent.com', 'mgid.com', 'propellerads.com',
        'popads.net', 'popcash.net', 'exoclick.com', 'juicyads.com',
        'trafficjunky.net', 'onclickads.net', 'adsterra.com',
    )
    REMOTE_LIST_URL = "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts"

    def __init__(self, enabled=True, verify_ssl=True):
        self.enabled = enabled
        self.verify_ssl = verify_ssl
        self.domains = set(self.BUILTIN_DOMAINS)
        self.blocked_count = 0
        self.cache_path = os.path.join(config_dir(), "adblock_hosts.txt")
        self._load_cache()

    def _load_cache(self):
        try:
            if os.path.exists(self.cache_path):
                with open(self.cache_path, "r", encoding="utf-8") as f:
                    self._parse_hosts(f.read())
        except OSError:
            pass

    def _parse_hosts(self, text):
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ('0.0.0.0', '127.0.0.1'):
                host = parts[1].lower().strip()
                if host and host not in ('localhost',):
                    self.domains.add(host)
            elif len(parts) == 1 and '.' in parts[0]:
                self.domains.add(parts[0].lower())

    def update_from_remote(self):
        try:
            resp = requests.get(self.REMOTE_LIST_URL, timeout=30, verify=self.verify_ssl)
            resp.raise_for_status()
            text = resp.text
            self._parse_hosts(text)
            try:
                with open(self.cache_path, "w", encoding="utf-8") as f:
                    f.write(text)
            except OSError:
                pass
        except Exception:
            pass
        return len(self.domains)

    def should_block(self, url):
        if not self.enabled:
            return False
        try:
            host = urlparse(url).netloc.lower()
        except Exception:
            return False
        if not host:
            return False
        if ':' in host:
            host = host.split(':', 1)[0]
        if host in self.domains:
            return True
        labels = host.split('.')
        for i in range(1, len(labels) - 1):
            if '.'.join(labels[i:]) in self.domains:
                return True
        return False


# ============================================================
# CSS for cosmetic ad hiding
# ============================================================
ADBLOCK_COSMETIC_CSS = """
[id^="ad-"], [id^="ads-"], [id*="-ad-"], [id$="-ad"], [id$="-ads"],
[class^="ad-"], [class*=" ad-"], [class*="-ads"], [class*="adbox"],
[class*="ad-banner"], [class*="ad-container"], [class*="advert"],
[class*="sponsor"], [id*="google_ads"], ins.adsbygoogle,
iframe[src*="doubleclick"], iframe[src*="googlesyndication"],
iframe[src*="/ads/"], iframe[id*="google_ads"],
.ad, .ads, .adsbox, .ad-slot, .ad-wrapper, .banner-ad, .sponsored {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
    max-height: 0 !important;
}
"""

FLASH_HIDE_CSS = """
embed[type="application/x-shockwave-flash"],
object[type="application/x-shockwave-flash"],
object[classid*="clsid:D27CDB6E"],
*[data*=".swf"], *[src*=".swf"],
.flash-container, .flash-content, .flashplayer,
.flash-wrapper, #flashContainer, #flashContent,
#flash-wrapper, .flash-video, .flash-message,
.no-flash, .flash-warning, .flash-notice,
.install-flash, [id*="flash_"],
embed[type*="flash"], object>param[name="movie"],
div[id*="flashmessage"], div[class*="no-flash"] {
    display: none !important; visibility: hidden !important;
    height: 0 !important; width: 0 !important;
    overflow: hidden !important; position: absolute !important;
    opacity: 0 !important; pointer-events: none !important;
}
"""


# ============================================================
# In-page floating "Download Video" button (injected into Browser page)
# A compact IDM-style badge that overlays the top-right corner of the
# playing video itself and follows it on scroll/resize. Reports the
# best direct media URL to the app via the console bridge (__ADM_VIDEO_DL__).
# ============================================================
VIDEO_BUTTON_JS = """
(function() {
    if (window.__admVideoBtnInstalled) return;
    window.__admVideoBtnInstalled = true;

    function getHost() {
        return document.body || document.documentElement;
    }

    // Idempotent across JS worlds (ApplicationWorld + MainWorld fallback).
    function getOrCreateButton() {
        var existing = document.getElementById('adm-download-video-btn');
        if (existing) return existing;
        var b = document.createElement('div');
        b.id = 'adm-download-video-btn';
        // Build with textContent, NOT innerHTML — sites with a
        // Trusted-Types CSP (e.g. YouTube) reject innerHTML strings.
        var icon = document.createElement('span');
        icon.style.cssText = 'font-size:16px;line-height:1;';
        icon.textContent = '\\u2913';
        var label = document.createElement('span');
        label.style.cssText = 'font-size:12px;font-weight:600;';
        label.textContent = 'Download';
        b.appendChild(icon);
        b.appendChild(label);
        b.title = 'Download video (ADM Pro)';
        b.style.cssText =
            'position:fixed;z-index:2147483647;display:none;cursor:pointer;' +
            'background:rgba(15,20,45,.92);border:2px solid #8B5CF6;' +
            'border-radius:22px;padding:7px 13px;color:#fff;user-select:none;' +
            'font:600 12px "Segoe UI",Arial,sans-serif;gap:6px;align-items:center;' +
            'justify-content:center;box-shadow:0 4px 18px rgba(0,0,0,.55);' +
            'white-space:nowrap;';
        b.onmouseenter = function() {
            b.style.borderColor = '#22D3EE';
            b.style.background = 'rgba(99,102,241,.95)';
        };
        b.onmouseleave = function() {
            b.style.borderColor = '#8B5CF6';
            b.style.background = 'rgba(15,20,45,.92)';
        };
        b.onclick = function() {
            var info = window.__admGetVideoInfo();
            if (!info) return;
            try {
                // Shared across JS worlds — polled by the app from MainWorld.
                document.documentElement.setAttribute('data-adm-dl', JSON.stringify(info));
            } catch (e) {}
            console.log('__ADM_VIDEO_DL__' + JSON.stringify(info));
        };
        getHost().appendChild(b);
        return b;
    }

    function findVideo() {
        var vids = document.querySelectorAll('video');
        for (var i = 0; i < vids.length; i++) {
            var v = vids[i];
            var src = v.currentSrc || v.src || '';
            if (!src && v.querySelector) {
                var s = v.querySelector('source');
                if (s) src = s.src || '';
            }
            if (src && src.indexOf('about:blank') !== 0) return v;
        }
        return vids.length ? vids[0] : null;
    }

    function bestDirectUrl(video) {
        var src = (video.currentSrc || video.src || '').trim();
        if (src && src.indexOf('blob:') !== 0) return src;
        var out = src;
        try {
            var entries = window.performance.getEntriesByType('resource') || [];
            for (var i = entries.length - 1; i >= 0; i--) {
                var n = entries[i].name || '';
                if (/\\.m3u8(\\?|$)/.test(n) || /\\.mpd(\\?|$)/.test(n) ||
                    n.indexOf('videoplayback') >= 0) { out = n; break; }
            }
        } catch (e) {}
        return out;
    }

    window.__admGetVideoInfo = function() {
        var v = findVideo();
        if (!v) return null;
        var url = bestDirectUrl(v);
        if (!url || url.indexOf('blob:') === 0) url = location.href;  // page URL → yt-dlp
        return { url: url, title: document.title, pageUrl: location.href };
    };

    // Pin the badge to the top-right corner of the video element.
    function positionOverVideo(b, v) {
        var r = v.getBoundingClientRect();
        if (!r || r.width < 40 || r.height < 40) {
            b.style.display = 'none';
            return;
        }
        var w = b.offsetWidth || 118;
        var h = b.offsetHeight || 36;
        b.style.left = Math.max(6, r.right - w - 10) + 'px';
        b.style.top  = Math.max(6, r.top + 10) + 'px';
        b.style.display = 'flex';
    }

    function update() {
        try {
            var host = getHost();
            if (!host) return;
            var btn = getOrCreateButton();
            var v = findVideo();
            if (v) {
                positionOverVideo(btn, v);
            } else {
                btn.style.display = 'none';
            }
        } catch (e) {}
    }

    if (window.MutationObserver) {
        var obs = new MutationObserver(function() { window.setTimeout(update, 250); });
        obs.observe(document.documentElement, { childList: true, subtree: true });
    }
    window.addEventListener('scroll', function() { window.setTimeout(update, 120); }, true);
    window.addEventListener('resize', update);
    document.addEventListener('play', update, true);
    document.addEventListener('pause', update, true);
    document.addEventListener('timeupdate', function() { window.setTimeout(update, 400); }, true);
    document.addEventListener('DOMContentLoaded', update);
    window.setInterval(update, 800);
    update();
})();
"""


# ============================================================
# Media Interceptor
# ============================================================
class MediaInterceptor(QWebEngineUrlRequestInterceptor):
    HINTS = ('.m3u8', '.mpd', '.mp4', '.m4a', '.webm', 'videoplayback')

    def __init__(self, on_media, ad_blocker=None):
        super().__init__()
        self.on_media = on_media
        self.ad_blocker = ad_blocker

    def interceptRequest(self, info):
        url = info.requestUrl().toString()
        if self.ad_blocker and self.ad_blocker.should_block(url):
            self.ad_blocker.blocked_count += 1
            info.block(True)
            return
        low = url.lower()
        if any(h in low for h in self.HINTS):
            self.on_media(url)


# ============================================================
# Clipboard Monitor
# ============================================================
class ClipboardMonitor(QThread):
    """Polls the system clipboard for downloadable URLs every second."""
    link_detected = pyqtSignal(str)

    def __init__(self, app):
        super().__init__()
        self._app = app
        self._running = True
        self._last_url = ""

    def run(self):
        while self._running:
            try:
                clipboard = self._app.clipboard()
                text = clipboard.text().strip()
                if text and text != self._last_url:
                    if self._is_downloadable(text):
                        self._last_url = text
                        self.link_detected.emit(text)
            except Exception:
                pass
            self.msleep(1000)

    @staticmethod
    def _is_downloadable(text):
        if not re.match(r'^https?://', text, re.IGNORECASE):
            return False
        low = text.lower().split('?')[0]   # strip query string for ext check
        return any(low.endswith('.' + ext) for ext in CLIPBOARD_EXTENSIONS)

    def stop(self):
        self._running = False


# ============================================================
# Clipboard Popup (toast near system tray)
# ============================================================
class ClipboardPopup(QDialog):
    """Small non-blocking popup asking the user to download a detected URL."""

    def __init__(self, url, parent=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.url = url
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("""
            QDialog { background: transparent; }
            QWidget#popup_body {
                background-color: #141C38;
                border: 2px solid #8B5CF6;
                border-radius: 14px;
            }
            QLabel { color: #EEF2FF; background: transparent; border: none; }
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        body = QWidget()
        body.setObjectName("popup_body")
        outer.addWidget(body)

        layout = QVBoxLayout(body)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(10)

        title = QLabel("⬇ ADM Pro – Download Link Detected")
        title.setStyleSheet("font-size: 13px; font-weight: bold; color: #A78BFA; background: transparent; border: none;")
        layout.addWidget(title)

        short = url if len(url) <= 60 else url[:57] + "..."
        url_lbl = QLabel(short)
        url_lbl.setToolTip(url)
        url_lbl.setWordWrap(True)
        url_lbl.setStyleSheet("font-size: 11px; color: #94A3B8; background: transparent; border: none;")
        layout.addWidget(url_lbl)

        btn_row = QHBoxLayout()
        btn_download = QPushButton("⬇ Download Now")
        btn_download.setObjectName("AccentBtn")
        btn_download.clicked.connect(self._on_download)
        btn_ignore = QPushButton("✕ Dismiss")
        btn_ignore.clicked.connect(self.reject)
        btn_row.addWidget(btn_download)
        btn_row.addWidget(btn_ignore)
        layout.addLayout(btn_row)

        # Position near bottom-right of screen
        screen = QApplication.primaryScreen().availableGeometry()
        self.move(screen.right() - self.width() - 20,
                  screen.bottom() - self.height() - 60)

        # Auto-close after 10 seconds
        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.timeout.connect(self.reject)
        self._auto_timer.start(10000)

    def _on_download(self):
        self._auto_timer.stop()
        self.accept()

    def closeEvent(self, event):
        self._auto_timer.stop()
        super().closeEvent(event)


# ============================================================
# UI Card Frame
# ============================================================
class CardFrame(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "background-color: #141C38; border-radius: 14px; border: 1px solid #2E3A5E;")
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(124, 58, 237, 60))   # soft violet glow
        self.setGraphicsEffect(shadow)


# ============================================================
# Download Item Widget
# ============================================================
class DownloadItemWidget(CardFrame):
    download_finished = pyqtSignal(object)   # emitted on completion/error for queue

    def __init__(self, url, save_path, verify_ssl=True, is_media=None,
                 task_id=None, store=None, settings=None, speed_limiter=None,
                 autostart=True, queued_mode=False, parent=None):
        super().__init__(parent)
        self.url = url
        self.save_path = save_path
        self.verify_ssl = verify_ssl
        self.is_media = is_media_url(url) if is_media is None else is_media
        self.task_id = task_id or uuid.uuid4().hex
        self.store = store
        self.settings = settings
        self.speed_limiter = speed_limiter
        self.autostart = autostart
        self.queued_mode = queued_mode   # True = waiting in sequential queue
        self.thread = None
        self.last_speed = 0
        self._last_downloaded = 0
        self.init_ui()
        self._persist(status="queued", downloaded=0)
        if queued_mode:
            self.status_lbl.setText("⏳ Queued")
            self.status_lbl.setStyleSheet("color: #FBBF24; background: transparent; border: none;")

    def _persist(self, **fields):
        if self.store is not None:
            data = {"url": self.url, "save_path": self.save_path, "is_media": self.is_media}
            data.update(fields)
            self.store.upsert(self.task_id, **data)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(10)

        top_layout = QHBoxLayout()
        if os.path.isdir(self.save_path) and not self.is_media:
            label = "Resolving filename..."
        else:
            label = os.path.basename(self.save_path) or self.url
        prefix = "🎬 " if self.is_media else "📄 "
        self.name_lbl = QLabel(prefix + label)
        self.name_lbl.setStyleSheet("font-size: 15px; font-weight: bold; color: #F4F7FF; background: transparent; border: none;")
        self.size_lbl = QLabel("0 B")
        self.size_lbl.setStyleSheet("color: #94A3B8; background: transparent; border: none;")
        top_layout.addWidget(self.name_lbl)
        top_layout.addStretch()
        top_layout.addWidget(self.size_lbl)
        layout.addLayout(top_layout)

        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setTextVisible(False)
        layout.addWidget(self.progress_bar)

        bot_layout = QHBoxLayout()
        self.speed_lbl = QLabel("0 KB/s")
        self.speed_lbl.setStyleSheet("color: #22D3EE; font-weight: bold; background: transparent; border: none;")
        self.status_lbl = QLabel("Ready")
        self.status_lbl.setStyleSheet("color: #94A3B8; background: transparent; border: none;")

        self.btn_start = QPushButton("▶ Start")
        self.btn_start.setFixedWidth(90)
        self.btn_start.clicked.connect(self.toggle_download)
        if self.queued_mode:
            self.btn_start.setEnabled(False)

        self.btn_cancel = QPushButton("✕")
        self.btn_cancel.setFixedWidth(40)
        self.btn_cancel.clicked.connect(self.cancel)

        self.btn_open = QPushButton("📂 Open")
        self.btn_open.setFixedWidth(80)
        self.btn_open.setVisible(False)
        self.btn_open.clicked.connect(self.open_file)

        bot_layout.addWidget(self.speed_lbl)
        bot_layout.addWidget(self.status_lbl)
        bot_layout.addStretch()
        bot_layout.addWidget(self.btn_start)
        bot_layout.addWidget(self.btn_open)
        bot_layout.addWidget(self.btn_cancel)
        layout.addLayout(bot_layout)

    def toggle_download(self):
        if self.thread and self.thread.isRunning():
            if self.is_media:
                return
            if self.thread._paused:
                self.thread.resume()
                self.btn_start.setText("⏸ Pause")
                self.status_lbl.setText("Downloading...")
            else:
                self.thread.pause()
                self.btn_start.setText("▶ Resume")
                self.status_lbl.setText("Paused")
        else:
            self.start_download()

    def start_download(self):
        self.queued_mode = False
        self.btn_start.setEnabled(True)
        proxies = self.settings.build_proxy_dict() if self.settings else None

        if self.is_media:
            self.thread = MediaDownloadThread(self.url, self.save_path, proxies=proxies)
            self.btn_start.setEnabled(False)
        else:
            segments = self.settings.get("segments", 8) if self.settings else 8
            self.thread = MultiSegmentDownloadThread(
                self.url, self.save_path, segments=segments,
                verify_ssl=self.verify_ssl, proxies=proxies,
                speed_limiter=self.speed_limiter)
            self.btn_start.setText("⏸ Pause")
            self.thread.filename_resolved.connect(self.update_filename)

        self.thread.progress.connect(self.update_progress)
        self.thread.status.connect(self.status_lbl.setText)
        self.thread.finished.connect(self.on_finished)
        self.thread.start()
        self.status_lbl.setText("Downloading...")
        self._persist(status="downloading")

    def show_resumable(self, downloaded=0):
        self.status_lbl.setText("Interrupted – press Resume")
        self.btn_start.setText("▶ Resume")
        if downloaded:
            self.size_lbl.setText(format_size(downloaded))

    def update_progress(self, percent, speed, downloaded):
        self.last_speed = speed
        self._last_downloaded = downloaded
        self.progress_bar.setValue(percent)
        self.size_lbl.setText(format_size(downloaded))
        self.speed_lbl.setText(format_speed(speed))

    def update_filename(self, filename, full_path):
        self.save_path = full_path
        self.name_lbl.setText("📄 " + filename)
        self._persist(save_path=self.save_path)

    def on_finished(self, success, msg):
        self.last_speed = 0
        if success:
            # --- Auto-categorize ---
            if (self.settings and self.settings.get("auto_categorize", True)
                    and not self.is_media):
                self._auto_categorize()

            self.progress_bar.setValue(100)
            self.status_lbl.setText("✓ Completed")
            self.status_lbl.setStyleSheet("color: #34D399; background: transparent; border: none;")
            self.btn_start.setText("✓ Done")
            self.btn_start.setEnabled(False)
            self.btn_open.setVisible(True)
            if self.store is not None:
                self.store.remove(self.task_id)
        else:
            self.status_lbl.setText(f"✗ {msg}")
            self.status_lbl.setStyleSheet("color: #F87171; background: transparent; border: none;")
            self.btn_start.setText("▶ Retry")
            self.btn_start.setEnabled(True)
            self._persist(status="interrupted", downloaded=self._last_downloaded)

        self.download_finished.emit(self)

    def _auto_categorize(self):
        """Move the finished file to its category subfolder."""
        try:
            base_dir = self.settings.get("download_dir", get_default_download_dir())
            dest_dir = categorize_file(os.path.basename(self.save_path), base_dir)
            if dest_dir == os.path.dirname(os.path.abspath(self.save_path)):
                return   # already in correct place
            os.makedirs(dest_dir, exist_ok=True)
            dest_path = unique_path(os.path.join(dest_dir, os.path.basename(self.save_path)))
            shutil.move(self.save_path, dest_path)
            self.save_path = dest_path
            self.name_lbl.setText("📄 " + os.path.basename(dest_path))
        except Exception as e:
            print(f"Auto-categorize error: {e}")

    def persist_progress(self):
        if self.thread and self.thread.isRunning():
            self._persist(status="downloading",
                          downloaded=getattr(self.thread, 'downloaded', 0))

    def cancel(self):
        if self.thread:
            self.thread.stop()
            self.thread.wait(3000)
        if self.store is not None:
            self.store.remove(self.task_id)
        self.download_finished.emit(self)
        self.deleteLater()

    def open_file(self):
        if self.is_media:
            path = self.save_path
            if os.path.isdir(path):
                subprocess.Popen(['explorer', path])
            else:
                subprocess.Popen(['explorer', os.path.dirname(os.path.abspath(path))])
        else:
            path = os.path.abspath(self.save_path)
            if os.path.exists(path):
                subprocess.Popen(['explorer', '/select,', path])


# ============================================================
# Downloads Page (with Queue & Scheduler)
# ============================================================
class DownloadsPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)

        # Stats bar
        stats_card = CardFrame()
        stats_layout = QHBoxLayout(stats_card)
        stats_layout.setContentsMargins(30, 20, 30, 20)
        self.stat_speed      = self._stat("Global Speed", "0 B/s", "#22D3EE")
        self.stat_downloaded = self._stat("Total Downloaded", "0 MB", "#34D399")
        self.stat_active     = self._stat("Active Tasks", "0", "#F472B6")
        stats_layout.addWidget(self.stat_speed)
        stats_layout.addStretch()
        stats_layout.addWidget(self.stat_downloaded)
        stats_layout.addStretch()
        stats_layout.addWidget(self.stat_active)
        layout.addWidget(stats_card)

        # Animated flow bar
        self.flow_bar = QProgressBar()
        self.flow_bar.setFixedHeight(8)
        self.flow_bar.setTextVisible(False)
        self.flow_bar.setStyleSheet("""
            QProgressBar { background-color: #131B36; border-radius: 4px; border: none; }
            QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                stop:0 #22D3EE, stop:0.35 #6366F1, stop:0.7 #A855F7, stop:1 #EC4899);
                border-radius: 4px; }
        """)
        self.flow_bar.setValue(100)
        self.flow_offset = 0
        self.flow_timer = QTimer(self)
        self.flow_timer.timeout.connect(self._animate_flow)
        self.flow_timer.start(50)
        layout.addWidget(self.flow_bar)

        # URL input row
        add_card = CardFrame()
        add_layout = QHBoxLayout(add_card)
        add_layout.setContentsMargins(15, 15, 15, 15)
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Paste a download or video URL (YouTube, etc.)...")
        self.url_input.returnPressed.connect(self.add_download)
        self.btn_add = QPushButton("➕ Add Download")
        self.btn_add.setObjectName("AccentBtn")
        self.btn_add.clicked.connect(self.add_download)
        add_layout.addWidget(self.url_input)
        add_layout.addWidget(self.btn_add)
        layout.addWidget(add_card)

        # Scroll list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setAlignment(Qt.AlignTop)
        self.list_layout.setSpacing(15)
        self.scroll.setWidget(self.list_widget)
        layout.addWidget(self.scroll, 1)

        self.downloads = []

        # Timers
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._update_global_stats)
        self.stats_timer.start(500)

        self.persist_timer = QTimer(self)
        self.persist_timer.timeout.connect(self._checkpoint)
        self.persist_timer.start(3000)

        # Scheduler: check every 30 seconds
        self.scheduler_timer = QTimer(self)
        self.scheduler_timer.timeout.connect(self._check_schedule)
        self.scheduler_timer.start(30000)
        self._scheduler_active = False   # True while we're inside the active window

    # ---------------------------------------------------
    def _stat(self, title, value, color):
        w = QWidget()
        w.setStyleSheet("background: transparent; border: none;")
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(5)
        val_lbl = QLabel(value)
        val_lbl.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color}; background: transparent; border: none;")
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 13px; color: #94A3B8; background: transparent; border: none;")
        l.addWidget(val_lbl)
        l.addWidget(title_lbl)
        w.value_lbl = val_lbl
        return w

    def _animate_flow(self):
        self.flow_offset = (self.flow_offset + 2) % 100
        self.flow_bar.setMaximum(100)
        self.flow_bar.setValue(90 + (self.flow_offset // 10))

    def _checkpoint(self):
        for d in self.downloads:
            d.persist_progress()

    # ---------------------------------------------------
    def _settings(self):
        w = self.parent_window
        return w.settings_store if w else None

    def _speed_limiter(self):
        w = self.parent_window
        return w.speed_limiter if w else None

    def _store(self):
        w = self.parent_window
        return w.task_store if w else None

    # ---------------------------------------------------
    def create_download(self, url, save_path, is_media=None,
                        task_id=None, autostart=True, restored_downloaded=0):
        settings   = self._settings()
        store      = self._store()
        speed_lim  = self._speed_limiter()
        verify_ssl = settings.get("verify_ssl", True) if settings else True

        # Determine if sequential queue mode
        seq = settings.get("queue_sequential", False) if settings else False
        active_running = [d for d in self.downloads
                          if d.thread and d.thread.isRunning() and not d.thread._paused]
        in_queue = seq and len(active_running) > 0

        item = DownloadItemWidget(
            url, save_path, verify_ssl, is_media,
            task_id=task_id, store=store, settings=settings,
            speed_limiter=speed_lim,
            autostart=autostart and not in_queue,
            queued_mode=in_queue,
            parent=self)
        item.download_finished.connect(self._on_item_finished)
        self.downloads.append(item)
        self.list_layout.addWidget(item)

        if autostart and not in_queue:
            item.start_download()
        elif in_queue:
            pass   # will auto-start when the current one finishes
        else:
            item.show_resumable(restored_downloaded)
        return item

    def _on_item_finished(self, item):
        """When a download finishes, start the next queued one (if any)."""
        settings = self._settings()
        if not settings:
            return
        if not settings.get("queue_sequential", False):
            return
        waiting = [d for d in self.downloads
                   if d.queued_mode and d.thread is None]
        if waiting:
            next_item = waiting[0]
            QTimer.singleShot(500, next_item.start_download)

    def restore_tasks(self):
        store = self._store()
        if not store:
            return
        for t in store.unfinished():
            self.create_download(
                t.get("url"), t.get("save_path"),
                is_media=t.get("is_media", False),
                task_id=t.get("id"), autostart=False,
                restored_downloaded=t.get("downloaded", 0))

    def add_download(self):
        url = self.url_input.text().strip()
        if not url:
            return
        settings = self._settings()
        download_dir = settings.get("download_dir", get_default_download_dir()) if settings else get_default_download_dir()
        media = is_media_url(url)
        if media:
            save_dir = QFileDialog.getExistingDirectory(self, "Choose download folder",
                                                         download_dir)
            if not save_dir:
                return
            if not ffmpeg_available():
                QMessageBox.warning(self, "ffmpeg missing",
                    "ffmpeg not found. Video/audio may not merge correctly.")
            self.url_input.clear()
            self.create_download(url, save_dir, is_media=True)
        else:
            self.url_input.clear()
            self.create_download(url, download_dir, is_media=False)

    def add_download_from_url(self, url):
        """Called by ClipboardMonitor popup or other external sources."""
        settings = self._settings()
        download_dir = settings.get("download_dir", get_default_download_dir()) if settings else get_default_download_dir()
        media = is_media_url(url)
        if media:
            save_dir = QFileDialog.getExistingDirectory(self, "Choose download folder", download_dir)
            if not save_dir:
                return
            self.create_download(url, save_dir, is_media=True)
        else:
            self.create_download(url, download_dir, is_media=False)

    def _update_global_stats(self):
        total_speed = total_downloaded = active = 0
        for d in self.downloads:
            t = d.thread
            if t and t.isRunning() and not t._paused:
                active += 1
                total_downloaded += getattr(t, 'downloaded', 0)
                total_speed += getattr(d, 'last_speed', 0)
        self.stat_active.value_lbl.setText(str(active))
        self.stat_speed.value_lbl.setText(format_speed(total_speed))
        self.stat_downloaded.value_lbl.setText(format_size(total_downloaded))
        self.flow_timer.setInterval(30 if active > 0 else 1000)

    def _check_schedule(self):
        """Start/stop downloads based on the scheduler settings."""
        settings = self._settings()
        if not settings or not settings.get("scheduler_enabled", False):
            return
        now = datetime.now().time().replace(second=0, microsecond=0)
        try:
            h, m = map(int, settings.get("scheduler_start", "02:00").split(":"))
            start_t = dtime(h, m)
            h, m = map(int, settings.get("scheduler_stop", "07:00").split(":"))
            stop_t = dtime(h, m)
        except Exception:
            return

        if start_t <= stop_t:
            in_window = start_t <= now < stop_t
        else:   # overnight window (e.g. 22:00 – 06:00)
            in_window = now >= start_t or now < stop_t

        if in_window and not self._scheduler_active:
            self._scheduler_active = True
            # Resume all paused/waiting downloads
            for d in self.downloads:
                if d.thread and d.thread._paused:
                    d.thread.resume()
                    d.btn_start.setText("⏸ Pause")
                    d.status_lbl.setText("Downloading...")
                elif not d.thread or not d.thread.isRunning():
                    if not getattr(d, '_completed', False):
                        QTimer.singleShot(200, d.start_download)

        elif not in_window and self._scheduler_active:
            self._scheduler_active = False
            # Pause all running downloads
            for d in self.downloads:
                if d.thread and d.thread.isRunning() and not d.thread._paused:
                    d.thread.pause()
                    d.btn_start.setText("▶ Resume")
                    d.status_lbl.setText("⏸ Paused by scheduler")


# ============================================================
# Settings Page
# ============================================================
class SettingsPage(QWidget):
    settings_saved = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(20)
        layout.setContentsMargins(10, 10, 10, 20)
        scroll.setWidget(container)
        outer.addWidget(scroll)

        # ── Title
        title = QLabel("⚙ Settings")
        title.setStyleSheet("font-size: 22px; font-weight: bold; color: #A5B4FC; background: transparent;")
        layout.addWidget(title)

        # ── 1. Download folder
        grp_dir = QGroupBox("📁 Default Download Folder")
        g1 = QHBoxLayout(grp_dir)
        self.dir_edit = QLineEdit()
        self.dir_edit.setReadOnly(True)
        btn_browse = QPushButton("Browse...")
        btn_browse.setFixedWidth(100)
        btn_browse.clicked.connect(self._browse_dir)
        g1.addWidget(self.dir_edit, 1)
        g1.addWidget(btn_browse)
        layout.addWidget(grp_dir)

        # ── 2. Ad blocker + SSL
        grp_net = QGroupBox("🛡 Network")
        g2 = QVBoxLayout(grp_net)
        self.chk_adblock = QCheckBox("Enable Ad Blocker")
        self.chk_ssl     = QCheckBox("Verify SSL Certificates")
        g2.addWidget(self.chk_adblock)
        g2.addWidget(self.chk_ssl)
        layout.addWidget(grp_net)

        # ── 3. Proxy
        grp_proxy = QGroupBox("🔀 Proxy Settings")
        g3 = QFormLayout(grp_proxy)
        self.proxy_host = QLineEdit()
        self.proxy_host.setPlaceholderText("e.g. 127.0.0.1")
        self.proxy_port = QLineEdit()
        self.proxy_port.setPlaceholderText("e.g. 8080")
        g3.addRow("Host:", self.proxy_host)
        g3.addRow("Port:", self.proxy_port)
        layout.addWidget(grp_proxy)

        # ── 4. Startup
        grp_startup = QGroupBox("🚀 Startup")
        g4 = QVBoxLayout(grp_startup)
        self.chk_startup = QCheckBox("Launch ADM Pro automatically with Windows")
        g4.addWidget(self.chk_startup)
        layout.addWidget(grp_startup)

        # ── 5. Clipboard monitor
        grp_clip = QGroupBox("📋 Clipboard Monitor")
        g5 = QVBoxLayout(grp_clip)
        self.chk_clipboard = QCheckBox("Auto-detect download links copied to clipboard")
        g5.addWidget(self.chk_clipboard)
        layout.addWidget(grp_clip)

        # ── 6. Speed limiter
        grp_speed = QGroupBox("🚦 Speed Limiter")
        g6 = QFormLayout(grp_speed)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["Unlimited", "128 KB/s", "256 KB/s",
                                    "512 KB/s", "1 MB/s", "2 MB/s", "5 MB/s"])
        g6.addRow("Max download speed:", self.speed_combo)
        layout.addWidget(grp_speed)

        # ── 7. Queue & Scheduler
        grp_queue = QGroupBox("📋 Download Queue & Scheduler")
        g7 = QVBoxLayout(grp_queue)
        self.chk_sequential = QCheckBox("Enable sequential queue (one file at a time)")
        g7.addWidget(self.chk_sequential)

        sched_row = QHBoxLayout()
        self.chk_scheduler = QCheckBox("Enable scheduler")
        sched_row.addWidget(self.chk_scheduler)
        g7.addLayout(sched_row)

        time_form = QFormLayout()
        self.sched_start = QTimeEdit()
        self.sched_start.setDisplayFormat("HH:mm")
        self.sched_stop  = QTimeEdit()
        self.sched_stop.setDisplayFormat("HH:mm")
        time_form.addRow("Start time:", self.sched_start)
        time_form.addRow("Stop time:",  self.sched_stop)
        g7.addLayout(time_form)
        layout.addWidget(grp_queue)

        # ── 8. Auto-categorize
        grp_cat = QGroupBox("🗂 Auto-Categorization")
        g8 = QVBoxLayout(grp_cat)
        self.chk_categorize = QCheckBox("Auto-sort files into subfolders (Videos / Audio / Documents / Programs)")
        g8.addWidget(self.chk_categorize)
        layout.addWidget(grp_cat)

        # ── 9. Connections
        grp_conn = QGroupBox("🔗 Parallel Connections")
        g9 = QFormLayout(grp_conn)
        self.spin_segments = QSpinBox()
        self.spin_segments.setRange(1, 32)
        self.spin_segments.setValue(8)
        g9.addRow("Connections per file:", self.spin_segments)
        layout.addWidget(grp_conn)

        # ── Save button + feedback
        save_row = QHBoxLayout()
        self.btn_save = QPushButton("💾 Save Settings")
        self.btn_save.setObjectName("AccentBtn")
        self.btn_save.setFixedHeight(44)
        self.btn_save.clicked.connect(self._save)
        self.save_msg = QLabel("")
        self.save_msg.setStyleSheet("color: #10B981; font-weight: bold; background: transparent;")
        save_row.addStretch()
        save_row.addWidget(self.btn_save)
        save_row.addWidget(self.save_msg)
        save_row.addStretch()
        layout.addLayout(save_row)
        layout.addStretch()

        # Speed label → bytes map
        self._speed_map = {
            "Unlimited": 0,
            "128 KB/s":  128 * 1024,
            "256 KB/s":  256 * 1024,
            "512 KB/s":  512 * 1024,
            "1 MB/s":    1   * 1024 * 1024,
            "2 MB/s":    2   * 1024 * 1024,
            "5 MB/s":    5   * 1024 * 1024,
        }

    def load_settings(self):
        s = self.parent_window.settings_store
        self.dir_edit.setText(s.get("download_dir", get_default_download_dir()))
        self.chk_adblock.setChecked(s.get("ad_blocker_enabled", True))
        self.chk_ssl.setChecked(s.get("verify_ssl", True))
        self.proxy_host.setText(s.get("proxy_host", ""))
        self.proxy_port.setText(s.get("proxy_port", ""))
        self.chk_startup.setChecked(s.get("run_on_startup", False))
        self.chk_clipboard.setChecked(s.get("clipboard_monitor", True))
        self.chk_sequential.setChecked(s.get("queue_sequential", False))
        self.chk_scheduler.setChecked(s.get("scheduler_enabled", False))
        self.chk_categorize.setChecked(s.get("auto_categorize", True))
        self.spin_segments.setValue(s.get("segments", 8))

        limit_bytes = s.get("speed_limit_bytes", 0)
        rev = {v: k for k, v in self._speed_map.items()}
        label = rev.get(limit_bytes, "Unlimited")
        idx = self.speed_combo.findText(label)
        self.speed_combo.setCurrentIndex(idx if idx >= 0 else 0)

        try:
            h, m = map(int, s.get("scheduler_start", "02:00").split(":"))
            self.sched_start.setTime(QTime(h, m))
            h, m = map(int, s.get("scheduler_stop", "07:00").split(":"))
            self.sched_stop.setTime(QTime(h, m))
        except Exception:
            pass

    def _browse_dir(self):
        current = self.dir_edit.text() or get_default_download_dir()
        d = QFileDialog.getExistingDirectory(self, "Choose Download Folder", current)
        if d:
            os.makedirs(d, exist_ok=True)
            self.dir_edit.setText(d)

    def _save(self):
        s = self.parent_window.settings_store

        # Validate proxy
        host = self.proxy_host.text().strip()
        port = self.proxy_port.text().strip()
        if host or port:
            try:
                port_int = int(port)
                if not (1 <= port_int <= 65535):
                    raise ValueError
            except ValueError:
                QMessageBox.warning(self, "Invalid Proxy", "Proxy address is invalid.\nMake sure the port is between 1 and 65535.")
                return

        s.set("download_dir",       self.dir_edit.text())
        s.set("ad_blocker_enabled", self.chk_adblock.isChecked())
        s.set("verify_ssl",         self.chk_ssl.isChecked())
        s.set("proxy_host",         host)
        s.set("proxy_port",         port)
        s.set("run_on_startup",     self.chk_startup.isChecked())
        s.set("clipboard_monitor",  self.chk_clipboard.isChecked())
        s.set("queue_sequential",   self.chk_sequential.isChecked())
        s.set("scheduler_enabled",  self.chk_scheduler.isChecked())
        s.set("auto_categorize",    self.chk_categorize.isChecked())
        s.set("segments",           self.spin_segments.value())
        s.set("speed_limit_bytes",  self._speed_map.get(self.speed_combo.currentText(), 0))
        s.set("scheduler_start",    self.sched_start.time().toString("HH:mm"))
        s.set("scheduler_stop",     self.sched_stop.time().toString("HH:mm"))
        s.save()

        # Apply immediately
        s.set_startup(self.chk_startup.isChecked())
        self.parent_window.apply_settings()

        self.save_msg.setText("✓ Settings saved successfully")
        QTimer.singleShot(3000, lambda: self.save_msg.setText(""))
        self.settings_saved.emit()


# ============================================================
# Browser Page
# ============================================================
class AdmWebEnginePage(QWebEnginePage):
    """Page subclass that bridges the in-page floating download button
    back to Python through the console (__ADM_VIDEO_DL__ channel).
    """
    video_download = pyqtSignal(str, str)

    def __init__(self, profile, parent=None):
        super().__init__(profile, parent)

    def javaScriptConsoleMessage(self, level, message, line, source):
        if message.startswith("__ADM_VIDEO_DL__"):
            try:
                data = json.loads(message[len("__ADM_VIDEO_DL__"):])
                self.video_download.emit(data.get("url", ""), data.get("title", ""))
            except Exception:
                pass
            return   # consume our bridge messages
        super().javaScriptConsoleMessage(level, message, line, source)


class BrowserPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        toolbar = CardFrame()
        tb_layout = QHBoxLayout(toolbar)
        tb_layout.setContentsMargins(10, 10, 10, 10)

        self.btn_back    = QPushButton("◀")
        self.btn_back.setFixedWidth(40)
        self.btn_forward = QPushButton("▶")
        self.btn_forward.setFixedWidth(40)
        self.btn_reload  = QPushButton("⟳")
        self.btn_reload.setFixedWidth(40)

        self.search_engine = QComboBox()
        self.search_engine.addItems(["Google", "Bing", "DuckDuckGo"])
        self.search_engine.setFixedWidth(120)

        self.url_bar = QLineEdit()
        self.url_bar.setPlaceholderText("Search or enter website URL...")
        self.url_bar.returnPressed.connect(self.navigate)

        self.btn_adblock = QPushButton("🛡 Ad Block: ON")
        self.btn_adblock.setCheckable(True)
        self.btn_adblock.setChecked(True)
        self.btn_adblock.setToolTip("Toggle the built-in ad and tracker blocker")
        self.btn_adblock.clicked.connect(self.toggle_adblock)

        self.btn_sniff = QPushButton("🎣 Sniff Links")
        self.btn_sniff.setObjectName("AccentBtn")
        self.btn_sniff.clicked.connect(self.sniff_page)

        self.btn_download_page = QPushButton("⬇ Download Page")
        self.btn_download_page.setObjectName("AccentBtn")
        self.btn_download_page.clicked.connect(self.download_page)

        self.btn_play = QPushButton("▶ Play")
        self.btn_play.setObjectName("AccentBtn")
        self.btn_play.clicked.connect(self.play_page)

        self.extract_status = QLabel("")
        self.extract_status.setStyleSheet("color: #F59E0B; font-weight: bold; background: transparent; border: none;")

        for w in (self.btn_back, self.btn_forward, self.btn_reload,
                  self.search_engine, self.url_bar, self.btn_adblock,
                  self.btn_sniff, self.btn_download_page, self.btn_play,
                  self.extract_status):
            if w is self.url_bar:
                tb_layout.addWidget(w, 1)
            else:
                tb_layout.addWidget(w)
        layout.addWidget(toolbar)

        self.ad_blocker = self.parent_window.ad_blocker
        self.interceptor = MediaInterceptor(
            self.parent_window.add_sniffed_media, ad_blocker=self.ad_blocker)

        # Each browser page gets its own off-the-record profile so their
        # downloadRequested signals are completely independent.
        self._profile = QWebEngineProfile(self)   # off-the-record (no name)
        self._profile.setHttpUserAgent(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
        self._profile.setUrlRequestInterceptor(self.interceptor)
        self._profile.downloadRequested.connect(self.on_download_requested)
        self._install_video_script()

        self.browser = QWebEngineView()
        self.page = AdmWebEnginePage(self._profile, self.browser)
        self.page.video_download.connect(self._on_video_dl)
        self.browser.setPage(self.page)
        self.browser.setUrl(QUrl("https://www.google.com"))
        self.browser.urlChanged.connect(self.update_url)
        self.browser.loadFinished.connect(self.on_load_finished)

        self.btn_back.clicked.connect(self.browser.back)
        self.btn_forward.clicked.connect(self.browser.forward)
        self.btn_reload.clicked.connect(self.browser.reload)
        layout.addWidget(self.browser, 1)

        # Poll for video-download requests left by the in-page badge.
        # (DOM attribute channel — world-agnostic, more reliable than console.)
        self._video_poll_timer = QTimer(self)
        self._video_poll_timer.timeout.connect(self._poll_video_dl)
        self._video_poll_timer.start(600)

    def on_download_requested(self, download_item):
        try:
            url = download_item.url().toString()
        except Exception:
            url = ""
        try:
            download_item.cancel()
        except Exception:
            pass
        if url:
            self.parent_window.confirm_download(url)

    def _install_video_script(self):
        """Inject the floating video-download badge with QWebEngineScript so it
        runs automatically on every page load (survives redirects and pages
        where loadFinished reports ok=False), in the Application JS world.
        A MainWorld runJavaScript re-injection also happens on loadFinished
        as a fallback — badge creation is idempotent across worlds.
        """
        script = QWebEngineScript()
        script.setName("admVideoButton")
        script.setInjectionPoint(QWebEngineScript.DocumentCreation)
        script.setWorldId(QWebEngineScript.ApplicationWorld)
        script.setRunsOnSubFrames(False)
        script.setSourceCode(VIDEO_BUTTON_JS)
        self._profile.scripts().insert(script)

    def toggle_adblock(self):
        enabled = self.btn_adblock.isChecked()
        self.ad_blocker.enabled = enabled
        self.btn_adblock.setText("🛡 Ad Block: ON" if enabled else "🛡 Ad Block: OFF")
        self.browser.reload()

    def on_load_finished(self, ok):
        if ok:
            css = ADBLOCK_COSMETIC_CSS + FLASH_HIDE_CSS
            js = (
                "(function(){var s=document.getElementById('adm-hide-css');"
                "if(!s){s=document.createElement('style');"
                "s.id='adm-hide-css';s.type='text/css';"
                "s.appendChild(document.createTextNode(%s));"
                "document.head.appendChild(s);}})();"
                % json.dumps(css)
            )
            self.browser.page().runJavaScript(js)
            self.browser.page().runJavaScript(VIDEO_BUTTON_JS)

    def _on_video_dl(self, url, title):
        """Floating 'Download Video' button clicked inside the page."""
        if not url:
            return
        self.extract_status.setText("⬇ Adding video download...")
        self.parent_window.downloads_page.add_download_from_url(url)
        self.parent_window.switch_page(0)

    def _poll_video_dl(self):
        """Read (and clear) any download request the badge stored in the DOM."""
        page = self.browser.page()
        if not page:
            return
        page.runJavaScript(
            "(function(){var v=document.documentElement.getAttribute('data-adm-dl');"
            "if(v){document.documentElement.removeAttribute('data-adm-dl');return v;}"
            "return '';})()",
            self._on_pending_dl)

    def _on_pending_dl(self, payload):
        if not payload:
            return
        try:
            data = json.loads(payload)
            url = data.get("url", "")
            title = data.get("title", "")
        except Exception:
            url, title = payload, ""
        self._on_video_dl(url, title)

    def navigate(self):
        text = self.url_bar.text().strip()
        if not text:
            return
        if re.match(r'^[a-zA-Z]+://', text) or text.startswith('www.'):
            if not text.startswith('http'):
                text = 'https://' + text
            self.browser.setUrl(QUrl(text))
        else:
            engine = self.search_engine.currentText()
            if engine == "Google":
                url = f"https://www.google.com/search?q={text}"
            elif engine == "Bing":
                url = f"https://www.bing.com/search?q={text}"
            else:
                url = f"https://duckduckgo.com/?q={text}"
            self.browser.setUrl(QUrl(url))

    def update_url(self, url):
        self.url_bar.setText(url.toString())

    def download_page(self):
        self.parent_window.confirm_download(self.browser.url().toString())

    def play_page(self):
        page_url = self.browser.url().toString()
        self.extract_status.setText("Extracting video...")
        self.btn_play.setEnabled(False)
        self.thread_extract = VideoExtractThread(page_url)
        self.thread_extract.url_ready.connect(self._on_video_url)
        self.thread_extract.error.connect(self._on_video_error)
        self.thread_extract.start()

    def _on_video_url(self, direct_url):
        self.extract_status.setText("")
        self.btn_play.setEnabled(True)
        self.browser.setUrl(QUrl(direct_url))

    def _on_video_error(self, msg):
        self.extract_status.setText(f"Error: {msg}")
        self.btn_play.setEnabled(True)

    def sniff_page(self):
        page_url = self.browser.url().toString()
        if is_media_url(page_url):
            self.parent_window.add_sniffed_media(page_url, force_media=True)
            self.parent_window.show_sniffer_view()
            return
        js_code = """
        var links = [];
        var extensions = ['mp4','mkv','avi','mov','mp3','wav','flac','zip','rar','7z','exe','pdf','doc','iso','apk'];
        var seen = {};
        document.querySelectorAll('a, video, audio, source').forEach(function(el) {
            var href = el.href || el.src;
            if (href && !seen[href]) {
                var isMedia = (el.tagName==='VIDEO'||el.tagName==='AUDIO'||el.tagName==='SOURCE');
                var isDownload = extensions.some(ext => href.toLowerCase().includes('.' + ext));
                if (isMedia || isDownload) { seen[href]=true; links.push({url:href,type:isMedia?'Media':'File'}); }
            }
        });
        JSON.stringify(links);
        """
        self.browser.page().runJavaScript(js_code, self.handle_sniffed_links)

    def handle_sniffed_links(self, result):
        if not result:
            return
        try:
            links = json.loads(result)
        except Exception as e:
            QMessageBox.warning(self, "Sniffer", f"Sniff error: {e}")
            return
        for link in links:
            self.parent_window.add_sniffed_media(link['url'], force_media=(link['type'] == 'Media'))
        if links:
            self.parent_window.show_sniffer_view()
        else:
            QMessageBox.information(self, "Sniffer", "No downloadable links found on this page.")


# ============================================================
# Sniffer Page
# ============================================================
class SnifferPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self._seen = set()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)

        header = QLabel("🎣 Sniffed Links & Media")
        header.setStyleSheet("font-size: 20px; font-weight: bold; color: #A78BFA; background: transparent;")
        layout.addWidget(header)

        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Type", "Name / URL", "Action"])
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)

    def add_link(self, url, force_media=False):
        if url in self._seen:
            return
        self._seen.add(url)
        media = force_media or is_media_url(url)
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem("Media" if media else "File"))
        display_url = url if len(url) < 70 else url[:67] + "..."
        item = QTableWidgetItem(display_url)
        item.setToolTip(url)
        self.table.setItem(row, 1, item)
        btn = QPushButton("⬇ Download")
        btn.setObjectName("AccentBtn")
        btn.clicked.connect(lambda checked, u=url, m=media: self.download_link(u, m))
        self.table.setCellWidget(row, 2, btn)

    def download_link(self, url, media):
        main_win = self.parent_window
        settings = main_win.settings_store
        download_dir = settings.get("download_dir", get_default_download_dir())
        if media:
            save_dir = QFileDialog.getExistingDirectory(self, "Choose download folder", download_dir)
            if not save_dir:
                return
            if not ffmpeg_available():
                QMessageBox.warning(self, "ffmpeg missing",
                    "ffmpeg not found. Video/audio may not merge correctly.")
            main_win.downloads_page.create_download(url, save_dir, is_media=True)
        else:
            main_win.downloads_page.create_download(url, download_dir, is_media=False)
        main_win.switch_page(0)


# ============================================================
# YouTube Page
# ============================================================
class YoutubePage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        ad_blocker = self.parent_window.ad_blocker if self.parent_window else None
        self.interceptor = MediaInterceptor(
            self.parent_window.add_sniffed_media, ad_blocker=ad_blocker)

        self._profile = QWebEngineProfile(self)   # off-the-record
        self._profile.setHttpUserAgent(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36")
        self._profile.setUrlRequestInterceptor(self.interceptor)
        self._profile.downloadRequested.connect(self.on_download_requested)

        self.browser = QWebEngineView()
        self.browser.setPage(QWebEnginePage(self._profile, self.browser))
        self.browser.setUrl(QUrl("https://y2mate.tw/"))
        layout.addWidget(self.browser)

    def on_download_requested(self, download_item):
        try:
            url = download_item.url().toString()
        except Exception:
            url = ""
        try:
            download_item.cancel()
        except Exception:
            pass
        if url:
            self.parent_window.confirm_download(url)


# ============================================================
# Audio Download Thread  (yt-dlp → mp3 via ffmpeg)
# ============================================================
class AudioDownloadThread(QThread):
    progress = pyqtSignal(int, int, int)
    status   = pyqtSignal(str)
    finished = pyqtSignal(bool, str)

    def __init__(self, url, save_dir, fmt=None, proxies=None, quality_label=None):
        super().__init__()
        self.url           = url
        self.save_dir      = save_dir
        self.fmt           = fmt or 'bestaudio/best'
        self.proxies       = proxies
        self.quality_label = quality_label
        self._cancel       = False
        self.downloaded    = 0
        self._paused       = False

    def _hook(self, d):
        if self._cancel:
            raise Exception("Cancelled by user")
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            self.downloaded = d.get('downloaded_bytes', 0)
            speed   = int(d.get('speed') or 0)
            percent = int(self.downloaded / total * 100) if total else 0
            self.progress.emit(percent, speed, self.downloaded)
        elif d['status'] == 'finished':
            self.status.emit("Converting to MP3…")

    def run(self):
        try:
            # Build a filename template with the quality label
            safe_q = ""
            if self.quality_label:
                safe_q = re.sub(r'[^\w\-]', '_', self.quality_label).strip('_')
            tmpl = os.path.join(
                self.save_dir,
                f'%(title)s [{safe_q}].%(ext)s' if safe_q else '%(title)s.%(ext)s')

            opts = {
                'format':           self.fmt,
                'outtmpl':          tmpl,
                'progress_hooks':   [self._hook],
                'noprogress':       True,
                'quiet':            True,
                'no_warnings':      True,
                # Extract audio and convert to mp3
                'postprocessors': [{
                    'key':            'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'keepvideo': False,
            }
            ff = ffmpeg_path()
            if ff:
                opts['ffmpeg_location'] = ff
            if self.proxies:
                proxy_url = self.proxies.get("https") or self.proxies.get("http", "")
                if proxy_url:
                    opts['proxy'] = proxy_url

            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([self.url])

            self.progress.emit(100, 0, self.downloaded)
            self.status.emit("Completed")
            self.finished.emit(True, "Success")
        except Exception as e:
            self.finished.emit(False, str(e))

    def stop(self):
        self._cancel = True

    def pause(self):
        pass

    def resume(self):
        pass


# ============================================================
# Video Formats Extract Thread  (yt-dlp)
# ============================================================
# Generic yt-dlp format lister — works for OK.RU, VK Video, and
# any other yt-dlp-supported site. We store format_id only —
# never the raw URL, which expires quickly.
# ============================================================
class VideoFormatsExtractThread(QThread):
    """Uses yt-dlp to list available formats from a video URL.
    We store format_id only — never the raw URL, which expires quickly.
    """
    formats_ready = pyqtSignal(list)
    error         = pyqtSignal(str)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            opts = {'quiet': True, 'no_warnings': True, 'skip_download': True}
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=False)

            duration = info.get('duration') or 0   # seconds

            # Find the best audio-only stream size to add to each video size
            best_audio_size = 0
            for f in info.get('formats', []):
                if f.get('vcodec') in ('none', None, '') and f.get('acodec') not in ('none', None, ''):
                    audio_size = self._estimate_size(f, duration)
                    if audio_size > best_audio_size:
                        best_audio_size = audio_size

            formats = []
            seen_heights = set()
            for f in reversed(info.get('formats', [])):
                vcodec = f.get('vcodec', 'none')
                fmt_id = f.get('format_id', '')
                height = f.get('height') or 0
                ext    = f.get('ext', 'mp4')

                # Skip audio-only streams
                if vcodec in ('none', None, ''):
                    continue

                label = f"{height}p" if height else f"{ext.upper()} ({fmt_id})"
                # Keep only the best-bitrate entry per height
                if height and height in seen_heights:
                    continue
                if height:
                    seen_heights.add(height)

                # Estimate total size: video size + best audio size
                video_size = self._estimate_size(f, duration)
                total_size = video_size + best_audio_size if video_size else 0

                # Always merge with best audio — yt-dlp + ffmpeg muxes automatically
                merged_fmt = f"{fmt_id}+bestaudio/bestvideo+bestaudio/best"

                formats.append({
                    'quality':   label,
                    'ext':       'mp4',
                    'format_id': merged_fmt,
                    'filesize':  total_size,
                    'has_audio': True,
                    'is_audio_only': False,
                })

            # Highest quality first
            formats.sort(
                key=lambda x: int(x['quality'].replace('p', ''))
                if x['quality'].endswith('p') else 0,
                reverse=True)

            # Estimate "Best" size = largest video + best audio
            best_size = formats[0]['filesize'] if formats else 0

            # Prepend "Best (auto-merge)"
            formats.insert(0, {
                'quality':   '⭐ Best (auto-merge)',
                'ext':       'mp4',
                'format_id': 'bestvideo+bestaudio/best',
                'filesize':  best_size,
                'has_audio': True,
                'is_audio_only': False,
            })

            # ── Audio-only options ────────────────────────────────────────────
            # Collect all audio-only streams and offer quality variants
            audio_formats = []
            seen_abr = set()
            for f in info.get('formats', []):
                if f.get('vcodec') not in ('none', None, ''):
                    continue
                acodec = f.get('acodec', 'none')
                if acodec in ('none', None, ''):
                    continue
                abr   = int(f.get('abr') or 0)
                fmt_id = f.get('format_id', '')
                size  = self._estimate_size(f, duration)
                if abr in seen_abr:
                    continue
                seen_abr.add(abr)
                audio_formats.append((abr, fmt_id, size))

            # Sort by bitrate descending
            audio_formats.sort(reverse=True)

            # Add MP3 options (converted via ffmpeg) for each audio stream
            for abr, fmt_id, size in audio_formats:
                label = f"🎵 MP3 {abr}kbps" if abr else "🎵 MP3 (best)"
                formats.append({
                    'quality':       label,
                    'ext':           'mp3',
                    'format_id':     fmt_id,
                    'filesize':      size,
                    'has_audio':     True,
                    'is_audio_only': True,
                })

            # If no audio-only streams found, add a generic "best audio → mp3"
            if not audio_formats:
                formats.append({
                    'quality':       '🎵 MP3 (best audio)',
                    'ext':           'mp3',
                    'format_id':     'bestaudio/best',
                    'filesize':      best_audio_size,
                    'has_audio':     True,
                    'is_audio_only': True,
                })

            self.formats_ready.emit(formats)
        except Exception as e:
            self.error.emit(str(e))

    @staticmethod
    def _estimate_size(fmt, duration):
        """Return best available size estimate for a single format in bytes."""
        # 1. Exact filesize reported by server
        size = fmt.get('filesize') or 0
        if size:
            return int(size)
        # 2. Approximate filesize from yt-dlp
        size = fmt.get('filesize_approx') or 0
        if size:
            return int(size)
        # 3. Calculate from total bitrate × duration
        tbr = fmt.get('tbr') or 0          # kbps
        if tbr and duration:
            return int(tbr * 1000 / 8 * duration)
        # 4. Calculate from video + audio bitrates
        vbr = fmt.get('vbr') or 0
        abr = fmt.get('abr') or 0
        br  = vbr + abr
        if br and duration:
            return int(br * 1000 / 8 * duration)
        return 0


class SiteVideoPage(QWidget):
    """Generic yt-dlp video downloader page (OK.RU, VK Video, ...).

    Subclasses define SITE_NAME, VALID_DOMAINS, ACCENT_COLOR and the
    header/subtitle texts; everything else is shared.
    """
    SITE_NAME       = ""
    VALID_DOMAINS   = ()
    HEADER_EMOJI    = "🎬"
    ACCENT_COLOR    = "#22D3EE"
    SUBTITLE        = ""
    URL_PLACEHOLDER = ""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self._formats      = []
        self._extract_thread = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # ── Header ──────────────────────────────────────────────────────────
        hdr = QLabel(f"{self.HEADER_EMOJI}  {self.SITE_NAME} Video Downloader")
        hdr.setStyleSheet(
            f"font-size: 22px; font-weight: bold; color: {self.ACCENT_COLOR}; background: transparent;")
        layout.addWidget(hdr)

        sub = QLabel(self.SUBTITLE)
        sub.setStyleSheet("color: #8A94B8; background: transparent; font-size: 13px;")
        layout.addWidget(sub)

        # ── URL input row ────────────────────────────────────────────────────
        url_card = CardFrame()
        url_row  = QHBoxLayout(url_card)
        url_row.setContentsMargins(16, 14, 16, 14)

        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText(self.URL_PLACEHOLDER)
        self.url_input.returnPressed.connect(self._fetch)

        self.btn_fetch = QPushButton("🔍 Fetch Formats")
        self.btn_fetch.setObjectName("AccentBtn")
        self.btn_fetch.setFixedWidth(150)
        self.btn_fetch.clicked.connect(self._fetch)

        url_row.addWidget(self.url_input, 1)
        url_row.addWidget(self.btn_fetch)
        layout.addWidget(url_card)

        # ── Status label ────────────────────────────────────────────────────
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(
            "color: #FBBF24; font-weight: bold; background: transparent; font-size: 13px;")
        layout.addWidget(self.status_lbl)

        # ── Formats table ────────────────────────────────────────────────────
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["Quality", "Format", "Size", "Download"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMinimumHeight(200)
        layout.addWidget(self.table, 1)

        layout.addStretch()

    # ── Fetch ────────────────────────────────────────────────────────────────
    def _fetch(self):
        url = self.url_input.text().strip()
        if not url:
            return
        if not any(d in url.lower() for d in self.VALID_DOMAINS):
            self.status_lbl.setText(f"⚠ Please enter a valid {self.SITE_NAME} video URL.")
            self.status_lbl.setStyleSheet(
                "color: #F87171; font-weight: bold; background: transparent;")
            return

        self.table.setRowCount(0)
        self.btn_fetch.setEnabled(False)
        self.status_lbl.setText("⏳ Fetching available formats…")
        self.status_lbl.setStyleSheet(
            "color: #FBBF24; font-weight: bold; background: transparent;")

        self._extract_thread = VideoFormatsExtractThread(url)
        self._extract_thread.formats_ready.connect(self._on_formats)
        self._extract_thread.error.connect(self._on_error)
        self._extract_thread.start()

    def _on_formats(self, formats):
        self._formats = formats
        self.btn_fetch.setEnabled(True)
        self.status_lbl.setText(f"✓ Found {len(formats)} format(s). Choose one to download.")
        self.status_lbl.setStyleSheet(
            "color: #34D399; font-weight: bold; background: transparent;")

        self.table.setRowCount(0)
        for fmt in formats:
            row = self.table.rowCount()
            self.table.insertRow(row)

            is_audio = fmt.get('is_audio_only', False)

            quality_item = QTableWidgetItem(fmt['quality'])
            quality_item.setTextAlignment(Qt.AlignCenter)
            if is_audio:
                quality_item.setForeground(QColor("#A78BFA"))  # purple for audio
            self.table.setItem(row, 0, quality_item)

            fmt_label = "MP3 🎵" if is_audio else "MP4 🔊"
            ext_item = QTableWidgetItem(fmt_label)
            ext_item.setTextAlignment(Qt.AlignCenter)
            if is_audio:
                ext_item.setForeground(QColor("#A78BFA"))
            self.table.setItem(row, 1, ext_item)

            size_str = (format_size(fmt['filesize']) + " ~") if fmt['filesize'] else "—"
            size_item = QTableWidgetItem(size_str)
            size_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, size_item)

            btn = QPushButton("⬇ Download")
            btn.setObjectName("AccentBtn")
            if is_audio:
                btn.setStyleSheet(
                    "QPushButton { background: qlineargradient(x1:0,y1:0,x2:1,y2:0,"
                    "stop:0 #7C3AED,stop:1 #A78BFA); color:#fff; border:none; "
                    "font-weight:700; border-radius:10px; padding:8px 14px; }"
                    "QPushButton:hover { background: #6D28D9; }")
            btn.clicked.connect(
                lambda checked, f=fmt: self._start_download(f))
            self.table.setCellWidget(row, 3, btn)

        self.table.resizeRowsToContents()

    def _on_error(self, msg):
        self.btn_fetch.setEnabled(True)
        self.status_lbl.setText(f"✗ Error: {msg}")
        self.status_lbl.setStyleSheet(
            "color: #F87171; font-weight: bold; background: transparent;")

    def _start_download(self, fmt):
        settings     = self.parent_window.settings_store
        download_dir = settings.get("download_dir", get_default_download_dir())
        auto_cat     = settings.get("auto_categorize", True)
        is_audio     = fmt.get('is_audio_only', False)

        # Pick the right subfolder
        if auto_cat:
            save_dir = os.path.join(download_dir, "Audio" if is_audio else "Videos")
        else:
            save_dir = download_dir
        os.makedirs(save_dir, exist_ok=True)

        if not ffmpeg_available():
            QMessageBox.warning(
                self, "ffmpeg missing",
                "ffmpeg not found. Audio/video processing will not work.\n"
                "Install it from: https://ffmpeg.org/download.html")
            return

        page_url     = self.url_input.text().strip()
        format_id    = fmt['format_id']
        quality_lbl  = fmt['quality']
        proxies      = settings.build_proxy_dict()
        settings_obj = settings

        item = DownloadItemWidget(
            page_url, save_dir,
            verify_ssl=settings_obj.get("verify_ssl", True),
            is_media=True,
            store=self.parent_window.task_store,
            settings=settings_obj,
            speed_limiter=self.parent_window.speed_limiter,
            autostart=False,
            parent=self.parent_window.downloads_page)

        def patched_start():
            item.queued_mode = False
            item.btn_start.setEnabled(True)

            if is_audio:
                # Audio extraction → convert to MP3 via yt-dlp postprocessor
                item.thread = AudioDownloadThread(
                    page_url, save_dir,
                    fmt=format_id,
                    proxies=proxies,
                    quality_label=quality_lbl)
            else:
                item.thread = MediaDownloadThread(
                    page_url, save_dir,
                    fmt=format_id,
                    proxies=proxies,
                    quality_label=quality_lbl)

            item.thread.progress.connect(item.update_progress)
            item.thread.status.connect(item.status_lbl.setText)
            item.thread.finished.connect(item.on_finished)
            item.thread.start()
            item.status_lbl.setText("Downloading...")
            item._persist(status="downloading")

        item.start_download = patched_start
        item.download_finished.connect(
            self.parent_window.downloads_page._on_item_finished)
        self.parent_window.downloads_page.downloads.append(item)
        self.parent_window.downloads_page.list_layout.addWidget(item)
        item.start_download()
        self.parent_window.switch_page(0)


class OkruPage(SiteVideoPage):
    SITE_NAME       = "OK.RU"
    VALID_DOMAINS   = ('ok.ru', 'odnoklassniki')
    HEADER_EMOJI    = "🎬"
    ACCENT_COLOR    = "#22D3EE"
    SUBTITLE        = "Paste an OK.ru video link and click Fetch to see available qualities."
    URL_PLACEHOLDER = "https://ok.ru/video/1234567890  or  https://ok.ru/live/..."


class VkVideoPage(SiteVideoPage):
    SITE_NAME       = "VK Video"
    VALID_DOMAINS   = ('vk.com', 'vkvideo.ru', 'vk.ru')
    HEADER_EMOJI    = "🎥"
    ACCENT_COLOR    = "#A78BFA"
    SUBTITLE        = "Paste a VK / vkvideo.ru video link and click Fetch to see available qualities."
    URL_PLACEHOLDER = "https://vkvideo.ru/video-12345_67890  or  https://vk.com/video12345_67890"


# ============================================================
# Main Window
# ============================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Advanced Download Manager Pro v1.1")
        self.setGeometry(100, 100, 1280, 820)
        self.setStyleSheet(GLOBAL_STYLESHEET)

        icon_path = resource_path("icon.png")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))
        elif os.path.exists(resource_path("icon.ico")):
            self.setWindowIcon(QIcon(resource_path("icon.ico")))

        # Core services
        self.settings_store      = SettingsStore()
        self.task_store          = TaskStore()
        self.speed_limiter       = SpeedLimiter(self.settings_store.get("speed_limit_bytes", 0))
        self.ad_blocker          = AdBlocker(
            enabled=self.settings_store.get("ad_blocker_enabled", True),
            verify_ssl=self.settings_store.get("verify_ssl", True))
        self._clipboard_monitor  = None   # must exist before apply_settings()

        self.tray_icon = None
        self.setup_tray_icon()
        self._build_ui()
        self.apply_settings()

        # Background ad-list refresh
        self._adblock_updater = AdBlockUpdateThread(self.ad_blocker)
        self._adblock_updater.start()

        # Restore interrupted downloads
        if self.downloads_page:
            self.downloads_page.restore_tasks()
            restored = len(self.downloads_page.downloads)
            if restored:
                QTimer.singleShot(600, lambda: QMessageBox.information(
                    self, "Tasks Restored",
                    f"{restored} interrupted download(s) were restored.\nPress Resume on each to continue."))

    # --------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        self.sidebar = QFrame()
        self.sidebar.setFixedWidth(260)
        self.sidebar.setStyleSheet(
            "background-color: qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            "stop:0 #0B1024, stop:0.6 #0D0C24, stop:1 #120B2A);"
            "border-right: 1px solid #232C4A;")
        sidebar_layout = QVBoxLayout(self.sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        sidebar_layout.setSpacing(10)

        logo = QLabel("⚡ ADM Pro")
        logo.setStyleSheet("font-size: 26px; font-weight: bold; color: #C4B5FD; padding: 20px 20px 5px 20px; background: transparent; border: none;")
        logo.setAlignment(Qt.AlignCenter)
        logo_shadow = QGraphicsDropShadowEffect()
        logo_shadow.setBlurRadius(30)
        logo_shadow.setOffset(0, 0)
        logo_shadow.setColor(QColor(139, 92, 246, 170))
        logo.setGraphicsEffect(logo_shadow)
        sidebar_layout.addWidget(logo)

        logo_sub = QLabel("by THE_HUNTER  •  v1.1")
        logo_sub.setStyleSheet("font-size: 11px; font-weight: bold; color: #7C86AC; margin-top: -5px; margin-bottom: 10px; background: transparent; border: none;")
        logo_sub.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(logo_sub)
        sidebar_layout.addSpacing(10)

        self.sidebar_buttons = []
        pages_def = [
            ("📥  Downloads",          DownloadsPage),
            ("🌐  Browser",            BrowserPage),
            ("🎣  Sniffer",            SnifferPage),
            ("🎵  YouTube Downloader", YoutubePage),
            ("🎬  OK.RU Downloader",   OkruPage),
            ("🎥  VK Downloader",      VkVideoPage),
            ("⚙  Settings",            SettingsPage),
        ]

        self.stack = QStackedWidget()
        self.downloads_page  = None
        self.sniffer_page    = None
        self.settings_page   = None
        self._page_titles    = []

        for i, (text, PageClass) in enumerate(pages_def):
            btn = QPushButton(text)
            btn.setObjectName("SidebarBtn")
            btn.setCheckable(True)
            if i == 0:
                btn.setProperty("active", "true")
            btn.clicked.connect(lambda checked, idx=i: self.switch_page(idx))
            sidebar_layout.addWidget(btn)
            self.sidebar_buttons.append(btn)

            page = PageClass(self)
            self.stack.addWidget(page)
            self._page_titles.append(text.split("  ", 1)[-1].strip())

            if isinstance(page, DownloadsPage):
                self.downloads_page = page
            elif isinstance(page, SnifferPage):
                self.sniffer_page = page
            elif isinstance(page, SettingsPage):
                self.settings_page = page

        sidebar_layout.addStretch()

        ffmpeg_note = QLabel("✅ ffmpeg ready" if ffmpeg_available() else "⚠ ffmpeg missing")
        ffmpeg_note.setStyleSheet(
            "color: %s; background: transparent; border: none; padding: 4px 8px;"
            % ("#34D399" if ffmpeg_available() else "#FBBF24"))
        ffmpeg_note.setAlignment(Qt.AlignCenter)
        sidebar_layout.addWidget(ffmpeg_note)

        self.btn_minimize = QPushButton("🔽 Minimize to Tray")
        self.btn_minimize.setStyleSheet("""
            QPushButton { background-color: #1B2440; color: #98A2C8;
                border: 1px solid #2E3A5E; border-radius: 10px; padding: 12px; font-size: 13px; }
            QPushButton:hover { background-color: #243055; color: #22D3EE; border: 1px solid #22D3EE; }
        """)
        self.btn_minimize.clicked.connect(self.hide_to_tray)
        sidebar_layout.addWidget(self.btn_minimize)

        # Content area
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        self.top_bar = QFrame()
        self.top_bar.setFixedHeight(50)
        self.top_bar.setStyleSheet("background-color: #0C1126; border-bottom: 1px solid #232C4A;")
        top_bar_layout = QHBoxLayout(self.top_bar)
        top_bar_layout.setContentsMargins(15, 5, 15, 5)
        top_bar_layout.setSpacing(15)

        self.btn_toggle_sidebar = QPushButton("☰")
        self.btn_toggle_sidebar.setToolTip("Toggle Sidebar")
        self.btn_toggle_sidebar.setFixedSize(40, 35)
        self.btn_toggle_sidebar.setStyleSheet("""
            QPushButton { background-color: #1B2440; color: #22D3EE;
                border: 1px solid #2E3A5E; border-radius: 8px; font-size: 16px; padding: 0px; }
            QPushButton:hover { background-color: #243055; color: #E0F2FE; border: 1px solid #22D3EE; }
        """)
        self.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)
        top_bar_layout.addWidget(self.btn_toggle_sidebar)

        self.page_title_lbl = QLabel("Downloads")
        self.page_title_lbl.setStyleSheet("font-size: 16px; font-weight: bold; color: #F1F5F9; background: transparent; border: none;")
        top_bar_layout.addWidget(self.page_title_lbl)
        top_bar_layout.addStretch()

        dev_lbl = QLabel("Developer: THE_HUNTER")
        dev_lbl.setStyleSheet("font-size: 13px; font-weight: bold; color: #A78BFA; background: transparent; border: none;")
        top_bar_layout.addWidget(dev_lbl)

        content_layout.addWidget(self.top_bar)
        content_layout.addWidget(self.stack, 1)

        main_layout.addWidget(self.sidebar)
        main_layout.addWidget(content_widget, 1)
        self.switch_page(0)

    # --------------------------------------------------
    def apply_settings(self):
        """Apply current settings_store values to all live components."""
        s = self.settings_store
        # Ad blocker
        self.ad_blocker.enabled = s.get("ad_blocker_enabled", True)
        self.ad_blocker.verify_ssl = s.get("verify_ssl", True)
        # Speed limiter
        self.speed_limiter.set_limit(s.get("speed_limit_bytes", 0))
        # Clipboard monitor
        want_clip = s.get("clipboard_monitor", True)
        if want_clip and self._clipboard_monitor is None:
            self._start_clipboard_monitor()
        elif not want_clip and self._clipboard_monitor is not None:
            self._stop_clipboard_monitor()

    def _start_clipboard_monitor(self):
        self._clipboard_monitor = ClipboardMonitor(QApplication.instance())
        self._clipboard_monitor.link_detected.connect(self._on_clipboard_link)
        self._clipboard_monitor.start()

    def _stop_clipboard_monitor(self):
        if self._clipboard_monitor:
            self._clipboard_monitor.stop()
            self._clipboard_monitor.wait(2000)
            self._clipboard_monitor = None

    def _on_clipboard_link(self, url):
        """Show clipboard popup toast."""
        popup = ClipboardPopup(url, self)
        if popup.exec_() == QDialog.Accepted:
            self.downloads_page.add_download_from_url(url)
            self.switch_page(0)
            if not self.isVisible():
                self.show_from_tray()

    # --------------------------------------------------
    def add_sniffed_media(self, url, force_media=False):
        if self.sniffer_page:
            self.sniffer_page.add_link(url, force_media=force_media)

    def confirm_download(self, url):
        media = is_media_url(url)
        name = "media (yt-dlp)" if media else safe_filename_from_url(url)
        display = url if len(url) < 90 else url[:87] + "..."
        reply = QMessageBox.question(
            self, "Download detected",
            f"A download link was detected:\n\n{name}\n{display}\n\nDownload it now?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        if reply != QMessageBox.Yes:
            return
        settings = self.settings_store
        download_dir = settings.get("download_dir", get_default_download_dir())
        if media:
            save_dir = QFileDialog.getExistingDirectory(self, "Choose download folder", download_dir)
            if not save_dir:
                return
            if not ffmpeg_available():
                QMessageBox.warning(self, "ffmpeg missing",
                    "ffmpeg not found. Video/audio may not merge correctly.")
            self.downloads_page.create_download(url, save_dir, is_media=True)
        else:
            self.downloads_page.create_download(url, download_dir, is_media=False)
        self.switch_page(0)

    def show_sniffer_view(self):
        self.switch_page(2)

    # --------------------------------------------------
    def setup_tray_icon(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon_path = resource_path("icon.png")
        if os.path.exists(icon_path):
            icon = QIcon(icon_path)
        elif os.path.exists(resource_path("icon.ico")):
            icon = QIcon(resource_path("icon.ico"))
        else:
            pixmap = QPixmap(32, 32)
            pixmap.fill(QColor("#8B5CF6"))
            icon = QIcon(pixmap)
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip("Advanced Download Manager Pro")
        tray_menu = QMenu()
        show_action = QAction("Show Window", self)
        show_action.triggered.connect(self.show_from_tray)
        tray_menu.addAction(show_action)
        hide_action = QAction("Hide Window", self)
        hide_action.triggered.connect(self.hide_to_tray)
        tray_menu.addAction(hide_action)
        tray_menu.addSeparator()
        settings_action = QAction("⚙ Settings", self)
        settings_action.triggered.connect(lambda: (self.show_from_tray(), self.switch_page(6)))
        tray_menu.addAction(settings_action)
        tray_menu.addSeparator()
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.quit_application)
        tray_menu.addAction(exit_action)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self.on_tray_icon_activated)
        self.tray_icon.show()

    def on_tray_icon_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            if self.isVisible():
                self.hide_to_tray()
            else:
                self.show_from_tray()

    def hide_to_tray(self):
        if not self.tray_icon:
            return
        self.hide()
        self.tray_icon.showMessage(
            "ADM Pro", "Running in the background. Double-click the tray icon to show.",
            QSystemTrayIcon.Information, 2000)

    def show_from_tray(self):
        self.show()
        self.showNormal()
        self.activateWindow()

    def quit_application(self):
        self._stop_clipboard_monitor()
        if self.downloads_page:
            for d in self.downloads_page.downloads:
                if d.thread and d.thread.isRunning():
                    d.thread.stop()
                    d.thread.wait(3000)
        if self.tray_icon:
            self.tray_icon.hide()
        QApplication.quit()

    def closeEvent(self, event):
        if self.tray_icon and self.tray_icon.isVisible():
            self.hide_to_tray()
            event.ignore()
        else:
            self.quit_application()
            event.accept()

    def switch_page(self, index):
        self.stack.setCurrentIndex(index)
        # Load settings values when switching to settings page
        if index == 6 and self.settings_page:
            self.settings_page.load_settings()
        for i, btn in enumerate(self.sidebar_buttons):
            btn.setChecked(i == index)
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if 0 <= index < len(self._page_titles):
            self.page_title_lbl.setText(self._page_titles[index])

    def toggle_sidebar(self):
        self.sidebar.setVisible(not self.sidebar.isVisible())


# ============================================================
# Entry Point
# ============================================================
if __name__ == "__main__":
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setQuitOnLastWindowClosed(False)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
