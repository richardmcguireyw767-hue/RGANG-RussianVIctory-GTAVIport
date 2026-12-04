import os
import subprocess
import sys
import zipfile
from pathlib import Path

from PyQt5 import QtCore, QtGui, QtWidgets

BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
PAYLOAD_ZIP = BUNDLE_DIR / "payload.zip"
ICON_PATH = BUNDLE_DIR / "rgang.ico"

BG_DARK = "#0E091A"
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

class AnimButton(QtWidgets.QPushButton):
    def __init__(self, text="", base_bg=BG_INPUT, hover_bg=PURPLE_BTN, border_col=BORDER_SUBTLE,
                 text_col=TEXT_MAIN, radius=10, font_px=13, bold=True, parent=None):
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
        self._anim.stop(); self._anim.setStartValue(self._hover_t); self._anim.setEndValue(1.0); self._anim.start()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._anim.stop(); self._anim.setStartValue(self._hover_t); self._anim.setEndValue(0.0); self._anim.start()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self._pressed = True; self.update()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        self._pressed = False; self.update()
        super().mouseReleaseEvent(e)

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        t = self._hover_t
        bg = QtGui.QColor(
            int(self._base_bg.red() + (self._hover_bg.red() - self._base_bg.red()) * t),
            int(self._base_bg.green() + (self._hover_bg.green() - self._base_bg.green()) * t),
            int(self._base_bg.blue() + (self._hover_bg.blue() - self._base_bg.blue()) * t),
        )
        if self._pressed:
            bg = bg.darker(115)
        inset = 1.5 if self._pressed else 0.5
        rect = QtCore.QRectF(inset, inset, self.width() - 2 * inset, self.height() - 2 * inset)
        p.setBrush(bg)
        p.setPen(QtGui.QPen(self._border_col, 1.2) if self._border_col else QtCore.Qt.NoPen)
        p.drawRoundedRect(rect, self._radius, self._radius)
        p.setPen(self._text_col)
        f = QtGui.QFont("Segoe UI", -1)
        f.setPixelSize(self._font_px)
        f.setBold(self._bold)
        p.setFont(f)
        p.drawText(rect, QtCore.Qt.AlignCenter, self.text())

class InstallWorker(QtCore.QThread):
    progress = QtCore.pyqtSignal(int, str)
    done = QtCore.pyqtSignal(bool, str)

    def __init__(self, target_dir: Path, make_shortcut: bool):
        super().__init__()
        self.target_dir = target_dir
        self.make_shortcut = make_shortcut

    def run(self):
        try:
            if not PAYLOAD_ZIP.exists():
                self.done.emit(False, f"payload.zip not found at {PAYLOAD_ZIP}")
                return
            with zipfile.ZipFile(PAYLOAD_ZIP, "r") as zf:
                members = zf.infolist()
                total = max(1, len(members))
                for idx, m in enumerate(members, 1):
                    self.progress.emit(int(idx * 95 / total), f"Installing {Path(m.filename).name}...")
                    zf.extract(m, self.target_dir)
            if self.make_shortcut:
                self.progress.emit(98, "Creating desktop shortcut...")
                exe = self.target_dir / "RGANG-Launcher.exe"
                ico = self.target_dir / "rgang.ico"
                ps = (
                    f'$ws = New-Object -ComObject WScript.Shell; '
                    f'$s = $ws.CreateShortcut([Environment]::GetFolderPath("Desktop") + "\\RGANG Launcher (3pbg).lnk"); '
                    f'$s.TargetPath = "{exe}"; $s.WorkingDirectory = "{self.target_dir}"; '
                    f'$s.IconLocation = "{ico}"; $s.Save()'
                )
                subprocess.run(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], check=False)
            self.progress.emit(100, "Installation complete!")
            self.done.emit(True, str(self.target_dir / "RGANG-Launcher.exe"))
        except Exception as exc:
            self.done.emit(False, str(exc))

