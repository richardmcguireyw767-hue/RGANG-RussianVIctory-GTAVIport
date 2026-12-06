import ctypes
from ctypes import wintypes
import hashlib
import io
import json
import math
import os
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
import wave
import winsound
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
CONFIG_FILE = APP_DIR / "launcher_config.json"
ICON_PATH = BUNDLE_DIR / "rgang.ico" if (BUNDLE_DIR / "rgang.ico").exists() else (APP_DIR / "rgang.ico")

_PORTABLE_DIR = APP_DIR / "3pbg"
_FALLBACK_DIR = Path(r"C:\Users\Fix\Downloads\codefloe.com--trustno1--darner")
VICTORY_DIR = _PORTABLE_DIR if (_PORTABLE_DIR / "3pbg.exe").exists() else _FALLBACK_DIR
PLAY_RIG = VICTORY_DIR / "scripts" / "play-rig.ps1"
VICTORY_EXE = VICTORY_DIR / "3pbg.exe"
LEILA_CFG = Path(os.environ.get("APPDATA", "")) / "Leila" / "config.json"
GAME_EXE = APP_DIR / "game_scarlett_master.exe"
LOCAL_VICTORY = Path(os.environ.get("LOCALAPPDATA", "")) / "3pbg"
VICTORY_SETTINGS = LOCAL_VICTORY / "3pbg-settings.txt"
LOGS_DIR = LOCAL_VICTORY / "logs"

PORT_VERSION_FILE = _PORTABLE_DIR / "version.txt"
DEFAULT_PORT_VERSION = "2.0.0"
REMOTE_VERSION_URL = "https://raw.githubusercontent.com/richardmcguireyw767-hue/RGANG-RussianVIctory-GTAVIport/main/VERSION/version.json"

DISCORD_CLIENT_ID = "1101146038091403314"

BG_SIDE = "#0E091A"
BG_CARD = "#150F28"
BG_INNER = "#1D1536"
BG_INPUT = "#241B42"
BORDER_SUBTLE = "#2F2452"
TEXT_MAIN = "#F5F2FF"
TEXT_MUTED = "#9B90BA"
PINK = "#FF3B8D"
ORANGE = "#FF8B4D"
GOLD = "#FFC457"
CYAN = "#00E5FF"
PURPLE_BTN = "#3B2C66"
GREEN = "#36D399"
RED = "#FF4D6D"

DEFAULTS = {
    "port": "3pbg",
    "victory_exe": str(VICTORY_EXE),
    "console": "series-x",
    "controls": "DualShock",
    "res": "1080to1440",
    "dlss": "quality",
    "dlss_preset": "k",
    "framegen": "3",
    "fps": "1000",
    "cores": "pcores",
    "preload": "no",
    "ambient": "1",
    "shadow_lift": 0.09,
    "probe_neutral": True,
    "ambient_specular": False,
    "nan_scrub": True,
    "indirect_rest_fix": True,
    "memory_split": True,
    "card_steps": "1",
    "ray_tracing": True,
    "fog": "standard",
    "ao": "2",
    "sharpen": True,
    "motion_blur": False,
    "detail_dist": 0.7,
    "discord_rpc": True,
    "discord_client_id": DISCORD_CLIENT_ID,
    "discord_image": "gta6",
    "extra_set": "",
}

def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
        except Exception:
            pass
    if not Path(cfg.get("victory_exe", "")).exists():
        cfg["victory_exe"] = str(VICTORY_EXE)
    return cfg

def save_config(cfg: dict) -> None:
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")

def sync_victory_settings(cfg: dict) -> None:
    if not VICTORY_SETTINGS.parent.exists():
        return
    ctrl_val = {"Keyboard": "keyboard", "DualSense": "dualsense"}.get(cfg["controls"], "gamepad")
    mnk_val = "1" if cfg["controls"] == "Keyboard" else ""
    updates = {
        "3PBG_MENU_PRESET": "custom",
        "3PBG_MENU_CONSOLE": cfg["console"],
        "3PBG_MENU_RES": cfg["res"] if cfg["res"] in ("1440", "1080to1440", "4k") else "1440",
        "3PBG_MENU_DLSS": cfg["dlss"],
        "3PBG_MENU_RT": "hardware" if cfg["ray_tracing"] else "off",
        "3PBG_MENU_FPS": cfg["fps"],
        "3PBG_MENU_FRAMEGEN": cfg["framegen"],
        "3PBG_DLSS_PRESET": cfg["dlss_preset"],
        "3PBG_CONTROLS": ctrl_val,
        "3PBG_MNK": mnk_val,
        "3PBG_HW_RT": "1" if cfg["ray_tracing"] else "0",
        "3PBG_CARD_STEPS": cfg["card_steps"],
    }
    try:
        lines = VICTORY_SETTINGS.read_text(encoding="ascii", errors="ignore").splitlines() if VICTORY_SETTINGS.exists() else []
        out, seen = [], set()
        for line in lines:
            key = line.split("=", 1)[0]
            if key in updates:
                out.append(f"{key}={updates[key]}")
                seen.add(key)
            else:
                out.append(line)
        for k, v in updates.items():
            if k not in seen:
                out.append(f"{k}={v}")
        VICTORY_SETTINGS.write_text("\n".join(out) + "\n", encoding="ascii")
    except Exception:
        pass

def sync_leila_graphics(cfg: dict) -> None:
    if not LEILA_CFG.exists():
        return
    try:
        data = json.loads(LEILA_CFG.read_text(encoding="utf-8"))
        opts = data.setdefault("options", {})
        opts["console"] = cfg["console"]
        opts["dlss"] = cfg["dlss"] if cfg["dlss"] != "dlaa" else "quality"
        opts["rayTracing"] = bool(cfg["ray_tracing"])
        opts["ambient"] = float(cfg["ambient"])
        opts["mouseKeyboard"] = cfg["controls"] == "Keyboard"
        g = opts.setdefault("graphics", {})
        g["fog"] = cfg["fog"]
        g["ambientOcclusion"] = int(cfg["ao"])
        g["sharpen"] = bool(cfg["sharpen"])
        g["motionBlur"] = bool(cfg["motion_blur"])
        g["detailDistance"] = round(float(cfg["detail_dist"]), 2)
        LEILA_CFG.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:
        pass

def play_success_sound() -> None:
    try:
        sr = 44100
        dur = 0.55
        n = int(sr * dur)
        freqs = [523.25, 659.25, 783.99, 1046.50]
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            frames = bytearray()
            for i in range(n):
                t = i / sr
                val = 0.0
                for idx, f in enumerate(freqs):
                    start = idx * 0.065
                    if t >= start:
                        lt = t - start
                        env = math.exp(-lt * 6.5) * min(1.0, lt * 60.0)
                        val += math.sin(2.0 * math.pi * f * lt) * env * 0.25
                s = max(-32767, min(32767, int(val * 28000)))
                frames.extend(s.to_bytes(2, "little", signed=True))
            wf.writeframes(bytes(frames))
        winsound.PlaySound(buf.getvalue(), winsound.SND_MEMORY | winsound.SND_ASYNC)
    except Exception:
        pass

def get_free_ram_gb() -> float:
    try:
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]
        st = MEMORYSTATUSEX(dwLength=ctypes.sizeof(MEMORYSTATUSEX))
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        return st.ullAvailPhys / (1024 ** 3)
    except Exception:
        return 0.0

def file_sha256_short(path: Path) -> str:
    try:
        h = hashlib.sha256()
        with path.open("rb") as f:
            while chunk := f.read(1 << 20):
                h.update(chunk)
        return h.hexdigest()[:16]
    except Exception:
        return "not built"

def find_game_gui_window() -> bool:
    found = False
    keywords = ("russian victory", "3pbg", "victory", "leonida", "leila", "grand theft auto")
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32 = ctypes.windll.user32

    def cb(hwnd, _):
        nonlocal found
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.lower()
        if any(k in title for k in keywords) and "rgang" not in title:
            found = True
            return False
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(cb), 0)
    except Exception:
        pass
    return found

class DiscordRPC:

    def __init__(self):
        self._pipe = None
        self._lock = threading.Lock()

    def _send(self, op: int, payload: dict):
        data = json.dumps(payload).encode("utf-8")
        self._pipe.write(struct.pack("<II", op, len(data)) + data)
        self._pipe.flush()

    def _recv(self):
        hdr = self._pipe.read(8)
        if len(hdr) < 8:
            return None
        _, length = struct.unpack("<II", hdr)
        return self._pipe.read(length)

    def start(self, client_id: str, details: str = "جراند ثفت أوتو VI", state: str = "In launcher 3pbg port — Benjamin Netanyahu Edition", image_key: str = "gta6"):
        cid = (client_id or "").strip()
        if not cid:
            return

        def _worker():
            with self._lock:
                self._close_unlocked()
                for i in range(10):
                    try:
                        self._pipe = open(rf"\\.\pipe\discord-ipc-{i}", "r+b", buffering=0)
                        self._send(0, {"v": 1, "client_id": cid})
                        self._recv()
                        self._send(1, {
                            "cmd": "SET_ACTIVITY",
                            "args": {
                                "pid": os.getpid(),
                                "activity": {
                                    "details": details,
                                    "state": state,
                                    "timestamps": {"start": int(time.time())},
                                    "assets": {
                                        "large_image": image_key or "gta6",
                                        "large_text": details,
                                    },
                                },
                            },
                            "nonce": str(uuid.uuid4()),
                        })
                        self._recv()
                        return
                    except Exception:
                        self._close_unlocked()

        threading.Thread(target=_worker, daemon=True).start()

    def _close_unlocked(self):
        if self._pipe is not None:
            try:
                self._pipe.close()
            except Exception:
                pass
            self._pipe = None

    def clear(self):
        with self._lock:
            if self._pipe is not None:
                try:
                    self._send(1, {
                        "cmd": "SET_ACTIVITY",
                        "args": {"pid": os.getpid()},
                        "nonce": str(uuid.uuid4()),
                    })
                except Exception:
                    pass
                self._close_unlocked()

