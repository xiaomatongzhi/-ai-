# -*- coding: utf-8 -*-
"""
戏法桌宠 · Trick Bar Pet
-------------------------
把素材里那只恶魔女（FEMME SOULE）和戴手套的手（DARLING）做成常驻桌面的宠物。

· 无边框、透明背景、始终置顶，不占任务栏
· 左键拖动搬家，单击互动，双击敬酒，滚轮缩放
· 右键菜单：说话 / 动作 / 大小 / 置顶 / 散步 / 换角色 / 退出
· 会自己眨眼、换姿势、偶尔嘀咕，还会在桌面上慢慢散步
· 位置、大小、角色、设置都会记住，下次打开还在原地

依赖：pip install PyQt6
"""

import json
import os
import random
import sys
from pathlib import Path

from PyQt6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PyQt6.QtGui import (QAction, QColor, QFont, QFontMetrics, QIcon, QImageReader,
                         QMovie, QPainter, QPainterPath, QPen, QPixmap)
from PyQt6.QtWidgets import QApplication, QLabel, QMenu, QSystemTrayIcon, QWidget

FROZEN = getattr(sys, "frozen", False)


def resource_dir():
    """打包成 exe 后资源在临时解包目录里。"""
    if FROZEN:
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent


APP_DIR = resource_dir()
ASSETS = APP_DIR / "assets"
CFG_DIR = Path(os.getenv("APPDATA") or Path.home()) / "TrickBarPet"
CFG_FILE = CFG_DIR / "config.json"

MAX_W = 900  # 气泡最大宽度

# ============================ 台词 ============================
LINES = {
    "her": {
        "idle": [
            "别盯着看，我脸上又没有牌。",
            "这桌酒我请——前提是你输得起。",
            "手别停啊，客人。",
            "今晚的客人怎么都这么安静……",
            "台上的灯是我调的，别嫌暗。",
            "你的手在抖哦。",
            "要不要来一杯？我调的酒不太老实。",
            "牌在袖子里？我看得见。",
        ],
        "click": [
            "嗯？找我？",
            "别戳，角会疼的。",
            "你很闲啊。",
            "……看什么看。",
            "再戳我就把你这桌的账结了。",
        ],
        "drag": ["放我下来。", "喂——我自己会走。", "轻点，裙子要皱了。"],
        "double": ["敬你一杯。", "喝完这杯，我们继续。", "干杯——别手软。"],
        "drink": ["……这杯有点冲。", "再来。我还没渴。"],
        "win": ["你今晚有点东西。", "手快有什么用？", "喝吧，小丑。"],
        "morning": ["天亮了？收摊吧。", "客人，吧台要关了。"],
        "goodnight": ["晚安。别在梦里出老千。"],
    },
    "hand": {
        "idle": ["……", "（手在桌上敲了两下）", "（比了个手势）", "……抖了一下。"],
        "click": ["（指了指你）", "（摆手）", "（弹了个响指）", "……"],
        "drag": ["（被抓起来了）", "（挣扎）"],
        "double": ["（举杯）", "（打了个响指）"],
        "drink": ["（喝了一口）", "（放下杯子）"],
        "win": ["（竖起一根手指）", "（转了个硬币）"],
        "morning": ["（伸了个懒腰）"],
        "goodnight": ["（关灯）"],
    },
}

# 角色 → 动作表 (key, 是否一次性)
CHARS = {
    "her": {
        "name": "FEMME SOULE",
        "cn": "恶魔女",
        "idles": ["idle1", "idle2", "idle3", "idle4"],
        "blink": "blink",
        "reactions": ["drink", "cheers", "propose", "facepalm", "sulk", "cry"],
        "menu": [
            ("喝一杯", "drink"), ("干杯", "cheers"), ("提议赌局", "propose"),
            ("洗牌", "shuffle"), ("捂脸", "facepalm"), ("撒娇", "sulk"),
            ("哭", "cry"), ("吐出", "puke"), ("鞠躬", "bow"),
            ("庆祝", "victory"), ("趴下", "passed"),
        ],
        "base_h": 300,
    },
    "hand": {
        "name": "DARLING",
        "cn": "你的手",
        "idles": ["standby"],
        "blink": "standby",
        "reactions": ["yes", "no", "cheers", "pray", "coin"],
        "menu": [
            ("同意", "yes"), ("拒绝", "no"), ("喝一口", "drink"),
            ("干杯", "cheers"), ("摇铃", "bell"), ("抛硬币", "coin"),
            ("祈祷", "pray"), ("飞吻", "kiss"), ("双手", "twohand"),
        ],
        "base_h": 240,
    },
}


