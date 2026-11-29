"""PyQt6 dashboard widget for live OpenAlex API usage."""

from datetime import datetime

from PyQt6.QtCore import QRunnable, QThreadPool, QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import api_usage


class UsageRefreshSignals(QObject):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)


class UsageRefreshWorker(QRunnable):
    """Fetch and parse usage data off the GUI thread."""

    def __init__(self, key_provider, timeout=15):
        super().__init__()
        self._key_provider = key_provider
        self._timeout = timeout
        self.signals = UsageRefreshSignals()

    def run(self):
        try:
            key = self._key_provider()
        except Exception as exc:
            self.signals.error.emit("Could not read the API key: " + str(exc))
            return

        payload, error = api_usage.fetch_usage(key, timeout=self._timeout)
        if error:
            self.signals.error.emit(error)
            return

        try:
            parsed = api_usage.parse_usage(payload, api_key=key)
        except Exception as exc:
            self.signals.error.emit("Could not parse usage data: " + str(exc))
            return
        self.signals.finished.emit(parsed)


def apply_dashboard_style(widget, colors):
    """Apply the shared dashboard stylesheet to a widget."""
    colors = dict(colors or {})
    if not colors:
        return
    text = colors.get("text", "#1a1b26")
    secondary = colors.get("text_secondary", "#5a5b6e")
    border = colors.get("border", "#c4c4c9")
    bg_secondary = colors.get("bg_secondary", "#e8e8ed")
    bg_tertiary = colors.get("bg_tertiary", "#d4d4d9")
    input_bg = colors.get("input_bg", "#ffffff")
    danger = colors.get("danger", "#c62828")
    warning = colors.get("warning", "#f57c00")
    widget.setStyleSheet(
        """
        QLabel#usageTitle { font-size: 18px; font-weight: bold; color: %s; }
        QLabel#statLabel, QLabel#kpiLabel, QLabel#usageStatus, QLabel#usageNote {
            color: %s; font-size: 12px;
        }
        QLabel#statValue { color: %s; font-size: 12px; font-weight: 500; }
        QLabel#kpiValue { color: %s; font-size: 20px; font-weight: bold; }
        QLabel#usageError { color: %s; font-size: 12px; }
        QLabel#usageWarning { color: %s; font-size: 12px; font-weight: bold; }
        QFrame#kpiCard {
            background-color: %s;
            border: 1px solid %s;
            border-radius: 8px;
        }
        QTableWidget {
            background-color: %s;
            color: %s;
            border: 1px solid %s;
            border-radius: 6px;
            gridline-color: %s;
        }
        QTableWidget::item { padding: 6px; }
        QHeaderView::section {
            background-color: %s;
            color: %s;
            padding: 6px;
            border: none;
            font-weight: bold;
        }
        """
        % (
            text,
            secondary,
            text,
            text,
            danger,
            warning,
            bg_secondary,
            border,
            input_bg,
            text,
            border,
            border,
            bg_tertiary,
            text,
        )
    )


