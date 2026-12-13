from __future__ import annotations

import math
from typing import Any, Optional

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QWheelEvent,
)
from PyQt6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsLineItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
)

from core.graph import SimpleGraph, canonical_edge, node_sort_key


COLOR_BG = QColor("#F8FAFC")
COLOR_GRID = QColor("#E2E8F0")

COLOR_EDGE_NORMAL = QColor("#475569")
COLOR_EDGE_PLANAR = QColor("#0F766E")
COLOR_EDGE_KURATOWSKI = QColor("#EA580C")
COLOR_EDGE_REMOVED = QColor("#DC2626")

COLOR_NODE_FILL = QColor("#1D4ED8")
COLOR_NODE_BORDER = QColor("#1E3A8A")
COLOR_NODE_PLANAR_FILL = QColor("#0F766E")
COLOR_NODE_PLANAR_BORDER = QColor("#115E59")
COLOR_NODE_SELECTED_FILL = QColor("#0284C7")
COLOR_NODE_SELECTED_BORDER = QColor("#F59E0B")
COLOR_NODE_KURATOWSKI_FILL = QColor("#EA580C")
COLOR_NODE_KURATOWSKI_BORDER = QColor("#9A3412")
COLOR_NODE_KURATOWSKI_SUB_FILL = QColor("#F97316")
COLOR_NODE_TEXT = QColor("#FFFFFF")


