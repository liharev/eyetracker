"""Диалоги входа и задания учётных данных администратора."""
from __future__ import annotations

from typing import Optional

from .. import auth
from ..config import AuthConfig
from ..i18n import tr
from ..qt import Qt, QtWidgets, exec_
from . import kde


def _dialog_layout(dlg: QtWidgets.QDialog) -> tuple:
    lay = QtWidgets.QVBoxLayout(dlg)
    lay.setContentsMargins(kde.LARGE * 2, kde.LARGE * 2, kde.LARGE * 2, kde.LARGE * 2)
    lay.setSpacing(kde.LARGE)
    msg = kde.MessageWidget(dlg, closable=False)
    lay.addWidget(msg)
    form = kde.form()
    lay.addLayout(form)
    return lay, form, msg


class LoginDialog(QtWidgets.QDialog):
    def __init__(self, auth_cfg: AuthConfig, guard: auth.LoginGuard, purpose: str = "", parent=None):
        super().__init__(parent)
        self.auth_cfg = auth_cfg
        self.guard = guard
        self.failed_user: Optional[str] = None
        self.setWindowTitle(purpose or tr("Войти как администратор"))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        lay, form, self.error = _dialog_layout(self)
        lay.insertWidget(0, kde.explanation(tr("Введите имя и пароль администратора программы.")))
        self.user = QtWidgets.QLineEdit(auth_cfg.username)
        self.password = kde.password_field()
        form.addRow(tr("Имя:"), self.user)
        form.addRow(tr("Пароль:"), self.password)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok
                                             | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        ok = buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        ok.setText(tr("Войти"))
        ok.setIcon(kde.icon("unlock", "dialog-ok"))
        buttons.accepted.connect(self._try)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        (self.password if auth_cfg.username else self.user).setFocus()
        self.failures = 0
        self.setMinimumWidth(kde.grid_unit() * 22)

    def _try(self) -> None:
        ok, msg = self.guard.attempt(self.auth_cfg, self.user.text(), self.password.text())
        if ok:
            self.accept()
            return
        self.failures += 1
        self.failed_user = self.user.text()
        self.error.show_message(kde.MessageWidget.ERROR, msg)
        self.password.clear()
        self.password.setFocus()


class SetCredentialsDialog(QtWidgets.QDialog):
    """Первичная настройка или смена имени и пароля администратора."""

    def __init__(self, auth_cfg: AuthConfig, first_time: bool, parent=None):
        super().__init__(parent)
        self.auth_cfg = auth_cfg
        self.setWindowTitle(tr("Задать имя и пароль администратора") if first_time
                            else tr("Сменить имя и пароль"))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        lay, form, self.error = _dialog_layout(self)
        if first_time:
            lay.insertWidget(0, kde.explanation(
                tr("Первый запуск: задайте имя и пароль администратора. Они понадобятся, чтобы открыть окно "
                   "программы, приостановить контроль или завершить работу программы.")))
        self.user = QtWidgets.QLineEdit(auth_cfg.username or "admin")
        self.p1 = kde.password_field()
        self.p2 = kde.password_field()
        form.addRow(tr("Имя:"), self.user)
        form.addRow(tr("Новый пароль:"), self.p1)
        form.addRow(tr("Ещё раз:"), self.p2)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Save
                                             | QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        self._save = buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Save)
        buttons.accepted.connect(self._ok)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        for edit in (self.p1, self.p2):
            edit.textChanged.connect(self._check)
        self._check()
        self.setMinimumWidth(kde.grid_unit() * 24)

    def _check(self, *_) -> None:
        """Ошибку видно сразу, а сохранить можно только правильные данные."""
        if self.p2.text() and self.p1.text() != self.p2.text():
            self.error.show_message(kde.MessageWidget.ERROR, tr("Пароли не совпадают."))
        else:
            self.error.hide()
        self._save.setEnabled(bool(self.p1.text()) and self.p1.text() == self.p2.text())

    def _ok(self) -> None:
        if self.p1.text() != self.p2.text():
            return
        try:
            auth.set_credentials(self.auth_cfg, self.user.text(), self.p1.text())
        except ValueError as exc:
            self.error.show_message(kde.MessageWidget.ERROR, str(exc))
            return
        self.accept()


def run_dialog(dlg: QtWidgets.QDialog) -> bool:
    dlg.raise_()
    dlg.activateWindow()
    return int(exec_(dlg)) == 1
