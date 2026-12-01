"""Qt user interface for AUTO COMPOSITING PRO."""
import os
import traceback

try:
    import nuke
except ImportError:
    nuke = None

try:
    from PySide6 import QtCore, QtWidgets
except ImportError:
    try:
        from PySide2 import QtCore, QtWidgets
    except ImportError:
        QtCore = QtWidgets = None

from .graph import BuildError, build_composite

_DIALOG = None


def _message(parent, title, text, icon=None):
    box = QtWidgets.QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(icon or QtWidgets.QMessageBox.Information)
    box.exec()


class AutoCompositingDialog(QtWidgets.QDialog if QtWidgets else object):
    def __init__(self, parent=None):
        super(AutoCompositingDialog, self).__init__(parent)
        self.setWindowTitle("AUTO COMPOSITING PRO — Green Screen")
        self.setMinimumWidth(560)
        self._screen_rgb = (0.0, 1.0, 0.0)
        root = QtWidgets.QVBoxLayout(self)
        intro = QtWidgets.QLabel("Build an editable Keylight composite using native Nuke nodes.\n"
                                 "Screen color defaults to green; verify the result in the Viewer.")
        intro.setWordWrap(True)
        root.addWidget(intro)

        self.fg = self._file_row(root, "Foreground video")
        self.bg = self._file_row(root, "Background video")
        screen_row = QtWidgets.QHBoxLayout()
        screen_row.addWidget(QtWidgets.QLabel("Screen color"))
        self.color_button = QtWidgets.QPushButton("Sample color: green (#00FF00)")
        self.color_button.clicked.connect(self._choose_color)
        screen_row.addWidget(self.color_button, 1)
        root.addLayout(screen_row)

        controls = QtWidgets.QFormLayout()
        self.clip_black = self._spin(0.0, 1.0, 0.02, 0.0)
        self.clip_white = self._spin(0.0, 1.0, 0.02, 1.0)
        self.choke = self._spin(-10.0, 10.0, 0.25, 0.0)
        self.softness = self._spin(0.0, 10.0, 0.25, 0.0)
        self.despill = self._spin(0.0, 1.0, 0.05, 1.0)
        self.exposure = self._spin(-5.0, 5.0, 0.1, 0.0)
        controls.addRow("Keylight clip black", self.clip_black)
        controls.addRow("Keylight clip white", self.clip_white)
        controls.addRow("Matte choke (pixels; negative expands)", self.choke)
        controls.addRow("Matte softness (pixels)", self.softness)
        controls.addRow("Keylight despill amount*", self.despill)
        controls.addRow("Foreground exposure (stops)", self.exposure)
        root.addLayout(controls)
        note = QtWidgets.QLabel("* Despill amount is applied only if the installed Keylight exposes a matching knob. "
                                "This tool does not claim automatic color matching; exposure is a manual adjustment.")
        note.setWordWrap(True)
        root.addWidget(note)

        buttons = QtWidgets.QHBoxLayout()
        self.build_button = QtWidgets.QPushButton("Build Composite")
        self.build_button.clicked.connect(self._build)
        reset = QtWidgets.QPushButton("Reset Settings")
        reset.clicked.connect(self._reset)
        close = QtWidgets.QPushButton("Close")
        close.clicked.connect(self.close)
        buttons.addWidget(self.build_button)
        buttons.addWidget(reset)
        buttons.addWidget(close)
        root.addLayout(buttons)
        self.status = QtWidgets.QLabel("Ready — existing nodes will not be deleted.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

    @staticmethod
    def _spin(low, high, step, value):
        widget = QtWidgets.QDoubleSpinBox()
        widget.setRange(low, high)
        widget.setSingleStep(step)
        widget.setValue(value)
        widget.setDecimals(2)
        return widget

    def _file_row(self, layout, title):
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel(title))
        field = QtWidgets.QLineEdit()
        field.setPlaceholderText("Choose a footage file…")
        browse = QtWidgets.QPushButton("Browse…")
        browse.clicked.connect(lambda: self._browse(field))
        row.addWidget(field, 1)
        row.addWidget(browse)
        layout.addLayout(row)
        return field

    def _browse(self, field):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select footage", os.path.dirname(field.text()) or "",
            "Media files (*.mov *.mp4 *.mxf *.avi *.mkv *.exr *.dpx *.tif *.tiff *.png *.jpg *.jpeg *.bmp *.cin);;All files (*)")
        if path:  # Cancel is deliberately a no-op.
            field.setText(path)

    def _choose_color(self):
        color = QtWidgets.QColorDialog.getColor(QtWidgets.QColor(0, 255, 0), self, "Choose screen color")
        if color.isValid():
            self._screen_rgb = (color.redF(), color.greenF(), color.blueF())
            self.color_button.setText("Screen color: {}".format(color.name().upper()))

    def _reset(self):
        self._screen_rgb = (0.0, 1.0, 0.0)
        self.color_button.setText("Sample color: green (#00FF00)")
        self.clip_black.setValue(0.0)
        self.clip_white.setValue(1.0)
        self.choke.setValue(0.0)
        self.softness.setValue(0.0)
        self.despill.setValue(1.0)
        self.exposure.setValue(0.0)
        self.status.setText("Settings reset. File selections are unchanged.")

    def _build(self):
        if nuke is None:
            _message(self, "Nuke unavailable", "This interface must run inside Foundry Nuke.", QtWidgets.QMessageBox.Warning)
            return
        self.build_button.setEnabled(False)
        try:
            result = build_composite(nuke, self.fg.text().strip(), self.bg.text().strip(), {
                "screen_color": self._screen_rgb,
                "clip_black": self.clip_black.value(),
                "clip_white": self.clip_white.value(),
                "choke": self.choke.value(),
                "softness": self.softness.value(),
                "despill": self.despill.value(),
                "exposure": self.exposure.value(),
            })
            self.status.setText("Composite graph created and connections validated. Viewer node: {}."
                                .format(result["viewer"].name()))
            message = ("Created and validated the editable node graph. A Viewer node is connected to the final OVER.\n\n"
                       "Open/select '{}' in the node graph to inspect the result. Inspect the matte at full resolution; "
                       "codec support and image quality depend on your Nuke installation and footage.".format(result["viewer"].name()))
            if not result["despill_knobs_available"]:
                message += "\n\nWarning: this Keylight build exposed no recognized despill amount knob; its default despill is unchanged."
            _message(self, "Composite created", message)
        except Exception as exc:
            details = traceback.format_exc()
            try:
                nuke.tprint(details)
            except Exception:
                print(details)
            self.status.setText("Build failed; newly created nodes were rolled back. Existing graph was preserved.")
            _message(self, "Composite build failed", str(exc) + "\n\nFull traceback was sent to the Script Editor.",
                     QtWidgets.QMessageBox.Critical)
        finally:
            self.build_button.setEnabled(True)


def show():
    global _DIALOG
    if nuke is None or QtWidgets is None:
        raise RuntimeError("AUTO COMPOSITING PRO requires Nuke and its bundled Qt bindings.")
    try:
        parent = nuke.mainWindow()
    except Exception:
        parent = None
    if _DIALOG is not None:
        try:
            _DIALOG.close()
        except Exception:
            pass
    _DIALOG = AutoCompositingDialog(parent)
    _DIALOG.show()
    _DIALOG.raise_()
    return _DIALOG