class ApiUsageTab(QWidget):
    """Live API usage dashboard. Receives a key provider, never the key itself."""

    validation_changed = pyqtSignal(str, str)

    def __init__(self, key_provider, colors=None, parent=None):
        super().__init__(parent)
        self._key_provider = key_provider
        self._colors = dict(colors or {})
        self._threadpool = QThreadPool()
        self._worker = None
        self._kpi_cards = []
        self._kpi_columns = 0
        self._percentages = {}
        self._build_ui()
        self._relayout_kpis(4)
        self.set_theme(self._colors)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        self._root_layout = layout
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("📊 OpenAlex API Usage")
        title.setObjectName("usageTitle")
        header.addWidget(title)
        header.addStretch()
        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.setObjectName("primary")
        self.refresh_btn.clicked.connect(self.refresh)
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        self.status_label = QLabel("Not refreshed yet — click Refresh to load live data.")
        self.status_label.setObjectName("usageStatus")
        layout.addWidget(self.status_label)

        self.error_label = QLabel("")
        self.error_label.setObjectName("usageError")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        self.loading_bar = QProgressBar()
        self.loading_bar.setRange(0, 0)
        self.loading_bar.setTextVisible(False)
        self.loading_bar.setFixedHeight(6)
        self.loading_bar.setVisible(False)
        layout.addWidget(self.loading_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(0, 0, 0, 0)
        self._content_layout.setSpacing(12)
        scroll.setWidget(content)
        layout.addWidget(scroll)

        self._build_overview()
        self._credit_labels = self._add_info_group(
            "API Credit Statistics",
            [
                ("credits_limit", "Credits limit"),
                ("credits_used", "Credits used"),
                ("credits_remaining", "Credits remaining"),
                ("credits_pct", "Percentage consumed"),
                ("resets_at", "Daily reset time"),
                ("resets_in", "Remaining time until reset"),
            ],
        )
        self._build_endpoint_table()
        self._limit_labels = self._add_info_group(
            "Rate Limits",
            [(key, label) for key, label in api_usage.RATE_LIMIT_LABELS],
        )
        self._account_labels = self._add_info_group(
            "Account Information",
            [
                ("api_key_masked", "API key"),
                ("is_grandfathered", "Grandfathered account"),
                ("prepaid_balance_usd", "Prepaid balance"),
                ("prepaid_remaining_usd", "Prepaid remaining balance"),
                ("onetime_credits_balance", "One-time credits balance"),
                ("resets_at", "Quota reset timestamp"),
            ],
        )
        self._insight_labels = self._add_info_group(
            "Usage Insights",
            [
                ("daily_budget_used_pct", "Daily budget utilization"),
                ("credits_used_pct", "Credit utilization"),
                ("estimated_searches", "Estimated remaining searches"),
                ("estimated_content_requests", "Estimated remaining content requests"),
                ("estimated_semantic_searches", "Estimated remaining semantic searches"),
            ],
        )
        note = QLabel(
            "Estimates show theoretical capacity based on available credits, "
            "not guaranteed availability."
        )
        note.setObjectName("usageNote")
        note.setWordWrap(True)
        self._content_layout.addWidget(note)

    def _build_overview(self):
        overview = QGroupBox("Usage Overview")
        layout = QVBoxLayout(overview)
        layout.setSpacing(10)

        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(10)
        specs = [
            ("daily_budget", "Daily budget"),
            ("daily_used", "Daily usage"),
            ("daily_remaining", "Daily remaining"),
            ("credits_remaining", "Remaining credits"),
        ]
        self._value_labels = {}
        for key, label_text in specs:
            card = QFrame()
            card.setObjectName("kpiCard")
            card.setFrameShape(QFrame.Shape.StyledPanel)
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 10, 12, 10)
            name = QLabel(label_text)
            name.setObjectName("kpiLabel")
            value = QLabel("—")
            value.setObjectName("kpiValue")
            card_layout.addWidget(name)
            card_layout.addWidget(value)
            self._kpi_cards.append(card)
            self._value_labels[key] = value
        layout.addLayout(self.kpi_grid)

        self._progress_bars = {}
        for key, label_text in (
            ("budget", "Daily budget consumption"),
            ("credits", "Credit consumption"),
        ):
            row = QHBoxLayout()
            row.addWidget(QLabel(label_text))
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setFormat("%p%")
            percent = QLabel("0.0%")
            percent.setObjectName("statLabel")
            row.addWidget(bar, 1)
            row.addWidget(percent)
            layout.addLayout(row)
            self._progress_bars[key] = (bar, percent)

        self._content_layout.addWidget(overview)

    def _build_endpoint_table(self):
        group = QGroupBox("Endpoint Cost Table")
        layout = QVBoxLayout(group)
        self.endpoint_table = QTableWidget(0, 3)
        self.endpoint_table.setHorizontalHeaderLabels(["Endpoint", "Cost (USD)", "Credits"])
        header = self.endpoint_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.endpoint_table.verticalHeader().setVisible(False)
        self.endpoint_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.endpoint_table.setAlternatingRowColors(True)
        self.endpoint_table.setMinimumHeight(220)
        layout.addWidget(self.endpoint_table)
        self._content_layout.addWidget(group)

    def _add_info_group(self, title, items):
        group = QGroupBox(title)
        grid = QGridLayout(group)
        grid.setColumnStretch(1, 1)
        grid.setHorizontalSpacing(16)
        labels = {}
        for row, (key, label_text) in enumerate(items):
            name = QLabel(label_text)
            name.setObjectName("statLabel")
            value = QLabel("—")
            value.setObjectName("statValue")
            value.setWordWrap(True)
            grid.addWidget(name, row, 0)
            grid.addWidget(value, row, 1)
            labels[key] = value
        self._content_layout.addWidget(group)
        return labels

    def _relayout_kpis(self, columns):
        while self.kpi_grid.count():
            item = self.kpi_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
        for index, card in enumerate(self._kpi_cards):
            self.kpi_grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self.kpi_grid.setColumnStretch(column, 1)
        self._kpi_columns = columns

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.width()
        columns = 4 if width >= 900 else (2 if width >= 520 else 1)
        if columns != self._kpi_columns:
            self._relayout_kpis(columns)

    def refresh(self):
        if self._worker is not None:
            return
        self.error_label.setVisible(False)
        self.refresh_btn.setEnabled(False)
        self.loading_bar.setVisible(True)
        self.status_label.setText("Refreshing live usage data…")
        worker = UsageRefreshWorker(self._key_provider)
        self._worker = worker
        worker.signals.finished.connect(self._on_finished)
        worker.signals.error.connect(self._on_error)
        self._threadpool.start(worker)

    def _on_finished(self, data):
        self._worker = None
        self.loading_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.status_label.setText("Last refresh: " + timestamp)
        self.validation_changed.emit("valid", timestamp)
        self._render(data)

    def _on_error(self, message):
        self._worker = None
        self.loading_bar.setVisible(False)
        self.refresh_btn.setEnabled(True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.error_label.setText("⚠️ " + message)
        self.error_label.setVisible(True)
        self.validation_changed.emit(api_usage.validation_status_for_error(message), timestamp)
        if not self.status_label.text().startswith("Last refresh"):
            self.status_label.setText("Refresh failed — no live data loaded yet")

    def _set_progress(self, key, percent):
        bar, label = self._progress_bars[key]
        rounded = int(round(percent))
        bar.setValue(rounded)
        label.setText(api_usage.format_percent(percent))
        self._percentages[key] = percent
        self._style_progress(key)

    def _style_progress(self, key):
        if key not in self._percentages or not self._colors:
            return
        percent = self._percentages[key]
        if percent >= 85:
            color = self._colors.get("danger", "#c62828")
        elif percent >= 60:
            color = self._colors.get("warning", "#f57c00")
        else:
            color = self._colors.get("success", "#2e7d32")
        bar, _ = self._progress_bars[key]
        bar.setStyleSheet(
            "QProgressBar::chunk { background-color: %s; border-radius: 6px; }" % color
        )

    def _render(self, data):
        money = api_usage.format_money
        count = api_usage.format_count
        self._value_labels["daily_budget"].setText(money(data["daily_budget_usd"]))
        self._value_labels["daily_used"].setText(money(data["daily_used_usd"]))
        self._value_labels["daily_remaining"].setText(money(data["daily_remaining_usd"]))
        self._value_labels["credits_remaining"].setText(count(data["credits_remaining"]))

        insights = data["insights"]
        self._set_progress("budget", insights["daily_budget_used_pct"])
        self._set_progress("credits", insights["credits_used_pct"])

        credits_pct = api_usage.format_percent(insights["credits_used_pct"])
        self._credit_labels["credits_limit"].setText(count(data["credits_limit"]))
        self._credit_labels["credits_used"].setText(count(data["credits_used"]))
        self._credit_labels["credits_remaining"].setText(count(data["credits_remaining"]))
        self._credit_labels["credits_pct"].setText(credits_pct)
        self._credit_labels["resets_at"].setText(data["resets_at"] or "—")
        self._credit_labels["resets_in"].setText(
            api_usage.format_countdown(data["resets_in_seconds"])
        )

        self.endpoint_table.setRowCount(0)
        for row, endpoint in enumerate(data["endpoint_costs"]):
            self.endpoint_table.insertRow(row)
            values = [
                endpoint["name"],
                money(endpoint["cost_usd"]),
                count(endpoint["credits"]),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.endpoint_table.setItem(row, column, item)

        for key, _ in api_usage.RATE_LIMIT_LABELS:
            self._limit_labels[key].setText(count(data["per_second_limits"].get(key, 0)))

        self._account_labels["api_key_masked"].setText(data["api_key_masked"])
        self._account_labels["is_grandfathered"].setText(
            "Yes" if data["is_grandfathered"] else "No"
        )
        self._account_labels["prepaid_balance_usd"].setText(money(data["prepaid_balance_usd"]))
        self._account_labels["prepaid_remaining_usd"].setText(money(data["prepaid_remaining_usd"]))
        self._account_labels["onetime_credits_balance"].setText(
            count(data["onetime_credits_balance"])
        )
        self._account_labels["resets_at"].setText(data["resets_at"] or "—")

        self._insight_labels["daily_budget_used_pct"].setText(
            api_usage.format_percent(insights["daily_budget_used_pct"])
        )
        self._insight_labels["credits_used_pct"].setText(credits_pct)
        for key, label in (
            ("estimated_searches", "estimated_searches"),
            ("estimated_content_requests", "estimated_content_requests"),
            ("estimated_semantic_searches", "estimated_semantic_searches"),
        ):
            value = insights[label]
            self._insight_labels[key].setText(count(value) if value is not None else "Unlimited / unknown")

    def set_theme(self, colors):
        self._colors = dict(colors or {})
        apply_dashboard_style(self, self._colors)
        for key in self._percentages:
            self._style_progress(key)
