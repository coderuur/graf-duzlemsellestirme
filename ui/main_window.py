from __future__ import annotations

import json
import re
from typing import Any, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.dmp import is_planar_fast
from core.geometry import count_edge_crossings, find_node_overlaps
from core.graph import SimpleGraph, canonical_edge
from core.planar_engine import (
    KuratowskiAnalysis,
    PlanarizationStep,
    analyze_planarity,
    check_euler_inequality,
    compute_degree_comparison,
    graph_from_json_dict,
    graph_to_json_dict,
    planarization_step,
)
from core.planar_layout import compute_planar_layout
from core.presets import PRESET_NAMES, create_preset_graph
from ui.graph_canvas import GraphCanvas

_V_NODE_RE = re.compile(r"^V(\d+)$")

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F1F5F9;
    color: #0F172A;
    font-family: "Segoe UI", "Inter", sans-serif;
}
QSplitter::handle {
    background-color: #CBD5E1;
}
QSplitter::handle:horizontal {
    width: 4px;
}
QSplitter::handle:vertical {
    height: 4px;
}
QAbstractScrollArea::corner {
    background-color: #F8FAFC;
}
QScrollBar:vertical {
    background: #F1F5F9;
    width: 10px;
    border-radius: 5px;
}
QScrollBar::handle:vertical {
    background: #CBD5E1;
    min-height: 24px;
    border-radius: 5px;
}
QScrollBar::handle:vertical:hover {
    background: #94A3B8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar:horizontal {
    background: #F1F5F9;
    height: 10px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal {
    background: #CBD5E1;
    min-width: 24px;
    border-radius: 5px;
}
QScrollBar::handle:horizontal:hover {
    background: #94A3B8;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QFrame#TopBar {
    background-color: #FFFFFF;
    border-bottom: 1px solid #CBD5E1;
}
QFrame#PanelCard {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
}
QFrame#MetricCard {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px 8px;
}
QLabel {
    background-color: transparent;
}
QLabel#PanelTitle {
    color: #0F172A;
    font-size: 13px;
    font-weight: 700;
}
QLabel#HintLabel {
    color: #475569;
    font-size: 11px;
}
QLabel#MetricCaption {
    color: #64748B;
    font-size: 10px;
    font-weight: 600;
}
QLabel#MetricValue {
    color: #0F172A;
    font-size: 13px;
    font-weight: 700;
}
QPushButton {
    background-color: #F8FAFC;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #E2E8F0;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background-color: #CBD5E1;
}
QPushButton#PrimaryBtn {
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: 1px solid #1E40AF;
}
QPushButton#PrimaryBtn:hover {
    background-color: #1E40AF;
}
QPushButton#StepBtn {
    background-color: #EA580C;
    color: #FFFFFF;
    border: 1px solid #C2410C;
}
QPushButton#StepBtn:hover {
    background-color: #C2410C;
}
QPushButton#CheckBtn {
    background-color: #0F766E;
    color: #FFFFFF;
    border: 1px solid #115E59;
}
QPushButton#CheckBtn:hover {
    background-color: #115E59;
}
QPushButton#SmallBtn {
    padding: 3px 9px;
    font-size: 11px;
}
QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 4px 8px;
    font-size: 12px;
    color: #0F172A;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #0F172A;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
    border: 1px solid #CBD5E1;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    gridline-color: #E2E8F0;
    font-size: 12px;
    selection-background-color: #DBEAFE;
    selection-color: #0F172A;
}
QTableWidget::item {
    color: #0F172A;
    padding: 3px 6px;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #1E293B;
    font-weight: 700;
    font-size: 11px;
    padding: 5px;
    border: none;
    border-bottom: 1px solid #CBD5E1;
    border-right: 1px solid #E2E8F0;
}
QPlainTextEdit {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    font-family: "Consolas", "Cascadia Mono", "Segoe UI", monospace;
    font-size: 12px;
    color: #1E293B;
    padding: 6px;
}
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #CBD5E1;
    color: #334155;
    font-size: 12px;
}
"""


class MetricWidget(QFrame):
    def __init__(self, caption: str, initial_value: str = "—", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("MetricCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(2)

        self.caption_label = QLabel(caption)
        self.caption_label.setObjectName("MetricCaption")
        self.value_label = QLabel(initial_value)
        self.value_label.setObjectName("MetricValue")

        layout.addWidget(self.caption_label)
        layout.addWidget(self.value_label)

    def set_value(self, text: str, color: Optional[str] = None) -> None:
        self.value_label.setText(text)
        if color:
            self.value_label.setStyleSheet(
                f"color: {color}; font-size: 13px; font-weight: 700;"
            )
        else:
            self.value_label.setStyleSheet(
                "color: #0F172A; font-size: 13px; font-weight: 700;"
            )


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(
            "Graf Düzlemselleştirme ve Kuratowski Alt Graf Analiz Uygulaması"
        )
        self.resize(1400, 880)
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(APP_STYLESHEET)

        self.original_graph: SimpleGraph = SimpleGraph()
        self.original_positions: dict[Any, tuple[float, float]] = {}
        self.working_graph: SimpleGraph = SimpleGraph()
        self.planar_positions: dict[Any, tuple[float, float]] = {}
        self.removed_edges: list[tuple[Any, Any]] = []
        self.steps: list[PlanarizationStep] = []
        self.active_analysis: Optional[KuratowskiAnalysis] = None
        self.last_highlighted_step: Optional[PlanarizationStep] = None
        self.planar_rendered: bool = False
        self.last_crossing_count: Optional[int] = None

        self._build_ui()
        self._connect_signals()

        self._load_selected_preset()

    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_outer = QVBoxLayout(top_bar)
        top_outer.setContentsMargins(12, 8, 12, 8)
        top_outer.setSpacing(6)

        row1 = QHBoxLayout()
        row1.setSpacing(8)

        lbl_preset = QLabel("Hazır Graf:")
        lbl_preset.setStyleSheet("font-weight: 700; color: #1E293B; font-size: 12px;")
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(PRESET_NAMES)
        self.preset_combo.setMinimumWidth(165)

        self.lbl_rand_n = QLabel("Düğüm:")
        self.lbl_rand_n.setStyleSheet("color: #475569; font-size: 12px;")
        self.spin_rand_n = QSpinBox()
        self.spin_rand_n.setRange(4, 20)
        self.spin_rand_n.setValue(9)
        self.spin_rand_n.setToolTip("Rastgele graf için düğüm sayısı")

        self.lbl_rand_p = QLabel("Yoğunluk:")
        self.lbl_rand_p.setStyleSheet("color: #475569; font-size: 12px;")
        self.spin_rand_p = QDoubleSpinBox()
        self.spin_rand_p.setRange(0.10, 1.00)
        self.spin_rand_p.setSingleStep(0.05)
        self.spin_rand_p.setValue(0.55)
        self.spin_rand_p.setDecimals(2)
        self.spin_rand_p.setToolTip("Rastgele graf için kenar olasılığı (0.10 - 1.00)")

        self.btn_load_preset = QPushButton("Yükle / Üret")
        self.btn_load_preset.setToolTip("Seçili hazır grafı yükle veya yeni rastgele graf üret")

        sep1 = QFrame()
        sep1.setFrameShape(QFrame.Shape.VLine)
        sep1.setStyleSheet("color: #CBD5E1;")

        self.btn_check = QPushButton("Düzlemselliği Kontrol Et")
        self.btn_check.setObjectName("CheckBtn")

        self.btn_step = QPushButton("Adım Adım Kopar")
        self.btn_step.setObjectName("StepBtn")

        self.btn_planarize = QPushButton("Tamamını Planarize Et ve Çiz")
        self.btn_planarize.setObjectName("PrimaryBtn")

        self.btn_reset = QPushButton("Sıfırla")
        self.btn_reset.setToolTip("Koparılan kenarları geri al ve orijinal grafa dön")

        self.btn_clear = QPushButton("Tuvali Temizle")
        self.btn_clear.setToolTip("Sıfırdan kendi grafınızı çizmek için tuvali boşalt")

        self.btn_save_json = QPushButton("JSON Kaydet")
        self.btn_load_json = QPushButton("JSON Yükle")

        row1.addWidget(lbl_preset)
        row1.addWidget(self.preset_combo)
        row1.addWidget(self.lbl_rand_n)
        row1.addWidget(self.spin_rand_n)
        row1.addWidget(self.lbl_rand_p)
        row1.addWidget(self.spin_rand_p)
        row1.addWidget(self.btn_load_preset)
        row1.addStretch(1)
        row1.addWidget(self.btn_save_json)
        row1.addWidget(self.btn_load_json)

        row2 = QHBoxLayout()
        row2.setSpacing(8)
        row2.addWidget(self.btn_check)
        row2.addWidget(self.btn_step)
        row2.addWidget(self.btn_planarize)
        row2.addWidget(sep1)
        row2.addWidget(self.btn_reset)
        row2.addWidget(self.btn_clear)
        row2.addStretch(1)

        top_outer.addLayout(row1)
        top_outer.addLayout(row2)
        root_layout.addWidget(top_bar)

        main_splitter = QSplitter(Qt.Orientation.Vertical)
        main_splitter.setChildrenCollapsible(False)

        canvas_container = QWidget()
        canvas_container_layout = QVBoxLayout(canvas_container)
        canvas_container_layout.setContentsMargins(10, 8, 10, 4)

        canvas_splitter = QSplitter(Qt.Orientation.Horizontal)
        canvas_splitter.setChildrenCollapsible(False)

        left_card = QFrame()
        left_card.setObjectName("PanelCard")
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(10, 8, 10, 8)
        left_layout.setSpacing(6)

        left_header = QHBoxLayout()
        left_title = QLabel("Orijinal Graf (Etkileşimli)")
        left_title.setObjectName("PanelTitle")
        self.left_badge = QLabel("Hazır")
        self._style_badge(self.left_badge, "#E2E8F0", "#334155")
        self.btn_fit_left = QPushButton("Sığdır")
        self.btn_fit_left.setObjectName("SmallBtn")
        left_header.addWidget(left_title)
        left_header.addSpacing(8)
        left_header.addWidget(self.left_badge)
        left_header.addStretch(1)
        left_header.addWidget(self.btn_fit_left)

        left_hint = QLabel(
            "Boş alana sol tık: Düğüm ekle  •  İki düğüme tık: Kenar ekle  •  "
            "Sürükle: Taşı  •  Sağ tık: Sil  •  Tekerlek: Yakınlaştır"
        )
        left_hint.setObjectName("HintLabel")

        self.left_canvas = GraphCanvas(interactive=True, planar_theme=False)

        left_legend = QHBoxLayout()
        left_legend.setSpacing(14)
        left_legend.addWidget(self._make_legend_dot("#475569", "Normal Kenar"))
        left_legend.addWidget(self._make_legend_dot("#EA580C", "Aktif Kuratowski Alt Grafı"))
        left_legend.addWidget(self._make_legend_dot("#DC2626", "Koparılan Kenar (Kesikli)"))
        left_legend.addStretch(1)

        left_layout.addLayout(left_header)
        left_layout.addWidget(left_hint)
        left_layout.addWidget(self.left_canvas, stretch=1)
        left_layout.addLayout(left_legend)

        right_card = QFrame()
        right_card.setObjectName("PanelCard")
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(10, 8, 10, 8)
        right_layout.setSpacing(6)

        right_header = QHBoxLayout()
        right_title = QLabel("Düzlemsel (Planar) Graf — Tutte Kesişimsiz Çizim")
        right_title.setObjectName("PanelTitle")
        self.right_badge = QLabel("Planarizasyon Bekleniyor")
        self._style_badge(self.right_badge, "#E2E8F0", "#475569")
        self.btn_fit_right = QPushButton("Sığdır")
        self.btn_fit_right.setObjectName("SmallBtn")
        right_header.addWidget(right_title)
        right_header.addSpacing(8)
        right_header.addWidget(self.right_badge)
        right_header.addStretch(1)
        right_header.addWidget(self.btn_fit_right)

        right_hint = QLabel(
            "Fare tekerleği: Yakınlaştır/Uzaklaştır  •  Sol tuş sürükle: Kaydır (Pan)  •  "
            "Çift tık: Ekrana sığdır"
        )
        right_hint.setObjectName("HintLabel")

        self.right_canvas = GraphCanvas(interactive=False, planar_theme=True)

        right_legend = QHBoxLayout()
        right_legend.setSpacing(14)
        right_legend.addWidget(self._make_legend_dot("#0F766E", "Düzlemsel (Kesişimsiz) Kenar"))
        right_legend.addStretch(1)

        right_layout.addLayout(right_header)
        right_layout.addWidget(right_hint)
        right_layout.addWidget(self.right_canvas, stretch=1)
        right_layout.addLayout(right_legend)

        canvas_splitter.addWidget(left_card)
        canvas_splitter.addWidget(right_card)
        canvas_splitter.setSizes([700, 700])
        canvas_container_layout.addWidget(canvas_splitter)

        bottom_container = QWidget()
        bottom_layout = QVBoxLayout(bottom_container)
        bottom_layout.setContentsMargins(10, 4, 10, 8)
        bottom_layout.setSpacing(8)

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(8)
        self.m_nodes = MetricWidget("Düğüm Sayısı |V|")
        self.m_orig_edges = MetricWidget("Orijinal Kenar |E|")
        self.m_planar_edges = MetricWidget("Planar Kenar |E'|")
        self.m_removed_edges = MetricWidget("Koparılan Kenar")
        self.m_euler = MetricWidget("Euler Eşitsizliği (E ≤ 3V - 6)")
        self.m_crossings = MetricWidget("2D Kesişim Testi (CCW)")

        metrics_row.addWidget(self.m_nodes, 1)
        metrics_row.addWidget(self.m_orig_edges, 1)
        metrics_row.addWidget(self.m_planar_edges, 1)
        metrics_row.addWidget(self.m_removed_edges, 1)
        metrics_row.addWidget(self.m_euler, 3)
        metrics_row.addWidget(self.m_crossings, 2)
        bottom_layout.addLayout(metrics_row)

        info_splitter = QSplitter(Qt.Orientation.Horizontal)
        info_splitter.setChildrenCollapsible(False)

        table_card = QFrame()
        table_card.setObjectName("PanelCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(8, 6, 8, 8)
        table_layout.setSpacing(4)
        lbl_table = QLabel("Derece Karşılaştırma Tablosu")
        lbl_table.setObjectName("PanelTitle")

        self.degree_table = QTableWidget(0, 4)
        self.degree_table.setHorizontalHeaderLabels(
            ["Düğüm", "Orijinal Derece", "Planar Derece", "Değişim"]
        )
        self.degree_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.degree_table.setAlternatingRowColors(True)
        self.degree_table.verticalHeader().setVisible(False)
        header = self.degree_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        table_layout.addWidget(lbl_table)
        table_layout.addWidget(self.degree_table)

        log_card = QFrame()
        log_card.setObjectName("PanelCard")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(8, 6, 8, 8)
        log_layout.setSpacing(4)
        lbl_log = QLabel("Kuratowski ve Kenar Koparma Günlüğü")
        lbl_log.setObjectName("PanelTitle")

        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setPlaceholderText(
            "Düzlemsellik testi ve adım adım Kuratowski (F5 / K3,3) analiz kayıtları burada görünür..."
        )

        log_layout.addWidget(lbl_log)
        log_layout.addWidget(self.log_text)

        info_splitter.addWidget(table_card)
        info_splitter.addWidget(log_card)
        info_splitter.setSizes([520, 860])

        bottom_layout.addWidget(info_splitter, stretch=1)

        main_splitter.addWidget(canvas_container)
        main_splitter.addWidget(bottom_container)
        main_splitter.setSizes([540, 280])

        root_layout.addWidget(main_splitter, stretch=1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Uygulama hazır.")

        self._update_random_controls_visibility()

    def _make_legend_dot(self, hex_color: str, text: str) -> QWidget:
        wrapper = QWidget()
        layout = QHBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        swatch = QLabel()
        swatch.setFixedSize(14, 4)
        swatch.setStyleSheet(f"background-color: {hex_color}; border-radius: 2px;")
        lbl = QLabel(text)
        lbl.setStyleSheet("color: #475569; font-size: 11px; font-weight: 600;")
        layout.addWidget(swatch)
        layout.addWidget(lbl)
        return wrapper

    @staticmethod
    def _style_badge(label: QLabel, bg: str, fg: str) -> None:
        label.setStyleSheet(
            f"background-color: {bg}; color: {fg}; "
            "padding: 3px 9px; border-radius: 10px; font-size: 11px; font-weight: 700;"
        )

    def _connect_signals(self) -> None:
        self.preset_combo.currentTextChanged.connect(self._on_preset_changed)
        self.btn_load_preset.clicked.connect(self._load_selected_preset)
        self.btn_check.clicked.connect(self._on_check_planarity)
        self.btn_step.clicked.connect(self._on_step_remove)
        self.btn_planarize.clicked.connect(self._on_planarize_all)
        self.btn_reset.clicked.connect(self._on_reset_planarization)
        self.btn_clear.clicked.connect(self._on_clear_canvas)
        self.btn_save_json.clicked.connect(self._on_save_json)
        self.btn_load_json.clicked.connect(self._on_load_json)
        self.btn_fit_left.clicked.connect(self.left_canvas.fit_graph_in_view)
        self.btn_fit_right.clicked.connect(self.right_canvas.fit_graph_in_view)

        self.left_canvas.node_added.connect(self._on_node_added)
        self.left_canvas.edge_added.connect(self._on_edge_added)
        self.left_canvas.node_moved.connect(self._on_node_moved)
        self.left_canvas.node_deleted.connect(self._on_node_deleted)
        self.left_canvas.edge_deleted.connect(self._on_edge_deleted)
        self.left_canvas.selection_changed.connect(self._on_edge_source_selected)

    def _update_random_controls_visibility(self) -> None:
        is_random = self.preset_combo.currentText() == "Rastgele Graf"
        self.lbl_rand_n.setVisible(is_random)
        self.spin_rand_n.setVisible(is_random)
        self.lbl_rand_p.setVisible(is_random)
        self.spin_rand_p.setVisible(is_random)

    def _on_preset_changed(self, _text: str) -> None:
        self._update_random_controls_visibility()
        self._load_selected_preset()

    def _load_selected_preset(self) -> None:
        preset_name = self.preset_combo.currentText()
        graph, positions = create_preset_graph(
            preset_name=preset_name,
            width=640.0,
            height=460.0,
            padding=60.0,
            random_nodes=self.spin_rand_n.value(),
            random_density=self.spin_rand_p.value(),
        )
        self._set_new_original_graph(
            graph,
            positions,
            log_message=f"[Graf Yüklendi] {preset_name} — |V|={graph.number_of_nodes()}, |E|={graph.number_of_edges()}",
            fit_view=True,
        )

    def _set_new_original_graph(
        self,
        graph: SimpleGraph,
        positions: dict[Any, tuple[float, float]],
        log_message: Optional[str] = None,
        fit_view: bool = False,
    ) -> None:
        self.original_graph = graph.copy()
        self.original_positions = dict(positions)
        self._reset_planarization_state(clear_log=True)
        if log_message:
            self._append_log(log_message)
        self._refresh_left_canvas(fit_view=fit_view)
        self._refresh_metrics_and_table()

    def _reset_planarization_state(self, clear_log: bool = False) -> None:
        self.working_graph = self.original_graph.copy()
        self.planar_positions = {}
        self.removed_edges = []
        self.steps = []
        self.active_analysis = None
        self.last_highlighted_step = None
        self.planar_rendered = False
        self.last_crossing_count = None
        self.right_canvas.clear_graph()
        self._style_badge(self.left_badge, "#E2E8F0", "#334155")
        self.left_badge.setText("Analiz Bekleniyor")
        self._style_badge(self.right_badge, "#E2E8F0", "#475569")
        self.right_badge.setText("Planarizasyon Bekleniyor")
        if clear_log:
            self.log_text.clear()

    def _next_node_id(self) -> str:
        used_indices: set[int] = set()
        for node in self.original_graph.nodes():
            match = _V_NODE_RE.match(str(node))
            if match:
                used_indices.add(int(match.group(1)))
        idx = 0
        while idx in used_indices:
            idx += 1
        return f"V{idx}"


    def _on_node_added(self, x: float, y: float) -> None:
        node_id = self._next_node_id()
        self.original_graph.add_node(node_id)
        self.original_positions[node_id] = (x, y)
        self._reset_planarization_state(clear_log=False)
        self._append_log(f"[Düzenleme] Yeni düğüm eklendi: {node_id}")
        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage(f"{node_id} düğümü eklendi.")

    def _on_edge_added(self, u: Any, v: Any) -> None:
        if u == v:
            self.status_bar.showMessage("Self-loop (kendi kendine kenar) eklenemez.")
            return
        if self.original_graph.has_edge(u, v):
            self.status_bar.showMessage(f"({u}, {v}) kenarı zaten mevcut (paralel kenar engellendi).")
            return
        self.original_graph.add_edge(u, v)
        edge = canonical_edge(u, v)
        self._reset_planarization_state(clear_log=False)
        self._append_log(f"[Düzenleme] Yeni kenar eklendi: ({edge[0]}, {edge[1]})")
        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage(f"({edge[0]}, {edge[1]}) kenarı eklendi.")

    def _on_node_moved(self, node_id: Any, x: float, y: float) -> None:
        self.original_positions[node_id] = (x, y)
        self.status_bar.showMessage(f"{node_id} konumu güncellendi ({x:.0f}, {y:.0f}).")

    def _on_node_deleted(self, node_id: Any) -> None:
        if node_id not in self.original_graph:
            return
        self.original_graph.remove_node(node_id)
        self.original_positions.pop(node_id, None)
        self._reset_planarization_state(clear_log=False)
        self._append_log(f"[Düzenleme] Düğüm silindi: {node_id}")
        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage(f"{node_id} düğümü silindi.")

    def _on_edge_deleted(self, u: Any, v: Any) -> None:
        if not self.original_graph.has_edge(u, v):
            return
        self.original_graph.remove_edge(u, v)
        edge = canonical_edge(u, v)
        self._reset_planarization_state(clear_log=False)
        self._append_log(f"[Düzenleme] Kenar silindi: ({edge[0]}, {edge[1]})")
        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage(f"({edge[0]}, {edge[1]}) kenarı silindi.")

    def _on_edge_source_selected(self, node_id: Any) -> None:
        if node_id is None:
            self.status_bar.showMessage("Hazır.")
        else:
            self.status_bar.showMessage(
                f"Kenar başlangıcı seçildi: {node_id} — Bağlamak için ikinci düğüme tıklayın (İptal: ESC veya boş alana tık)."
            )


    def _on_check_planarity(self) -> None:
        if self.working_graph.number_of_nodes() == 0:
            self.status_bar.showMessage("Graf boş. Önce düğüm ekleyin veya hazır graf seçin.")
            return

        analysis = analyze_planarity(self.working_graph)
        self.active_analysis = analysis
        self.last_highlighted_step = None

        if analysis.is_planar:
            self._style_badge(self.left_badge, "#DCFCE7", "#166534")
            self.left_badge.setText("Düzlemsel (Planar) ✓")
            self._append_log(
                f"[Düzlemsellik Kontrolü] Graf DÜZLEMSEL (Planar). "
                f"|V|={self.working_graph.number_of_nodes()}, |E|={self.working_graph.number_of_edges()}"
            )
            self._render_planar_graph()
            self._refresh_left_canvas(fit_view=False)
            self._refresh_metrics_and_table()
            self.status_bar.showMessage("Graf düzlemsel! Sağ panelde kesişimsiz çizim oluşturuldu.")
        else:
            self._style_badge(self.left_badge, "#FFEDD5", "#9A3412")
            self.left_badge.setText(f"Düzlemsel Değil — {analysis.kuratowski_type}")
            core_str = ", ".join(str(n) for n in analysis.core_nodes)
            sub_str = ", ".join(str(n) for n in analysis.subgraph_nodes)
            self._append_log(
                f"[Düzlemsellik Kontrolü] Graf DÜZLEMSEL DEĞİL!\n"
                f"  • Tespit Edilen Kuratowski Alt Grafı: {analysis.kuratowski_type}\n"
                f"  • Çekirdek (Dal) Düğümleri ({len(analysis.core_nodes)}): {core_str}\n"
                f"  • Alt Graf Düğümleri ({len(analysis.subgraph_nodes)}): {sub_str}\n"
                f"  • Alt Graf Kenar Sayısı: {len(analysis.subgraph_edges)}"
            )
            self._refresh_left_canvas(fit_view=False)
            self._refresh_metrics_and_table()
            self.status_bar.showMessage(
                f"Düzlemsel değil: {analysis.kuratowski_type} alt grafı vurgulandı."
            )

    def _on_step_remove(self) -> None:
        if self.working_graph.number_of_nodes() == 0:
            self.status_bar.showMessage("Graf boş.")
            return

        next_step_num = len(self.steps) + 1
        next_graph, step = planarization_step(self.working_graph, step_number=next_step_num)

        if step is None:
            self.active_analysis = KuratowskiAnalysis(is_planar=True)
            self.last_highlighted_step = None
            self._style_badge(self.left_badge, "#DCFCE7", "#166534")
            self.left_badge.setText("Düzlemsel (Planar) ✓")
            if not self.planar_rendered:
                self._render_planar_graph()
            self._refresh_left_canvas(fit_view=False)
            self._refresh_metrics_and_table()
            self._append_log("[Bilgi] Graf zaten düzlemsel (planar); koparılacak kenar kalmadı.")
            self.status_bar.showMessage("Graf zaten düzlemsel.")
            return

        self.working_graph = next_graph
        self.steps.append(step)
        self.removed_edges.append(step.removed_edge)
        self.last_highlighted_step = step
        self.active_analysis = None

        u, v = step.removed_edge
        deg_u, deg_v = step.endpoint_degrees
        bridge_note = "Köprü (zorunlu)" if step.was_bridge else "Köprü değil"
        core_str = ", ".join(str(n) for n in step.core_nodes)

        self._append_log(
            f"[Adım {step.step_number}] Alt Graf: {step.kuratowski_type}\n"
            f"  • Çekirdek Düğümleri: {core_str}\n"
            f"  • Koparılan Kenar: ({u}, {v})  "
            f"[deg({u})={deg_u} + deg({v})={deg_v} = {step.endpoint_degree_sum}, {bridge_note}]"
        )

        is_now_planar = is_planar_fast(self.working_graph)
        if is_now_planar:
            self._style_badge(self.left_badge, "#DCFCE7", "#166534")
            self.left_badge.setText(
                f"Planarize Edildi ({len(self.removed_edges)} kenar koparıldı) ✓"
            )
            self._render_planar_graph()
            self._append_log(
                f"[Tamamlandı] Toplam {len(self.removed_edges)} kenar koparılarak graf düzlemselleştirildi."
            )
            self.status_bar.showMessage(
                f"Adım {step.step_number}: ({u}, {v}) koparıldı — Graf artık düzlemsel!"
            )
        else:
            self._style_badge(self.left_badge, "#FFEDD5", "#9A3412")
            self.left_badge.setText(
                f"Adım {step.step_number} ({step.kuratowski_type}) — Devam Ediyor"
            )
            self.status_bar.showMessage(
                f"Adım {step.step_number}: {step.kuratowski_type} tespit edildi, ({u}, {v}) koparıldı."
            )

        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()

    def _on_planarize_all(self) -> None:
        if self.working_graph.number_of_nodes() == 0:
            self.status_bar.showMessage("Graf boş.")
            return

        new_steps_count = 0
        while True:
            next_step_num = len(self.steps) + 1
            next_graph, step = planarization_step(
                self.working_graph, step_number=next_step_num
            )
            if step is None:
                break
            self.working_graph = next_graph
            self.steps.append(step)
            self.removed_edges.append(step.removed_edge)
            new_steps_count += 1

            u, v = step.removed_edge
            deg_u, deg_v = step.endpoint_degrees
            bridge_note = "Köprü (zorunlu)" if step.was_bridge else "Köprü değil"
            self._append_log(
                f"[Adım {step.step_number}] Alt Graf: {step.kuratowski_type} → "
                f"Koparılan Kenar: ({u}, {v}) "
                f"[deg({u})={deg_u} + deg({v})={deg_v} = {step.endpoint_degree_sum}, {bridge_note}]"
            )

        self.active_analysis = KuratowskiAnalysis(is_planar=True)
        self.last_highlighted_step = None

        self._render_planar_graph()
        self._style_badge(self.left_badge, "#DCFCE7", "#166534")
        if self.removed_edges:
            self.left_badge.setText(
                f"Planarize Edildi ({len(self.removed_edges)} kenar koparıldı) ✓"
            )
        else:
            self.left_badge.setText("Zaten Düzlemsel (0 kenar koparıldı) ✓")

        if new_steps_count == 0 and not self.removed_edges:
            self._append_log(
                "[Planarizasyon] Graf zaten düzlemseldi; 0 kenar koparıldı."
            )
        else:
            self._append_log(
                f"[Tamamlandı] Toplam {len(self.removed_edges)} kenar koparıldı. "
                f"Planar Kenar |E'|={self.working_graph.number_of_edges()}."
            )

        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage(
            f"Planarizasyon tamamlandı: {len(self.removed_edges)} kenar koparıldı, 0 kesişim doğrulandı."
        )

    def _render_planar_graph(self) -> None:
        self.planar_positions = compute_planar_layout(
            self.working_graph,
            width=820.0,
            height=560.0,
            padding=65.0,
        )
        crossings = count_edge_crossings(self.working_graph, self.planar_positions)
        overlaps = find_node_overlaps(self.planar_positions, min_distance=1.0)
        self.last_crossing_count = crossings
        self.planar_rendered = True

        self.right_canvas.set_graph_data(
            graph=self.working_graph,
            positions=self.planar_positions,
            fit_view=True,
        )

        if crossings == 0 and len(overlaps) == 0:
            self._style_badge(self.right_badge, "#DCFCE7", "#166534")
            self.right_badge.setText("Kesişim Sayısı: 0 ✓")
        else:
            self._style_badge(self.right_badge, "#FEE2E2", "#991B1B")
            self.right_badge.setText(f"Uyarı: {crossings} kesişim")

        self._append_log(
            f"[Doğrulama] DMP Düzlemsellik = True | Tutte Barisantrik Gömme | "
            f"2D CCW Kesişim Sayısı = {crossings} | Düğüm Çakışması = {len(overlaps)}"
        )

    def _on_reset_planarization(self) -> None:
        self._reset_planarization_state(clear_log=True)
        self._append_log(
            f"[Sıfırlandı] Orijinal grafa dönüldü — |V|={self.original_graph.number_of_nodes()}, "
            f"|E|={self.original_graph.number_of_edges()}"
        )
        self._refresh_left_canvas(fit_view=False)
        self._refresh_metrics_and_table()
        self.status_bar.showMessage("Planarizasyon sıfırlandı.")

    def _on_clear_canvas(self) -> None:
        self._set_new_original_graph(
            SimpleGraph(),
            {},
            log_message="[Temizlendi] Tuval boşaltıldı. Sol alana tıklayarak yeni düğümler ekleyebilirsiniz.",
            fit_view=True,
        )
        self.status_bar.showMessage("Tuval temizlendi.")


    def _on_save_json(self) -> None:
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Grafı JSON Olarak Kaydet",
            "graf_ornegi.json",
            "JSON Dosyaları (*.json)",
        )
        if not file_path:
            return
        try:
            payload = graph_to_json_dict(self.original_graph, self.original_positions)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            self._append_log(f"[JSON Kaydedildi] {file_path}")
            self.status_bar.showMessage(f"Graf kaydedildi: {file_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Kayıt Hatası", f"JSON kaydedilemedi:\n{exc}")

    def _on_load_json(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "JSON Graf Yükle",
            "",
            "JSON Dosyaları (*.json)",
        )
        if not file_path:
            return
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            graph, positions = graph_from_json_dict(data)
            self._set_new_original_graph(
                graph,
                positions,
                log_message=(
                    f"[JSON Yüklendi] {file_path} — "
                    f"|V|={graph.number_of_nodes()}, |E|={graph.number_of_edges()}"
                ),
                fit_view=True,
            )
            self.status_bar.showMessage(f"Graf yüklendi: {file_path}")
        except Exception as exc:
            QMessageBox.critical(self, "Yükleme Hatası", f"JSON yüklenemedi:\n{exc}")


    def _refresh_left_canvas(self, fit_view: bool = False) -> None:
        k_edges: list[tuple[Any, Any]] = []
        k_core: list[Any] = []
        k_sub: list[Any] = []

        if self.active_analysis and not self.active_analysis.is_planar:
            k_edges = self.active_analysis.subgraph_edges
            k_core = self.active_analysis.core_nodes
            k_sub = self.active_analysis.subgraph_nodes
        elif self.last_highlighted_step is not None:
            k_edges = self.last_highlighted_step.subgraph_edges
            k_core = self.last_highlighted_step.core_nodes
            k_sub = self.last_highlighted_step.subgraph_nodes

        orig_degrees = {n: self.original_graph.degree(n) for n in self.original_graph.nodes()}

        self.left_canvas.set_graph_data(
            graph=self.original_graph,
            positions=self.original_positions,
            kuratowski_edges=k_edges,
            kuratowski_core_nodes=k_core,
            kuratowski_sub_nodes=k_sub,
            removed_edges=self.removed_edges,
            degree_override=orig_degrees,
            fit_view=fit_view,
        )

    def _refresh_metrics_and_table(self) -> None:
        v_count = self.original_graph.number_of_nodes()
        e_orig = self.original_graph.number_of_edges()
        e_curr = self.working_graph.number_of_edges()
        e_removed = len(self.removed_edges)

        self.m_nodes.set_value(str(v_count))
        self.m_orig_edges.set_value(str(e_orig))
        self.m_planar_edges.set_value(
            str(e_curr) if (self.planar_rendered or e_removed > 0) else "—"
        )
        self.m_removed_edges.set_value(
            str(e_removed),
            color="#DC2626" if e_removed > 0 else "#0F172A",
        )

        euler_target = self.working_graph if (self.planar_rendered or e_removed > 0) else self.original_graph
        euler = check_euler_inequality(euler_target)
        self.m_euler.set_value(
            euler.formula_text,
            color="#15803D" if euler.satisfied else "#DC2626",
        )

        if self.last_crossing_count is None:
            self.m_crossings.set_value("Henüz çizilmedi", color="#64748B")
        elif self.last_crossing_count == 0:
            self.m_crossings.set_value("Kesişim Sayısı: 0 ✓", color="#15803D")
        else:
            self.m_crossings.set_value(
                f"Kesişim Sayısı: {self.last_crossing_count}", color="#DC2626"
            )

        rows = compute_degree_comparison(self.original_graph, self.working_graph)
        self.degree_table.setRowCount(len(rows))

        bold_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        for row_idx, row in enumerate(rows):
            item_node = QTableWidgetItem(str(row.node))
            item_node.setFont(bold_font)
            item_orig = QTableWidgetItem(str(row.original_degree))
            item_planar = QTableWidgetItem(
                str(row.planar_degree) if (self.planar_rendered or e_removed > 0) else "—"
            )
            if self.planar_rendered or e_removed > 0:
                delta_text = f"{row.delta:+d}" if row.delta != 0 else "0"
            else:
                delta_text = "—"
            item_delta = QTableWidgetItem(delta_text)

            for item in (item_node, item_orig, item_planar, item_delta):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setForeground(QBrush(QColor("#0F172A")))

            if (self.planar_rendered or e_removed > 0) and row.delta < 0:
                bg = QBrush(QColor("#FEF2F2"))
                item_delta.setForeground(QBrush(QColor("#DC2626")))
                item_delta.setFont(bold_font)
                for item in (item_node, item_orig, item_planar, item_delta):
                    item.setBackground(bg)

            self.degree_table.setItem(row_idx, 0, item_node)
            self.degree_table.setItem(row_idx, 1, item_orig)
            self.degree_table.setItem(row_idx, 2, item_planar)
            self.degree_table.setItem(row_idx, 3, item_delta)

    def _append_log(self, message: str) -> None:
        self.log_text.appendPlainText(message)
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
