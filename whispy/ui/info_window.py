from __future__ import annotations

from whispy.utils import load_design
from whispy.utils._markdown import format_markdown
from whispy.utils.config_checks import (
    DESIGN_FILE, design_problems, info_screen_problems, raise_problems)
from .base import (
    _BaseUIWindow,
    _markdown_document,
    _markdown_trailing_space,
    style_qpushbutton,
)

import math
from typing import Any, Optional

from PyQt6.QtCore import QEvent, QObject, Qt
from PyQt6.QtGui import QCloseEvent, QColor, QFont, QFontMetricsF, QScreen
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QMainWindow, QPushButton, QScrollArea, QVBoxLayout, QWidget

# Module-level registry of top-level InfoWindows that are not stored by the user.
# This keeps them alive so they don't get garbage collected before the user closes them.
_orphaned_windows: list[InfoWindow] = []

_SCREEN_MARGIN_FACTOR = 0.9
_SCROLL_WIDTH_MARGIN_FACTOR = 1.1
# Default of design.yml's info_max_text_width, in average characters.
_DEFAULT_MAX_TEXT_WIDTH = 90
_PERSISTENT_SCROLLBAR_STYLE = """
QScrollBar:vertical {
    background: rgba(255, 255, 255, 0.15);
    width: 6px;
    margin: 0px;
    border-radius: 6px;
}
QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.70);
    width: 6px;
    min-height: 24px;
    border-radius: 6px;
}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    background: transparent;
}
"""


