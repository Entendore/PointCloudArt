#!/usr/bin/env python3
"""
Point Cloud Studio - PySide6 GUI
==================================
A graphical interface for generating point cloud animations.
"""

import sys
import time
import json
import logging
from pathlib import Path
from typing import Optional
from dataclasses import asdict

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QGroupBox, QLabel, QComboBox, QSpinBox, QDoubleSpinBox,
    QPushButton, QSlider, QLineEdit, QTextEdit, QProgressBar,
    QCheckBox, QColorDialog, QFileDialog, QMessageBox, QSplitter,
    QFrame, QGridLayout, QScrollArea, QSizePolicy
)
from PySide6.QtCore import (
    Qt, QThread, Signal, QTimer, QSize, QElapsedTimer
)
from PySide6.QtGui import (
    QColor, QIcon, QFont, QPixmap, QPainter, QPalette
)

from constants import (
    DEFAULT_CONFIG, VARIANTS_2D, VARIANTS_3D, 
    COLORMAP_CATEGORIES, ALL_COLORMAPS
)
from models import AnimationParams
from studio import PointCloudStudio
from generator import PointCloudGenerator


# =============================================================================
# Worker Thread for Background Generation
# =============================================================================

class GenerationWorker(QThread):
    """Worker thread for animation generation to keep GUI responsive."""
    
    progress = Signal(int, int, str)  # current, total, message
    finished = Signal(object)         # metadata or list of metadata
    error = Signal(str)               # error message
    log = Signal(str, str)            # level, message
    
    def __init__(self, studio: PointCloudStudio, mode: str, **kwargs):
        super().__init__()
        self.studio = studio
        self.mode = mode
        self.kwargs = kwargs
        self._is_cancelled = False
        
        # Redirect logger to signal
        self._original_logger = studio.logger
        studio.logger = self._create_proxy_logger()
    
    def _create_proxy_logger(self):
        """Create a logger that emits signals."""
        proxy = logging.getLogger('PointCloudGUI')
        proxy.setLevel(logging.INFO)
        
        class SignalHandler(logging.Handler):
            def __init__(self, log_signal):
                super().__init__()
                self.log_signal = log_signal
            
            def emit(self, record):
                self.log_signal.emit(record.levelname, self.format(record))
        
        handler = SignalHandler(self.log)
        handler.setFormatter(logging.Formatter('%(message)s'))
        proxy.handlers.clear()
        proxy.addHandler(handler)
        return proxy
    
    def cancel(self):
        """Cancel the generation."""
        self._is_cancelled = True
    
    def run(self):
        try:
            if self.mode == 'single':
                self._run_single()
            elif self.mode == 'collection':
                self._run_collection()
            elif self.mode == 'preview':
                self._run_preview()
        except Exception as e:
            self.error.emit(str(e))
    
    def _run_single(self):
        meta = self.studio.generate_single(**self.kwargs)
        self.progress.emit(1, 1, "Complete!")
        self.finished.emit(meta)
    
    def _run_collection(self):
        dimensions = self.kwargs.get('dimensions', ['2d'])
        variants = self.kwargs.get('variants', None)
        num_per = self.kwargs.get('num_per_variant', 1)
        fmt = self.kwargs.get('fmt', 'gif')
        
        # Calculate total
        total = 0
        for dim in dimensions:
            var_list = variants or (VARIANTS_2D if dim == '2d' else VARIANTS_3D)
            total += len(var_list) * num_per
        
        count = 0
        for dim in dimensions:
            var_list = variants or (VARIANTS_2D if dim == '2d' else VARIANTS_3D)
            for var in var_list:
                for i in range(num_per):
                    if self._is_cancelled:
                        self.finished.emit(self.studio.metadata)
                        return
                    
                    count += 1
                    ext = 'gif' if fmt == 'gif' else 'mp4' if fmt == 'mp4' else ''
                    self.progress.emit(count, total, f"Generating {dim}/{var} ({i+1}/{num_per})")
                    self.studio.generate_single(var, dim, f"{dim}_{var}_{i+1}.{ext}", fmt=fmt)
        
        self.finished.emit(self.studio.metadata)
    
    def _run_preview(self):
        # Preview is handled differently - runs in main thread via signal
        self.finished.emit(None)


# =============================================================================
# Preview Widget
# =============================================================================

