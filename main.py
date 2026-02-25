import sys
import struct
import math

from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLineEdit, QLabel, QSpinBox,
    QFileDialog, QGraphicsView, QGraphicsScene,
    QSlider, QComboBox, QCheckBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap, QImage

from PIL import Image, ImageDraw, ImageFont


# =========================================================
# MRF WRITER
# =========================================================

class MRFWriter:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.glyphs = {}

    def add_glyph(self, codepoint, bits):
        self.glyphs[codepoint] = bits

    def _pack_bits(self, bits):
        packed = bytearray()
        for i in range(0, len(bits), 8):
            byte = 0
            for b in range(8):
                if i + b < len(bits):
                    byte |= (bits[i + b] & 1) << (7 - b)
            packed.append(byte)
        return bytes(packed)

    def save(self, path):
        glyph_count = len(self.glyphs)
        glyph_size = math.ceil(self.width * self.height / 8)

        with open(path, "wb") as f:
            f.write(struct.pack("<III", self.width, self.height, glyph_count))

            offset = 0
            for codepoint in sorted(self.glyphs.keys()):
                f.write(struct.pack("<II", codepoint, offset))
                offset += glyph_size

            for codepoint in sorted(self.glyphs.keys()):
                packed = self._pack_bits(self.glyphs[codepoint])
                if len(packed) < glyph_size:
                    packed += b"\x00" * (glyph_size - len(packed))
                f.write(packed)


# =========================================================
# ZOOM VIEW
# =========================================================

class ZoomView(QGraphicsView):
    def wheelEvent(self, event):
        factor = 1.2
        if event.angleDelta().y() > 0:
            self.scale(factor, factor)
        else:
            self.scale(1 / factor, 1 / factor)


# =========================================================
# MAIN TOOL
# =========================================================