class SpinnerRing(QtWidgets.QWidget):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(136, 136)
        self.angle = 0
        self.mode = "spin"
        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)

    def _tick(self) -> None:
        if self.mode == "spin":
            self.angle = (self.angle + 6) % 360
            self.update()

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.update()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(14, 14, self.width() - 28, self.height() - 28)

        if self.mode == "error":
            p.setPen(QtGui.QPen(QtGui.QColor(255, 77, 109, 60), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawEllipse(rect)
            p.setPen(QtGui.QPen(QtGui.QColor(RED), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawEllipse(rect)
            p.setPen(QtGui.QColor(RED))
            p.setFont(QtGui.QFont("Segoe UI", 14, QtGui.QFont.Bold))
            p.drawText(self.rect(), QtCore.Qt.AlignCenter, "ERROR")
        elif self.mode == "success":
            p.setPen(QtGui.QPen(QtGui.QColor(54, 211, 153, 60), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawEllipse(rect)
            p.setPen(QtGui.QPen(QtGui.QColor(GREEN), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawEllipse(rect)
            p.setPen(QtGui.QColor(GREEN))
            p.setFont(QtGui.QFont("Segoe UI", 13, QtGui.QFont.Bold))
            p.drawText(self.rect(), QtCore.Qt.AlignCenter, "SUCCESS")
        else:
            p.setPen(QtGui.QPen(QtGui.QColor("#281E47"), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawEllipse(rect)
            p.setPen(QtGui.QPen(QtGui.QColor(PINK), 7, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawArc(rect, -self.angle * 16, 115 * 16)
            p.setPen(QtGui.QPen(QtGui.QColor(CYAN), 5, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
            p.drawArc(rect, -(self.angle + 180) * 16, 75 * 16)
            p.setPen(QtGui.QColor(TEXT_MAIN))
            p.setFont(QtGui.QFont("Segoe UI", 12, QtGui.QFont.Bold))
            p.drawText(self.rect(), QtCore.Qt.AlignCenter, "3pbg")

class ToggleSwitch(QtWidgets.QCheckBox):
    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedSize(48, 26)
        self._pos_t = 1.0 if checked else 0.0
        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(120)
        self._anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self.setChecked(checked)
        self.toggled.connect(self._animate_toggle)

    def hitButton(self, pos: QtCore.QPoint) -> bool:
        return self.rect().contains(pos)

    def _on_anim(self, val):
        self._pos_t = float(val)
        self.update()

    def _animate_toggle(self, checked: bool):
        self._anim.stop()
        self._anim.setStartValue(self._pos_t)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def paintEvent(self, _event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        t = self._pos_t
        c0, c1 = QtGui.QColor(BG_INPUT), QtGui.QColor(PINK)
        bg = QtGui.QColor(
            int(c0.red() + (c1.red() - c0.red()) * t),
            int(c0.green() + (c1.green() - c0.green()) * t),
            int(c0.blue() + (c1.blue() - c0.blue()) * t),
        )
        track_rect = QtCore.QRectF(2, 2, 44, 22)
        p.setBrush(bg)
        p.setPen(QtGui.QPen(QtGui.QColor(BORDER_SUBTLE), 1))
        p.drawRoundedRect(track_rect, 11, 11)
        x = 4.0 + 20.0 * t
        k0, k1 = QtGui.QColor(TEXT_MUTED), QtGui.QColor(GOLD)
        knob = QtGui.QColor(
            int(k0.red() + (k1.red() - k0.red()) * t),
            int(k0.green() + (k1.green() - k0.green()) * t),
            int(k0.blue() + (k1.blue() - k0.blue()) * t),
        )
        p.setBrush(knob)
        p.setPen(QtCore.Qt.NoPen)
        p.drawEllipse(QtCore.QRectF(x, 4, 18, 18))

class SegmentedControl(QtWidgets.QWidget):
    changed = QtCore.pyqtSignal(str)

    def __init__(self, options: list[str], initial: str = "", parent=None):
        super().__init__(parent)
        self._btns: dict[str, QtWidgets.QPushButton] = {}
        self._value = initial or options[0]
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(3, 3, 3, 3)
        lay.setSpacing(3)
        for opt in options:
            b = QtWidgets.QPushButton(opt)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setFixedHeight(28)
            b.clicked.connect(lambda _=False, v=opt: self.set_value(v))
            self._btns[opt] = b
            lay.addWidget(b)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setStyleSheet(f"SegmentedControl {{ background: {BG_INNER}; border: 1px solid {BORDER_SUBTLE}; border-radius: 8px; }}")
        self._refresh()

    def value(self) -> str:
        return self._value

    def set_value(self, val: str):
        if val not in self._btns:
            return
        changed = val != self._value
        self._value = val
        self._refresh()
        if changed:
            self.changed.emit(val)

    def _refresh(self):
        for k, b in self._btns.items():
            if k == self._value:
                b.setStyleSheet(f"QPushButton {{ background: {PURPLE_BTN}; color: {TEXT_MAIN}; border: none; border-radius: 6px; padding: 0 12px; font-weight: bold; font-size: 12px; }}")
            else:
                b.setStyleSheet(f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: none; border-radius: 6px; padding: 0 12px; font-size: 12px; }} QPushButton:hover {{ color: {TEXT_MAIN}; }}")

class AnimButton(QtWidgets.QPushButton):

    def __init__(self, text: str = "", base_bg: str = BG_INPUT, hover_bg: str = PURPLE_BTN,
                 border_col: str = BORDER_SUBTLE, text_col: str = TEXT_MAIN, radius: int = 8,
                 font_px: int = 13, bold: bool = True, parent=None):
        super().__init__(text, parent)
        self._base_bg = QtGui.QColor(base_bg)
        self._hover_bg = QtGui.QColor(hover_bg)
        self._border_col = QtGui.QColor(border_col) if border_col else None
        self._text_col = QtGui.QColor(text_col)
        self._radius = radius
        self._font_px = font_px
        self._bold = bold
        self._hover_t = 0.0
        self._pressed = False
        self.setCursor(QtCore.Qt.PointingHandCursor)

        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def _on_anim(self, val):
        self._hover_t = float(val)
        self.update()

    def enterEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._hover_t)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._hover_t)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self._pressed = True
            self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._pressed = False
        self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        t = self._hover_t
        r = self._base_bg.red() + (self._hover_bg.red() - self._base_bg.red()) * t
        g = self._base_bg.green() + (self._hover_bg.green() - self._base_bg.green()) * t
        b = self._base_bg.blue() + (self._hover_bg.blue() - self._base_bg.blue()) * t
        bg = QtGui.QColor(int(r), int(g), int(b))
        if self._pressed:
            bg = bg.darker(115)

        inset = 1.5 if self._pressed else 0.5
        rect = QtCore.QRectF(inset, inset, self.width() - 2 * inset, self.height() - 2 * inset)
        p.setBrush(bg)
        if self._border_col:
            p.setPen(QtGui.QPen(self._border_col, 1.2))
        else:
            p.setPen(QtCore.Qt.NoPen)
        p.drawRoundedRect(rect, self._radius, self._radius)

        p.setPen(self._text_col)
        f = QtGui.QFont("Segoe UI", -1)
        f.setPixelSize(self._font_px)
        f.setBold(self._bold)
        p.setFont(f)
        p.drawText(rect, QtCore.Qt.AlignCenter, self.text())

class NavButton(QtWidgets.QPushButton):

    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self._active = False
        self._hover_t = 0.0
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedHeight(36)

        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(150)
        self._anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)

    def _on_anim(self, val):
        self._hover_t = float(val)
        self.update()

    def set_active(self, active: bool):
        self._active = active
        self.update()

    def enterEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._hover_t)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._anim.stop()
        self._anim.setStartValue(self._hover_t)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(e)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(0, 0, self.width(), self.height())
        if self._active:
            p.setBrush(QtGui.QColor(PURPLE_BTN))
            p.setPen(QtCore.Qt.NoPen)
            p.drawRoundedRect(rect, 8, 8)
            grad = QtGui.QLinearGradient(0, 6, 0, self.height() - 6)
            grad.setColorAt(0.0, QtGui.QColor(PINK))
            grad.setColorAt(1.0, QtGui.QColor(GOLD))
            p.setBrush(grad)
            p.drawRoundedRect(QtCore.QRectF(0, 7, 3.5, self.height() - 14), 2, 2)
            p.setPen(QtGui.QColor(TEXT_MAIN))
        else:
            if self._hover_t > 0.01:
                c = QtGui.QColor(BG_INNER)
                c.setAlpha(int(255 * self._hover_t))
                p.setBrush(c)
                p.setPen(QtCore.Qt.NoPen)
                p.drawRoundedRect(rect, 8, 8)
            c0, c1 = QtGui.QColor(TEXT_MUTED), QtGui.QColor(TEXT_MAIN)
            t = self._hover_t
            p.setPen(QtGui.QColor(
                int(c0.red() + (c1.red() - c0.red()) * t),
                int(c0.green() + (c1.green() - c0.green()) * t),
                int(c0.blue() + (c1.blue() - c0.blue()) * t),
            ))
        f = QtGui.QFont("Segoe UI", -1)
        f.setPixelSize(13)
        f.setBold(self._active)
        p.setFont(f)
        p.drawText(rect.adjusted(14, 0, -8, 0), QtCore.Qt.AlignVCenter | QtCore.Qt.AlignLeft, self.text())

QSS = f"""
QWidget {{
    color: {TEXT_MAIN};
    font-family: "Segoe UI";
    font-size: 13px;
}}
QFrame#Card {{
    background: {BG_CARD};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 14px;
}}
QFrame#InnerBox {{
    background: {BG_INNER};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 10px;
}}
QFrame#SideBar {{
    background: {BG_SIDE};
    border-right: 1px solid {BORDER_SUBTLE};
    border-bottom-left-radius: 16px;
}}
QFrame#TopBar {{
    background: {BG_SIDE};
    border-bottom: 1px solid {BORDER_SUBTLE};
    border-top-left-radius: 16px;
    border-top-right-radius: 16px;
}}
QFrame#BotBar {{
    background: {BG_SIDE};
    border-top: 1px solid {BORDER_SUBTLE};
    border-bottom-left-radius: 16px;
    border-bottom-right-radius: 16px;
}}
QComboBox {{
    background: {BG_INPUT};
    color: {TEXT_MAIN};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 5px 10px;
    min-height: 24px;
    font-weight: bold;
}}
QComboBox:hover {{
    border: 1px solid {PINK};
}}
QComboBox::drop-down {{
    border: none;
    width: 24px;
}}
QComboBox QAbstractItemView {{
    background: {BG_CARD};
    color: {TEXT_MAIN};
    border: 1px solid {BORDER_SUBTLE};
    selection-background-color: {PURPLE_BTN};
    outline: 0;
}}
QLineEdit, QPlainTextEdit {{
    background: {BG_INNER};
    color: {TEXT_MAIN};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 6px 10px;
}}
QPushButton#BtnDark {{
    background: {BG_INPUT};
    color: {TEXT_MAIN};
    border: 1px solid {BORDER_SUBTLE};
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: bold;
}}
QPushButton#BtnDark:hover {{
    background: {PURPLE_BTN};
}}
QPushButton#BtnPurple {{
    background: {PURPLE_BTN};
    color: {TEXT_MAIN};
    border: none;
    border-radius: 8px;
    padding: 6px 16px;
    font-weight: bold;
}}
QPushButton#BtnPurple:hover {{
    background: #4E3B85;
}}
QPushButton#BtnLaunch {{
    background: {PINK};
    color: #FFFFFF;
    border: 1px solid {GOLD};
    border-radius: 12px;
    font-size: 17px;
    font-weight: bold;
    min-height: 50px;
}}
QPushButton#BtnLaunch:hover {{
    background: #E02878;
}}
QScrollArea, QScrollArea > QWidget > QWidget, QWidget#ScrollInner {{
    background: transparent;
    border: none;
}}
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_SUBTLE};
    border-radius: 4px;
    min-height: 24px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""

class RGangLauncher(QtWidgets.QWidget):
    update_status_sig = QtCore.pyqtSignal(str, str)

    def __init__(self):
        super().__init__()
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.setStyleSheet(QSS)

        self.cfg = load_config()
        self.proc: subprocess.Popen | None = None
        self.run_start: float | None = None
        self.loading_mode = True
        self.hover_mode = False
        self.launch_ts = 0.0
        self._drag_pos: QtCore.QPoint | None = None
        self.full_w, self.full_h = 1120, 710

        screen = QtWidgets.QApplication.primaryScreen().availableGeometry()
        self._center = screen.center()
        self._anim_start_size = QtCore.QSize(300, 300)
        self._anim_end_size = QtCore.QSize(300, 300)
        self._set_centered_geometry(300, 300)

        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(420)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QtCore.QEasingCurve.InOutQuint)
        self._anim.valueChanged.connect(self._on_anim_step)

        self.rpc = DiscordRPC()
        self._setup_tray()
        self._build_ui()
        self._apply_cfg(self.cfg)
        self._sync_launcher_rpc()
        self._select_tab("Play")

        self.setMinimumSize(300, 300)
        self.main_page.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        self.root_stack.setCurrentIndex(1)
        self._set_centered_geometry(300, 300)
        self.lbl_load_state.setText("Loading...")
        self.lbl_load_state.setStyleSheet(f"color: {CYAN}; font-size: 14px; font-weight: bold;")
        self.spinner.set_mode("spin")
        self.btn_load_back.hide()
        QtCore.QTimer.singleShot(3000, self._restore_from_load)

        self._tick_timer = QtCore.QTimer(self)
        self._tick_timer.timeout.connect(self._tick)
        self._tick_timer.start(800)

        self._grad_phase = 0.0
        self._grad_timer = QtCore.QTimer(self)
        self._grad_timer.timeout.connect(self._step_gradient)
        self._grad_timer.start(33)

        self.update_status_sig.connect(self._on_update_status)
        threading.Thread(target=self._check_port_updates, daemon=True).start()

    @staticmethod
    def _local_port_version() -> str:
        try:
            if PORT_VERSION_FILE.exists():
                v = PORT_VERSION_FILE.read_text(encoding="utf-8").strip()
                if v:
                    return v
        except Exception:
            pass
        return DEFAULT_PORT_VERSION

    @staticmethod
    def _ver_tuple(v: str) -> tuple[int, ...]:
        nums = []
        for part in v.strip().lstrip("vV").split("."):
            digits = "".join(ch for ch in part if ch.isdigit())
            nums.append(int(digits) if digits else 0)
        return tuple(nums)

    def _on_update_status(self, text: str, color: str) -> None:
        try:
            self.lbl_ver.setText(text)
            self.lbl_ver.setStyleSheet(f"color: {color}; font-size: 10px; padding-left: 8px;")
        except Exception:
            pass

    def _check_port_updates(self) -> None:
        try:
            local_v = self._local_port_version()
            self.update_status_sig.emit(f"v{local_v} • checking...", TEXT_MUTED)
            req = urllib.request.Request(REMOTE_VERSION_URL, headers={"User-Agent": "rgang-updater"})
            with urllib.request.urlopen(req, timeout=8) as r:
                manifest = json.loads(r.read().decode("utf-8"))
            remote_v = str(manifest.get("version", "")).strip()
            if not remote_v or self._ver_tuple(remote_v) <= self._ver_tuple(local_v):
                self.update_status_sig.emit(f"v{local_v} • up to date", GREEN)
                return
            self.update_status_sig.emit(f"Updating v{local_v} -> v{remote_v}...", CYAN)
            for item in manifest.get("files", []):
                rel = str(item.get("path", "")).strip()
                url = str(item.get("url", "")).strip()
                want_sha = str(item.get("sha256", "")).strip().lower()
                if not rel or not url:
                    continue
                target = (APP_DIR / rel).resolve()
                if APP_DIR.resolve() not in target.parents and target != APP_DIR.resolve():
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_suffix(target.suffix + ".tmp")
                h = hashlib.sha256()
                dreq = urllib.request.Request(url, headers={"User-Agent": "rgang-updater"})
                with urllib.request.urlopen(dreq, timeout=120) as dr, open(tmp, "wb") as out:
                    while True:
                        chunk = dr.read(262144)
                        if not chunk:
                            break
                        out.write(chunk)
                        h.update(chunk)
                if want_sha and h.hexdigest().lower() != want_sha:
                    tmp.unlink(missing_ok=True)
                    raise ValueError(f"Checksum mismatch for {rel}")
                os.replace(tmp, target)
            PORT_VERSION_FILE.parent.mkdir(parents=True, exist_ok=True)
            PORT_VERSION_FILE.write_text(remote_v, encoding="utf-8")
            self.update_status_sig.emit(f"v{remote_v} • updated!", GREEN)
        except Exception:
            try:
                self.update_status_sig.emit(f"v{self._local_port_version()} • 3pbg Edition", TEXT_MUTED)
            except Exception:
                pass

    def _step_gradient(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self._grad_phase = (self._grad_phase + 0.012) % 1.0
            self.update()

    def _setup_tray(self):
        self.tray = QtWidgets.QSystemTrayIcon(self)
        if ICON_PATH.exists():
            self.tray.setIcon(QtGui.QIcon(str(ICON_PATH)))
        else:
            self.tray.setIcon(self.windowIcon())
        self.tray.setToolTip("RGANG Launcher")
        menu = QtWidgets.QMenu()
        act_open = menu.addAction("Open RGANG Launcher")
        act_exit = menu.addAction("Exit")
        act_open.triggered.connect(self._restore_from_tray)
        act_exit.triggered.connect(self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self._restore_from_tray() if reason == QtWidgets.QSystemTrayIcon.DoubleClick else None)

    def _set_centered_geometry(self, w: int, h: int) -> None:
        self.setGeometry(self._center.x() - w // 2, self._center.y() - h // 2, w, h)

    def _on_anim_step(self, value: object) -> None:
        t = float(value)
        w = round(self._anim_start_size.width() + (self._anim_end_size.width() - self._anim_start_size.width()) * t)
        h = round(self._anim_start_size.height() + (self._anim_end_size.height() - self._anim_start_size.height()) * t)
        self._set_centered_geometry(w, h)

    def _animate_to(self, w: int, h: int) -> None:
        self._anim.stop()
        self._anim_start_size = self.size()
        self._anim_end_size = QtCore.QSize(w, h)
        self._anim.start()

    def paintEvent(self, _event: QtGui.QPaintEvent) -> None:
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        p.fillPath(path, QtGui.QColor(14, 9, 26, 248))

        grad = QtGui.QConicalGradient(rect.center(), self._grad_phase * 360.0)
        grad.setColorAt(0.0, QtGui.QColor(GOLD))
        grad.setColorAt(0.25, QtGui.QColor(ORANGE))
        grad.setColorAt(0.50, QtGui.QColor(PINK))
        grad.setColorAt(0.75, QtGui.QColor(ORANGE))
        grad.setColorAt(1.0, QtGui.QColor(GOLD))
        p.setPen(QtGui.QPen(QtGui.QBrush(grad), 2.5))
        p.drawPath(path)

    def mousePressEvent(self, event: QtGui.QMouseEvent) -> None:
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QtGui.QMouseEvent) -> None:
        if self._drag_pos is not None and event.buttons() & QtCore.Qt.LeftButton:
            top_left = event.globalPos() - self._drag_pos
            self._center = QtCore.QPoint(top_left.x() + self.width() // 2, top_left.y() + self.height() // 2)
            self.move(top_left)

    def mouseReleaseEvent(self, _event: QtGui.QMouseEvent) -> None:
        self._drag_pos = None

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(3, 3, 3, 3)
        outer.setSpacing(0)

        self.top = QtWidgets.QFrame()
        self.top.setObjectName("TopBar")
        self.top.setFixedHeight(44)
        tl = QtWidgets.QHBoxLayout(self.top)
        tl.setContentsMargins(16, 0, 12, 0)
        brand = QtWidgets.QLabel(f'<span style="color:{PINK};font-weight:bold;font-size:15px;">R G A N G</span>  <span style="color:{GOLD};font-size:11px;font-weight:bold;">LAUNCHER</span>')
        tl.addWidget(brand)
        tl.addStretch()
        btn_min = QtWidgets.QPushButton("—")
        btn_close = QtWidgets.QPushButton("✕")
        for b, hov in ((btn_min, PURPLE_BTN), (btn_close, RED)):
            b.setFixedSize(30, 26)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton {{ background: transparent; border: none; border-radius: 6px; font-weight: bold; }} QPushButton:hover {{ background: {hov}; }}")
        btn_min.clicked.connect(self.showMinimized)
        btn_close.clicked.connect(self._quit_app)
        tl.addWidget(btn_min)
        tl.addWidget(btn_close)
        outer.addWidget(self.top)

        self.root_stack = QtWidgets.QStackedWidget()
        outer.addWidget(self.root_stack)

        self.main_page = QtWidgets.QWidget()
        main_page = self.main_page
        mp_lay = QtWidgets.QVBoxLayout(main_page)
        mp_lay.setContentsMargins(0, 0, 0, 0)
        mp_lay.setSpacing(0)

        ws = QtWidgets.QWidget()
        ws_lay = QtWidgets.QHBoxLayout(ws)
        ws_lay.setContentsMargins(0, 0, 0, 0)
        ws_lay.setSpacing(0)

        side = QtWidgets.QFrame()
        side.setObjectName("SideBar")
        side.setFixedWidth(200)
        sl = QtWidgets.QVBoxLayout(side)
        sl.setContentsMargins(12, 14, 12, 14)
        sl.setSpacing(4)
        lbl_nav = QtWidgets.QLabel("NAVIGATION")
        lbl_nav.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold; padding-left: 8px; margin-bottom: 4px;")
        sl.addWidget(lbl_nav)

        self.nav_btns: dict[str, NavButton] = {}
        self.page_map: dict[str, int] = {}
        self.pages_stack = QtWidgets.QStackedWidget()
        self._tab_fx = QtWidgets.QGraphicsOpacityEffect(self.pages_stack)
        self._tab_fx.setOpacity(1.0)
        self.pages_stack.setGraphicsEffect(self._tab_fx)
        self._tab_anim = QtCore.QPropertyAnimation(self._tab_fx, b"opacity", self)
        self._tab_anim.setDuration(190)
        self._tab_anim.setEasingCurve(QtCore.QEasingCurve.OutCubic)

        for idx, name in enumerate(["Play", "Graphics", "Game files", "Build & tools", "Logs", "Settings"]):
            b = NavButton(name)
            b.clicked.connect(lambda _=False, n=name: self._select_tab(n))
            self.nav_btns[name] = b
            self.page_map[name] = idx
            sl.addWidget(b)
        sl.addStretch()
        self.lbl_ver = QtWidgets.QLabel(f"v{self._local_port_version()}  •  3pbg Edition")
        self.lbl_ver.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; padding-left: 8px;")
        lbl_tg = QtWidgets.QLabel(f'<a href="https://t.me/AntiHyp3Train" style="color:{GOLD}; text-decoration:none;">TG: @AntiHyp3Train</a>')
        lbl_tg.setOpenExternalLinks(True)
        lbl_tg.setStyleSheet("font-size: 10px; font-weight: bold; padding-left: 8px;")
        sl.addWidget(self.lbl_ver)
        sl.addWidget(lbl_tg)
        ws_lay.addWidget(side)

        content_wrap = QtWidgets.QWidget()
        cw_lay = QtWidgets.QVBoxLayout(content_wrap)
        cw_lay.setContentsMargins(16, 14, 16, 14)
        cw_lay.addWidget(self.pages_stack)
        ws_lay.addWidget(content_wrap)
        mp_lay.addWidget(ws, 1)

        bot = QtWidgets.QFrame()
        bot.setObjectName("BotBar")
        bot.setFixedHeight(28)
        bl = QtWidgets.QHBoxLayout(bot)
        bl.setContentsMargins(14, 0, 14, 0)
        self.lbl_bot_left = QtWidgets.QLabel("GTA6.Xbox.v1.0.2.1-CYBERLEEK")
        self.lbl_bot_left.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        lbl_bot_right = QtWidgets.QLabel(f'Credits: <a href="https://t.me/AntiHyp3Train" style="color:{PINK}; text-decoration:none;">TG: https://t.me/AntiHyp3Train</a>')
        lbl_bot_right.setOpenExternalLinks(True)
        lbl_bot_right.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold;")
        bl.addWidget(self.lbl_bot_left)
        bl.addStretch()
        bl.addWidget(lbl_bot_right)
        mp_lay.addWidget(bot)
        self.root_stack.addWidget(main_page)

        load_page = QtWidgets.QWidget()
        lp_lay = QtWidgets.QVBoxLayout(load_page)
        lp_lay.setAlignment(QtCore.Qt.AlignCenter)
        lp_lay.setSpacing(10)
        self.spinner = SpinnerRing()
        self.lbl_load_state = QtWidgets.QLabel("Loading...")
        self.lbl_load_state.setAlignment(QtCore.Qt.AlignCenter)
        self.btn_load_back = AnimButton("Back", base_bg=PURPLE_BTN, hover_bg="#4E3B85", border_col="")
        self.btn_load_back.setFixedSize(96, 30)
        self.btn_load_back.clicked.connect(self._restore_from_load)
        lp_lay.addStretch()
        lp_lay.addWidget(self.spinner, alignment=QtCore.Qt.AlignCenter)
        lp_lay.addWidget(self.lbl_load_state, alignment=QtCore.Qt.AlignCenter)
        lp_lay.addWidget(self.btn_load_back, alignment=QtCore.Qt.AlignCenter)
        lp_lay.addStretch()
        self.root_stack.addWidget(load_page)

        self._build_play_page()
        self._build_graphics_page()
        self._build_files_page()
        self._build_tools_page()
        self._build_logs_page()
        self._build_settings_page()

    def _select_tab(self, name: str):
        for k, b in self.nav_btns.items():
            b.set_active(k == name)
        new_idx = self.page_map[name]
        if self.pages_stack.currentIndex() != new_idx:
            self.pages_stack.setCurrentIndex(new_idx)
            self._tab_anim.stop()
            self._tab_anim.setStartValue(0.15)
            self._tab_anim.setEndValue(1.0)
            self._tab_anim.start()
        if name == "Logs":
            self._refresh_logs()

    def _make_card(self) -> tuple[QtWidgets.QFrame, QtWidgets.QVBoxLayout]:
        card = QtWidgets.QFrame()
        card.setObjectName("Card")
        lay = QtWidgets.QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        return card, lay

    def _build_play_page(self):
        p = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(p)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        h1 = QtWidgets.QLabel("Play")
        h1.setStyleSheet("font-size: 22px; font-weight: bold;")
        sub = QtWidgets.QLabel("Configure 3pbg profile and controls, then press LOAD.")
        sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        lay.addWidget(h1)
        lay.addWidget(sub)

        cols = QtWidgets.QHBoxLayout()
        cols.setSpacing(12)
        left = QtWidgets.QVBoxLayout()
        left.setSpacing(10)

        bcard, bl = self._make_card()
        t = QtWidgets.QLabel("Port & Build")
        t.setStyleSheet("font-size: 14px; font-weight: bold;")
        d = QtWidgets.QLabel("Select GTA VI PC runtime fork to launch (shared saves).")
        d.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        bl.addWidget(t)
        bl.addWidget(d)

        prow = QtWidgets.QHBoxLayout()
        self.cb_port = QtWidgets.QComboBox()
        self.cb_port.addItems(["3pbg"])
        self.cb_port.currentTextChanged.connect(self._on_port_change)
        btn_browse = AnimButton("Browse")
        btn_browse.setFixedHeight(32)
        btn_browse.clicked.connect(self._browse_exe)
        btn_ref = AnimButton("↻")
        btn_ref.setFixedSize(36, 32)
        btn_ref.clicked.connect(self._refresh_build)
        prow.addWidget(self.cb_port, 1)
        prow.addWidget(btn_browse)
        prow.addWidget(btn_ref)
        bl.addLayout(prow)

        self.lbl_sha = QtWidgets.QLabel(f"Binary: 3pbg  •  SHA-256 {file_sha256_short(VICTORY_EXE)}")
        self.lbl_sha.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        bl.addWidget(self.lbl_sha)
        left.addWidget(bcard)

        scard, sl = self._make_card()
        st = QtWidgets.QLabel("Launch Profile")
        st.setStyleSheet("font-size: 14px; font-weight: bold;")
        sl.addWidget(st)

        r1 = QtWidgets.QHBoxLayout()
        r1.setSpacing(16)
        c1 = QtWidgets.QVBoxLayout()
        l_cp = QtWidgets.QLabel("CONSOLE PROFILE")
        l_cp.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold;")
        l_cpd = QtWidgets.QLabel("Series S = max FPS; Series X = sharp.")
        l_cpd.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        self.seg_console = SegmentedControl(["Series X", "Series S"], "Series X")
        c1.addWidget(l_cp); c1.addWidget(l_cpd); c1.addWidget(self.seg_console)

        c2 = QtWidgets.QVBoxLayout()
        l_ct = QtWidgets.QLabel("CONTROLS")
        l_ct.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold;")
        l_ctd = QtWidgets.QLabel("Input device passed to runtime.")
        l_ctd.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        self.seg_controls = SegmentedControl(["DualShock", "DualSense", "Keyboard"], "DualShock")
        c2.addWidget(l_ct); c2.addWidget(l_ctd); c2.addWidget(self.seg_controls)
        r1.addLayout(c1)
        r1.addLayout(c2)
        sl.addLayout(r1)

        l_qp = QtWidgets.QLabel("QUICK PRESET")
        l_qp.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold; margin-top: 8px;")
        l_qpd = QtWidgets.QLabel("One-click tuning for FPS, DLAA sharpness, or pure native frames.")
        l_qpd.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        self.cb_preset = QtWidgets.QComboBox()
        self.cb_preset.addItems([
            "Max Graphics + DLSS 3x FG",
            "1440p Ultra + 2x FG (Series X, DLSS Bal, No RT)",
            "30-45 FPS Smooth + 2x FG (Series S, DLSS Qual, No RT)",
            "60 FPS Native (No FG, DLSS Perf)",
            "60 FPS Default (Series S, DLAA sharp)",
            "DLSS Quality (Series S, faster)",
            "No DLSS (Pure Frames, Series S)",
        ])
        self.cb_preset.currentTextChanged.connect(self._on_preset_pick)
        sl.addWidget(l_qp); sl.addWidget(l_qpd); sl.addWidget(self.cb_preset)

        rt_row = QtWidgets.QHBoxLayout()
        rt_txt = QtWidgets.QVBoxLayout()
        rt_l = QtWidgets.QLabel("Ray tracing")
        rt_l.setStyleSheet("font-weight: bold;")
        rt_d = QtWidgets.QLabel("Hardware DXR ray tracing. Heavy on FPS.")
        rt_d.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        rt_txt.addWidget(rt_l); rt_txt.addWidget(rt_d)
        self.sw_rt = ToggleSwitch(True)
        rt_row.addLayout(rt_txt, 1)
        rt_row.addWidget(self.sw_rt)
        sl.addSpacing(8)
        sl.addLayout(rt_row)
        sl.addStretch()
        left.addWidget(scard, 1)
        cols.addLayout(left, 1)

        right, rl = self._make_card()
        right.setFixedWidth(265)
        self.lbl_ready = QtWidgets.QLabel("Ready to load")
        self.lbl_ready.setStyleSheet(f"color: {GREEN}; font-size: 12px;")
        rl.addWidget(self.lbl_ready)

        self.btn_launch = AnimButton("▶  LOAD", base_bg=PINK, hover_bg="#FF549E", border_col=GOLD, text_col="#FFFFFF", radius=12, font_px=17, bold=True)
        self.btn_launch.setFixedHeight(50)
        self.btn_launch.clicked.connect(self._launch)
        rl.addWidget(self.btn_launch)

        tbox = QtWidgets.QFrame()
        tbox.setObjectName("InnerBox")
        tl = QtWidgets.QVBoxLayout(tbox)
        tl.setContentsMargins(12, 8, 12, 8)
        tl_h = QtWidgets.QLabel("RUN TIME")
        tl_h.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold;")
        self.lbl_runtime = QtWidgets.QLabel("0:00:00")
        self.lbl_runtime.setStyleSheet("font-family: Consolas; font-size: 22px; font-weight: bold;")
        self.lbl_runsub = QtWidgets.QLabel("idle")
        self.lbl_runsub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        tl.addWidget(tl_h); tl.addWidget(self.lbl_runtime); tl.addWidget(self.lbl_runsub)
        rl.addWidget(tbox)

        grid = QtWidgets.QGridLayout()
        grid.setSpacing(8)
        self.lbl_ram_val, _ = self._stat_tile(grid, 0, 0, "FREE RAM", f"{get_free_ram_gb():.1f} GB", "system")
        self.lbl_fps_val, self.lbl_fps_sub = self._stat_tile(grid, 0, 1, "FPS", "-", "ms/frame")
        self.lbl_port_val, _ = self._stat_tile(grid, 1, 0, "PORT", "3pbg", "active")
        self.lbl_fg_val, _ = self._stat_tile(grid, 1, 1, "TARGET", "1000 FPS", "3x FG")
        rl.addLayout(grid, 1)
        cols.addWidget(right)

        lay.addLayout(cols, 1)
        self.pages_stack.addWidget(p)

    def _stat_tile(self, grid: QtWidgets.QGridLayout, r: int, c: int, title: str, val: str, sub: str):
        box = QtWidgets.QFrame()
        box.setObjectName("InnerBox")
        bl = QtWidgets.QVBoxLayout(box)
        bl.setContentsMargins(10, 8, 10, 8)
        bl.setSpacing(2)
        lt = QtWidgets.QLabel(title)
        lt.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        lv = QtWidgets.QLabel(val)
        lv.setStyleSheet("font-size: 15px; font-weight: bold;")
        ls = QtWidgets.QLabel(sub)
        ls.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        bl.addWidget(lt); bl.addWidget(lv); bl.addWidget(ls)
        grid.addWidget(box, r, c)
        return lv, ls

    def _make_scroll_page(self, title: str, subtitle: str) -> QtWidgets.QVBoxLayout:
        container = QtWidgets.QWidget()
        cl = QtWidgets.QVBoxLayout(container)
        cl.setContentsMargins(0, 0, 0, 0)
        h1 = QtWidgets.QLabel(title)
        h1.setStyleSheet("font-size: 22px; font-weight: bold;")
        sub = QtWidgets.QLabel(subtitle)
        sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; margin-bottom: 6px;")
        cl.addWidget(h1); cl.addWidget(sub)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.viewport().setStyleSheet("background: transparent;")
        inner = QtWidgets.QWidget()
        inner.setObjectName("ScrollInner")
        inner.setStyleSheet("background: transparent;")
        il = QtWidgets.QVBoxLayout(inner)
        il.setContentsMargins(0, 0, 6, 0)
        il.setSpacing(6)
        scroll.setWidget(inner)
        cl.addWidget(scroll, 1)
        self.pages_stack.addWidget(container)
        return il

    def _add_combo_row(self, lay: QtWidgets.QVBoxLayout, title: str, desc: str, items: list[str]) -> QtWidgets.QComboBox:
        card = QtWidgets.QFrame(); card.setObjectName("Card")
        hl = QtWidgets.QHBoxLayout(card); hl.setContentsMargins(14, 8, 14, 8)
        vl = QtWidgets.QVBoxLayout()
        lt = QtWidgets.QLabel(title)
        ld = QtWidgets.QLabel(desc); ld.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        vl.addWidget(lt); vl.addWidget(ld)
        cb = QtWidgets.QComboBox(); cb.addItems(items); cb.setFixedWidth(160)
        hl.addLayout(vl, 1); hl.addWidget(cb)
        lay.addWidget(card)
        return cb

    def _add_switch_row(self, lay: QtWidgets.QVBoxLayout, title: str, desc: str) -> ToggleSwitch:
        card = QtWidgets.QFrame(); card.setObjectName("Card")
        hl = QtWidgets.QHBoxLayout(card); hl.setContentsMargins(14, 8, 14, 8)
        vl = QtWidgets.QVBoxLayout()
        lt = QtWidgets.QLabel(title)
        ld = QtWidgets.QLabel(desc); ld.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        vl.addWidget(lt); vl.addWidget(ld)
        sw = ToggleSwitch()
        hl.addLayout(vl, 1); hl.addWidget(sw)
        lay.addWidget(card)
        return sw

    def _build_graphics_page(self):
        lay = self._make_scroll_page("Graphics", "DLSS upscaling, frame generation, night lighting, and quality tuning.")
        self.cb_dlss = self._add_combo_row(lay, "DLSS Mode", "Super Resolution mode. DLAA uses native res (sharpest); Quality is faster.", ["dlaa", "quality", "balanced", "performance", "off"])
        self.cb_dlss_preset = self._add_combo_row(lay, "DLSS Model (Preset)", "Transformer model K/J reduces smearing and ghosting in motion.", ["k", "j", "auto", "m", "l"])
        self.cb_framegen = self._add_combo_row(lay, "Frame Generation", "2x/3x/4x multiplies frames smoothly; 0 disables generated frames.", ["2", "0", "3", "4"])
        self.cb_fps = self._add_combo_row(lay, "FPS Cap", "Locks output frame rate for steady pacing.", ["60", "120", "1000", "30"])
        self.cb_res = self._add_combo_row(lay, "Resolution (--res)", "Render/output target.", ["1080to1440", "1440", "4k", "auto"])
        self.cb_ambient = self._add_combo_row(lay, "Night Ambient Light", "Boosts shadowed & night areas when Ray Tracing is off.", ["1", "0.8", "1.2", "0.5"])
        self.cb_fog = self._add_combo_row(lay, "Fog Quality", "Volumetric fog density.", ["standard", "low", "high"])
        self.cb_ao = self._add_combo_row(lay, "Ambient Occlusion", "SSAO quality level (0-3).", ["2", "1", "3", "0"])

        sl_card, sl_lay = self._make_card()
        self.lbl_shadow = QtWidgets.QLabel("Night Shadow Lift: 0.09  (lifts crushed blacks at night)")
        self.lbl_shadow.setStyleSheet("font-weight: bold;")
        self.sl_shadow = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.sl_shadow.setRange(0, 30)
        self.sl_shadow.valueChanged.connect(lambda v: self.lbl_shadow.setText(f"Night Shadow Lift: {v/100:.2f}  (lifts crushed blacks at night)"))
        sl_lay.addWidget(self.lbl_shadow); sl_lay.addWidget(self.sl_shadow)
        lay.addWidget(sl_card)

        self.sw_sharpen = self._add_switch_row(lay, "Image Sharpening", "Crisps distant textures.")
        self.sw_motion_blur = self._add_switch_row(lay, "Motion Blur", "Keep off to prevent blocky camera-turn smears.")
        lay.addStretch()

    def _build_files_page(self):
        p = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(p); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        h1 = QtWidgets.QLabel("Game files"); h1.setStyleSheet("font-size: 22px; font-weight: bold;")
        sub = QtWidgets.QLabel("Paths to game executable, 3pbg runtime, and saves."); sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        lay.addWidget(h1); lay.addWidget(sub)
        card, cl = self._make_card()
        for title, path, folder in [
            ("Game Dump", str(GAME_EXE), APP_DIR),
            ("Runtime: 3pbg", str(VICTORY_EXE), VICTORY_DIR),
            ("Saves", str(LOCAL_VICTORY / "data"), LOCAL_VICTORY),
        ]:
            lt = QtWidgets.QLabel(title); lt.setStyleSheet(f"color: {GOLD}; font-weight: bold; font-size: 12px;")
            lp = QtWidgets.QLabel(path); lp.setStyleSheet("font-family: Consolas; font-size: 11px;")
            btn = AnimButton("Open folder"); btn.setFixedSize(110, 30)
            btn.clicked.connect(lambda _=False, f=folder: os.startfile(str(f)))
            cl.addWidget(lt); cl.addWidget(lp); cl.addWidget(btn)
        lay.addWidget(card)
        lay.addStretch()
        self.pages_stack.addWidget(p)

    def _build_tools_page(self):
        p = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(p); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        h1 = QtWidgets.QLabel("Build & tools"); h1.setStyleSheet("font-size: 22px; font-weight: bold;")
        sub = QtWidgets.QLabel("Quick helpers for batch launch and Remote Access diagnostics."); sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        lay.addWidget(h1); lay.addWidget(sub)
        card, cl = self._make_card()
        for label, desc, cmd in [
            ("Run Play-RussianVIctory-60FPS.bat", "Direct batch launch without launcher UI.", ["cmd", "/c", str(APP_DIR / "Play-RussianVIctory-60FPS.bat")]),
            ("Remote Access Health Check", "Verify Tailscale, AmneziaWG, Sunshine, SSH, WebTerm.", ["powershell", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", r"D:\gta6\remote-access\scripts\Check-And-Heal.ps1"]),
        ]:
            lt = QtWidgets.QLabel(label); lt.setStyleSheet("font-weight: bold;")
            ld = QtWidgets.QLabel(desc); ld.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
            btn = AnimButton("Execute"); btn.setFixedSize(110, 30)
            btn.clicked.connect(lambda _=False, c=cmd: subprocess.Popen(c, cwd=str(APP_DIR), creationflags=subprocess.CREATE_NEW_CONSOLE))
            cl.addWidget(lt); cl.addWidget(ld); cl.addWidget(btn)
        lay.addWidget(card)
        lay.addStretch()
        self.pages_stack.addWidget(p)

    def _build_logs_page(self):
        p = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(p); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(8)
        hdr = QtWidgets.QHBoxLayout()
        h1 = QtWidgets.QLabel("Logs"); h1.setStyleSheet("font-size: 22px; font-weight: bold;")
        b_ref = AnimButton("Refresh"); b_ref.setFixedSize(90, 30); b_ref.clicked.connect(self._refresh_logs)
        b_open = AnimButton("Open folder"); b_open.setFixedSize(110, 30); b_open.clicked.connect(lambda: os.startfile(str(LOGS_DIR)))
        hdr.addWidget(h1); hdr.addStretch(); hdr.addWidget(b_ref); hdr.addWidget(b_open)
        lay.addLayout(hdr)
        self.txt_logs = QtWidgets.QPlainTextEdit()
        self.txt_logs.setReadOnly(True)
        self.txt_logs.setStyleSheet("font-family: Consolas; font-size: 11px;")
        lay.addWidget(self.txt_logs, 1)
        self.pages_stack.addWidget(p)

    def _build_settings_page(self):
        lay = self._make_scroll_page("Settings", "Engine stability, anti-flicker, CPU affinity, and custom switches.")
        self.cb_cores = self._add_combo_row(lay, "CPU Core Affinity", "pcores pins heavy threads to Performance cores.", ["pcores", "all"])
        self.cb_preload = self._add_combo_row(lay, "RAM Preload", "Pre-reads 112 GB into RAM if available; keep 'no' on 32 GB.", ["no", "yes"])
        self.cb_card_steps = self._add_combo_row(lay, "Card Steps (Render Distance)", "1-2 for smooth FPS; 3 for far geometry.", ["2", "1", "3"])
        self.sw_probe = self._add_switch_row(lay, "Neutral Probe Light", "Balances ambient probe colour without RT.")
        self.sw_spec = self._add_switch_row(lay, "Reflection Estimate (no RT)", "Turn off to avoid coloured square reflections.")
        self.sw_nan = self._add_switch_row(lay, "NaN Pixel Scrub", "Cleans NaN/infinity pixels from translated shaders.")
        self.sw_indirect_fix = self._add_switch_row(lay, "Outdoor Anti-Flicker", "Stops outdoor draw drops.")
        self.sw_memory_split = self._add_switch_row(lay, "Smart RAM / VRAM Split", "Splits Xbox unified memory across RAM & VRAM (INPLACE_VIEW=2, INPLACE=3, SLOT_EVICT=1).")
        self.sw_discord_rpc = self._add_switch_row(lay, "Discord Rich Presence", "Shows 'جراند ثفت أوتو VI — Benjamin Netanyahu Edition' in Discord (in launcher and in-game).")

        ex, el = self._make_card()
        lt = QtWidgets.QLabel("Extra switches (comma-separated)"); lt.setStyleSheet("font-weight: bold;")
        ld = QtWidgets.QLabel("Example: 3PBG_TEXTURE_ROOM_PERCENT=78,3PBG_TEXTURE_SOFT_MB=4096"); ld.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px;")
        self.ed_extra = QtWidgets.QLineEdit()
        el.addWidget(lt); el.addWidget(ld); el.addWidget(self.ed_extra)
        lay.addWidget(ex)

        btns = QtWidgets.QHBoxLayout()
        b_save = AnimButton("Save settings", base_bg=PURPLE_BTN, hover_bg="#4E3B85", border_col=""); b_save.setFixedSize(130, 34); b_save.clicked.connect(self._save_only)
        b_def = AnimButton("Reset defaults"); b_def.setFixedSize(130, 34); b_def.clicked.connect(self._reset_defaults)
        btns.addWidget(b_save); btns.addWidget(b_def); btns.addStretch()
        lay.addLayout(btns)
        lay.addStretch()

    def _on_port_change(self, _port_name: str):
        self.cb_port.setCurrentText("3pbg")
        self.cfg["victory_exe"] = str(VICTORY_EXE)
        self.lbl_port_val.setText("3pbg")
        self._refresh_build()

    def _browse_exe(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Select runner .exe", str(VICTORY_DIR), "Executable (*.exe)")
        if path:
            self.cfg["victory_exe"] = path
            self._refresh_build()

    def _refresh_build(self):
        p = Path(self.cfg.get("victory_exe", str(VICTORY_EXE)))
        self.lbl_sha.setText(f"Binary: 3pbg  •  SHA-256 {file_sha256_short(p)}")

    def _on_preset_pick(self, choice: str):
        if "30-45 FPS Smooth" in choice:
            self.seg_console.set_value("Series S")
            self.cb_res.setCurrentText("1080to1440")
            self.cb_dlss.setCurrentText("quality")
            self.cb_dlss_preset.setCurrentText("k")
            self.cb_framegen.setCurrentText("2")
            self.cb_fps.setCurrentText("1000")
            self.cb_cores.setCurrentText("pcores")
            self.sw_rt.setChecked(False)
            self.cb_card_steps.setCurrentText("2")
            self.cb_fog.setCurrentText("standard")
            self.cb_ao.setCurrentText("2")
            self.sw_sharpen.setChecked(True)
            self.sw_memory_split.setChecked(True)
            self.ed_extra.setText("3PBG_TEXTURE_ROOM_PERCENT=80,3PBG_TEXTURE_SOFT_MB=4096,3PBG_VRAM_BUDGET_MB=9600")
        elif "1440p Ultra" in choice:
            self.seg_console.set_value("Series X")
            self.cb_res.setCurrentText("1080to1440")
            self.cb_dlss.setCurrentText("balanced")
            self.cb_dlss_preset.setCurrentText("k")
            self.cb_framegen.setCurrentText("2")
            self.cb_fps.setCurrentText("1000")
            self.cb_cores.setCurrentText("pcores")
            self.sw_rt.setChecked(False)
            self.cb_card_steps.setCurrentText("2")
            self.cb_fog.setCurrentText("standard")
            self.cb_ao.setCurrentText("2")
            self.sw_sharpen.setChecked(True)
            self.sw_memory_split.setChecked(True)
            self.ed_extra.setText("3PBG_TEXTURE_ROOM_PERCENT=80,3PBG_TEXTURE_SOFT_MB=4096,3PBG_VRAM_BUDGET_MB=9800")
        elif "Max Graphics" in choice:
            self.seg_console.set_value("Series X"); self.cb_res.setCurrentText("1080to1440"); self.cb_dlss.setCurrentText("quality"); self.cb_dlss_preset.setCurrentText("k"); self.cb_framegen.setCurrentText("3"); self.cb_fps.setCurrentText("1000"); self.cb_cores.setCurrentText("pcores"); self.sw_rt.setChecked(True); self.cb_card_steps.setCurrentText("1"); self.sw_memory_split.setChecked(True); self.ed_extra.setText("")
        elif "Native" in choice:
            self.seg_console.set_value("Series S"); self.cb_res.setCurrentText("auto"); self.cb_dlss.setCurrentText("performance"); self.cb_dlss_preset.setCurrentText("k"); self.cb_framegen.setCurrentText("0"); self.cb_fps.setCurrentText("60"); self.cb_cores.setCurrentText("pcores")
        elif "Quality" in choice:
            self.seg_console.set_value("Series S"); self.cb_dlss.setCurrentText("quality"); self.cb_dlss_preset.setCurrentText("k"); self.cb_framegen.setCurrentText("2"); self.cb_fps.setCurrentText("60")
        elif "No DLSS" in choice:
            self.seg_console.set_value("Series S"); self.cb_dlss.setCurrentText("off"); self.cb_framegen.setCurrentText("0"); self.cb_fps.setCurrentText("1000")
        else:
            self.seg_console.set_value("Series S"); self.cb_dlss.setCurrentText("dlaa"); self.cb_dlss_preset.setCurrentText("k"); self.cb_framegen.setCurrentText("2"); self.cb_fps.setCurrentText("60")

    def _apply_cfg(self, c: dict):
        self.cb_port.setCurrentText("3pbg")
        self.seg_console.set_value("Series S" if c["console"] == "series-s" else "Series X")
        self.seg_controls.set_value(c.get("controls", "DualShock"))
        self.cb_res.setCurrentText(c["res"])
        self.cb_dlss.setCurrentText(c["dlss"])
        self.cb_dlss_preset.setCurrentText(c["dlss_preset"])
        self.cb_framegen.setCurrentText(c["framegen"])
        self.cb_fps.setCurrentText(c["fps"])
        self.cb_cores.setCurrentText(c["cores"])
        self.cb_preload.setCurrentText(c["preload"])
        self.cb_ambient.setCurrentText(c["ambient"])
        self.sl_shadow.setValue(int(round(float(c["shadow_lift"]) * 100)))
        self.sw_probe.setChecked(bool(c["probe_neutral"]))
        self.sw_spec.setChecked(bool(c["ambient_specular"]))
        self.sw_nan.setChecked(bool(c["nan_scrub"]))
        self.sw_indirect_fix.setChecked(bool(c["indirect_rest_fix"]))
        self.sw_memory_split.setChecked(bool(c.get("memory_split", True)))
        self.sw_discord_rpc.setChecked(bool(c.get("discord_rpc", True)))
        self.cb_card_steps.setCurrentText(c["card_steps"])
        self.sw_rt.setChecked(bool(c["ray_tracing"]))
        self.cb_fog.setCurrentText(c.get("fog", "standard"))
        self.cb_ao.setCurrentText(str(c.get("ao", "2")))
        self.sw_sharpen.setChecked(bool(c.get("sharpen", True)))
        self.sw_motion_blur.setChecked(bool(c.get("motion_blur", False)))
        self.ed_extra.setText(c.get("extra_set", ""))

    def _collect_cfg(self) -> dict:
        return {
            "port": "3pbg",
            "victory_exe": self.cfg.get("victory_exe", str(VICTORY_EXE)),
            "console": "series-s" if self.seg_console.value() == "Series S" else "series-x",
            "controls": self.seg_controls.value(),
            "res": self.cb_res.currentText(),
            "dlss": self.cb_dlss.currentText(),
            "dlss_preset": self.cb_dlss_preset.currentText(),
            "framegen": self.cb_framegen.currentText(),
            "fps": self.cb_fps.currentText(),
            "cores": self.cb_cores.currentText(),
            "preload": self.cb_preload.currentText(),
            "ambient": self.cb_ambient.currentText(),
            "shadow_lift": round(self.sl_shadow.value() / 100.0, 2),
            "probe_neutral": self.sw_probe.isChecked(),
            "ambient_specular": self.sw_spec.isChecked(),
            "nan_scrub": self.sw_nan.isChecked(),
            "indirect_rest_fix": self.sw_indirect_fix.isChecked(),
            "memory_split": self.sw_memory_split.isChecked(),
            "discord_rpc": self.sw_discord_rpc.isChecked(),
            "discord_client_id": DISCORD_CLIENT_ID,
            "discord_image": self.cfg.get("discord_image", "gta6"),
            "card_steps": self.cb_card_steps.currentText(),
            "ray_tracing": self.sw_rt.isChecked(),
            "fog": self.cb_fog.currentText(),
            "ao": self.cb_ao.currentText(),
            "sharpen": self.sw_sharpen.isChecked(),
            "motion_blur": self.sw_motion_blur.isChecked(),
            "detail_dist": self.cfg.get("detail_dist", 0.7),
            "extra_set": self.ed_extra.text().strip(),
        }

    def _sync_launcher_rpc(self):
        if self.proc is not None:
            return
        if self.cfg.get("discord_rpc", True):
            self.rpc.start(
                DISCORD_CLIENT_ID,
                details="جراند ثفت أوتو VI",
                state="In launcher 3pbg port — Benjamin Netanyahu Edition",
                image_key=self.cfg.get("discord_image", "gta6"),
            )
        else:
            self.rpc.clear()

    def _save_only(self):
        self.cfg = self._collect_cfg()
        save_config(self.cfg)
        sync_leila_graphics(self.cfg)
        self._sync_launcher_rpc()
        self.lbl_bot_left.setText("Settings saved.")

    def _reset_defaults(self):
        self.cfg = dict(DEFAULTS)
        self._apply_cfg(self.cfg)
        save_config(self.cfg)
        self._sync_launcher_rpc()
        self.lbl_bot_left.setText("Defaults restored.")

    def _refresh_logs(self):
        if not LOGS_DIR.exists():
            self.txt_logs.setPlainText("No logs directory yet.")
            return
        logs = sorted(LOGS_DIR.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not logs:
            self.txt_logs.setPlainText("No log files found.")
            return
        latest = logs[0]
        lines = latest.read_text(encoding="utf-8", errors="ignore").splitlines()[-120:]
        self.txt_logs.setPlainText(f"=== {latest.name} ===\n\n" + "\n".join(lines))

    def _enter_load_mode(self):
        self.loading_mode = True
        self.hover_mode = False
        self.btn_load_back.hide()
        self.spinner.set_mode("spin")
        self.lbl_load_state.setText("Waiting for start...")
        self.lbl_load_state.setStyleSheet(f"color: {GOLD}; font-size: 14px; font-weight: bold;")
        self.main_page.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        self.setMinimumSize(300, 300)
        self.root_stack.setCurrentIndex(1)
        self.root_stack.updateGeometry()
        self._animate_to(300, 300)

    def _restore_from_load(self):
        self.loading_mode = False
        self.hover_mode = False
        self.main_page.setSizePolicy(QtWidgets.QSizePolicy.Preferred, QtWidgets.QSizePolicy.Preferred)
        self.root_stack.setCurrentIndex(0)
        self._animate_to(self.full_w, self.full_h)

    def _enter_hover_mode(self):
        self.hover_mode = True
        self.hide()
        self.tray.show()

    def _restore_from_tray(self):
        self.tray.hide()
        self.show()
        self._restore_from_load()
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self.rpc.clear()
        self.tray.hide()
        QtWidgets.QApplication.quit()

    def _copy_error(self, msg: str):
        QtWidgets.QApplication.clipboard().setText(msg)
        self.spinner.set_mode("error")
        self.lbl_load_state.setText("ERROR (copied to clipboard)")
        self.lbl_load_state.setStyleSheet(f"color: {RED}; font-size: 13px; font-weight: bold;")
        self.btn_load_back.show()

    def _launch(self):
        self.cfg = self._collect_cfg()
        save_config(self.cfg)
        self.launch_ts = time.time()
        self._enter_load_mode()

        try:
            exe_path = Path(self.cfg.get("victory_exe", str(VICTORY_EXE)))
            if not exe_path.exists():
                exe_path = VICTORY_EXE
            if not exe_path.exists():
                raise FileNotFoundError(f"3pbg.exe not found at {exe_path}")
            if not GAME_EXE.exists():
                raise FileNotFoundError(f"game_scarlett_master.exe not found at {GAME_EXE}")
            sync_victory_settings(self.cfg)
            ctrl_val = {"Keyboard": "keyboard", "DualSense": "dualsense"}.get(self.cfg["controls"], "gamepad")
            env = os.environ.copy()
            env.update({
                "3PBG_GAME_DIR": str(APP_DIR),
                "3PBG_CONTROLS": ctrl_val,
                "3PBG_MNK": "1" if self.cfg["controls"] == "Keyboard" else "0",
                "3PBG_DLSS_PRESET": self.cfg["dlss_preset"],
                "3PBG_AMBIENT": self.cfg["ambient"],
                "3PBG_SHADOW_LIFT": f"{self.cfg['shadow_lift']:.2f}",
                "3PBG_PROBE_NEUTRAL": "0.3" if self.cfg["probe_neutral"] else "0",
                "3PBG_AMBIENT_SPECULAR": "1" if self.cfg["ambient_specular"] else "0",
                "3PBG_NAN_SCRUB": "1" if self.cfg["nan_scrub"] else "0",
                "3PBG_INDIRECT_REST": "0" if self.cfg["indirect_rest_fix"] else "1",
                "3PBG_CARD_STEPS": self.cfg["card_steps"],
                "3PBG_HW_RT": "1" if self.cfg["ray_tracing"] else "0",
                "3PBG_DISCORD_RPC": "1" if self.cfg.get("discord_rpc", True) else "0",
                "3PBG_DISCORD_CLIENT_ID": DISCORD_CLIENT_ID,
            })
            if self.cfg["framegen"] == "0":
                env["3PBG_FRAMEGEN"] = "0"
            if self.cfg["extra_set"]:
                for item in self.cfg["extra_set"].split(","):
                    if "=" in item:
                        k, v = item.split("=", 1)
                        if k.strip():
                            env[k.strip()] = v.strip()
            console_arg = "series-s" if self.cfg["console"] == "series-s" else "series-x"
            args = [str(exe_path), "run", str(GAME_EXE), "--execute", "--console", console_arg]
            self.proc = subprocess.Popen(args, cwd=str(APP_DIR), env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
            self.run_start = time.time()
            self.lbl_fg_val.setText(f"{self.cfg['fps']} FPS")
            self.rpc.clear()
        except Exception as exc:
            self._copy_error(f"RGANG Launch Error: {exc}")

    def _tick(self):
        self.lbl_ram_val.setText(f"{get_free_ram_gb():.1f} GB")

        if self.loading_mode and not self.hover_mode and self.proc is not None:
            rc = self.proc.poll()
            if rc is not None and rc != 0:
                err_txt = f"Process exited early with code {rc}."
                try:
                    if LOGS_DIR.exists():
                        logs = sorted(LOGS_DIR.glob("3pbg-play-*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
                        if logs:
                            errs = [l for l in logs[0].read_text(encoding="utf-8", errors="ignore").splitlines()[-40:] if "ERROR" in l or "panic" in l]
                            if errs:
                                err_txt = "\n".join(errs[-5:])
                except Exception:
                    pass
                self._copy_error(err_txt)
                self.proc = None
            elif (time.time() - self.launch_ts) > 2.5 and find_game_gui_window():
                self.spinner.set_mode("success")
                self.lbl_load_state.setText("SUCCESS")
                self.lbl_load_state.setStyleSheet(f"color: {GREEN}; font-size: 14px; font-weight: bold;")
                play_success_sound()
                self.hover_mode = True
                QtCore.QTimer.singleShot(1400, self._enter_hover_mode)

        if self.run_start is not None:
            if self.proc is not None and self.proc.poll() is not None:
                self.proc = None
                self.run_start = None
                self._sync_launcher_rpc()
                if self.hover_mode:
                    self._restore_from_tray()
                self.lbl_ready.setText("Ready to load")
                self.lbl_ready.setStyleSheet(f"color: {GREEN}; font-size: 12px;")
                self.lbl_runsub.setText("last run finished")
            else:
                el = int(time.time() - self.run_start)
                h, rem = divmod(el, 3600)
                m, s = divmod(rem, 60)
                self.lbl_runtime.setText(f"{h}:{m:02d}:{s:02d}")
                self._poll_latest_fps()

    def _poll_latest_fps(self):
        try:
            if not LOGS_DIR.exists():
                return
            logs = sorted(LOGS_DIR.glob("3pbg-play-*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
            if not logs:
                return
            tail = logs[0].read_text(encoding="utf-8", errors="ignore").splitlines()[-40:]
            for line in reversed(tail):
                if "fps," in line and "ms/frame" in line:
                    part = line.split("victory_gpu::host:")[-1].strip()
                    self.lbl_fps_val.setText(part.split(" fps,")[0].strip())
                    self.lbl_fps_sub.setText(part.split(" fps,")[1].split(" ms/frame")[0].strip() + " ms")
                    break
        except Exception:
            pass

if __name__ == "__main__":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("rgang.launcher.3pbg")
    except Exception:
        pass
    app = QtWidgets.QApplication(sys.argv)
    if ICON_PATH.exists():
        app.setWindowIcon(QtGui.QIcon(str(ICON_PATH)))
    win = RGangLauncher()
    if ICON_PATH.exists():
        win.setWindowIcon(QtGui.QIcon(str(ICON_PATH)))
    win.show()
    sys.exit(app.exec_())
