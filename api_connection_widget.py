"""Settings widget for OpenAlex API connection credentials."""

from PyQt6.QtWidgets import (
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import api_usage
import credential_store
from api_usage_widget import apply_dashboard_style


class ApiConnectionWidget(QWidget):
    """Credential status and cURL import controls for the Settings tab."""

    def __init__(self, key_provider, colors=None, validate_callback=None, parent=None):
        super().__init__(parent)
        self._key_provider = key_provider
        self._validate_callback = validate_callback
        self._colors = dict(colors or {})
        self._validation_status = "unknown"
        self._last_validation = ""
        self._build_ui()
        self.set_theme(self._colors)
        self._refresh_credential_status()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.message_label = QLabel("")
        self.message_label.setObjectName("usageStatus")
        self.message_label.setVisible(False)
        layout.addWidget(self.message_label)

        self.error_label = QLabel("")
        self.error_label.setObjectName("usageError")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        status_group = QGroupBox("Credential Status")
        status_layout = QVBoxLayout(status_group)
        status_layout.setSpacing(8)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setColumnStretch(1, 1)
        rows = [
            ("api_key", "API key"),
            ("ui_token", "UI token"),
            ("cookies", "Browser cookies"),
            ("validation", "Authentication validation"),
            ("last_validation", "Last validation"),
            ("connection", "Connection"),
        ]
        self._status_values = {}
        for row, (key, label_text) in enumerate(rows):
            name = QLabel(label_text)
            name.setObjectName("statLabel")
            value = QLabel("—")
            value.setObjectName("statValue")
            value.setWordWrap(True)
            grid.addWidget(name, row, 0)
            grid.addWidget(value, row, 1)
            self._status_values[key] = value
        status_layout.addLayout(grid)

        actions = QHBoxLayout()
        self.replace_btn = QPushButton("Replace credentials")
        self.replace_btn.clicked.connect(self._replace_credentials)
        self.remove_btn = QPushButton("Remove credentials")
        self.remove_btn.clicked.connect(self._remove_credentials)
        self.validate_btn = QPushButton("Validate connection")
        self.validate_btn.clicked.connect(self._validate)
        actions.addWidget(self.replace_btn)
        actions.addWidget(self.remove_btn)
        actions.addWidget(self.validate_btn)
        actions.addStretch()
        status_layout.addLayout(actions)

        self.credential_warning = QLabel("")
        self.credential_warning.setObjectName("usageWarning")
        self.credential_warning.setWordWrap(True)
        self.credential_warning.setVisible(False)
        status_layout.addWidget(self.credential_warning)
        layout.addWidget(status_group)

        self.auth_group = QGroupBox("Authentication & API Connection")
        self.auth_group.setCheckable(True)
        self.auth_group.setChecked(False)
        auth_layout = QVBoxLayout(self.auth_group)
        auth_layout.setSpacing(8)

        hint = QLabel(
            "Paste the entire cURL command copied from Chrome DevTools. "
            "It is parsed as text only and never executed. "
            "JWT expiry is decoded locally; signatures are not verified."
        )
        hint.setObjectName("usageNote")
        hint.setWordWrap(True)
        auth_layout.addWidget(hint)

        self.curl_input = QTextEdit()
        self.curl_input.setPlaceholderText(
            "curl --url 'https://api.openalex.org/rate-limit?fresh=1' \\\n"
            "  -H 'authorization: Bearer YOUR_KEY' \\\n"
            "  -H 'x-openalex-ui: YOUR_UI_TOKEN' \\\n"
            "  -b 'session=YOUR_COOKIE'"
        )
        self.curl_input.setMinimumHeight(90)
        auth_layout.addWidget(self.curl_input)

        buttons = QHBoxLayout()
        self.import_btn = QPushButton("Import & Validate")
        self.import_btn.setObjectName("primary")
        self.import_btn.clicked.connect(self._import_curl)
        self.clear_curl_btn = QPushButton("Clear")
        self.clear_curl_btn.clicked.connect(self._clear_curl)
        buttons.addWidget(self.import_btn)
        buttons.addWidget(self.clear_curl_btn)
        buttons.addStretch()
        auth_layout.addLayout(buttons)
        layout.addWidget(self.auth_group)

    def _show_error(self, message):
        self.message_label.setVisible(False)
        self.error_label.setText("⚠️ " + message)
        self.error_label.setVisible(True)

    def _validate(self):
        if callable(self._validate_callback):
            self._validate_callback()

    def set_validation(self, status, timestamp):
        self._validation_status = status
        self._last_validation = timestamp
        self._refresh_credential_status()

    def _refresh_credential_status(self):
        imported = credential_store.read_imported()
        try:
            key = self._key_provider()
        except Exception:
            key = ""

        self._status_values["api_key"].setText(
            "Configured ({})".format(api_usage.mask_api_key(key)) if key else "Missing"
        )

        ui_token = imported["ui_token"]
        expiry = api_usage.token_expiration(ui_token) if ui_token else None
        if not ui_token:
            token_text = "Missing"
        elif expiry["status"] == "expired":
            token_text = "Expired — paste a fresh cURL command"
        elif expiry["status"] == "valid":
            token_text = "Available — expires in " + api_usage.format_countdown(
                expiry["remaining_seconds"]
            )
        else:
            token_text = "Available — expiration unknown"
        self._status_values["ui_token"].setText(token_text)
        self._status_values["cookies"].setText(
            "Available" if imported["cookies"] else "Missing"
        )
        self._status_values["validation"].setText(
            {"valid": "Valid", "invalid": "Invalid", "unknown": "Unknown"}[
                self._validation_status
            ]
        )
        self._status_values["last_validation"].setText(self._last_validation or "Never")
        self._status_values["connection"].setText(
            "Connected" if self._validation_status == "valid" else "Disconnected"
        )

        warnings = []
        if expiry and expiry["status"] == "expired":
            warnings.append(
                "The UI token has expired. Paste a fresh cURL command; "
                "this does not mean the API key expired."
            )
        if not key and not ui_token and not imported["cookies"]:
            warnings.append(
                "No credentials configured. Add an API key above or import a cURL command."
            )
        self.credential_warning.setText(" ".join(warnings))
        self.credential_warning.setVisible(bool(warnings))

    def _import_curl(self):
        credentials = api_usage.parse_curl_command(self.curl_input.toPlainText())
        if credentials["error"]:
            self._show_error(credentials["error"])
            return
        if not any((credentials["api_key"], credentials["ui_token"], credentials["cookies"])):
            self._show_error("No authentication headers found in the pasted cURL command.")
            return

        credential_store.write_imported(
            credentials["api_key"], credentials["ui_token"], credentials["cookies"]
        )
        self.curl_input.clear()
        self.auth_group.setChecked(False)
        self.error_label.setVisible(False)
        self.message_label.setText("Imported credentials saved.")
        self.message_label.setVisible(True)
        self._refresh_credential_status()
        self._validate()

    def _clear_curl(self):
        self.curl_input.clear()

    def _replace_credentials(self):
        self.auth_group.setChecked(True)
        self.curl_input.clear()
        self.curl_input.setFocus()

    def _remove_credentials(self):
        credential_store.clear_imported()
        self.error_label.setVisible(False)
        self.message_label.setText("Imported credentials removed.")
        self.message_label.setVisible(True)
        self._refresh_credential_status()

    def set_theme(self, colors):
        self._colors = dict(colors or {})
        apply_dashboard_style(self, self._colors)