class InfoWindow(_BaseUIWindow):
    """
    Display a popup window to render markdown text.

    Parameters
    ----------
    info_text : str
        Markdown text to display.
    fontsize : int, optional
        Font size for the text and button.
    fontcolor : str, optional
        Text color.
    background_color : str, optional
        Window background color. Like ``fontsize``/``fontcolor`` it falls
        back to the global theme (``configs/design.yml``).
    fullscreen : bool, optional
        If ``True``, show the window fullscreen on the target screen (the
        ``screen:`` setting of ``configs/design.yml``).
    minimum_width : int, optional
        Minimum width for the content block in pixel.
    center : bool, optional
        If ``True``, center the text horizontally inside the window.
    blocking : bool, optional
        If True, block until Continue is clicked.
    debug : bool, optional
        If False, the window close button is disabled and Continue is the
        only way to close the window.
    parent : QMainWindow, optional
        If provided, reuse the host window instead of creating a new one.
        The host's central widget is replaced with this UI's content.
        The OS window is not opened or resized. Call ``close()`` on any UI
        instance sharing the host to close the window.
    screen_of : QWidget, optional
        The window that opens this popup, for example a test UI whose
        submit gate failed. A standalone popup opens on the monitor that
        window is on, centered on it, instead of on the ``screen:``
        setting of ``configs/design.yml``. Ignored when that window is not
        visible, and when ``parent`` is given.
    """

    def __init__(
        self,
        info_text: str,
        *,
        fontsize: Optional[int] = None,
        fontcolor: Optional[str] = None,
        background_color: Optional[str] = None,
        fullscreen: bool = False,
        minimum_width: int=320,
        center: bool = True,
        blocking: bool = True,
        debug: bool = False,
        parent: Optional[QMainWindow] = None,
        screen_of: Optional[QWidget] = None,
    ) -> None:
        super().__init__(blocking=blocking, debug=debug, parent=parent)
        self._screen_of = screen_of
        self._closed_by_enter = False    # see `eventFilter()`

        # Fall back to the global theme so standalone info screens match the
        # other listening-test UIs. Explicit args still win.
        design = load_design()
        if fontsize is None:
            fontsize = int(design.get("fontsize", 12))
        if fontcolor is None:
            fontcolor = str(design.get("fontcolor", "#FFFFFF"))
        if background_color is None:
            background_color = str(design.get("window_background_color", "#2b2b2b"))
        self._screen_setting = design.get("screen")
        self._max_text_width = _resolve_max_text_width(
            design.get("info_max_text_width", _DEFAULT_MAX_TEXT_WIDTH))
        self._fullscreen = fullscreen
        self._center = center
        self._fontsize = max(1, int(fontsize))
        self._minimum_width = max(1, int(minimum_width))
        self._info_text = info_text
        self._formatted_text = format_markdown(info_text)

        if parent is None:
            self.setWindowTitle("")
            self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
            if not debug:
                self.disable_close_button()

        self._content_widget = QWidget()
        self._content_widget.setStyleSheet(
            f"background-color: {background_color};"
        )
        content_layout = QVBoxLayout(self._content_widget)
        content_layout.setContentsMargins(10, 10, 10, 10)
        content_layout.setSpacing(10)

        self._scroll_area = QScrollArea(self._content_widget)
        self._scroll_area.setWidgetResizable(False)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._scroll_area.verticalScrollBar().setStyleSheet(_PERSISTENT_SCROLLBAR_STYLE)

        # The text is shown as the rich text of _markdown_document(), so a
        # wrapped line has the same pitch as a line broken by hand.
        self.info_label = QLabel()
        self.info_label.setFont(QFont("Helvetica", self._fontsize))
        document = _markdown_document(self._formatted_text, self.info_label.font())
        self.info_label.setTextFormat(Qt.TextFormat.RichText)
        self.info_label.setText(document.toHtml())
        # Cut the empty distance after the last line, so the box ends where
        # the plain Markdown layout ended.
        self.info_label.setContentsMargins(0, 0, 0, -_markdown_trailing_space(document))
        self.info_label.setWordWrap(True)
        self.info_label.setStyleSheet(f"color: {QColor(fontcolor).name()};")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self._scroll_area.setWidget(self.info_label)

        if self._center:
            content_layout.addWidget(self._scroll_area, 0, Qt.AlignmentFlag.AlignHCenter)
        else:
            content_layout.addWidget(self._scroll_area)

        controls_layout = QHBoxLayout()
        controls_layout.addStretch(1)

        self.continue_button = QPushButton("Continue")
        style_qpushbutton(
            self.continue_button, fontsize,
            design.get("button_text_color", "#2b3550"),
            design.get("button_background_color", "#ffffff"),
            design.get("button_border_radius", "8px"),
            design.get("button_hover_background_color"),
            design.get("button_border_color"),
        )
        self.continue_button.clicked.connect(self._on_continue_clicked)

        controls_layout.addWidget(self.continue_button)
        content_layout.addLayout(controls_layout)

        # Wrap the content widget so we can center it vertically in the host.
        outer = QWidget()
        outer_layout = QVBoxLayout(outer)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)
        if self._center:
            outer_layout.addStretch(1)
            outer_layout.addWidget(self._content_widget, 0, Qt.AlignmentFlag.AlignHCenter)
            outer_layout.addStretch(1)
        else:
            outer_layout.addWidget(
                self._content_widget,
                0,
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
            )

        self._host.setCentralWidget(outer)
        self._resize_to_content()

        if parent is None:
            if self._fullscreen:
                width, height = self._target_screen_size()
                self._show_host_window(
                    width=width, height=height, fullscreen=True,
                    background_color=background_color)
            else:
                # The window can be a few pixels higher than its content; without
                # a color of its own that part shows the system's window color.
                self._show_host_window(background_color=background_color)
                self._center_on_screen()
            # Keep top-level windows alive even if the caller does not store them.
            _orphaned_windows.append(self)

        if blocking:
            self.wait_until_closed()

    def _resize_to_content(self) -> None:
        screen_geometry = self._target_screen().availableGeometry()
        max_width = max(self._minimum_width, math.floor(screen_geometry.width() * _SCREEN_MARGIN_FACTOR))
        max_height = max(30, math.floor(screen_geometry.height() * _SCREEN_MARGIN_FACTOR))

        content_layout = self._content_widget.layout()
        margins = content_layout.contentsMargins()
        spacing = content_layout.spacing()
        button_width = self.continue_button.width()
        button_height = self.continue_button.height()

        width_padding = margins.left() + margins.right() + 8
        controls_height = button_height + margins.top() + margins.bottom() + spacing + 8
        min_content_width = max(self._minimum_width, button_width + width_padding)
        available_text_width = max(1, max_width - width_padding)
        available_text_height = max(1, max_height - controls_height)

        # A line longer than the view wraps; the scroll bar width stays free
        # so a vertical scroll bar never covers the end of a wrapped line.
        # info_max_text_width caps the line length at a readable width.
        scrollbar_width = self._scroll_area.verticalScrollBar().sizeHint().width()
        wrap_width = max(1, available_text_width - scrollbar_width)
        if self._max_text_width is not None:
            average_char_width = QFontMetricsF(self.info_label.font()).averageCharWidth()
            wrap_width = min(
                wrap_width, max(1, math.ceil(self._max_text_width * average_char_width)))
        text_width, text_height = self._measure_markdown(wrap_width)

        target_text_width = math.ceil(text_width * _SCROLL_WIDTH_MARGIN_FACTOR)
        visible_text_width = min(target_text_width, available_text_width)
        visible_text_height = min(text_height, available_text_height)
        width = max(min_content_width, visible_text_width + width_padding)
        height = visible_text_height + controls_height
        needs_vertical_scroll = text_height > available_text_height

        self.info_label.setFixedSize(text_width, text_height)
        self._scroll_area.setFixedSize(max(1, visible_text_width), max(1, visible_text_height))

        self._content_widget.setFixedSize(width, height)
        self._scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn if needs_vertical_scroll else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        if not self._fullscreen and self._host is self:
            self._host.adjustSize()

    def _opener_window(self) -> Optional[QWidget]:
        """Return the visible top-level window given as ``screen_of``, or None."""
        opener = self._screen_of
        if opener is None:
            return None
        try:
            # A test UI given parent= is never shown itself: its content
            # lives in the shared host.
            window = opener._host if isinstance(opener, _BaseUIWindow) else opener.window()
            if window is not None and window is not self._host and window.isVisible():
                return window
        except RuntimeError:  # the opener's C++ object is already deleted
            pass
        return None

    def _target_screen(self) -> QScreen:
        # A popup opened by a test window goes on that window's monitor, not
        # on the design.yml screen; a visible popup stays where it is.
        if not self._host.isVisible():
            opener = self._opener_window()
            if opener is not None:
                screen = QWidget.screen(opener)
                if screen is not None:
                    return screen
        return super()._target_screen()

    def _center_on_screen(self) -> None:
        # Re-center with the now-accurate frame geometry, staying on the
        # target screen (a popup shown over a running test stays on the
        # test's screen, see _BaseUIWindow._target_screen()), and centered
        # on the window that opened it when there is one.
        screen = self._target_screen()
        opener = self._opener_window()
        center = None
        if opener is not None and QWidget.screen(opener) is screen:
            center = opener.frameGeometry().center()
        self._move_host_to_screen(screen, center)

    def _measure_markdown(self, max_text_width: int) -> tuple[int, int]:
        """Return the label's width and height when wrapped at ``max_text_width``.

        The width is the widest unwrapped line, capped at ``max_text_width``,
        and the height is the label's own wrapped layout at that width, so
        the two always describe the same layout.
        """
        # The unwrapped document is as wide as its widest line plus its
        # document margins; the label alone would leave out the margins.
        doc = _markdown_document(self._formatted_text, self.info_label.font())
        self.info_label.setWordWrap(False)
        natural_width = max(math.ceil(doc.idealWidth()), self.info_label.sizeHint().width())
        text_width = max(1, min(natural_width, max_text_width))
        self.info_label.setWordWrap(True)
        text_height = max(1, self.info_label.heightForWidth(text_width))
        return text_width, text_height

    def _on_continue_clicked(self) -> None:
        # Standalone popup (owns its window): close it on Continue so it does
        # not linger. closeEvent also quits any blocking loop, so a blocking
        # caller still returns after the participant clicks Continue.
        if self._host is self:
            self._released = True
            self._allow_close = True
            QMainWindow.close(self)
            return
        # Reused host: just unblock the caller; the shared window stays open and
        # is managed by whoever owns the host.
        self.unblock()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # type: ignore[override]
        """Close the popup of a test window on Enter, like Continue does.

        ``_BaseUIWindow._show_popup()`` installs this filter on the
        application, in front of the key filter of the trial. An Enter that
        goes to the test window counts too if Enter is Submit there
        (``_enter_submits``); elsewhere it can belong to a text field.

        A held Enter is one press: its auto-repeats do not close the popup
        that it opened, and after it closed one they are kept from the test
        window until the next real key press.
        """
        if event.type() != QEvent.Type.KeyPress:
            return False
        is_enter = event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
        if self.isVisible():
            if not is_enter or not (
                    self._screen_of._enter_submits or self._receives(obj)):
                return False
            if not event.isAutoRepeat():
                self._closed_by_enter = True
                # Only hides this window, which can be the receiver of this
                # very event; `_recently_closed` keeps it alive.
                self._on_continue_clicked()
                # The next Enter must reach the test window; not every
                # system gives the focus back to it.
                opener = self._opener_window()
                if opener is not None:
                    opener.activateWindow()
            return True
        if is_enter and event.isAutoRepeat():
            return True
        QApplication.instance().removeEventFilter(self)
        return False

    def _receives(self, obj: QObject) -> bool:
        """Return whether an event for ``obj`` goes to this window.

        Qt sends a key to the native window first, then to the widget with
        the focus.
        """
        if isinstance(obj, QWidget):
            return obj.window() is self
        return obj is self.windowHandle()

    def closeEvent(self, event: QCloseEvent) -> None:
        # Remove from orphaned windows registry if present
        if self in _orphaned_windows:
            _orphaned_windows.remove(self)
        super().closeEvent(event)
        if event.isAccepted() and not self._closed_by_enter:
            QApplication.instance().removeEventFilter(self)