# ============================ 配置 ============================
def load_cfg():
    default = {"x": None, "y": None, "scale": 0.8, "char": "her",
               "on_top": True, "wander": True}
    try:
        if CFG_FILE.exists():
            with open(CFG_FILE, "r", encoding="utf-8") as f:
                default.update(json.load(f))
    except Exception:
        pass
    return default


def save_cfg(cfg):
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        with open(CFG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ============================ 开机自启 ============================
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "TrickBarPet"


def _run_cmd():
    if FROZEN:
        return '"%s"' % sys.executable
    exe = sys.executable
    pyw = Path(exe).with_name("pythonw.exe")
    if pyw.exists():
        exe = str(pyw)
    return '"%s" "%s"' % (exe, str(Path(__file__).resolve().parent / "desktop_pet.py"))


def is_autostart():
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            v, _ = winreg.QueryValueEx(k, RUN_NAME)
            return bool(v)
    except Exception:
        return False


def set_autostart(on):
    if os.name != "nt":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, _run_cmd())
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


# ============================ 气泡 ============================
class Bubble(QWidget):
    """跟着宠物走的对话气泡。"""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool |
                         Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.text = ""
        self.font = QFont("Microsoft YaHei", 10)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)

    def say(self, text, ms=3600):
        self.text = text
        fm = QFontMetrics(self.font)
        rect = fm.boundingRect(QRect(0, 0, MAX_W, 2000),
                               int(Qt.TextFlag.TextWordWrap), text)
        self.w = max(96, rect.width() + 34)
        self.h = rect.height() + 24
        self.tail = 11
        self.setFixedSize(self.w, self.h + self.tail + 4)
        self.show()
        self.raise_()
        self.timer.start(ms)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        body = QRect(1, 1, self.w - 2, self.h - 2)
        path = QPainterPath()
        path.addRoundedRect(float(body.x()), float(body.y()),
                            float(body.width()), float(body.height()), 12, 12)
        tail = QPainterPath()
        cx = body.center().x()
        tail.moveTo(cx - 9, body.bottom() - 1)
        tail.lineTo(cx, body.bottom() + self.tail)
        tail.lineTo(cx + 9, body.bottom() - 1)
        tail.closeSubpath()
        shape = path.united(tail)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.translate(0, 2)
        p.drawPath(shape)
        p.translate(0, -2)
        p.setBrush(QColor(250, 244, 233, 246))
        p.drawPath(shape)
        p.setPen(QPen(QColor(216, 190, 150, 220), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shape)

        p.setFont(self.font)
        p.setPen(QColor(46, 30, 22))
        p.drawText(QRect(body.x() + 15, body.y() + 11, body.width() - 30,
                         body.height() - 22),
                   int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter),
                   self.text)


