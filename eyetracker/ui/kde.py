"""Элементы интерфейса по руководству KDE (KDE Human Interface Guidelines) для Qt Widgets.

Привязки KDE Frameworks для Python нет, поэтому здесь — небольшие аналоги того, что в программах
KDE дают KWidgetsAddons и Kirigami:

* единицы отступов Kirigami (smallSpacing, mediumSpacing, largeSpacing, gridUnit);
* цвета состояний из активной цветовой схемы (KColorScheme: Negative, Neutral, Positive, Active);
* MessageWidget — встроенное сообщение (KMessageWidget / Kirigami.InlineMessage);
* ContextualHelpButton — кнопка «?» с пояснением (KContextualHelpButton);
* PlaceholderMessage — заглушка пустого списка (Kirigami.PlaceholderMessage);
* заголовки разделов формы, поясняющий текст под элементом, значки из темы,
  подтверждение действия кнопкой с глаголом.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Iterable, Optional, Tuple

from .. import theme
from ..i18n import tr
from ..qt import QAction, Qt, QtCore, QtGui, QtWidgets, exec_

# --------------------------------------------------------------- единицы Kirigami
SMALL = 4        # smallSpacing: связанные элементы, заголовок и содержимое
MEDIUM = 6       # mediumSpacing: элементы панели инструментов
LARGE = 8        # largeSpacing: группы элементов, отступ от краёв окна

ICON_SMALL = 16          # значки в меню и на обычных кнопках
ICON_SMALL_MEDIUM = 22   # плоские кнопки, элементы списка без подзаголовка
ICON_MEDIUM = 32         # элементы списка с подзаголовком
ICON_HUGE = 64           # заглушки пустых списков


def grid_unit(widget: Optional[QtWidgets.QWidget] = None) -> int:
    """gridUnit Kirigami — высота строки шрифта (18 px при шрифте по умолчанию)."""
    font = widget.font() if widget is not None else QtWidgets.QApplication.font()
    return max(16, QtGui.QFontMetrics(font).height())


# --------------------------------------------------------------- цвета схемы
# Breeze по умолчанию (одинаковы в светлой и тёмной схемах)
_DEFAULTS = {"negative": (218, 68, 83), "neutral": (246, 116, 0), "positive": (39, 174, 96),
             "active": (61, 174, 233), "link": (41, 128, 185)}
_KEYS = {"negative": "ForegroundNegative", "neutral": "ForegroundNeutral", "positive": "ForegroundPositive",
         "active": "ForegroundActive", "link": "ForegroundLink"}


def scheme_color(role: str) -> QtGui.QColor:
    """Цвет состояния из активной цветовой схемы KDE (kdeglobals), иначе — цвет Breeze."""
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeglobals"
    view = theme.read_ini(path).get("Colors:View", {})
    value = view.get(_KEYS[role], "")
    try:
        r, g, b = (int(x) for x in value.split(",")[:3])
        return QtGui.QColor(r, g, b)
    except ValueError:
        return QtGui.QColor(*_DEFAULTS[role])


def level_color(lvl: int) -> QtGui.QColor:
    """0 — норма, 1 — повышенная, 2 — высокая (для шкал диагностики)."""
    return scheme_color(("positive", "neutral", "negative")[max(0, min(2, lvl))])


def inactive_text(widget: QtWidgets.QWidget) -> QtGui.QColor:
    """Цвет второстепенного текста (как неактивный текст в схеме)."""
    return widget.palette().color(QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.WindowText)


# --------------------------------------------------------------- значки
def init_icon_theme() -> None:
    """Тема значков рабочего стола. С модулем интеграции KDE Qt знает её сам; без него (например,
    Qt 5 в Plasma 6) тема берётся из kdeglobals, иначе — Breeze."""
    name = QtGui.QIcon.themeName()
    if name and name != "hicolor":
        return
    path = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "kdeglobals"
    wanted = theme.read_ini(path).get("Icons", {}).get("Theme", "")
    if not wanted:
        light = theme.desktop_is_light()
        wanted = "breeze-dark" if light is False else "breeze"
    QtGui.QIcon.setThemeName(wanted)
    if QtGui.QIcon.fromTheme("document-open").isNull():
        QtGui.QIcon.setThemeName("breeze")


def icon(name: str, *fallbacks: str) -> QtGui.QIcon:
    for n in (name, *fallbacks):
        ic = QtGui.QIcon.fromTheme(n)
        if not ic.isNull():
            return ic
    return QtGui.QIcon()


def button(text: str, icon_name: str = "", slot: Optional[Callable] = None,
           tooltip: str = "") -> QtWidgets.QPushButton:
    b = QtWidgets.QPushButton(icon(icon_name) if icon_name else QtGui.QIcon(), text)
    if slot is not None:
        b.clicked.connect(slot)
    if tooltip:
        b.setToolTip(tooltip)
    return b


def icon_button(text: str, icon_name: str, slot: Optional[Callable] = None) -> QtWidgets.QToolButton:
    """Кнопка только со значком: текст — для чтения с экрана и всплывающей подсказки."""
    b = QtWidgets.QToolButton()
    b.setIcon(icon(icon_name))
    b.setText(text)
    b.setToolTip(text)
    b.setAccessibleName(text)
    b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
    if slot is not None:
        b.clicked.connect(slot)
    return b


# --------------------------------------------------------------- текст
def heading(text: str, level: int = 2) -> QtWidgets.QLabel:
    """Заголовок (Kirigami.Heading): 1 — заголовок страницы, 2 — раздела."""
    lbl = QtWidgets.QLabel(text)
    f = lbl.font()
    f.setPointSizeF(f.pointSizeF() * (1.35 if level <= 1 else 1.15 if level == 2 else 1.0))
    f.setWeight(QtGui.QFont.Weight.DemiBold if level > 1 else QtGui.QFont.Weight.Normal)
    lbl.setFont(f)
    lbl.setWordWrap(True)
    lbl.setAccessibleName(text)
    return lbl


def explanation(text: str) -> QtWidgets.QLabel:
    """Поясняющий текст под элементом (мельче и бледнее основного)."""
    lbl = QtWidgets.QLabel(text)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.TextFormat.PlainText)
    f = lbl.font()
    f.setPointSizeF(max(7.0, f.pointSizeF() * 0.9))
    lbl.setFont(f)
    pal = lbl.palette()
    color = inactive_text(lbl)
    for group in (QtGui.QPalette.ColorGroup.Active, QtGui.QPalette.ColorGroup.Inactive):
        pal.setColor(group, QtGui.QPalette.ColorRole.WindowText, color)
    lbl.setPalette(pal)
    # занимает доступную ширину, но строка не длиннее ~85 знаков (≈450 px) — так текст читается легче
    lbl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
    lbl.setMaximumWidth(max(450, grid_unit() * 26))
    return lbl


def value_label(text: str = "") -> QtWidgets.QLabel:
    """Значение в форме (может быть длинным): переносится по словам и занимает всю ширину."""
    lbl = QtWidgets.QLabel(text)
    lbl.setWordWrap(True)
    lbl.setSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Preferred)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return lbl


def form() -> QtWidgets.QFormLayout:
    f = QtWidgets.QFormLayout()
    f.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    return f


def add_section(f: QtWidgets.QFormLayout, title: str, first: bool = False) -> QtWidgets.QLabel:
    """Заголовок раздела формы (Kirigami.FormData.isSection): отступ между группами — 2×largeSpacing."""
    if not first:
        spacer = QtWidgets.QWidget()
        spacer.setFixedHeight(LARGE * 2)
        f.addRow(spacer)
    h = heading(title, 2)
    f.addRow(h)
    return h


def add_hint(f: QtWidgets.QFormLayout, text: str, span: bool = False) -> QtWidgets.QLabel:
    """Пояснение под элементом — в столбце элементов (span — под элементом во всю ширину)."""
    lbl = explanation(text)
    if span:
        f.addRow(lbl)
    else:
        f.addRow("", lbl)
    return lbl


def hbox(*items, stretch: bool = True, spacing: int = MEDIUM) -> QtWidgets.QWidget:
    """Ряд элементов в одной строке формы."""
    w = QtWidgets.QWidget()
    lay = QtWidgets.QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(spacing)
    for it in items:
        if isinstance(it, str):
            it = QtWidgets.QLabel(it)
        lay.addWidget(it)
    if stretch:
        lay.addStretch(1)
    return w


def indented(widget: QtWidgets.QWidget, under: QtWidgets.QAbstractButton) -> QtWidgets.QWidget:
    """Элемент, зависящий от флажка, — с отступом на ширину квадратика флажка."""
    style = under.style()
    pad = style.pixelMetric(QtWidgets.QStyle.PixelMetric.PM_IndicatorWidth) + \
        style.pixelMetric(QtWidgets.QStyle.PixelMetric.PM_CheckBoxLabelSpacing)
    w = QtWidgets.QWidget()
    lay = QtWidgets.QHBoxLayout(w)
    lay.setContentsMargins(pad, 0, 0, 0)
    lay.addWidget(widget)
    return w


# --------------------------------------------------------------- встроенное сообщение
class MessageWidget(QtWidgets.QFrame):
    """Встроенное сообщение (KMessageWidget): не отвлекает окном, остаётся, пока актуально."""

    INFORMATION, POSITIVE, WARNING, ERROR = range(4)
    _ROLES = {INFORMATION: "active", POSITIVE: "positive", WARNING: "neutral", ERROR: "negative"}
    _ICONS = {INFORMATION: ("dialog-information",), POSITIVE: ("dialog-positive", "emblem-success"),
              WARNING: ("dialog-warning",), ERROR: ("dialog-error",)}

    def __init__(self, parent=None, closable: bool = True):
        super().__init__(parent)
        self._kind = self.INFORMATION
        self.setSizePolicy(QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Maximum)
        lay = QtWidgets.QHBoxLayout(self)
        lay.setContentsMargins(LARGE, MEDIUM, MEDIUM if closable else LARGE, MEDIUM)
        lay.setSpacing(LARGE)
        self._icon = QtWidgets.QLabel()
        self._icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        lay.addWidget(self._icon, 0, Qt.AlignmentFlag.AlignTop)
        self._text = QtWidgets.QLabel()
        self._text.setWordWrap(True)
        self._text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                           | Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self._text.setOpenExternalLinks(True)
        lay.addWidget(self._text, 1)
        self._actions = QtWidgets.QHBoxLayout()
        self._actions.setSpacing(MEDIUM)
        lay.addLayout(self._actions)
        self._close = None
        if closable:
            self._close = icon_button(tr("Закрыть"), "dialog-close", self.hide)
            self._close.setAutoRaise(True)
            lay.addWidget(self._close, 0, Qt.AlignmentFlag.AlignTop)
        self.hide()

    @property
    def kind(self) -> int:
        return self._kind

    def text(self) -> str:
        return self._text.text()

    def show_message(self, kind: int, text: str, actions: Iterable[Tuple[str, str, Callable]] = ()) -> None:
        """actions — (подпись, значок, обработчик): кнопки «исправить» справа от текста."""
        self._kind = kind
        self._text.setText(text)
        size = ICON_SMALL_MEDIUM
        self._icon.setPixmap(icon(*self._ICONS[kind]).pixmap(size, size))
        while self._actions.count():
            w = self._actions.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for label, icon_name, slot in actions:
            self._actions.addWidget(button(label, icon_name, slot))
        self.setAccessibleName(text)
        self.show()
        self.update()

    def paintEvent(self, ev):  # noqa: N802
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        color = scheme_color(self._ROLES[self._kind])
        bg = QtGui.QColor(color)
        bg.setAlphaF(0.2)
        p.setPen(QtGui.QPen(color, 1))
        p.setBrush(bg)
        p.drawRoundedRect(QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        p.end()


# --------------------------------------------------------------- контекстная справка
class ContextualHelpButton(QtWidgets.QToolButton):
    """Кнопка «?» рядом с элементом: пояснение длиннее одной фразы (KContextualHelpButton)."""

    def __init__(self, text: str, parent=None):
        super().__init__(parent)
        self.help_text = text
        self.setIcon(icon("help-contextual", "help-about", "dialog-information"))
        self.setText(tr("Пояснение"))
        self.setAccessibleName(tr("Пояснение"))
        self.setAccessibleDescription(text)
        self.setAutoRaise(True)
        self.setToolTip(f"<div style='max-width:{max(450, grid_unit() * 26)}px'>{_html(text)}</div>")
        self.clicked.connect(self._show)

    def _show(self) -> None:
        QtWidgets.QToolTip.showText(self.mapToGlobal(QtCore.QPoint(0, self.height())), self.toolTip(), self)


def _html(text: str) -> str:
    import html

    return html.escape(text).replace("\n", "<br>")


def with_help(widget: QtWidgets.QWidget, text: str) -> QtWidgets.QWidget:
    """Элемент формы и кнопка пояснения справа от него."""
    return hbox(widget, ContextualHelpButton(text), stretch=False, spacing=SMALL)


# --------------------------------------------------------------- заглушка пустого списка
class PlaceholderMessage(QtWidgets.QWidget):
    """Заглушка пустого списка: значок, текст, пояснение и, при необходимости, кнопка действия."""

    def __init__(self, icon_name: str, text: str, explanation_text: str = "",
                 action: Optional[Tuple[str, str, Callable]] = None, parent=None):
        super().__init__(parent)
        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(LARGE)
        lay.addStretch(1)
        ic = QtWidgets.QLabel()
        ic.setPixmap(icon(icon_name).pixmap(ICON_HUGE, ICON_HUGE))
        ic.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        ic.setEnabled(False)
        lay.addWidget(ic)
        self.title = heading(text, 2)
        self.title.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.title.setEnabled(False)
        lay.addWidget(self.title)
        self.text = explanation(explanation_text)
        self.text.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.text.setVisible(bool(explanation_text))
        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.text, 4)
        row.addStretch(1)
        lay.addLayout(row)
        if action is not None:
            b = button(*action)
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch(1)


# --------------------------------------------------------------- подтверждение
def confirm(parent, title: str, text: str, verb: str, icon_name: str = "",
            detail: str = "", warning: bool = False) -> bool:
    """Вопрос перед необратимым действием: кнопка с глаголом («Удалить») вместо «Да»."""
    box = QtWidgets.QMessageBox(parent)
    box.setIcon(QtWidgets.QMessageBox.Icon.Warning if warning else QtWidgets.QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setText(text)
    if detail:
        box.setInformativeText(detail)
    yes = box.addButton(verb, QtWidgets.QMessageBox.ButtonRole.AcceptRole)
    if icon_name:
        yes.setIcon(icon(icon_name))
    no = box.addButton(QtWidgets.QMessageBox.StandardButton.Cancel)
    box.setDefaultButton(no)
    exec_(box)
    return box.clickedButton() is yes


def menu_action(menu: QtWidgets.QMenu, text: str, icon_name: str, slot: Callable) -> QAction:
    act = menu.addAction(icon(icon_name), text)
    act.triggered.connect(lambda *_: slot())
    return act


def password_field(text: str = "") -> QtWidgets.QLineEdit:
    """Поле пароля с кнопкой «показать пароль» (Kirigami.PasswordField)."""
    edit = QtWidgets.QLineEdit(text)
    edit.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)
    act = edit.addAction(icon("password-show-on", "view-visible"),
                         QtWidgets.QLineEdit.ActionPosition.TrailingPosition)
    act.setToolTip(tr("Показать пароль"))

    def toggle():
        hidden = edit.echoMode() == QtWidgets.QLineEdit.EchoMode.Password
        edit.setEchoMode(QtWidgets.QLineEdit.EchoMode.Normal if hidden else QtWidgets.QLineEdit.EchoMode.Password)
        act.setIcon(icon("password-show-off", "view-hidden") if hidden else icon("password-show-on", "view-visible"))
        act.setToolTip(tr("Скрыть пароль") if hidden else tr("Показать пароль"))
    act.triggered.connect(toggle)
    return edit
