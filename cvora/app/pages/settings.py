from __future__ import annotations

import threading

from PySide6.QtCore import QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFormLayout, QLineEdit, QMessageBox, QPushButton,
                               QRadioButton, QVBoxLayout, QWidget)

from ... import __version__, paths, secrets_store
from ...ai.providers import PROVIDERS
from .. import winsys
from ..theme import C
from ..widgets import Segmented, button, card, hbox, label, scroll_page

DATA_FLOW = {
    "offline": "Nothing leaves your computer. Analysis and tailoring use CVora's built-in rules.",
    "anthropic": ("When CVora tailors a resume it sends Anthropic: the job description, and your Master Resume "
                  "without your name, email, phone number or links. Nothing is sent until you allow it, and only "
                  "when a resume is being made. Responses are cached on this computer so the same job isn't sent twice. "
                  "If you import a resume with AI, its text is sent with your email, phone number and links removed "
                  "(your name stays in the text)."),
}


class SettingsPage(QWidget):
    tested = Signal(bool, str)
    check_requested = Signal()

    def __init__(self, ctl):
        super().__init__()
        self.ctl = ctl
        self.tested.connect(self._tested)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(16)
        check_b = button("Check CVora", icon="check", tip="Test every part of CVora and see what to fix")
        check_b.clicked.connect(self.check_requested.emit)
        root.addLayout(hbox(label("Settings", "H1"), None, check_b))

        # ---------------------------------------------------------------- appearance
        theme_ctl = Segmented([("system", "System"), ("light", "Light"), ("dark", "Dark")], ctl.setting("theme"))
        theme_ctl.changed.connect(lambda k: ctl.set_setting("theme", k))
        root.addWidget(card(label("Appearance", "H2"),
                            label("System follows your Windows light or dark setting.", "Muted"), hbox(theme_ctl, None)))

        # ---------------------------------------------------------------- AI
        self.provider = QComboBox()
        for k, v in PROVIDERS.items():
            self.provider.addItem(v["label"], k)
        self.model = QComboBox()
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText("Paste your API key")
        self.key_state = label("", "Muted")
        save_key = QPushButton("Save key")
        save_key.clicked.connect(self._save_key)
        rm_key = QPushButton("Remove key")
        rm_key.clicked.connect(self._remove_key)
        self.consent = QCheckBox("Allow CVora to send the data described above to this provider")
        self.consent.toggled.connect(self._consent_toggled)
        self.flow = label("", "Secondary", wrap=True)
        self.ai_status = label("", wrap=True)
        self.test_b = QPushButton("Test connection")
        self.test_b.clicked.connect(self._test)
        self.usage = label("", "Muted", wrap=True)
        self.ai_extra = QWidget()
        ae = QFormLayout(self.ai_extra)
        ae.setContentsMargins(0, 0, 0, 0)
        ae.addRow("Model", self.model)
        ae.addRow("API key", hbox(self.key, save_key, rm_key))
        ae.addRow("", self.key_state)
        f = QFormLayout()
        f.addRow("Provider", self.provider)
        root.addWidget(card(label("AI", "H2"), f, self.ai_extra, self.flow, self.consent,
                            hbox(self.test_b, None), self.ai_status, self.usage))
        for combo in (self.provider, self.model):
            combo.setMaximumWidth(460)
        self.provider.currentIndexChanged.connect(self._provider_changed)
        self.model.currentIndexChanged.connect(self._model_changed)

        # ---------------------------------------------------------------- browser
        self.br_status = label("", wrap=True)
        self.token = QLineEdit()
        self.token.setReadOnly(True)
        copy_b = QPushButton("Copy")
        copy_b.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.token.text()))
        new_b = QPushButton("New code")
        new_b.setToolTip("Any paired browser will need the new code")
        new_b.clicked.connect(lambda: (ctl.regenerate_pairing_token(), self._refresh_browser()))
        guide_b = QPushButton("Set up the extension")
        guide_b.clicked.connect(self._extension_guide)
        bf = QFormLayout()
        bf.addRow("Pairing code", hbox(self.token, copy_b, new_b))
        root.addWidget(card(label("Browser extension", "H2"), self.br_status, bf,
                            label("Supported: LinkedIn and Indeed job pages, plus any site that publishes standard "
                                  "job data. On other sites, use Scan this page in the extension, or add the job "
                                  "manually.", "Muted", wrap=True), hbox(guide_b, None)))

        # ---------------------------------------------------------------- generation
        self.gen_group = QButtonGroup(self)
        gen_box = QVBoxLayout()
        for key, text in (("apply", "When I click Apply on a job (recommended)"),
                          ("open", "As soon as I open a job posting"),
                          ("manual", "Only when I ask (Scan this page or Add a job)")):
            rb = QRadioButton(text)
            rb.setProperty("key", key)
            self.gen_group.addButton(rb)
            gen_box.addWidget(rb)
        self.gen_group.buttonToggled.connect(self._gen_changed)
        self.paused = QCheckBox("Pause job detection")
        self.paused.toggled.connect(lambda v: ctl.set_setting("detection_paused", v))
        self.latex_dl = QCheckBox("Allow downloading missing LaTeX packages (only if a template needs one)")
        self.latex_dl.toggled.connect(lambda v: ctl.set_setting("allow_latex_downloads", v))
        root.addWidget(card(label("Resume generation", "H2"), label("Make a tailored resume", "Secondary"), gen_box,
                            self.paused, self.latex_dl,
                            label("CVora prepares resumes. It never submits applications for you.", "Muted", wrap=True)))

        # ---------------------------------------------------------------- desktop
        self.orb_vis = QCheckBox("Show the floating orb")
        self.orb_vis.toggled.connect(lambda v: ctl.set_setting("orb_visible", v))
        self.orb_size = QComboBox()
        for k in ("small", "medium", "large"):
            self.orb_size.addItem(k.title(), k)
        self.orb_size.currentIndexChanged.connect(lambda i: ctl.set_setting("orb_size", self.orb_size.itemData(i)))
        self.orb_glow = QCheckBox("Soft breathing glow around the orb")
        self.orb_glow.toggled.connect(lambda v: ctl.set_setting("orb_glow", v))
        self.startup = QCheckBox("Launch CVora when I sign in to Windows")
        self.startup.toggled.connect(self._startup_toggled)
        self.minimized = QCheckBox("Start in the background (orb and tray only)")
        self.minimized.toggled.connect(lambda v: ctl.set_setting("start_minimized", v))
        self.hotkey = QCheckBox("Ctrl+Alt+C opens CVora from anywhere")
        self.hotkey.toggled.connect(lambda v: ctl.set_setting("hotkey_enabled", v))
        self.orb_size.setMaximumWidth(220)
        df = QFormLayout()
        df.addRow("Orb size", self.orb_size)
        root.addWidget(card(label("Desktop", "H2"), self.orb_vis, df, self.orb_glow, self.startup, self.minimized,
                            self.hotkey))

        # ---------------------------------------------------------------- privacy
        open_data = QPushButton("Open data folder")
        open_data.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.data_root()))))
        wipe = QPushButton("Delete all my data")
        wipe.setObjectName("Danger")
        wipe.clicked.connect(self._wipe)
        root.addWidget(card(label("Privacy", "H2"),
                            label("Your Master Resume, jobs and resumes are stored only on this computer in "
                                  f"{paths.data_root()}. API keys are kept in Windows Credential Manager. CVora reads "
                                  "job pages only when they're open in your browser, keeps no browsing history and takes "
                                  "no screenshots. Logs never contain resume content.", "Secondary", wrap=True),
                            hbox(open_data, None, wipe)))

        # ---------------------------------------------------------------- about
        logs = QPushButton("Open logs")
        logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(paths.logs_dir()))))
        root.addWidget(card(label("About", "H2"), label(f"CVora {__version__}", "Secondary"), hbox(logs, None)))
        root.addStretch(1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(scroll_page(inner))
        ctl.bridge_changed.connect(self._refresh_browser)
        ctl.settings_changed.connect(lambda k: k in ("ai_provider", "ai_consent") and self._refresh_ai())
        self.load()

    # ---------------------------------------------------------------- load
    def load(self):
        c = self.ctl
        self._loading = True
        prov = c.setting("ai_provider")
        self.provider.setCurrentIndex(max(0, self.provider.findData(prov)))
        for rb in self.gen_group.buttons():
            rb.setChecked(rb.property("key") == c.setting("generate_on"))
        self.paused.setChecked(bool(c.setting("detection_paused")))
        self.latex_dl.setChecked(bool(c.setting("allow_latex_downloads")))
        self.orb_vis.setChecked(bool(c.setting("orb_visible")))
        self.orb_size.setCurrentIndex(max(0, self.orb_size.findData(c.setting("orb_size"))))
        self.orb_glow.setChecked(bool(c.setting("orb_glow")))
        self.startup.setChecked(winsys.get_launch_at_startup())
        self.minimized.setChecked(bool(c.setting("start_minimized")))
        self.hotkey.setChecked(bool(c.setting("hotkey_enabled")))
        self._loading = False
        self._refresh_ai()
        self._refresh_browser()

    def _refresh_ai(self):
        c = self.ctl
        prov = c.setting("ai_provider")
        external = PROVIDERS.get(prov, {}).get("external", False)
        self.ai_extra.setVisible(external)
        self.consent.setVisible(external)
        self.test_b.setVisible(external)
        self.flow.setText(DATA_FLOW.get(prov, ""))
        self._loading = True
        self.model.clear()
        for m in PROVIDERS.get(prov, {}).get("models", []):
            self.model.addItem(m, m)
        cur = c.setting("ai_model") or PROVIDERS.get(prov, {}).get("default_model", "")
        self.model.setCurrentIndex(max(0, self.model.findData(cur)))
        self.consent.setChecked(bool((c.setting("ai_consent") or {}).get(prov)))
        self._loading = False
        key = secrets_store.get_api_key(prov) if external else None
        self.key_state.setText(f"Saved key: {secrets_store.mask(key)}" if key else "No key saved")
        if c.provider_error and external:
            self.ai_status.setText(c.provider_error)
            self.ai_status.setStyleSheet(f"color:{C['warning']}")
        elif external and c.provider and not self.consent.isChecked():
            self.ai_status.setText("Ready once you allow data sharing above. Until then CVora works offline.")
            self.ai_status.setStyleSheet(f"color:{C['text-2']}")
        else:
            self.ai_status.setText("")
        u = c.store.usage_totals()
        self.usage.setText(f"AI requests so far: {u['n']} · {u['i'] + u['o']:,} tokens · "
                           f"estimated cost ${u['cost']:.4f}" if u["n"] else "")
        self.usage.setVisible(bool(self.usage.text()))
        self.ai_status.setVisible(bool(self.ai_status.text()))

    def _refresh_browser(self):
        c = self.ctl
        self.token.setText(c.pairing_token())
        if c.bridge.error:
            self.br_status.setText(c.bridge.error)
            self.br_status.setStyleSheet(f"color:{C['danger']}")
        elif c.bridge_connected():
            v = f" (extension {c.bridge.extension_version})" if c.bridge.extension_version else ""
            self.br_status.setText("Connected" + v)
            self.br_status.setStyleSheet(f"color:{C['success']}")
        else:
            self.br_status.setText("Not connected yet. Install the extension, open its popup and paste the pairing code.")
            self.br_status.setStyleSheet(f"color:{C['text-2']}")

    # ---------------------------------------------------------------- handlers
    def _provider_changed(self, i):
        if self._loading:
            return
        self.ctl.set_setting("ai_provider", self.provider.itemData(i))
        self.ctl.set_setting("ai_model", "")
        self.ctl.store.set_setting("ai_reviewed", True)
        self._refresh_ai()

    def _model_changed(self, i):
        if not self._loading and i >= 0:
            self.ctl.set_setting("ai_model", self.model.itemData(i))

    def _save_key(self):
        prov = self.ctl.setting("ai_provider")
        k = self.key.text().strip()
        if len(k) < 20:
            self.key_state.setText("That doesn't look like a complete API key.")
            return
        try:
            secrets_store.set_api_key(prov, k)
        except Exception as e:
            self.key_state.setText(f"Couldn't save to Windows Credential Manager: {e.__class__.__name__}")
            return
        self.key.clear()
        self.ctl.reload_provider()
        self._refresh_ai()

    def _remove_key(self):
        secrets_store.delete_api_key(self.ctl.setting("ai_provider"))
        self.ctl.reload_provider()
        self._refresh_ai()

    def _consent_toggled(self, on: bool):
        if self._loading:
            return
        prov = self.ctl.setting("ai_provider")
        (self.ctl.give_consent if on else self.ctl.revoke_consent)(prov)
        self.ctl.store.set_setting("ai_reviewed", True)
        self._refresh_ai()

    def _test(self):
        p = self.ctl.provider
        if p is None or not hasattr(p, "test"):
            self.ai_status.setText(self.ctl.provider_error or "Save an API key first.")
            return
        self.ai_status.setText("Testing\u2026")
        self.ai_status.setStyleSheet(f"color:{C['text-2']}")
        self.ai_status.setVisible(True)
        self.test_b.setEnabled(False)
        threading.Thread(target=lambda: self.tested.emit(*p.test()), name="cvora-test", daemon=True).start()

    def _tested(self, ok: bool, msg: str):
        self.test_b.setEnabled(True)
        self.ai_status.setText(msg)
        self.ai_status.setVisible(True)
        self.ai_status.setStyleSheet(f"color:{C['success'] if ok else C['danger']}")

    def _gen_changed(self, btn, checked):
        if checked and not self._loading:
            self.ctl.set_setting("generate_on", btn.property("key"))

    def _startup_toggled(self, on: bool):
        if self._loading:
            return
        try:
            winsys.set_launch_at_startup(on)
        except OSError as e:
            QMessageBox.warning(self, "Startup", f"Couldn't change the startup setting: {e}")

    def _extension_guide(self):
        from ..extension_guide import ExtensionGuide
        ExtensionGuide(self.ctl, self).exec()

    def _wipe(self):
        if QMessageBox.question(self, "Delete all data",
                                "Delete your Master Resume, all jobs, all generated resumes, cached AI responses "
                                "and usage records from this computer? This can't be undone.") != QMessageBox.Yes:
            return
        self.ctl.store.delete_everything()
        for prov in PROVIDERS:
            secrets_store.delete_api_key(prov)
        self.ctl.reload_provider()
        self.ctl.profile_changed.emit()
        self.ctl.jobs_changed.emit()
        self._refresh_ai()
        QMessageBox.information(self, "Deleted", "All CVora data on this computer was deleted.")