def _resolve_max_text_width(value: object) -> Optional[float]:
    """Return ``info_max_text_width`` in average characters, ``None`` for no limit.

    A value that is not a positive number falls back to the default, so a
    typo in ``design.yml`` cannot keep an info screen from showing.
    """
    if value is None:
        return None
    try:
        if isinstance(value, bool):
            raise TypeError(value)
        chars = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return float(_DEFAULT_MAX_TEXT_WIDTH)
    if not math.isfinite(chars) or chars <= 0:
        return float(_DEFAULT_MAX_TEXT_WIDTH)
    return chars


def check_info_screen(config: Any) -> None:
    """Check the config of an info screen before any window is opened.

    The notebooks read ``ui: message`` (and ``ui: fullscreen``) of
    ``configs/welcome.yml`` and ``configs/thanks.yml`` and show them with
    :class:`InfoWindow`. :func:`whispy.check_experiment` includes this check.

    Parameters
    ----------
    config : str, os.PathLike or dict
        The config: a YAML path or an already-loaded dict.

    Raises
    ------
    ValueError
        One error that lists every problem found: a missing or empty
        ``message``, a key that is not read, and a ``fullscreen`` that is not
        true or false. ``configs/design.yml``, which holds the look of the
        window, is checked with it.
    """
    raise_problems([
        (DESIGN_FILE, design_problems()),
        (config, info_screen_problems(config))])