class PreviewWidget(QWidget):
    """Widget for displaying animation preview frames."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.pixmap = None
        self.setStyleSheet("background-color: #000000; border: 1px solid #333;")
    
    def set_frame(self, pixmap: QPixmap):
        """Update the displayed frame."""
        self.pixmap = pixmap
        self.update()
    
    def clear(self):
        """Clear the preview."""
        self.pixmap = None
        self.update()
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0))
        
        if self.pixmap:
            # Scale to fit while maintaining aspect ratio
            scaled = self.pixmap.scaled(
                self.size(), 
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
        else:
            painter.setPen(QColor(100, 100, 100))
            painter.setFont(QFont("Arial", 14))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Preview")


# =============================================================================
# Colormap Selector Widget
# =============================================================================

class ColormapSelector(QWidget):
    """Custom widget for selecting colormaps with visual preview."""
    
    colormap_changed = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        # Category combo
        self.category_combo = QComboBox()
        self.category_combo.addItems(['All'] + list(COLORMAP_CATEGORIES.keys()))
        self.category_combo.currentTextChanged.connect(self._on_category_changed)
        layout.addWidget(self.category_combo)
        
        # Colormap combo
        self.colormap_combo = QComboBox()
        self._populate_colormaps('All')
        self.colormap_combo.currentTextChanged.connect(self._on_colormap_changed)
        layout.addWidget(self.colormap_combo)
        
        # Preview bar
        self.preview_label = QLabel()
        self.preview_label.setFixedHeight(25)
        self._update_preview(self.colormap_combo.currentText())
        layout.addWidget(self.preview_label)
    
    def _populate_colormaps(self, category: str):
        self.colormap_combo.clear()
        if category == 'All':
            self.colormap_combo.addItems(ALL_COLORMAPS)
        else:
            self.colormap_combo.addItems(COLORMAP_CATEGORIES.get(category, []))
    
    def _on_category_changed(self, category: str):
        self._populate_colormaps(category)
        self._update_preview(self.colormap_combo.currentText())
    
    def _on_colormap_changed(self, colormap: str):
        self._update_preview(colormap)
        self.colormap_changed.emit(colormap)
    
    def _update_preview(self, colormap_name: str):
        """Create a gradient preview of the colormap."""
        try:
            import matplotlib.pyplot as plt
            import numpy as np
            
            cmap = plt.get_cmap(colormap_name)
            gradient = np.linspace(0, 1, 256).reshape(1, -1)
            colors = (cmap(gradient) * 255).astype(np.uint8)
            
            # Create QImage from numpy array
            h, w, _ = colors.shape
            qimg = QImage(colors.data, w, h, w * 4, QImage.Format.Format_RGBA8888)
            pixmap = QPixmap.fromImage(qimg).scaled(
                self.preview_label.width() or 200, 20,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.preview_label.setPixmap(pixmap)
        except:
            self.preview_label.setText(f"  {colormap_name}")
    
    def currentColormap(self) -> str:
        return self.colormap_combo.currentText()
    
    def setCurrentColormap(self, name: str):
        idx = self.colormap_combo.findText(name)
        if idx >= 0:
            self.colormap_combo.setCurrentIndex(idx)
    
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_preview(self.colormap_combo.currentText())


# =============================================================================
# Parameter Panel Widget
# =============================================================================

class ParameterPanel(QWidget):
    """Panel containing all animation parameters."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(10)
        
        # === Variant Group ===
        variant_group = QGroupBox("Variant Selection")
        variant_layout = QGridLayout()
        
        variant_layout.addWidget(QLabel("Dimension:"), 0, 0)
        self.dim_combo = QComboBox()
        self.dim_combo.addItems(['2d', '3d'])
        self.dim_combo.currentTextChanged.connect(self._on_dim_changed)
        variant_layout.addWidget(self.dim_combo, 0, 1)
        
        variant_layout.addWidget(QLabel("Variant:"), 1, 0)
        self.variant_combo = QComboBox()
        self._populate_variants('2d')
        variant_layout.addWidget(self.variant_combo, 1, 1)
        
        variant_group.setLayout(variant_layout)
        layout.addWidget(variant_group)
        
        # === Animation Group ===
        anim_group = QGroupBox("Animation")
        anim_layout = QGridLayout()
        
        anim_layout.addWidget(QLabel("Points:"), 0, 0)
        self.points_spin = QSpinBox()
        self.points_spin.setRange(100, 1000000)
        self.points_spin.setSingleStep(1000)
        self.points_spin.setValue(DEFAULT_CONFIG['num_points'])
        self.points_spin.setSuffix(" pts")
        anim_layout.addWidget(self.points_spin, 0, 1)
        
        anim_layout.addWidget(QLabel("Frames:"), 1, 0)
        self.frames_spin = QSpinBox()
        self.frames_spin.setRange(10, 10000)
        self.frames_spin.setValue(DEFAULT_CONFIG['frames'])
        anim_layout.addWidget(self.frames_spin, 1, 1)
        
        anim_layout.addWidget(QLabel("FPS:"), 2, 0)
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 120)
        self.fps_spin.setValue(DEFAULT_CONFIG['fps'])
        anim_layout.addWidget(self.fps_spin, 2, 1)
        
        anim_layout.addWidget(QLabel("Speed:"), 3, 0)
        self.speed_spin = QDoubleSpinBox()
        self.speed_spin.setRange(0.001, 1.0)
        self.speed_spin.setSingleStep(0.01)
        self.speed_spin.setDecimals(3)
        self.speed_spin.setValue(DEFAULT_CONFIG['base_speed'])
        anim_layout.addWidget(self.speed_spin, 3, 1)
        
        anim_group.setLayout(anim_layout)
        layout.addWidget(anim_group)
        
        # === Visual Group ===
        visual_group = QGroupBox("Visual")
        visual_layout = QGridLayout()
        
        visual_layout.addWidget(QLabel("Colormap:"), 0, 0)
        self.colormap_selector = ColormapSelector()
        visual_layout.addWidget(self.colormap_selector, 0, 1, 1, 2)
        
        visual_layout.addWidget(QLabel("Color by:"), 1, 0)
        self.colorby_combo = QComboBox()
        self.colorby_combo.addItems(['distance', 'angle', 'random', 'height'])
        self.colorby_combo.setCurrentText(DEFAULT_CONFIG['color_by'])
        visual_layout.addWidget(self.colorby_combo, 1, 1, 1, 2)
        
        visual_layout.addWidget(QLabel("Point Size:"), 2, 0)
        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(0.1, 100)
        self.size_spin.setSingleStep(0.5)
        self.size_spin.setValue(DEFAULT_CONFIG['point_size'])
        visual_layout.addWidget(self.size_spin, 2, 1, 1, 2)
        
        visual_layout.addWidget(QLabel("Alpha:"), 3, 0)
        self.alpha_spin = QDoubleSpinBox()
        self.alpha_spin.setRange(0.01, 1.0)
        self.alpha_spin.setSingleStep(0.1)
        self.alpha_spin.setDecimals(2)
        self.alpha_spin.setValue(DEFAULT_CONFIG['alpha'])
        visual_layout.addWidget(self.alpha_spin, 3, 1, 1, 2)
        
        visual_layout.addWidget(QLabel("Background:"), 4, 0)
        self.bg_button = QPushButton()
        self.bg_button.setFixedSize(80, 25)
        self._set_bg_color(DEFAULT_CONFIG['background_color'])
        self.bg_button.clicked.connect(self._pick_bg_color)
        visual_layout.addWidget(self.bg_button, 4, 1)
        
        self.bg_label = QLabel(DEFAULT_CONFIG['background_color'])
        visual_layout.addWidget(self.bg_label, 4, 2)
        
        visual_group.setLayout(visual_layout)
        layout.addWidget(visual_group)
        
        # === Output Group ===
        output_group = QGroupBox("Output")
        output_layout = QGridLayout()
        
        output_layout.addWidget(QLabel("Directory:"), 0, 0)
        self.output_edit = QLineEdit(DEFAULT_CONFIG['output_folder'])
        output_layout.addWidget(self.output_edit, 0, 1)
        
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_output)
        output_layout.addWidget(browse_btn, 0, 2)
        
        output_layout.addWidget(QLabel("Format:"), 1, 0)
        self.format_combo = QComboBox()
        self.format_combo.addItems(['gif', 'mp4', 'png_sequence'])
        self.format_combo.setCurrentText('gif')
        output_layout.addWidget(self.format_combo, 1, 1, 1, 2)
        
        output_layout.addWidget(QLabel("Filename:"), 2, 0)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Auto-generate")
        output_layout.addWidget(self.name_edit, 2, 1, 1, 2)
        
        output_group.setLayout(output_layout)
        layout.addWidget(output_group)
        
        # === Advanced Group ===
        adv_group = QGroupBox("Advanced")
        adv_layout = QGridLayout()
        
        adv_layout.addWidget(QLabel("Seed:"), 0, 0)
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 999999)
        self.seed_spin.setSpecialValueText("Random")
        self.seed_spin.setValue(0)
        adv_layout.addWidget(self.seed_spin, 0, 1)
        
        self.use_seed_check = QCheckBox("Use fixed seed")
        adv_layout.addWidget(self.use_seed_check, 0, 2)
        
        output_group.setLayout(output_layout)
        adv_group.setLayout(adv_layout)
        layout.addWidget(adv_group)
        
        layout.addStretch()
        
        scroll.setWidget(container)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)
    
    def _populate_variants(self, dim: str):
        self.variant_combo.clear()
        variants = VARIANTS_2D if dim == '2d' else VARIANTS_3D
        self.variant_combo.addItems(variants)
    
    def _on_dim_changed(self, dim: str):
        self._populate_variants(dim)
    
    def _set_bg_color(self, hex_color: str):
        self.bg_button.setStyleSheet(f"background-color: {hex_color}; border: 1px solid #666;")
        self.bg_label.setText(hex_color)
        self._bg_color = hex_color
    
    def _pick_bg_color(self):
        color = QColorDialog.getColor(QColor(self._bg_color), self, "Select Background Color")
        if color.isValid():
            self._set_bg_color(color.name())
    
    def _browse_output(self):
        directory = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if directory:
            self.output_edit.setText(directory)
    
    def get_params(self) -> dict:
        """Get current parameters as dictionary."""
        seed = self.seed_spin.value() if self.use_seed_check.isChecked() else None
        name = self.name_edit.text() if self.name_edit.text() else None
        
        return {
            'variant': self.variant_combo.currentText(),
            'dimension': self.dim_combo.currentText(),
            'num_points': self.points_spin.value(),
            'frames': self.frames_spin.value(),
            'fps': self.fps_spin.value(),
            'base_speed': self.speed_spin.value(),
            'colormap': self.colormap_selector.currentColormap(),
            'color_by': self.colorby_combo.currentText(),
            'point_size': self.size_spin.value(),
            'alpha': self.alpha_spin.value(),
            'background_color': self._bg_color,
            'output_folder': self.output_edit.text(),
            'format': self.format_combo.currentText(),
            'output_name': name,
            'seed': seed,
        }
    
    def get_collection_params(self) -> dict:
        """Get parameters for collection mode."""
        params = self.get_params()
        return {
            'dimensions': [params['dimension']],
            'variants': None,  # All variants
            'num_per_variant': 1,
            'fmt': params['format'],
        }


