"""Lucarne-HA: Home Assistant shortcuts in the Windows 11 system tray.

Install: py -m pip install -r requirements.txt
Run:     double-click lucarne-ha.pyw
"""
import json
import os
import sys
import time
import winreg
from pathlib import Path

import keyring
from PySide6.QtCore import QEvent, QLocale, QRect, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QCursor, QFont, QIcon, QPainter, QPainterPath, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QDialog, QDialogButtonBox, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton, QScrollArea,
    QSlider, QSystemTrayIcon, QVBoxLayout, QWidget,
)

APP, OLD_APPS = "Lucarne-HA", ("Lucarne", "MaisonHA")
CONFIG = Path(os.environ["APPDATA"]) / APP / "config.json"
DOMAINS = ("light", "switch", "input_boolean", "fan", "cover", "scene", "script")
ICONS = {"light": "💡", "switch": "🔌", "input_boolean": "🔘", "fan": "🌀",
         "cover": "🪟", "scene": "🎬", "script": "▶️"}
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

FRENCH = QLocale.system().language() == QLocale.Language.French


def tr(english, french):
    return french if FRENCH else english


STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 14px; color: #f5f7fb; }
QDialog, QMenu { background: #1b1f2a; }
QMenu::item { padding: 7px 24px; } QMenu::item:selected { background: #343b4d; }
QLineEdit, QListWidget { background: #2a3040; border: 1px solid #454d63; border-radius: 8px; padding: 7px; }
QListWidget::item { padding: 5px; }
QListWidget::indicator { width: 16px; height: 16px; border: 2px solid #aab3c8; border-radius: 4px; }
QListWidget::indicator:checked { background: #ffc857; border-color: #ffc857; }
QPushButton { background: #343b4d; border: 0; border-radius: 10px; padding: 8px 14px; }
QPushButton:hover { background: #434b61; }
QScrollArea, #grid { background: transparent; border: 0; }
QScrollBar:vertical { width: 6px; background: transparent; }
QScrollBar::handle:vertical { background: #59627a; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QSlider { min-height: 34px; }
QSlider::groove:horizontal { height: 28px; border-radius: 14px; background: #343b4d; }
QSlider::sub-page:horizontal { border-radius: 14px; background: #ffc857; }
QSlider::handle:horizontal { width: 28px; border-radius: 14px; background: white; }
"""
SECTIONS = ((tr("Lights", "Lumières"), ("light",)), (tr("Scenes and scripts", "Scènes et scripts"), ("scene", "script")),
            (tr("Other devices", "Autres appareils"), ("switch", "input_boolean", "fan", "cover")))


class HomeAssistant:
    def __init__(self):
        self.net = QNetworkAccessManager()
        self.url = ""
        self.token = ""

    def call(self, path, done, data=None):
        req = QNetworkRequest(QUrl(self.url.rstrip("/") + "/api/" + path))
        req.setRawHeader(b"Authorization", f"Bearer {self.token}".encode())
        req.setHeader(QNetworkRequest.KnownHeaders.ContentTypeHeader, "application/json")
        req.setTransferTimeout(6000)
        reply = (self.net.get(req) if data is None
                 else self.net.post(req, json.dumps(data).encode()))

        def finished():
            if reply.error() == QNetworkReply.NetworkError.NoError:
                done(json.loads(bytes(reply.readAll()) or b"null"), None)
            else:
                done(None, reply.errorString())
            reply.deleteLater()

        reply.finished.connect(finished)


class Tile(QAbstractButton):
    details = Signal(str)
    dimmed = Signal(str, int)

    def __init__(self, entity_id):
        super().__init__()
        self.entity_id = entity_id
        self.domain = entity_id.split(".")[0]
        self.name, self.label, self.on = entity_id.split(".")[1], "…", False
        self.tint = QColor("#ffc857")
        self.level, self.dimmable = 0, False
        self.press_x, self.press_level, self.dragging = None, 0, False
        self.setFixedSize(184, 116)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda _: self.details.emit(entity_id))

    def show_state(self, state):
        if self.press_x is not None:
            return
        value = state.get("state", "unavailable")
        attrs = state.get("attributes", {})
        self.name = attrs.get("friendly_name", self.name)
        self.on = value in ("on", "open")
        self.label = {"on": tr("On", "Allumé"), "off": tr("Off", "Éteint"), "open": tr("Open", "Ouvert"),
                      "closed": tr("Closed", "Fermé"), "unavailable": tr("Unavailable", "Indisponible")}.get(value, value)
        if self.on and attrs.get("brightness"):
            self.label = tr("On at", "Allumé à") + f" {round(attrs['brightness'] / 2.55)} %"
        if self.domain in ("scene", "script"):
            self.label = tr("Run", "Lancer")
        self.dimmable = self.domain == "light" and any(
            m != "onoff" for m in attrs.get("supported_color_modes", []))
        self.level = 0
        if self.on:
            self.level = 100
            if self.dimmable and attrs.get("brightness"):
                self.level = max(1, round(attrs["brightness"] / 2.55))
        self.setToolTip(self.name)
        self.setEnabled(value != "unavailable")
        self.update()

    def mousePressEvent(self, event):
        if self.dimmable and event.button() == Qt.MouseButton.LeftButton:
            self.press_x, self.press_level = event.position().x(), self.level
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.press_x is None:
            return super().mouseMoveEvent(event)
        dx = event.position().x() - self.press_x
        if self.dragging or abs(dx) > 8:
            self.dragging = True
            self.level = max(0, min(100, round(self.press_level + dx * 100 / self.width())))
            self.on = self.level > 0
            self.label = tr("On at", "Allumé à") + f" {self.level} %" if self.on else tr("Off", "Éteint")
            self.update()

    def mouseReleaseEvent(self, event):
        pos = event.position()
        dragged, self.dragging, self.press_x = self.dragging, False, None
        if dragged:
            self.setDown(False)
            self.dimmed.emit(self.entity_id, self.level)
            return
        if (self.domain == "light" and event.button() == Qt.MouseButton.LeftButton
                and pos.x() > 134 and pos.y() < 50):
            self.setDown(False)
            self.details.emit(self.entity_id)
        else:
            super().mouseReleaseEvent(event)

    def text_style(self, p, size, color, bold=False):
        font = p.font()
        font.setPixelSize(size)
        font.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(color))

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 20, 20)
        p.setClipPath(shape)
        split = round(self.width() * self.level / 100)
        for lit, x, w in ((False, split, self.width() - split), (True, 0, split)):
            if w:
                p.save()
                p.setClipRect(x, 0, w, self.height(), Qt.ClipOperation.IntersectClip)
                self.draw(p, lit)
                p.restore()

    def draw(self, p, lit):
        p.setPen(Qt.PenStyle.NoPen)
        back = "#ffffff" if lit else ("#3a4358" if self.underMouse() else "#2c3344")
        p.setBrush(QColor(back))
        p.drawRect(self.rect())
        p.setBrush(self.tint if lit else QColor("#465068"))
        p.drawEllipse(14, 12, 38, 38)
        self.text_style(p, 19, "#ffffff")
        p.drawText(QRect(14, 12, 38, 38), Qt.AlignmentFlag.AlignCenter, ICONS[self.domain])
        if self.domain == "light":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#e7e9ef" if lit else "#465068"))
            p.drawEllipse(142, 16, 30, 30)
            self.text_style(p, 16, "#141821" if lit else "#ffffff", True)
            p.drawText(QRect(142, 12, 30, 30), Qt.AlignmentFlag.AlignCenter, "…")
        self.text_style(p, 14, "#141821" if lit else "#ffffff", True)
        name = p.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideRight, 280)
        p.drawText(QRect(14, 52, 158, 40), Qt.TextFlag.TextWordWrap
                   | Qt.AlignmentFlag.AlignBottom, name)
        self.text_style(p, 13, "#4d5568" if lit else "#b9c2d6")
        p.drawText(QRect(14, 93, 158, 18), Qt.AlignmentFlag.AlignVCenter, self.label)


class Settings(QDialog):
    def __init__(self, ha, config):
        super().__init__()
        self.ha, self.selected = ha, list(config.get("entities", []))
        self.setWindowTitle(tr("Lucarne-HA settings", "Réglages de Lucarne-HA"))
        self.resize(420, 520)
        box = QVBoxLayout(self)
        box.addWidget(QLabel(tr("Home Assistant address", "Adresse de Home Assistant")))
        self.url = QLineEdit(ha.url or "http://homeassistant.local:8123")
        box.addWidget(self.url)
        box.addWidget(QLabel(tr("Long-lived access token", "Jeton d'accès longue durée")))
        self.token = QLineEdit(ha.token)
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        box.addWidget(self.token)
        load = QPushButton(tr("Load my devices", "Charger mes appareils"))
        load.clicked.connect(self.load)
        box.addWidget(load)
        self.status = QLabel()
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        self.search = QLineEdit(placeholderText=tr("Search", "Rechercher"))
        self.search.textChanged.connect(self.filter)
        box.addWidget(self.search)
        self.list = QListWidget()
        box.addWidget(self.list)
        buttons = QDialogButtonBox()
        buttons.addButton(tr("Save", "Enregistrer"), QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton(tr("Cancel", "Annuler"), QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)
        if ha.token:
            self.load()

    def load(self):
        self.ha.url, self.ha.token = self.url.text().strip(), self.token.text().strip()
        self.status.setText(tr("Connecting…", "Connexion…"))
        self.ha.call("states", self.fill)

    def fill(self, states, error):
        if error:
            self.status.setText(tr("Connection failed. Check the address and token.",
                                   "Connexion impossible. Vérifie l'adresse et le jeton.") + f"\n{error}")
            return
        self.selected = self.chosen()
        self.list.clear()
        found = {s["entity_id"]: s for s in states
                 if s["entity_id"].split(".")[0] in DOMAINS}
        order = [e for e in self.selected if e in found]
        order += sorted(e for e in found if e not in order)
        for eid in order:
            name = found[eid]["attributes"].get("friendly_name", eid)
            item = QListWidgetItem(f"{ICONS[eid.split('.')[0]]}  {name}  ({eid})")
            item.setData(Qt.ItemDataRole.UserRole, eid)
            item.setCheckState(Qt.CheckState.Checked if eid in self.selected
                               else Qt.CheckState.Unchecked)
            self.list.addItem(item)
        self.status.setText(tr("Tick the shortcuts to show.", "Coche les raccourcis à afficher."))
        self.filter(self.search.text())

    def filter(self, text):
        for i in range(self.list.count()):
            item = self.list.item(i)
            item.setHidden(text.lower() not in item.text().lower())

    def chosen(self):
        if not self.list.count():
            return self.selected
        items = (self.list.item(i) for i in range(self.list.count()))
        return [i.data(Qt.ItemDataRole.UserRole) for i in items
                if i.checkState() == Qt.CheckState.Checked]


class Panel(QWidget):
    def __init__(self, ha):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.ha, self.tiles, self.states = ha, {}, {}
        self.current, self.hidden_at, self.busy = None, 0, False
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedWidth(420)
        self.on_settings = None
        box = QVBoxLayout(self)
        box.setContentsMargins(18, 16, 18, 18)
        box.setSpacing(10)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("Lucarne-HA")
        title.setStyleSheet("font-size: 26px; font-weight: 700;")
        self.summary = QLabel()
        self.summary.setStyleSheet("color: #b9c2d6;")
        titles.addWidget(title)
        titles.addWidget(self.summary)
        head.addLayout(titles)
        head.addStretch()
        gear = QPushButton(tr("Settings", "Réglages"))
        gear.clicked.connect(lambda: self.on_settings())
        head.addWidget(gear, alignment=Qt.AlignmentFlag.AlignTop)
        box.addLayout(head)
        self.message = QLabel()
        self.message.setWordWrap(True)
        box.addWidget(self.message)

        holder = QWidget(objectName="grid")
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setWidget(holder)
        self.scroll.viewport().setStyleSheet("background: transparent;")
        box.addWidget(self.scroll)

        # Fine tuning of a light ("…" button or right-click)
        self.detail = QWidget()
        d = QVBoxLayout(self.detail)
        d.setContentsMargins(0, 8, 0, 0)
        self.detail_name = QLabel()
        d.addWidget(self.detail_name)
        self.slider = QSlider(Qt.Orientation.Horizontal, minimum=1, maximum=100)
        self.slider.sliderReleased.connect(
            lambda: self.light(brightness_pct=self.slider.value()))
        d.addWidget(self.slider)
        self.colors = QWidget()
        row = QHBoxLayout(self.colors)
        row.setContentsMargins(0, 0, 0, 0)
        for hexa, rgb in (("#ffb46b", [255, 160, 80]), ("#fff1dc", [255, 225, 190]),
                          ("#dbe9ff", [215, 230, 255]), ("#ff4d5e", [255, 50, 70]),
                          ("#4cd964", [60, 220, 90]), ("#4a8cff", [60, 120, 255]),
                          ("#b45cff", [170, 80, 255])):
            b = QPushButton()
            b.setFixedSize(32, 32)
            b.setStyleSheet(f"background: {hexa}; border-radius: 16px;")
            b.clicked.connect(lambda _, c=rgb: self.light(rgb_color=c))
            row.addWidget(b)
        d.addWidget(self.colors)
        box.addWidget(self.detail)
        self.detail.hide()

        self.timer = QTimer(self, interval=3000)
        self.timer.timeout.connect(self.refresh)

    def build(self, entities):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.tiles, self.current = {}, None
        self.detail.hide()
        row = 0
        for heading, domains in SECTIONS:
            group = [e for e in entities if e.split(".")[0] in domains]
            if not group:
                continue
            label = QLabel(heading)
            label.setStyleSheet("font-size: 15px; font-weight: 600; padding-top: 4px;")
            self.grid.addWidget(label, row, 0, 1, 2)
            label.show()
            for i, eid in enumerate(group):
                tile = Tile(eid)
                if eid in self.states:
                    tile.show_state(self.states[eid])
                tile.clicked.connect(lambda _, e=eid: self.toggle(e))
                tile.details.connect(self.open_detail)
                tile.dimmed.connect(self.dim)
                self.grid.addWidget(tile, row + 1 + i // 2, i % 2)
                tile.show()
                self.tiles[eid] = tile
            row += 1 + (len(group) + 1) // 2
        self.message.setText("" if entities else
                             tr("No shortcuts yet. Open the settings to pick some.", "Aucun raccourci. Ouvre les réglages pour en choisir."))
        self.message.setVisible(not entities)

    def refresh(self):
        if not self.ha.token or self.busy:
            return
        self.busy = True
        self.ha.call("states", self.update_states)

    def update_states(self, states, error):
        self.busy = False
        self.message.setVisible(bool(error) or not self.tiles)
        if error:
            self.message.setText(tr("Home Assistant is not responding", "Home Assistant ne répond pas") + f": {error}")
            return
        self.states = {s["entity_id"]: s for s in states}
        for eid, tile in self.tiles.items():
            tile.show_state(self.states.get(eid, {}))
        lit = sum(t.on for t in self.tiles.values() if t.domain == "light")
        plural = "s" if lit > 1 else ""
        self.summary.setText(
            tr("All lights are off", "Toutes les lumières sont éteintes") if not lit
            else tr(f"{lit} light{plural} on",
                    f"{lit} lumière{plural} allumée{plural}"))

    def action(self, service, data):
        def done(_, error):
            if error:
                self.message.setText(tr("Command not sent", "Commande non envoyée") + f": {error}")
                self.message.show()
            QTimer.singleShot(400, self.refresh)
        self.ha.call(f"services/{service}", done, data)

    def toggle(self, eid):
        domain = eid.split(".")[0]
        verb = "turn_on" if domain in ("scene", "script") else "toggle"
        self.action(f"{domain}/{verb}", {"entity_id": eid})

    def dim(self, eid, level):
        if level:
            self.action("light/turn_on", {"entity_id": eid, "brightness_pct": level})
        else:
            self.action("light/turn_off", {"entity_id": eid})

    def open_detail(self, eid):
        if not eid.startswith("light.") or eid == self.current:
            self.current = None
            self.detail.hide()
        else:
            attrs = self.states.get(eid, {}).get("attributes", {})
            modes = attrs.get("supported_color_modes", [])
            self.current = eid
            self.detail_name.setText(attrs.get("friendly_name", eid))
            self.slider.setVisible(any(m != "onoff" for m in modes))
            self.slider.setValue(round((attrs.get("brightness") or 255) / 2.55))
            self.colors.setVisible(any(m in ("hs", "xy", "rgb", "rgbw", "rgbww")
                                       for m in modes))
            self.detail.show()
        self.place()

    def light(self, **data):
        if self.current:
            self.action("light/turn_on", {"entity_id": self.current, **data})

    def place(self):
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        self.grid.activate()
        room = screen.availableGeometry().height() - (300 if self.current else 160)
        self.scroll.setFixedHeight(min(self.grid.sizeHint().height(), room))
        self.layout().activate()
        self.setFixedHeight(self.layout().sizeHint().height())
        area = (QApplication.screenAt(QCursor.pos()) if not self.isVisible()
                else self.screen()) or QApplication.primaryScreen()
        g = area.availableGeometry()
        self.move(g.right() - self.width() - 12, g.bottom() - self.height() - 12)

    def toggle_panel(self):
        if self.isVisible():
            self.hide()
        elif time.monotonic() - self.hidden_at > 0.3:
            self.show()
            self.place()
            self.activateWindow()
            self.refresh()
            self.timer.start()

    def hideEvent(self, event):
        self.hidden_at = time.monotonic()
        self.timer.stop()

    def changeEvent(self, event):
        if event.type() == QEvent.Type.ActivationChange and not self.isActiveWindow():
            self.hide()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), 24, 24)
        p.fillPath(path, QColor("#171b25"))


def house_icon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    path = QPainterPath()
    path.moveTo(32, 4)
    for x, y in ((62, 30), (53, 30), (53, 60), (11, 60), (11, 30), (2, 30)):
        path.lineTo(x, y)
    p.fillPath(path, QColor("#ffb340"))
    p.end()
    return QIcon(pix)


def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP)
        return True
    except OSError:
        return False


def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            exe = (f'"{sys.executable}"' if getattr(sys, "frozen", False) else
                   f'"{Path(sys.executable).with_name("pythonw.exe")}" "{os.path.abspath(__file__)}"')
            winreg.SetValueEx(key, APP, 0, winreg.REG_SZ, exe)
        elif autostart_enabled():
            winreg.DeleteValue(key, APP)


def migrate():
    """Import settings, token and autostart from the former names."""
    for name in OLD_APPS:  # newest first
        old = CONFIG.parent.parent / name / "config.json"
        if old.exists() and not CONFIG.exists():
            CONFIG.parent.mkdir(parents=True, exist_ok=True)
            CONFIG.write_bytes(old.read_bytes())
        token = keyring.get_password(name, "token")
        if token:
            if not keyring.get_password(APP, "token"):
                keyring.set_password(APP, "token", token)
            keyring.delete_password(name, "token")
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                                winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
            set_autostart(True)
        except OSError:
            pass  # no autostart under this name


def main():
    migrate()
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        config = {}
    ha = HomeAssistant()
    ha.url = config.get("url", "")
    ha.token = keyring.get_password(APP, "token") or ""
    panel = Panel(ha)
    panel.build(config.get("entities", []))

    def settings():
        panel.hide()
        previous = ha.url, ha.token
        dialog = Settings(ha, config)
        if not dialog.exec():
            ha.url, ha.token = previous
            return
        ha.url, ha.token = dialog.url.text().strip(), dialog.token.text().strip()
        config.update(url=ha.url, entities=dialog.chosen())
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        CONFIG.write_text(json.dumps(config, indent=2), encoding="utf-8")
        keyring.set_password(APP, "token", ha.token)
        panel.build(config["entities"])
        panel.refresh()

    panel.on_settings = settings
    if autostart_enabled():
        set_autostart(True)  # refresh a command that opened a console
    tray = QSystemTrayIcon(house_icon())
    tray.setToolTip("Lucarne-HA")
    menu = QMenu()
    menu.addAction(tr("Settings", "Réglages"), settings)
    auto = QAction(tr("Start with Windows", "Lancer au démarrage de Windows"), menu, checkable=True)
    auto.setChecked(autostart_enabled())
    auto.toggled.connect(set_autostart)
    menu.addAction(auto)
    menu.addAction(tr("Quit", "Quitter"), app.quit)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: panel.toggle_panel()
        if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    if not ha.token:
        QTimer.singleShot(0, settings)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