# ============================ 桌宠 ============================
class Pet(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.cfg = load_cfg()
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("戏法桌宠")
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self.label = QLabel(self)
        self.label.setStyleSheet("background: transparent;")
        self.label.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.label.setScaledContents(False)
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.bubble = Bubble()
        self.movie = None
        self.char = self.cfg.get("char", "her")
        self.scale = float(self.cfg.get("scale", 1.0))
        self.on_top = bool(self.cfg.get("on_top", True))
        self.wander = bool(self.cfg.get("wander", True))
        self.busy = False          # 正在播一次性动作
        self.dragging = False
        self.drag_off = QPoint()
        self.press_pos = None
        self.moved = False

        self.t_idle = QTimer(self)
        self.t_idle.timeout.connect(self.idle_tick)
        self.t_talk = QTimer(self)
        self.t_talk.timeout.connect(self.random_talk)
        self.t_walk = QTimer(self)
        self.t_walk.timeout.connect(self.walk_tick)

        self.play("idle1", once=False)
        self.place()
        self.start_timers()
        self.say(random.choice(LINES[self.char]["idle"]))

    # ---------- 素材 ----------
    def path_of(self, key):
        p = ASSETS / (("%s_%s.gif") % (self.char, key))
        return p if p.exists() else ASSETS / ("%s_idle1.gif" % self.char)

    def target_size(self, nat):
        h = CHARS[self.char]["base_h"] * self.scale
        w = nat.width() * h / max(1, nat.height())
        return QSize(max(1, int(w)), max(1, int(h)))

    def play(self, key, once=False):
        self.current_key = key
        path = self.path_of(key)
        reader = QImageReader(str(path))
        nat = reader.size()
        if not nat.isValid():
            return
        self.dpr = self.devicePixelRatioF() or 1.0
        movie = QMovie(str(path))
        movie.setCacheMode(QMovie.CacheMode.CacheAll)
        logical = self.target_size(nat)
        # 按设备像素缩放，保证 2x 屏幕上不发虚
        movie.setScaledSize(QSize(int(logical.width() * self.dpr),
                                  int(logical.height() * self.dpr)))
        self.label.setFixedSize(logical)
        self.setFixedSize(logical)
        self.label.move(0, 0)
        self.movie = movie
        self.busy = once
        movie.frameChanged.connect(self._paint_frame)
        movie.start()
        self._paint_frame()
        if once:
            movie.frameChanged.connect(self._on_once_frame)

    def _paint_frame(self, *_):
        if not self.movie:
            return
        pm = self.movie.currentPixmap()
        if pm.isNull():
            return
        pm.setDevicePixelRatio(self.dpr)
        self.label.setPixmap(pm)

    def _on_once_frame(self, n):
        if self.busy and self.movie and n >= self.movie.frameCount() - 1:
            QTimer.singleShot(90, self.back_to_idle)

    def back_to_idle(self):
        if self.dragging:
            return
        self.busy = False
        key = random.choice(CHARS[self.char]["idles"])
        self.play(key, once=False)

    # ---------- 台词 ----------
    def say(self, text, ms=3800):
        if not text:
            return
        self.bubble.say(text, ms)
        self.reposition_bubble()

    def reposition_bubble(self):
        if not self.bubble.isVisible():
            return
        scr = self.screen().availableGeometry() if self.screen() else None
        x = self.x() + self.width() // 2 - self.bubble.width() // 2
        y = self.y() - self.bubble.height() + 12
        if scr:
            x = max(scr.left() + 4, min(x, scr.right() - self.bubble.width() - 4))
            if y < scr.top() + 4:
                y = self.y() + self.height() - 12
        self.bubble.move(x, y)

    # ---------- 摆位 ----------
    def place(self):
        scr = QApplication.primaryScreen().availableGeometry()
        if self.cfg.get("x") is None:
            x = scr.right() - self.width() - 80
            y = scr.bottom() - self.height() - 60
        else:
            x = int(self.cfg["x"])
            y = int(self.cfg["y"])
        self.move(self.clamp(x, y))

    def clamp(self, x, y):
        scr = QApplication.screenAt(QPoint(x + self.width() // 2,
                                           y + self.height() // 2)) or \
            QApplication.primaryScreen()
        r = scr.availableGeometry()
        x = max(r.left() - self.width() // 4,
                min(x, r.right() - self.width() * 3 // 4))
        y = max(r.top() - self.height() // 6,
                min(y, r.bottom() - self.height() // 2))
        return QPoint(x, y)

    def move_safe(self, x, y):
        self.move(self.clamp(x, y))
        self.reposition_bubble()

    def start_timers(self):
        self.t_idle.start(9000)
        self.t_talk.start(150000)
        self.t_walk.start(5200)

    # ---------- 自动行为 ----------
    def idle_tick(self):
        if self.busy or self.dragging:
            return
        if random.random() < 0.35:
            self.play(CHARS[self.char]["blink"], once=True)
        else:
            self.play(random.choice(CHARS[self.char]["idles"]), once=False)

    def random_talk(self):
        if self.busy or self.dragging:
            return
        self.say(random.choice(LINES[self.char]["idle"]))
        self.t_talk.start(random.randint(110000, 240000))

    def walk_tick(self):
        if not self.wander or self.busy or self.dragging:
            return
        if random.random() > 0.3:
            return
        scr = self.screen().availableGeometry() if self.screen() else None
        if not scr:
            return
        step = random.choice([-1, 1]) * random.randint(24, 70)
        nx = self.x() + step
        if nx < scr.left() - 20 or nx > scr.right() - self.width() + 20:
            step = -step
            nx = self.x() + step
        self.glide(nx, self.y())

    def glide(self, tx, ty, steps=14):
        sx, sy = self.x(), self.y()
        i = [0]

        def step():
            if self.dragging:
                return
            i[0] += 1
            k = i[0] / steps
            self.move_safe(int(sx + (tx - sx) * k), int(sy + (ty - sy) * k))
            if i[0] < steps:
                QTimer.singleShot(22, step)

        step()

    # ---------- 交互 ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.RightButton:
            self.open_menu(e.globalPosition().toPoint())
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self.press_pos = e.globalPosition().toPoint()
            self.drag_off = self.press_pos - self.frameGeometry().topLeft()
            self.moved = False
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.press_pos is None or not (e.buttons() & Qt.MouseButton.LeftButton):
            return
        cur = e.globalPosition().toPoint()
        if not self.moved and (cur - self.press_pos).manhattanLength() > 4:
            self.moved = True
            self.dragging = True
            self.bubble.hide()
        if self.moved:
            self.move(cur - self.drag_off)
            self.reposition_bubble()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        was_drag = self.moved
        self.press_pos = None
        self.moved = False
        if was_drag:
            self.dragging = False
            self.cfg["x"], self.cfg["y"] = self.x(), self.y()
            save_cfg(self.cfg)
            if random.random() < 0.55:
                self.say(random.choice(LINES[self.char]["drag"]))
            self.back_to_idle()
        else:
            self.on_click()

    def on_click(self):
        if self.busy:
            return
        pool = LINES[self.char]["click"]
        self.say(random.choice(pool))
        act = random.choice(CHARS[self.char]["reactions"])
        self.play(act, once=True)
        if act in ("drink",) and self.char == "her":
            pass

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        self.press_pos = None
        self.moved = False
        self.say(random.choice(LINES[self.char]["double"]))
        self.play("cheers", once=True)

    def rescale(self):
        """已加载的动画按新尺寸重新缩放。"""
        if not self.movie:
            return
        nat = QImageReader(str(self.path_of(self.current_key))).size()
        if not nat.isValid():
            return
        logical = self.target_size(nat)
        self.movie.setScaledSize(QSize(int(logical.width() * self.dpr),
                                       int(logical.height() * self.dpr)))
        self.label.setFixedSize(logical)
        self.setFixedSize(logical)
        self._paint_frame()

    def wheelEvent(self, e):
        delta = e.angleDelta().y()
        if not delta:
            return
        self.scale = max(0.45, min(1.6, self.scale + (0.06 if delta > 0 else -0.06)))
        self.scale = round(self.scale, 2)
        self.cfg["scale"] = self.scale
        save_cfg(self.cfg)
        self.rescale()
        self.reposition_bubble()

    def contextMenuEvent(self, e):
        self.open_menu(e.globalPos())

    # ---------- 菜单 ----------
    def open_menu(self, gpos):
        m = QMenu()
        m.setStyleSheet("""
            QMenu{background:#1b1210;color:#f0e2cc;border:1px solid rgba(224,176,114,.45);
                  padding:6px;border-radius:8px;font-family:"Microsoft YaHei";font-size:12px}
            QMenu::item{padding:6px 22px 6px 16px;border-radius:5px}
            QMenu::item:selected{background:#5b1220;color:#ffe9ea}
            QMenu::separator{height:1px;background:rgba(224,176,114,.25);margin:5px 8px}
            QMenu::item:disabled{color:#7a6a58}
        """)

        act_say = QAction("说句话", m)
        act_say.triggered.connect(lambda: self.say(random.choice(LINES[self.char]["idle"])))
        m.addAction(act_say)

        sub_act = m.addMenu("换个动作")
        for label, key in CHARS[self.char]["menu"]:
            a = QAction(label, m)
            a.triggered.connect(lambda _=False, k=key: self.play(k, once=True))
            sub_act.addAction(a)

        m.addSeparator()
        sub_char = m.addMenu("换个角色")
        for cid, info in CHARS.items():
            a = QAction("%s · %s" % (info["cn"], info["name"]), m)
            a.setCheckable(True)
            a.setChecked(cid == self.char)
            a.triggered.connect(lambda _=False, c=cid: self.switch_char(c))
            sub_char.addAction(a)

        sub_size = m.addMenu("大小")
        for label, sc in (("小", 0.55), ("中", 0.8), ("大", 1.05), ("特大", 1.3)):
            a = QAction(label, m)
            a.setCheckable(True)
            a.setChecked(abs(self.scale - sc) < 0.06)
            a.triggered.connect(lambda _=False, s=sc: self.set_scale(s))
            sub_size.addAction(a)

        act_top = QAction("始终置顶", m)
        act_top.setCheckable(True)
        act_top.setChecked(self.on_top)
        act_top.triggered.connect(self.toggle_top)
        m.addAction(act_top)

        act_walk = QAction("自己散步", m)
        act_walk.setCheckable(True)
        act_walk.setChecked(self.wander)
        act_walk.triggered.connect(self.toggle_wander)
        m.addAction(act_walk)

        act_boot = QAction("开机自动启动", m)
        act_boot.setCheckable(True)
        act_boot.setChecked(is_autostart())
        act_boot.triggered.connect(self.toggle_autostart)
        m.addAction(act_boot)

        act_hide = QAction("隐藏（托盘里找回）", m)
        act_hide.triggered.connect(self.hide)
        m.addAction(act_hide)

        m.addSeparator()
        act_quit = QAction("退出", m)
        act_quit.triggered.connect(QApplication.quit)
        m.addAction(act_quit)

        m.exec(gpos)

    def switch_char(self, cid):
        if cid == self.char:
            return
        cx = self.x() + self.width() // 2
        cy = self.y() + self.height()
        self.char = cid
        self.cfg["char"] = cid
        save_cfg(self.cfg)
        self.play(CHARS[cid]["idles"][0], once=False)
        self.move_safe(cx - self.width() // 2, cy - self.height())
        self.say("换手了？" if cid == "her" else "……")

    def set_scale(self, s):
        self.scale = s
        self.cfg["scale"] = s
        save_cfg(self.cfg)
        self.rescale()
        self.move_safe(self.x(), self.y())
        self.reposition_bubble()

    def toggle_top(self):
        self.on_top = not self.on_top
        self.cfg["on_top"] = self.on_top
        save_cfg(self.cfg)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, self.on_top)
        self.show()

    def toggle_wander(self):
        self.wander = not self.wander
        self.cfg["wander"] = self.wander
        save_cfg(self.cfg)
        self.say("那我自己玩了。" if self.wander else "行，我站这儿不动。")

    def toggle_autostart(self):
        want = not is_autostart()
        if set_autostart(want):
            self.say("下次开机我就在了。" if want else "那我就不来了。")
        else:
            self.say("注册表不让写，算了吧。")


# ============================ 入口 ============================
def build_tray(app, pet):
    icon_path = ASSETS / "her_idle1.gif"
    pm = QPixmap(str(icon_path))
    if pm.isNull():
        pm = QPixmap(64, 64)
        pm.fill(QColor(255, 127, 174))
    tray = QSystemTrayIcon(QIcon(pm), app)
    tray.setToolTip("戏法桌宠")

    menu = QMenu()
    a_show = menu.addAction("叫出来")
    a_show.triggered.connect(lambda: (pet.show(), pet.raise_()))
    a_say = menu.addAction("让她说句话")
    a_say.triggered.connect(lambda: pet.say(random.choice(LINES[pet.char]["idle"])))
    menu.addSeparator()
    a_quit = menu.addAction("退出")
    a_quit.triggered.connect(app.quit)
    tray.setContextMenu(menu)
    tray.show()
    return tray


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    pet = Pet()
    pet.show()
    tray = build_tray(app, pet)
    pet.tray = tray
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())