class SetupWindow(QtWidgets.QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Window)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.resize(620, 440)
        self._drag_pos = None
        self._grad_phase = 0.0
        self._installed_exe = ""

        self.setStyleSheet(f"""
            QWidget {{ color: {TEXT_MAIN}; font-family: "Segoe UI"; font-size: 13px; }}
            QFrame#Card {{ background: {BG_CARD}; border: 1px solid {BORDER_SUBTLE}; border-radius: 14px; }}
            QLineEdit {{ background: {BG_INNER}; color: {TEXT_MAIN}; border: 1px solid {BORDER_SUBTLE}; border-radius: 8px; padding: 7px 10px; }}
            QProgressBar {{ background: {BG_INNER}; border: 1px solid {BORDER_SUBTLE}; border-radius: 6px; height: 12px; text-align: center; color: transparent; }}
            QProgressBar::chunk {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {PINK}, stop:1 {GOLD}); border-radius: 5px; }}
            QCheckBox {{ color: {TEXT_MAIN}; spacing: 8px; }}
        """)

        self._build_ui()
        self._detect_default_dir()

        self._grad_timer = QtCore.QTimer(self)
        self._grad_timer.timeout.connect(self._step_grad)
        self._grad_timer.start(33)

    def _step_grad(self):
        if self.isVisible() and not self.isMinimized():
            self._grad_phase = (self._grad_phase + 0.012) % 1.0
            self.update()

    def paintEvent(self, _e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = QtCore.QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)
        path = QtGui.QPainterPath()
        path.addRoundedRect(rect, 16, 16)
        p.fillPath(path, QtGui.QColor(14, 9, 26, 250))
        grad = QtGui.QConicalGradient(rect.center(), self._grad_phase * 360.0)
        grad.setColorAt(0.0, QtGui.QColor(GOLD))
        grad.setColorAt(0.25, QtGui.QColor(ORANGE))
        grad.setColorAt(0.50, QtGui.QColor(PINK))
        grad.setColorAt(0.75, QtGui.QColor(ORANGE))
        grad.setColorAt(1.0, QtGui.QColor(GOLD))
        p.setPen(QtGui.QPen(QtGui.QBrush(grad), 2.5))
        p.drawPath(path)

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & QtCore.Qt.LeftButton:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, _e):
        self._drag_pos = None

    def _build_ui(self):
        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(12)

        top = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel(f'<span style="color:{PINK};font-weight:bold;font-size:17px;">3PBG • SETUP</span>  <span style="color:{GOLD};font-size:11px;font-weight:bold;">RGANG INSTALLER</span>')
        btn_min = QtWidgets.QPushButton("—")
        btn_close = QtWidgets.QPushButton("✕")
        for b, hov in ((btn_min, PURPLE_BTN), (btn_close, RED)):
            b.setFixedSize(28, 26)
            b.setCursor(QtCore.Qt.PointingHandCursor)
            b.setStyleSheet(f"QPushButton {{ background: transparent; border: none; border-radius: 6px; font-weight: bold; }} QPushButton:hover {{ background: {hov}; }}")
        btn_min.clicked.connect(self.showMinimized)
        btn_close.clicked.connect(QtWidgets.QApplication.quit)
        top.addWidget(title); top.addStretch(); top.addWidget(btn_min); top.addWidget(btn_close)
        lay.addLayout(top)

        sub = QtWidgets.QLabel("Select the folder containing game_scarlett_master.exe to install RGANG Launcher & 3pbg Runtime.")
        sub.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        sub.setWordWrap(True)
        lay.addWidget(sub)

        card = QtWidgets.QFrame(); card.setObjectName("Card")
        cl = QtWidgets.QVBoxLayout(card)
        cl.setContentsMargins(16, 14, 16, 14)
        cl.setSpacing(10)

        lbl_dir = QtWidgets.QLabel("GAME FOLDER (with game_scarlett_master.exe)")
        lbl_dir.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 10px; font-weight: bold;")
        cl.addWidget(lbl_dir)

        row = QtWidgets.QHBoxLayout()
        self.ed_path = QtWidgets.QLineEdit()
        self.ed_path.textChanged.connect(self._validate_dir)
        btn_browse = AnimButton("Browse...", base_bg=BG_INPUT, hover_bg=PURPLE_BTN)
        btn_browse.setFixedSize(100, 34)
        btn_browse.clicked.connect(self._browse)
        row.addWidget(self.ed_path, 1); row.addWidget(btn_browse)
        cl.addLayout(row)

        self.lbl_check = QtWidgets.QLabel("")
        self.lbl_check.setStyleSheet("font-size: 11px; font-weight: bold;")
        cl.addWidget(self.lbl_check)

        self.cb_shortcut = QtWidgets.QCheckBox("Create Desktop Shortcut (RGANG Launcher 3pbg)")
        self.cb_shortcut.setChecked(True)
        cl.addWidget(self.cb_shortcut)

        self.pbar = QtWidgets.QProgressBar()
        self.pbar.setValue(0)
        cl.addWidget(self.pbar)

        self.lbl_status = QtWidgets.QLabel("Ready to install (binaries only, no source code).")
        self.lbl_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px;")
        cl.addWidget(self.lbl_status)
        lay.addWidget(card, 1)

        btns = QtWidgets.QHBoxLayout()
        self.btn_install = AnimButton("INSTALL 3PBG", base_bg=PINK, hover_bg="#FF549E", border_col=GOLD, text_col="#FFFFFF", radius=10, font_px=14)
        self.btn_install.setFixedHeight(42)
        self.btn_install.clicked.connect(self._start_install)

        self.btn_launch = AnimButton("▶  LAUNCH", base_bg=GREEN, hover_bg="#42E3A6", border_col="", text_col="#0E091A", radius=10, font_px=14)
        self.btn_launch.setFixedHeight(42)
        self.btn_launch.clicked.connect(self._launch_installed)
        self.btn_launch.hide()

        btns.addWidget(self.btn_install, 1)
        btns.addWidget(self.btn_launch, 1)
        lay.addLayout(btns)

        cred = QtWidgets.QLabel(f'Credits: <a href="https://t.me/AntiHyp3Train" style="color:{GOLD}; text-decoration:none;">TG: https://t.me/AntiHyp3Train</a>')
        cred.setOpenExternalLinks(True)
        cred.setAlignment(QtCore.Qt.AlignCenter)
        cred.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; font-weight: bold;")
        lay.addWidget(cred)

    def _detect_default_dir(self):
        for cand in [Path.cwd(), Path(r"D:\gta6\GTA6.Xbox.v1.0.2.1-CYBERLEEK")]:
            if (cand / "game_scarlett_master.exe").exists():
                self.ed_path.setText(str(cand))
                return
        self.ed_path.setText(str(Path.cwd()))

    def _browse(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Select folder with game_scarlett_master.exe", self.ed_path.text())
        if d:
            self.ed_path.setText(d)

    def _validate_dir(self):
        p = Path(self.ed_path.text().strip())
        if (p / "game_scarlett_master.exe").exists():
            self.lbl_check.setText("✓ game_scarlett_master.exe found")
            self.lbl_check.setStyleSheet(f"color: {GREEN}; font-size: 11px; font-weight: bold;")
        else:
            self.lbl_check.setText("⚠ game_scarlett_master.exe not found in this folder")
            self.lbl_check.setStyleSheet(f"color: {GOLD}; font-size: 11px; font-weight: bold;")

    def _start_install(self):
        target = Path(self.ed_path.text().strip())
        if not target.exists():
            self.lbl_status.setText("Folder does not exist.")
            return
        self.btn_install.setEnabled(False)
        self.worker = InstallWorker(target, self.cb_shortcut.isChecked())
        self.worker.progress.connect(self._on_prog)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_prog(self, pct: int, msg: str):
        self.pbar.setValue(pct)
        self.lbl_status.setText(msg)

    def _on_done(self, ok: bool, info: str):
        self.btn_install.setEnabled(True)
        if ok:
            self._installed_exe = info
            self.lbl_status.setText("Installation complete! Ready to launch.")
            self.lbl_status.setStyleSheet(f"color: {GREEN}; font-size: 11px; font-weight: bold;")
            self.btn_install.hide()
            self.btn_launch.show()
        else:
            self.lbl_status.setText(f"Error: {info}")
            self.lbl_status.setStyleSheet(f"color: {RED}; font-size: 11px; font-weight: bold;")

    def _launch_installed(self):
        if self._installed_exe and Path(self._installed_exe).exists():
            subprocess.Popen([self._installed_exe], cwd=str(Path(self._installed_exe).parent))
            QtWidgets.QApplication.quit()

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    if ICON_PATH.exists():
        app.setWindowIcon(QtGui.QIcon(str(ICON_PATH)))
    w = SetupWindow()
    w.show()
    sys.exit(app.exec_())