# =============================================================================
# Collection Panel Widget
# =============================================================================

class CollectionPanel(QWidget):
    """Panel for batch/collection generation settings."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        
        # Dimension selection
        dim_group = QGroupBox("Dimensions")
        dim_layout = QHBoxLayout()
        
        self.dim_2d_check = QCheckBox("2D")
        self.dim_2d_check.setChecked(True)
        self.dim_3d_check = QCheckBox("3D")
        
        dim_layout.addWidget(self.dim_2d_check)
        dim_layout.addWidget(self.dim_3d_check)
        dim_layout.addStretch()
        dim_group.setLayout(dim_layout)
        layout.addWidget(dim_group)
        
        # Variant selection
        var_group = QGroupBox("Variants")
        var_layout = QVBoxLayout()
        
        self.all_variants_check = QCheckBox("Generate all variants")
        self.all_variants_check.setChecked(True)
        self.all_variants_check.stateChanged.connect(self._on_all_variants_changed)
        var_layout.addWidget(self.all_variants_check)
        
        self.variant_list = QTextEdit()
        self.variant_list.setPlaceholderText("Enter variant names separated by spaces...\ne.g., swirl wave spiral")
        self.variant_list.setEnabled(False)
        self.variant_list.setMaximumHeight(80)
        var_layout.addWidget(self.variant_list)
        
        var_group.setLayout(var_layout)
        layout.addWidget(var_group)
        
        # Per variant count
        count_group = QGroupBox("Copies per Variant")
        count_layout = QHBoxLayout()
        
        self.per_variant_spin = QSpinBox()
        self.per_variant_spin.setRange(1, 100)
        self.per_variant_spin.setValue(1)
        count_layout.addWidget(self.per_variant_spin)
        count_layout.addStretch()
        
        count_group.setLayout(count_layout)
        layout.addWidget(count_group)
        
        # Output format
        format_group = QGroupBox("Output Format")
        format_layout = QHBoxLayout()
        
        self.format_combo = QComboBox()
        self.format_combo.addItems(['gif', 'mp4', 'png_sequence'])
        format_layout.addWidget(self.format_combo)
        format_layout.addStretch()
        
        format_group.setLayout(format_layout)
        layout.addWidget(format_group)
        
        layout.addStretch()
    
    def _on_all_variants_changed(self, state):
        self.variant_list.setEnabled(not state)
    
    def get_params(self) -> dict:
        dimensions = []
        if self.dim_2d_check.isChecked():
            dimensions.append('2d')
        if self.dim_3d_check.isChecked():
            dimensions.append('3d')
        
        variants = None
        if not self.all_variants_check.isChecked():
            text = self.variant_list.toPlainText().strip()
            if text:
                variants = text.split()
        
        return {
            'dimensions': dimensions if dimensions else ['2d'],
            'variants': variants,
            'num_per_variant': self.per_variant_spin.value(),
            'fmt': self.format_combo.currentText(),
        }


# =============================================================================
# Log Widget
# =============================================================================

class LogWidget(QWidget):
    """Widget for displaying log messages."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        
        # Header
        header = QHBoxLayout()
        header.addWidget(QLabel("Log Output"))
        
        clear_btn = QPushButton("Clear")
        clear_btn.setFixedWidth(60)
        clear_btn.clicked.connect(self.clear)
        header.addWidget(clear_btn)
        
        layout.addLayout(header)
        
        # Text area
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setFont(QFont("Consolas", 9))
        self.text_edit.setStyleSheet("""
            QTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                border: 1px solid #333;
            }
        """)
        layout.addWidget(self.text_edit)
    
    def append_log(self, level: str, message: str):
        """Append a log message."""
        colors = {
            'DEBUG': '#888888',
            'INFO': '#4ec9b0',
            'WARNING': '#dcdcaa',
            'ERROR': '#f44747',
        }
        color = colors.get(level, '#d4d4d4')
        self.text_edit.append(f'<span style="color: {color}">[{level}] {message}</span>')
        self.text_edit.verticalScrollBar().setValue(
            self.text_edit.verticalScrollBar().maximum()
        )
    
    def clear(self):
        self.text_edit.clear()