class FontTool(QWidget):

    ASCII = "".join(chr(i) for i in range(32, 127))

    LANGUAGE_PRESETS = {
        "ASCII + Latin Extended":
            ASCII + "".join(chr(i) for i in range(0x00C0, 0x017F)),

        "ASCII + Cyrillic":
            ASCII + "".join(chr(i) for i in range(0x0400, 0x0500)),

        "ASCII + Greek":
            ASCII + "".join(chr(i) for i in range(0x0370, 0x0400)),

        "ASCII + Hebrew":
            ASCII + "".join(chr(i) for i in range(0x0590, 0x05FF)),

        "ASCII + Arabic":
            ASCII + "".join(chr(i) for i in range(0x0600, 0x06FF)),

        "ASCII + Japanese":
            ASCII +
            "".join(chr(i) for i in range(0x3040, 0x309F)) +  # Hiragana
            "".join(chr(i) for i in range(0x30A0, 0x30FF)),   # Katakana

        "ASCII + Korean":
            ASCII + "".join(chr(i) for i in range(0xAC00, 0xD7A3)),

        "ASCII + CJK Basic":
            ASCII + "".join(chr(i) for i in range(0x4E00, 0x4F00)),
    }

    UNICODE_SYMBOLS = (
        "".join(chr(i) for i in range(0x2190, 0x21FF)) +  # arrows
        "".join(chr(i) for i in range(0x2600, 0x26FF)) +  # misc symbols
        "".join(chr(i) for i in range(0x1F600, 0x1F64F)) +  # emoji faces
        "".join(chr(i) for i in range(0x2500, 0x257F)) +  # box drawing
        "".join(chr(i) for i in range(0x2200, 0x22FF))    # math symbols
    )

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Mirayo Font Tool v4")
        self.resize(1100, 650)

        self.font_path = "C:/Windows/Fonts/arial.ttf"

        self.init_ui()
        self.update_preview()

    # =====================================================

    def init_ui(self):

        main_layout = QHBoxLayout()
        self.setLayout(main_layout)

        self.scene = QGraphicsScene()
        self.view = ZoomView(self.scene)
        main_layout.addWidget(self.view, 2)

        right = QVBoxLayout()
        main_layout.addLayout(right, 1)

        btn_font = QPushButton("Select TTF")
        btn_font.clicked.connect(self.select_font)
        right.addWidget(btn_font)

        right.addWidget(QLabel("Cell Width"))
        self.spin_w = QSpinBox()
        self.spin_w.setRange(4, 128)
        self.spin_w.setValue(16)
        self.spin_w.valueChanged.connect(self.update_preview)
        right.addWidget(self.spin_w)

        right.addWidget(QLabel("Cell Height"))
        self.spin_h = QSpinBox()
        self.spin_h.setRange(4, 128)
        self.spin_h.setValue(16)
        self.spin_h.valueChanged.connect(self.update_preview)
        right.addWidget(self.spin_h)

        right.addWidget(QLabel("Offset X"))
        self.offset_x = QSlider(Qt.Orientation.Horizontal)
        self.offset_x.setRange(-64, 64)
        self.offset_x.valueChanged.connect(self.update_preview)
        right.addWidget(self.offset_x)

        right.addWidget(QLabel("Offset Y"))
        self.offset_y = QSlider(Qt.Orientation.Horizontal)
        self.offset_y.setRange(-64, 64)
        self.offset_y.valueChanged.connect(self.update_preview)
        right.addWidget(self.offset_y)

        right.addWidget(QLabel("Language Preset"))
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(self.LANGUAGE_PRESETS.keys())
        self.preset_combo.currentTextChanged.connect(self.apply_preset)
        right.addWidget(self.preset_combo)

        self.unicode_checkbox = QCheckBox("Include Unicode Symbols")
        self.unicode_checkbox.stateChanged.connect(self.apply_preset)
        right.addWidget(self.unicode_checkbox)

        right.addWidget(QLabel("Final Symbol Set"))
        self.symbol_input = QLineEdit()
        self.symbol_input.textChanged.connect(self.update_preview)
        right.addWidget(self.symbol_input)

        right.addWidget(QLabel("Preview Mode"))
        self.preview_mode = QComboBox()
        self.preview_mode.addItems(["Single", "Grid"])
        self.preview_mode.currentTextChanged.connect(self.update_preview)
        right.addWidget(self.preview_mode)

        btn_export = QPushButton("Export MRF")
        btn_export.clicked.connect(self.export_mrf)
        right.addWidget(btn_export)

        right.addStretch()

        self.apply_preset()

    # =====================================================

    def select_font(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Font", "", "Font Files (*.ttf *.otf)"
        )
        if path:
            self.font_path = path
            self.update_preview()

    # =====================================================

    def apply_preset(self):
        base = self.LANGUAGE_PRESETS[self.preset_combo.currentText()]

        if self.unicode_checkbox.isChecked():
            base += self.UNICODE_SYMBOLS

        # remove duplicates
        final = "".join(sorted(set(base), key=lambda c: ord(c)))

        self.symbol_input.setText(final)

    # =====================================================

    def render_char(self, char):

        w = self.spin_w.value()
        h = self.spin_h.value()

        font = ImageFont.truetype(self.font_path, h)

        img = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(img)

        bbox = draw.textbbox((0, 0), char, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

        x = (w - text_w) // 2 + self.offset_x.value()
        y = (h - text_h) // 2 + self.offset_y.value()

        draw.text((x, y), char, fill=255, font=font)

        return img

    # =====================================================

    def update_preview(self):
        self.scene.clear()

        symbols = self.symbol_input.text()
        if not symbols:
            return

        mode = self.preview_mode.currentText()
        w = self.spin_w.value()
        h = self.spin_h.value()

        if mode == "Single":
            img = self.render_char(symbols[0])
            self.scene.addPixmap(self.pil_to_pixmap(img))
        else:
            cols = 16
            for i, char in enumerate(symbols):
                img = self.render_char(char)
                pix = self.pil_to_pixmap(img)

                col = i % cols
                row = i // cols

                item = self.scene.addPixmap(pix)
                item.setPos(col * w, row * h)

        self.scene.setSceneRect(self.scene.itemsBoundingRect())

    # =====================================================

    def pil_to_pixmap(self, img):
        qimg = QImage(
            img.tobytes(),
            img.width,
            img.height,
            img.width,
            QImage.Format.Format_Grayscale8
        )
        return QPixmap.fromImage(qimg)

    # =====================================================

    def export_mrf(self):
        symbols = self.symbol_input.text()
        if not symbols:
            return

        path, _ = QFileDialog.getSaveFileName(
            self, "Save MRF", "", "Mirayo Font (*.mrf)"
        )
        if not path:
            return

        w = self.spin_w.value()
        h = self.spin_h.value()

        writer = MRFWriter(w, h)

        for char in symbols:
            img = self.render_char(char)
            pixels = img.load()

            bits = []
            for y in range(h):
                for x in range(w):
                    bits.append(1 if pixels[x, y] > 128 else 0)

            writer.add_glyph(ord(char), bits)

        writer.save(path)
        print("MRF exported.")


# =========================================================

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = FontTool()
    win.show()
    sys.exit(app.exec())