class EdgeItem(QGraphicsLineItem):
    def __init__(
        self,
        edge: tuple[Any, Any],
        p1: QPointF,
        p2: QPointF,
        style_kind: str = "normal",
    ) -> None:
        super().__init__(QLineF(p1, p2))
        self.edge = edge
        self.style_kind = style_kind
        self.setAcceptedMouseButtons(Qt.MouseButton.RightButton)
        self._apply_style()

    def _apply_style(self) -> None:
        if self.style_kind == "kuratowski":
            pen = QPen(COLOR_EDGE_KURATOWSKI, 4.2, Qt.PenStyle.SolidLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            self.setZValue(3.0)
        elif self.style_kind == "removed":
            pen = QPen(COLOR_EDGE_REMOVED, 2.8, Qt.PenStyle.DashLine)
            pen.setDashPattern([7.0, 5.0])
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            self.setZValue(2.5)
        elif self.style_kind == "planar":
            pen = QPen(COLOR_EDGE_PLANAR, 2.5, Qt.PenStyle.SolidLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            self.setZValue(1.0)
        else:
            pen = QPen(COLOR_EDGE_NORMAL, 2.3, Qt.PenStyle.SolidLine)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            self.setZValue(1.0)
        self.setPen(pen)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        line = self.line()
        path.moveTo(line.p1())
        path.lineTo(line.p2())
        stroker = QPainterPathStroker()
        stroker.setWidth(14.0)
        return stroker.createStroke(path)


class NodeItem(QGraphicsEllipseItem):
    RADIUS = 21.0

    def __init__(
        self,
        node_id: Any,
        degree: int,
        x: float,
        y: float,
        interactive: bool = True,
        planar_theme: bool = False,
        selected_for_edge: bool = False,
        kuratowski_role: Optional[str] = None,
    ) -> None:
        r = self.RADIUS
        super().__init__(-r, -r, 2.0 * r, 2.0 * r)
        self.node_id = node_id
        self.degree = degree
        self.interactive = interactive
        self.planar_theme = planar_theme
        self.selected_for_edge = selected_for_edge
        self.kuratowski_role = kuratowski_role

        self.setPos(x, y)
        self.setZValue(10.0)
        self.setCacheMode(QGraphicsItem.CacheMode.DeviceCoordinateCache)
        self.setToolTip(f"{node_id} (d={degree})")

        self._id_label = QGraphicsSimpleTextItem(str(node_id), self)
        self._deg_label = QGraphicsSimpleTextItem(f"(d={degree})", self)

        id_font = QFont("Segoe UI", 9, QFont.Weight.Bold)
        deg_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        self._id_label.setFont(id_font)
        self._deg_label.setFont(deg_font)
        self._id_label.setBrush(QBrush(COLOR_NODE_TEXT))
        self._deg_label.setBrush(QBrush(COLOR_NODE_TEXT))

        self._center_labels()
        self._apply_style()

    def _center_labels(self) -> None:
        id_rect = self._id_label.boundingRect()
        deg_rect = self._deg_label.boundingRect()
        self._id_label.setPos(-id_rect.width() / 2.0, -id_rect.height() + 1.5)
        self._deg_label.setPos(-deg_rect.width() / 2.0, 0.5)

    def _apply_style(self) -> None:
        if self.selected_for_edge:
            fill = COLOR_NODE_SELECTED_FILL
            border = COLOR_NODE_SELECTED_BORDER
            border_w = 3.5
        elif self.kuratowski_role == "core":
            fill = COLOR_NODE_KURATOWSKI_FILL
            border = COLOR_NODE_KURATOWSKI_BORDER
            border_w = 3.0
        elif self.kuratowski_role == "sub":
            fill = COLOR_NODE_KURATOWSKI_SUB_FILL
            border = COLOR_NODE_KURATOWSKI_BORDER
            border_w = 2.4
        elif self.planar_theme:
            fill = COLOR_NODE_PLANAR_FILL
            border = COLOR_NODE_PLANAR_BORDER
            border_w = 2.2
        else:
            fill = COLOR_NODE_FILL
            border = COLOR_NODE_BORDER
            border_w = 2.2

        self.setBrush(QBrush(fill))
        self.setPen(QPen(border, border_w))


class GraphCanvas(QGraphicsView):
    node_added = pyqtSignal(float, float)
    edge_added = pyqtSignal(object, object)
    node_moved = pyqtSignal(object, float, float)
    node_deleted = pyqtSignal(object)
    edge_deleted = pyqtSignal(object, object)
    selection_changed = pyqtSignal(object)

    def __init__(
        self,
        interactive: bool = True,
        planar_theme: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.interactive = interactive
        self.planar_theme = planar_theme

        self._scene = QGraphicsScene(self)
        self._scene.setSceneRect(-1200, -1200, 3200, 3200)
        self.setScene(self._scene)

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing
            | QPainter.RenderHint.TextAntialiasing
            | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)

        self._graph: SimpleGraph = SimpleGraph()
        self._positions: dict[Any, tuple[float, float]] = {}
        self._kuratowski_edges: set[tuple[Any, Any]] = set()
        self._kuratowski_core_nodes: set[Any] = set()
        self._kuratowski_sub_nodes: set[Any] = set()
        self._removed_edges: set[tuple[Any, Any]] = set()
        self._degree_override: Optional[dict[Any, int]] = None

        self._node_items: dict[Any, NodeItem] = {}
        self._edge_items: dict[tuple[Any, Any], EdgeItem] = {}

        self._selected_source_node: Optional[Any] = None
        self._dragging_node: Optional[Any] = None
        self._press_view_pos: Optional[QPointF] = None
        self._press_scene_pos: Optional[QPointF] = None
        self._drag_started: bool = False
        self._panning: bool = False
        self._pan_last_pos: Optional[QPointF] = None
        self._zoom_factor: float = 1.0

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        painter.fillRect(rect, COLOR_BG)
        grid_step = 32.0
        left = math.floor(rect.left() / grid_step) * grid_step
        top = math.floor(rect.top() / grid_step) * grid_step

        pen = QPen(COLOR_GRID, 0.8)
        painter.setPen(pen)

        x = left
        while x <= rect.right():
            painter.drawLine(QLineF(x, rect.top(), x, rect.bottom()))
            x += grid_step

        y = top
        while y <= rect.bottom():
            painter.drawLine(QLineF(rect.left(), y, rect.right(), y))
            y += grid_step

    def clear_edge_selection(self) -> None:
        if self._selected_source_node is not None:
            self._selected_source_node = None
            self.selection_changed.emit(None)
            self._rebuild_scene()

    def set_graph_data(
        self,
        graph: SimpleGraph,
        positions: dict[Any, tuple[float, float]],
        kuratowski_edges: Optional[list[tuple[Any, Any]]] = None,
        kuratowski_core_nodes: Optional[list[Any]] = None,
        kuratowski_sub_nodes: Optional[list[Any]] = None,
        removed_edges: Optional[list[tuple[Any, Any]]] = None,
        degree_override: Optional[dict[Any, int]] = None,
        fit_view: bool = False,
    ) -> None:
        self._graph = graph.copy()
        self._positions = {k: (float(v[0]), float(v[1])) for k, v in positions.items()}
        self._kuratowski_edges = {
            canonical_edge(u, v) for u, v in (kuratowski_edges or [])
        }
        self._kuratowski_core_nodes = set(kuratowski_core_nodes or [])
        self._kuratowski_sub_nodes = set(kuratowski_sub_nodes or [])
        self._removed_edges = {
            canonical_edge(u, v) for u, v in (removed_edges or [])
        }
        self._degree_override = dict(degree_override) if degree_override is not None else None

        if self._selected_source_node not in self._graph:
            self._selected_source_node = None
            self.selection_changed.emit(None)

        self._rebuild_scene()
        if fit_view:
            self.fit_graph_in_view()

    def clear_graph(self) -> None:
        self._graph = SimpleGraph()
        self._positions = {}
        self._kuratowski_edges = set()
        self._kuratowski_core_nodes = set()
        self._kuratowski_sub_nodes = set()
        self._removed_edges = set()
        self._degree_override = None
        self._selected_source_node = None
        self._rebuild_scene()

    def fit_graph_in_view(self, margin: float = 55.0) -> None:
        if not self._positions:
            self.resetTransform()
            self._zoom_factor = 1.0
            self.centerOn(320.0, 240.0)
            return

        xs = [p[0] for p in self._positions.values()]
        ys = [p[1] for p in self._positions.values()]
        min_x = min(xs) - NodeItem.RADIUS - margin
        max_x = max(xs) + NodeItem.RADIUS + margin
        min_y = min(ys) - NodeItem.RADIUS - margin
        max_y = max(ys) + NodeItem.RADIUS + margin

        bounds = QRectF(min_x, min_y, max(160.0, max_x - min_x), max(160.0, max_y - min_y))
        self.resetTransform()
        self.fitInView(bounds, Qt.AspectRatioMode.KeepAspectRatio)
        current_scale = self.transform().m11()
        if current_scale > 1.6:
            factor = 1.6 / current_scale
            self.scale(factor, factor)
        self._zoom_factor = self.transform().m11()

    def _rebuild_scene(self) -> None:
        self._scene.clear()
        self._node_items.clear()
        self._edge_items.clear()

        all_edges: set[tuple[Any, Any]] = {
            canonical_edge(u, v) for u, v in self._graph.edges() if u != v
        }
        all_edges.update(self._removed_edges)

        for edge in sorted(
            all_edges, key=lambda e: (node_sort_key(e[0]), node_sort_key(e[1]))
        ):
            u, v = edge
            if u not in self._positions or v not in self._positions:
                continue
            p1 = QPointF(*self._positions[u])
            p2 = QPointF(*self._positions[v])

            if edge in self._removed_edges:
                style = "removed"
            elif edge in self._kuratowski_edges:
                style = "kuratowski"
            elif self.planar_theme:
                style = "planar"
            else:
                style = "normal"

            item = EdgeItem(edge, p1, p2, style_kind=style)
            self._scene.addItem(item)
            self._edge_items[edge] = item

        for node in sorted(self._graph.nodes(), key=node_sort_key):
            if node not in self._positions:
                continue
            x, y = self._positions[node]
            if self._degree_override is not None and node in self._degree_override:
                deg = self._degree_override[node]
            else:
                deg = self._graph.degree(node)

            k_role: Optional[str] = None
            if node in self._kuratowski_core_nodes:
                k_role = "core"
            elif node in self._kuratowski_sub_nodes:
                k_role = "sub"

            node_item = NodeItem(
                node_id=node,
                degree=deg,
                x=x,
                y=y,
                interactive=self.interactive,
                planar_theme=self.planar_theme,
                selected_for_edge=(node == self._selected_source_node),
                kuratowski_role=k_role,
            )
            self._scene.addItem(node_item)
            self._node_items[node] = node_item

    def _update_node_edges_live(self, node_id: Any, new_pos: QPointF) -> None:
        self._positions[node_id] = (new_pos.x(), new_pos.y())
        for (u, v), edge_item in self._edge_items.items():
            if u == node_id or v == node_id:
                p1 = QPointF(*self._positions[u])
                p2 = QPointF(*self._positions[v])
                edge_item.setLine(QLineF(p1, p2))

    def _find_top_node_at(self, view_pos: QPointF) -> Optional[NodeItem]:
        for item in self.items(view_pos.toPoint()):
            if isinstance(item, NodeItem):
                return item
            if item.parentItem() is not None and isinstance(item.parentItem(), NodeItem):
                return item.parentItem()
        return None

    def _find_top_edge_at(self, view_pos: QPointF) -> Optional[EdgeItem]:
        for item in self.items(view_pos.toPoint()):
            if isinstance(item, EdgeItem):
                return item
        return None

    def wheelEvent(self, event: QWheelEvent) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.15 if delta > 0 else 1.0 / 1.15
        next_zoom = self._zoom_factor * factor
        if 0.2 <= next_zoom <= 4.5:
            self.scale(factor, factor)
            self._zoom_factor = next_zoom

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Escape and self._selected_source_node is not None:
            self.clear_edge_selection()
            event.accept()
            return
        super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:
        view_pos = event.position()
        scene_pos = self.mapToScene(view_pos.toPoint())

        if event.button() == Qt.MouseButton.MiddleButton:
            self._panning = True
            self._pan_last_pos = view_pos
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        if event.button() == Qt.MouseButton.RightButton:
            if not self.interactive:
                return
            node_item = self._find_top_node_at(view_pos)
            if node_item is not None:
                self._selected_source_node = None
                self.selection_changed.emit(None)
                self.node_deleted.emit(node_item.node_id)
                event.accept()
                return

            edge_item = self._find_top_edge_at(view_pos)
            if edge_item is not None:
                u, v = edge_item.edge
                self.edge_deleted.emit(u, v)
                event.accept()
                return

            if self._selected_source_node is not None:
                self.clear_edge_selection()
                event.accept()
                return
            return

        if event.button() == Qt.MouseButton.LeftButton:
            if not self.interactive:
                self._panning = True
                self._pan_last_pos = view_pos
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return

            node_item = self._find_top_node_at(view_pos)
            self._press_view_pos = view_pos
            self._press_scene_pos = scene_pos
            self._drag_started = False

            if node_item is not None:
                self._dragging_node = node_item.node_id
            else:
                self._dragging_node = None
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        view_pos = event.position()

        if self._panning and self._pan_last_pos is not None:
            delta = view_pos - self._pan_last_pos
            self._pan_last_pos = view_pos
            h_bar = self.horizontalScrollBar()
            v_bar = self.verticalScrollBar()
            h_bar.setValue(int(h_bar.value() - delta.x()))
            v_bar.setValue(int(v_bar.value() - delta.y()))
            event.accept()
            return

        if (
            self.interactive
            and self._press_view_pos is not None
            and (event.buttons() & Qt.MouseButton.LeftButton)
        ):
            dist = math.hypot(
                view_pos.x() - self._press_view_pos.x(),
                view_pos.y() - self._press_view_pos.y(),
            )
            if self._dragging_node is not None:
                if dist >= 5.0:
                    self._drag_started = True
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                if self._drag_started:
                    scene_pos = self.mapToScene(view_pos.toPoint())
                    node_item = self._node_items.get(self._dragging_node)
                    if node_item is not None:
                        node_item.setPos(scene_pos)
                        self._update_node_edges_live(self._dragging_node, scene_pos)
                event.accept()
                return
            else:
                if dist >= 6.0:
                    self._panning = True
                    self._pan_last_pos = view_pos
                    self._drag_started = True
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
                    event.accept()
                    return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._panning and event.button() in (
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.MiddleButton,
        ):
            self._panning = False
            self._pan_last_pos = None
            self._press_view_pos = None
            self._drag_started = False
            self.unsetCursor()
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and self.interactive:
            view_pos = event.position()
            scene_pos = self.mapToScene(view_pos.toPoint())

            if self._dragging_node is not None:
                node_id = self._dragging_node
                was_drag = self._drag_started
                self._dragging_node = None
                self._press_view_pos = None
                self._drag_started = False
                self.unsetCursor()

                if was_drag:
                    pos = self._positions.get(node_id, (scene_pos.x(), scene_pos.y()))
                    self.node_moved.emit(node_id, pos[0], pos[1])
                else:
                    if self._selected_source_node is None:
                        self._selected_source_node = node_id
                        self.selection_changed.emit(node_id)
                        self._rebuild_scene()
                    elif self._selected_source_node == node_id:
                        self._selected_source_node = None
                        self.selection_changed.emit(None)
                        self._rebuild_scene()
                    else:
                        src = self._selected_source_node
                        self._selected_source_node = None
                        self.selection_changed.emit(None)
                        self.edge_added.emit(src, node_id)
                event.accept()
                return

            was_drag = self._drag_started
            self._press_view_pos = None
            self._drag_started = False
            if not was_drag:
                if self._selected_source_node is not None:
                    self.clear_edge_selection()
                else:
                    self.node_added.emit(scene_pos.x(), scene_pos.y())
            event.accept()
            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if not self.interactive and event.button() == Qt.MouseButton.LeftButton:
            self.fit_graph_in_view()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)