# =============================================================================
# Main Window
# =============================================================================

class PointCloudStudioGUI(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Point Cloud Studio")
        self.setMinimumSize(1200, 800)
        
        self.worker = None
        self.preview_timer = None
        self.preview_generator = None
        self.preview_frame = 0
        
        self._setup_ui()
        self._setup_styles()
        self._setup_statusbar()
        
        # Apply default config
        self._apply_config(DEFAULT_CONFIG)
    
    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(10, 10, 10, 10)
        
        # Left panel - Parameters
        left_panel = QWidget()
        left_panel.setFixedWidth(350)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        # Tab widget for different modes
        self.tabs = QTabWidget()
        
        # Single mode tab
        self.single_panel = ParameterPanel()
        single_scroll = QScrollArea()
        single_scroll.setWidgetResizable(True)
        single_scroll.setWidget(self.single_panel)
        self.tabs.addTab(single_scroll, "Single")
        
        # Collection mode tab
        self.collection_panel = CollectionPanel()
        collection_scroll = QScrollArea()
        collection_scroll.setWidgetResizable(True)
        collection_scroll.setWidget(self.collection_panel)
        self.tabs.addTab(collection_scroll, "Collection")
        
        left_layout.addWidget(self.tabs)
        
        # Action buttons
        btn_layout = QVBoxLayout()
        
        self.preview_btn = QPushButton("👁 Preview")
        self.preview_btn.clicked.connect(self._on_preview)
        btn_layout.addWidget(self.preview_btn)
        
        self.generate_btn = QPushButton("▶ Generate")
        self.generate_btn.clicked.connect(self._on_generate)
        self.generate_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                font-weight: bold;
                padding: 10px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #666;
            }
        """)
        btn_layout.addWidget(self.generate_btn)
        
        self.cancel_btn = QPushButton("⏹ Cancel")
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                font-weight: bold;
                padding: 10px;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:disabled {
                background-color: #666;
            }
        """)
        btn_layout.addWidget(self.cancel_btn)
        
        left_layout.addLayout(btn_layout)
        
        main_layout.addWidget(left_panel)
        
        # Right panel - Preview and Log
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # Preview
        preview_group = QGroupBox("Preview")
        preview_layout = QVBoxLayout()
        
        self.preview_widget = PreviewWidget()
        preview_layout.addWidget(self.preview_widget)
        
        # Preview controls
        preview_ctrl = QHBoxLayout()
        
        self.preview_play_btn = QPushButton("▶")
        self.preview_play_btn.setFixedSize(30, 30)
        self.preview_play_btn.clicked.connect(self._toggle_preview_play)
        preview_ctrl.addWidget(self.preview_play_btn)
        
        self.preview_stop_btn = QPushButton("⏹")
        self.preview_stop_btn.setFixedSize(30, 30)
        self.preview_stop_btn.clicked.connect(self._stop_preview)
        preview_ctrl.addWidget(self.preview_stop_btn)
        
        preview_ctrl.addWidget(QLabel("Frame:"))
        self.frame_slider = QSlider(Qt.Orientation.Horizontal)
        self.frame_slider.setRange(0, 199)
        self.frame_slider.valueChanged.connect(self._on_frame_slider_changed)
        preview_ctrl.addWidget(self.frame_slider)
        
        self.frame_label = QLabel("0 / 200")
        self.frame_label.setFixedWidth(70)
        preview_ctrl.addWidget(self.frame_label)
        
        preview_layout.addLayout(preview_ctrl)
        preview_group.setLayout(preview_layout)
        right_layout.addWidget(preview_group)
        
        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        right_layout.addWidget(self.progress_bar)
        
        # Log
        self.log_widget = LogWidget()
        right_layout.addWidget(self.log_widget)
        
        # Splitter for adjustable sizes
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.addWidget(preview_group)
        splitter.addWidget(self.log_widget)
        splitter.setSizes([400, 200])
        
        right_layout_temp = QVBoxLayout()
        right_layout_temp.setContentsMargins(0, 0, 0, 0)
        right_layout_temp.addWidget(splitter)
        right_layout_temp.addWidget(self.progress_bar)
        
        right_panel.setLayout(right_layout_temp)
        main_layout.addWidget(right_panel, 1)
    
    def _setup_styles(self):
        self.setStyleSheet("""
            QMainWindow {
                background-color: #2b2b2b;
            }
            QWidget {
                color: #d4d4d4;
                font-size: 12px;
            }
            QGroupBox {
                border: 1px solid #555;
                border-radius: 4px;
                margin-top: 10px;
                padding-top: 15px;
                font-weight: bold;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QTabWidget::pane {
                border: 1px solid #555;
                background-color: #2b2b2b;
            }
            QTabBar::tab {
                background-color: #3c3c3c;
                padding: 8px 20px;
                border: 1px solid #555;
                border-bottom: none;
                border-top-left-radius: 4px;
                border-top-right-radius: 4px;
            }
            QTabBar::tab:selected {
                background-color: #2b2b2b;
            }
            QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit {
                background-color: #3c3c3c;
                border: 1px solid #555;
                padding: 4px;
                border-radius: 2px;
            }
            QPushButton {
                background-color: #3c3c3c;
                border: 1px solid #555;
                padding: 6px 12px;
                border-radius: 2px;
            }
            QPushButton:hover {
                background-color: #4c4c4c;
            }
            QCheckBox {
                spacing: 5px;
            }
            QSlider::groove:horizontal {
                height: 6px;
                background: #3c3c3c;
                border-radius: 3px;
            }
            QSlider::handle:horizontal {
                background: #888;
                width: 14px;
                margin: -4px 0;
                border-radius: 7px;
            }
            QProgressBar {
                border: 1px solid #555;
                border-radius: 2px;
                text-align: center;
                background-color: #3c3c3c;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
            }
            QScrollArea {
                border: none;
            }
        """)
    
    def _setup_statusbar(self):
        self.statusBar().showMessage("Ready")
        self.statusBar().setStyleSheet("""
            QStatusBar {
                background-color: #1e1e1e;
                color: #888;
            }
        """)
    
    def _apply_config(self, config: dict):
        """Apply config dictionary to UI."""
        panel = self.single_panel
        panel.points_spin.setValue(config.get('num_points', 20000))
        panel.frames_spin.setValue(config.get('frames', 200))
        panel.fps_spin.setValue(config.get('fps', 30))
        panel.speed_spin.setValue(config.get('base_speed', 0.05))
        panel.size_spin.setValue(config.get('point_size', 1))
        panel.alpha_spin.setValue(config.get('alpha', 0.8))
        panel._set_bg_color(config.get('background_color', '#000000'))
        panel.output_edit.setText(config.get('output_folder', 'output'))
        panel.colorby_combo.setCurrentText(config.get('color_by', 'distance'))
        
        self.frame_slider.setMaximum(config.get('frames', 200) - 1)
    
    def _get_current_tab(self) -> str:
        return 'single' if self.tabs.currentIndex() == 0 else 'collection'
    
    def _create_studio(self) -> PointCloudStudio:
        """Create a studio instance with current parameters."""
        params = self.single_panel.get_params()
        
        config = {
            'num_points': params['num_points'],
            'frames': params['frames'],
            'fps': params['fps'],
            'interval': int(1000 / params['fps']),
            'base_speed': params['base_speed'],
            'point_size': params['point_size'],
            'alpha': params['alpha'],
            'background_color': params['background_color'],
            'output_folder': params['output_folder'],
            'color_by': params['color_by'],
        }
        
        # Silent logger for generation
        logger = logging.getLogger('PointCloudStudio')
        logger.setLevel(logging.WARNING)
        
        return PointCloudStudio(config=config, logger=logger)
    
    def _create_params(self) -> AnimationParams:
        """Create AnimationParams from UI."""
        p = self.single_panel.get_params()
        return AnimationParams(
            variant=p['variant'],
            dimension=p['dimension'],
            num_points=p['num_points'],
            frames=p['frames'],
            fps=p['fps'],
            interval=int(1000 / p['fps']),
            base_speed=p['base_speed'],
            point_size=p['point_size'],
            alpha=p['alpha'],
            background_color=p['background_color'],
            colormap=p['colormap'],
            color_by=p['color_by'],
            seed=p['seed'],
        )
    
    # =========================================================================
    # Preview Functions
    # =========================================================================
    
    def _on_preview(self):
        """Start animation preview."""
        self._stop_preview()
        
        params = self._create_params()
        self.preview_generator = PointCloudGenerator(params)
        self.preview_frame = 0
        self.frame_slider.setValue(0)
        
        # Render first frame
        self._render_preview_frame(0)
        
        # Start timer
        self.preview_timer = QTimer()
        self.preview_timer.timeout.connect(self._preview_tick)
        self.preview_timer.start(int(1000 / params.fps))
        
        self.preview_play_btn.setText("⏸")
        self.statusBar().showMessage(f"Previewing {params.dimension}/{params.variant}")
    
    def _preview_tick(self):
        """Timer tick for preview animation."""
        if self.preview_generator is None:
            return
        
        self.preview_frame += 1
        frames = self.single_panel.frames_spin.value()
        
        if self.preview_frame >= frames:
            self.preview_frame = 0
        
        self.frame_slider.blockSignals(True)
        self.frame_slider.setValue(self.preview_frame)
        self.frame_slider.blockSignals(False)
        
        self._render_preview_frame(self.preview_frame)
    
    def _render_preview_frame(self, frame: int):
        """Render a single preview frame."""
        if self.preview_generator is None:
            return
        
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            import numpy as np
            from io import BytesIO
            
            params = self._create_params()
            
            # Create figure
            fig, ax = plt.subplots(
                figsize=(6, 6), 
                dpi=80, 
                facecolor=params.background_color
            )
            ax.set_facecolor(params.background_color)
            
            if params.dimension == "2d":
                coords = self.preview_generator.update(frame)
                ax.scatter(coords[0], coords[1], s=params.point_size, 
                          c=self.preview_generator.colors, alpha=params.alpha, 
                          edgecolors='none')
                ax.set_xlim(0, params.canvas_size)
                ax.set_ylim(0, params.canvas_size)
            else:
                fig = plt.figure(figsize=(6, 6), dpi=80, facecolor=params.background_color)
                ax = fig.add_subplot(111, projection='3d')
                ax.set_facecolor(params.background_color)
                coords = self.preview_generator.update(frame)
                ax.scatter(coords[0], coords[1], coords[2], s=params.point_size,
                          c=self.preview_generator.colors, alpha=params.alpha,
                          edgecolors='none')
                R = params.radius_3d
                ax.set_xlim(-R, R)
                ax.set_ylim(-R, R)
                ax.set_zlim(-R, R)
                ax.xaxis.pane.fill = False
                ax.yaxis.pane.fill = False
                ax.zaxis.pane.fill = False
            
            ax.axis('off')
            plt.tight_layout(pad=0)
            
            # Convert to QPixmap
            buf = BytesIO()
            fig.savefig(buf, format='png', dpi=80, facecolor=params.background_color)
            plt.close(fig)
            
            buf.seek(0)
            pixmap = QPixmap()
            pixmap.loadFromData(buf.getvalue())
            self.preview_widget.set_frame(pixmap)
            
            # Update frame label
            self.frame_label.setText(f"{frame} / {self.single_panel.frames_spin.value()}")
            
        except Exception as e:
            self.log_widget.append_log('ERROR', f"Preview error: {e}")
    
    def _toggle_preview_play(self):
        """Toggle preview play/pause."""
        if self.preview_timer and self.preview_timer.isActive():
            self.preview_timer.stop()
            self.preview_play_btn.setText("▶")
        elif self.preview_generator:
            params = self._create_params()
            self.preview_timer.start(int(1000 / params.fps))
            self.preview_play_btn.setText("⏸")
    
    def _stop_preview(self):
        """Stop preview animation."""
        if self.preview_timer:
            self.preview_timer.stop()
            self.preview_timer = None
        
        self.preview_generator = None
        self.preview_frame = 0
        self.preview_play_btn.setText("▶")
        self.frame_slider.setValue(0)
    
    def _on_frame_slider_changed(self, value):
        """Handle frame slider change."""
        if self.preview_generator:
            self.preview_frame = value
            self._render_preview_frame(value)
    
    # =========================================================================
    # Generation Functions
    # =========================================================================
    
    def _on_generate(self):
        """Start generation."""
        tab = self._get_current_tab()
        
        # Stop any running preview
        self._stop_preview()
        
        # Update UI state
        self.generate_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.preview_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Create studio with logging
        studio = PointCloudStudio()
        params = self.single_panel.get_params()
        
        # Apply parameters to studio config
        studio.config.update({
            'num_points': params['num_points'],
            'frames': params['frames'],
            'fps': params['fps'],
            'base_speed': params['base_speed'],
            'point_size': params['point_size'],
            'alpha': params['alpha'],
            'background_color': params['background_color'],
            'output_folder': params['output_folder'],
            'color_by': params['color_by'],
        })
        
        if tab == 'single':
            self.worker = GenerationWorker(
                studio, 'single',
                variant=params['variant'],
                dimension=params['dimension'],
                output_name=params['output_name'],
                colormap=params['colormap'],
                fmt=params['format'],
                seed=params['seed'],
            )
        else:
            collection_params = self.collection_panel.get_params()
            self.worker = GenerationWorker(studio, 'collection', **collection_params)
        
        # Connect signals
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(self._on_finished)
        self.worker.error.connect(self._on_error)
        self.worker.log.connect(self.log_widget.append_log)
        
        self.worker.start()
        self.statusBar().showMessage("Generating...")
    
    def _on_cancel(self):
        """Cancel generation."""
        if self.worker:
            self.worker.cancel()
            self.log_widget.append_log('WARNING', "Cancelling generation...")
    
    def _on_progress(self, current: int, total: int, message: str):
        """Update progress bar."""
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)
        self.statusBar().showMessage(message)
    
    def _on_finished(self, result):
        """Handle generation completion."""
        self.generate_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.preview_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        if result:
            self.log_widget.append_log('INFO', "Generation complete!")
            self.statusBar().showMessage("Generation complete")
            
            # Print summary to log
            if isinstance(result, list) and len(result) > 0:
                self.log_widget.append_log('INFO', f"Generated {len(result)} animations")
            elif hasattr(result, 'filename'):
                self.log_widget.append_log('INFO', f"Saved: {result.filename} in {result.generation_time:.2f}s")
        else:
            self.statusBar().showMessage("Ready")
        
        self.worker = None
    
    def _on_error(self, error_msg: str):
        """Handle generation error."""
        self.log_widget.append_log('ERROR', error_msg)
        self.statusBar().showMessage(f"Error: {error_msg}")
        
        self.generate_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.preview_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        self.worker = None
    
    # =========================================================================
    # Menu Functions
    # =========================================================================
    
    def closeEvent(self, event):
        """Handle window close."""
        self._stop_preview()
        
        if self.worker and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(2000)
        
        event.accept()


# =============================================================================
# Entry Point
# =============================================================================

def run_gui():
    """Launch the GUI application."""
    app = QApplication(sys.argv)
    app.setApplicationName("Point Cloud Studio")
    app.setOrganizationName("PointCloudStudio")
    
    # High DPI support
    app.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    window = PointCloudStudioGUI()
    window.show()
    
    sys.exit(app.exec())


if __name__ == '__main__':
    run_gui()