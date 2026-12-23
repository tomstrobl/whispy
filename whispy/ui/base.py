from __future__ import annotations

import sys
import os
import signal
import threading
from collections import deque
from typing import Any, Optional

from PyQt6.QtCore import QEventLoop, QPoint, Qt, QTimer
from PyQt6.QtGui import (
    QCloseEvent,
    QCursor,
    QFont,
    QScreen,
    QTextBlockFormat,
    QTextCursor,
    QTextDocument,
)
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from whispy.utils import load_design


# Module-level QApplication reference kept alive for the process lifetime so
# repeated widget construction in notebooks does not leave Qt without an app.
_qapp: Optional[QApplication] = None

# The largest value a Qt ``int`` argument (``resize``, ``setRange``, ...)
# accepts; a larger Python int raises ``OverflowError`` in PyQt6.
_QT_INT_MAX = 2**31 - 1


def _enable_qt_gui_in_ipython() -> None:
    """Enable Qt6 integration when running inside an IPython kernel."""
    try:
        from IPython import get_ipython

        ip = get_ipython()

        if ip is None:
            return

        ip.enable_gui("qt6")
        # Minimal deterministic wait: let Qt event loop tick once
        loop = QEventLoop()
        QTimer.singleShot(200, loop.quit)
        loop.exec()

    except Exception:
        pass


def ensure_qapplication() -> QApplication:
    """Return a QApplication instance, creating one when required."""
    global _qapp

    app = QApplication.instance()
    if app is None:
        force_software_gl = os.environ.get("WHISPY_FORCE_SOFTWARE_GL", "0") == "1"
        if force_software_gl:
            QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseSoftwareOpenGL, True)
        # Avoid passing notebook/kernel arguments through to Qt.
        _qapp = QApplication(sys.argv[:1])
        app = _qapp

        _enable_qt_gui_in_ipython()

    return app


def resolve_screen(setting: object = None) -> QScreen:
    """Resolve a config-driven screen setting into a ``QScreen``.

    ``setting`` may be:

    - ``None`` / ``"primary"``: the OS primary screen (the default).
    - ``"cursor"`` / ``"mouse"``: the screen currently containing the mouse
      pointer (useful to open the test wherever the experimenter is working).
    - an integer index into ``QApplication.screens()`` (``0``, ``1``, ...).
    - a string naming a screen (exact match first, then substring,
      case-insensitive), e.g. ``"DELL U2720Q"``.

    This is a failsafe resolver: any unknown, out-of-range, or otherwise
    invalid value falls back to the primary screen instead of raising, so a
    misconfigured ``screen:`` key can never prevent an experiment window from
    opening.
    """
    ensure_qapplication()
    primary = QApplication.primaryScreen()
    screens = QApplication.screens()

    if setting is None or isinstance(setting, bool) or not screens:
        return primary

    if isinstance(setting, str):
        name = setting.strip()
        lowered = name.lower()
        if lowered in ("", "primary", "default"):
            return primary
        if lowered in ("cursor", "mouse", "current"):
            return QApplication.screenAt(QCursor.pos()) or primary
        try:
            setting = int(name)
        except ValueError:
            for screen in screens:
                if screen.name().lower() == lowered:
                    return screen
            for screen in screens:
                if lowered in screen.name().lower():
                    return screen
            return primary

    if isinstance(setting, int):
        if 0 <= setting < len(screens):
            return screens[setting]
        return primary

    return primary


def require_stimuli_handler(stimuli_handler: Any, ui_name: str) -> Any:
    """Return the stimuli handler of a test UI, or raise if there is none.

    A test UI cannot build a handler itself: the handler needs the experiment
    config and the stimuli folder. Each UI calls this before it builds a
    window, so a missing handler stops the caller at once and not at the first
    (silently failing) playback.

    Parameters
    ----------
    stimuli_handler : StimuliHandler or None
        The value passed to the UI as ``stimuli_handler``.
    ui_name : str
        Class name of the UI, named in the error message.

    Returns
    -------
    StimuliHandler
        ``stimuli_handler``, unchanged.

    Raises
    ------
    TypeError
        If ``stimuli_handler`` is ``None``.
    """
    if stimuli_handler is None:
        raise TypeError(
            f"{ui_name} needs a stimuli handler, but stimuli_handler is None. "
            "Build one with whispy.interfaces.build_stimuli_handler(config, "
            f"stimuli_dir) and pass it as {ui_name}(stimuli_handler=...)."
        )
    return stimuli_handler


def style_qpushbutton(
    button: QPushButton, button_fontsize: int,
    button_fontcolor: str, button_background_color: str,
    button_border_radius: str = "8px",
    button_hover_background_color: Optional[str] = None,
    button_border_color: Optional[str] = None) -> None:
    font_size = max(1, int(button_fontsize))
    font = QFont("Helvetica", font_size, QFont.Weight.Normal)
    button.setFont(font)
    button.setCursor(Qt.CursorShape.PointingHandCursor)

    border = f"1px solid {button_border_color}" if button_border_color else "none"
    sheet = (
        f"QPushButton {{"
        f" background-color: {button_background_color};"
        f" color: {button_fontcolor};"
        f" border: {border};"
        f" border-radius: {button_border_radius};"
        f" padding: 6px 16px; }}"
    )
    if button_hover_background_color:
        sheet += (
            f"QPushButton:hover {{"
            f" background-color: {button_hover_background_color}; }}"
        )
    # Apply the stylesheet (incl. padding/border) BEFORE measuring, so the size
    # hint accounts for it and the label is never clipped.
    button.setStyleSheet(sheet)
    # Use the widget's style-aware size hint, then add a small safety margin.
    hint = button.sizeHint()
    width = hint.width() + max(6, int(font_size * 0.5))
    height = hint.height() + max(4, int(font_size * 0.3))
    button.setFixedSize(width, height)


def build_progress_widget(
    progress: object,
    *,
    text_template: str = "Trial {current} of {total}",
    fontsize: int = 11,
    fontcolor: str = "#2b2f38",
    bar_color: str = "#5cb874",
    trough_color: str = "#dbe2f1",
    parent: Optional[QWidget] = None,
) -> Optional[QWidget]:
    """Build the trial-progress indicator shared by every listening test.

    ``progress`` is the ``progress`` entry of a ``screen`` dict — either a
    ``{"current": ..., "total": ...}`` mapping or a ``(current, total)`` pair —
    telling the participant how far into the trial list they are. Returns a
    small widget (a centered text label over a slim filled bar) or ``None``
    when ``progress`` is missing/unusable, so callers can simply skip it.

    ``text_template`` is formatted with ``current``, ``total`` and
    ``remaining`` (``total - current``); a broken template falls back to the
    default wording instead of raising mid-experiment.
    """
    try:
        if isinstance(progress, dict):
            current = int(progress["current"])
            total = int(progress["total"])
        else:
            current = int(progress[0])  # type: ignore[index]
            total = int(progress[1])  # type: ignore[index]
    except Exception:
        return None
    if total < 1:
        return None
    current = max(1, min(current, total))

    try:
        text = str(text_template).format(
            current=current, total=total, remaining=total - current)
    except Exception:
        text = f"Trial {current} of {total}"

    widget = QWidget(parent)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(20)

    label = QLabel(text, widget)
    label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
    label.setStyleSheet(f"color: {fontcolor}; background-color: transparent;")
    label.setFont(QFont("Helvetica", max(1, int(fontsize))))
    layout.addWidget(label)

    bar = QProgressBar(widget)
    if total > _QT_INT_MAX:
        # Qt cannot hold such a range: show the same fraction on a
        # 0..1000 bar instead of raising mid-experiment.
        bar.setRange(0, 1000)
        bar.setValue(round(1000 * current / total))
    else:
        bar.setRange(0, total)
        bar.setValue(current)
    bar.setTextVisible(False)
    bar.setFixedHeight(8)
    bar.setStyleSheet(
        f"QProgressBar {{ background-color: {trough_color}; border: none;"
        f" border-radius: 4px; }}"
        f"QProgressBar::chunk {{ background-color: {bar_color};"
        f" border-radius: 4px; }}"
    )
    layout.addWidget(bar)

    return widget


def _markdown_document(markdown: str, font: QFont) -> QTextDocument:
    """Parse Markdown into a document whose wrapped and broken lines align.

    Qt's Markdown reader makes every hand line break (``format_markdown()``
    ends each source line with one) a paragraph of its own, with a paragraph
    margin above and below. A line that wraps inside a paragraph gets no
    margin, so it sits closer to the next line than a hand-broken line does.
    This moves each paragraph's bottom margin into the distance after each of
    its lines and takes it off the top margin of the block that follows, so
    every gap between blocks stays as it was and a wrapped line has the same
    pitch as a hand-broken one.

    The last block keeps the distance after its last line, where Qt ignored
    the bottom margin before; ``_markdown_trailing_space()`` returns it.

    Parameters
    ----------
    markdown : str
        Markdown text, already passed through ``format_markdown()``.
    font : QFont
        Font the text is shown in; Qt derives the paragraph margin from it.

    Returns
    -------
    QTextDocument
        The laid-out document. Show it with ``toHtml()`` as rich text.
    """
    doc = QTextDocument()
    doc.setDefaultFont(font)
    doc.setMarkdown(markdown)
    previous_distance = 0.0
    block = doc.begin()
    while block.isValid():
        block_format = block.blockFormat()
        distance = max(0.0, block_format.bottomMargin())
        block_format.setTopMargin(
            max(0.0, block_format.topMargin() - previous_distance))
        if distance > 0:
            block_format.setBottomMargin(0.0)
            block_format.setLineHeight(
                distance, QTextBlockFormat.LineHeightTypes.LineDistanceHeight.value)
        QTextCursor(block).setBlockFormat(block_format)
        previous_distance = distance
        block = block.next()
    return doc


def _markdown_trailing_space(doc: QTextDocument) -> int:
    """Return the empty space (px) ``_markdown_document()`` adds at the bottom."""
    block_format = doc.lastBlock().blockFormat()
    if block_format.lineHeightType() != QTextBlockFormat.LineHeightTypes.LineDistanceHeight.value:
        return 0
    return max(0, round(block_format.lineHeight()))


class _InterruptGuard:
    """Let an interrupt (``SIGINT``) end a blocking ``QEventLoop``.

    While Qt waits in C++, Python runs no code and so handles no signal. And
    when a callback runs, PyQt prints the ``KeyboardInterrupt`` raised in it
    and drops it. So for the time of the wait, the signal handler only takes
    a note, and a timer wakes Python regularly and quits the loop once the
    note is there. The caller then checks ``interrupted`` and raises.

    The previous handler is back after the ``with`` block. The guard does
    nothing where no handler can be set or put back: outside the main thread,
    if ``SIGINT`` is ignored, or if its handler was not set from Python. In
    nested waits an interrupt ends the outer waits too, because the exception
    of the inner one is lost in the callback that started it.
    """

    _WAKE_UP_MS = 100

    def __init__(self, loop: QEventLoop) -> None:
        self.interrupted = False
        self._loop = loop
        self._previous: Any = None
        self._timer = QTimer()
        self._timer.setInterval(self._WAKE_UP_MS)
        self._timer.timeout.connect(self._on_wake_up)

    def __enter__(self) -> "_InterruptGuard":
        if threading.current_thread() is threading.main_thread():
            previous = signal.getsignal(signal.SIGINT)
            if previous not in (None, signal.SIG_IGN):
                signal.signal(signal.SIGINT, self._on_sigint)
                self._previous = previous
                self._timer.start()
        return self

    def __exit__(self, *_exc_info: Any) -> None:
        self._timer.stop()
        if self._previous is not None:
            signal.signal(signal.SIGINT, self._previous)

    def _on_sigint(self, signum: int, frame: Any) -> None:
        self.interrupted = True
        outer = getattr(self._previous, "__self__", None)
        if isinstance(outer, _InterruptGuard):
            outer._on_sigint(signum, frame)

    def _on_wake_up(self) -> None:
        if self.interrupted:
            self._loop.quit()


# The windows that were closed last. A closed window is still the active one for
# Qt until another gets the focus, and Qt then sends events to both. If Python
# freed the closed one in the middle of that (a key filter runs Python code, so
# the garbage collector can start there), the process would crash.
_recently_closed: deque[QMainWindow] = deque(maxlen=8)


class _BaseUIWindow(QMainWindow):
    """Shared Qt host-window lifecycle for Whispy UI classes.

    This base class centralizes the behavior currently shared by the concrete
    UI windows: QApplication bootstrapping, reuse of a parent host window,
    blocking event-loop handling, and guarded close behavior.
    """

    # Whether Enter is Submit everywhere in this UI, through its key filter.
    # Then Enter also closes the open popup when it goes to the test window,
    # see `InfoWindow.eventFilter()`.
    _enter_submits = False

    def __init__(
        self,
        *,
        blocking: bool = True,
        debug: bool = False,
        parent: Optional["_BaseUIWindow"] = None,
    ) -> None:
        if parent is None:
            ensure_qapplication()

        super().__init__()
        self._host: QMainWindow = self if parent is None else parent._host
        # failed plays, counted on the host: see `_report_failed_play()`
        self._failed_plays: dict[tuple, int] = {}
        self._active_child_loop: Optional[QEventLoop] = None
        self._wait_loop: Optional[QEventLoop] = None
        # set by unblock(): Submit or Continue ended the wait, see `released`
        self._released = False
        # The UI whose content this window shows, from its construction until
        # its unblock(): closing the window ends it, see `_end_shown_ui()`.
        self._shown_ui: Optional["_BaseUIWindow"] = None
        if self._host is not self:
            self._host._shown_ui = self
        # the small window with a hint or a description, see `_show_popup()`
        self._popup: Optional["_BaseUIWindow"] = None
        self._blocking = bool(blocking)
        self._debug = bool(debug)
        self._allow_close = bool(debug)
        # Which screen (monitor) this UI opens on. Concrete UIs overwrite this
        # with the `screen:` key of their merged design/config before showing;
        # ``None`` falls back to the global default from configs/design.yml
        # (and ultimately to the primary screen), see ``_target_screen()``.
        self._screen_setting: object = None

    @staticmethod
    def _is_fullscreen_window_size(window_size: object) -> bool:
        """Return whether the config value requests fullscreen mode."""
        return isinstance(window_size, str) and window_size.strip().lower() == "fullscreen"

    def _target_screen(self) -> QScreen:
        """Return the screen every window of this experiment should open on.

        A host window that is already visible stays on whichever screen it
        currently occupies (so trials reusing a shared host, and popups shown
        over it, never jump to another monitor). Otherwise the configured
        ``screen:`` setting is resolved, falling back to the global default
        from ``configs/design.yml`` and ultimately to the primary screen.
        """
        if self._host.isVisible():
            # Call QWidget.screen() unbound: test UIs (NAFC/ABX/MUSHRA) store
            # their trial dict as `self.screen`, shadowing the Qt method.
            screen = QWidget.screen(self._host)
            if screen is not None:
                return screen

        setting = self._screen_setting
        if setting is None:
            try:
                setting = load_design().get("screen")
            except Exception:
                setting = None
        return resolve_screen(setting)

    def _target_screen_size(self) -> tuple[int, int]:
        """Return the target screen's available width and height."""
        geometry = self._target_screen().availableGeometry()
        return geometry.width(), geometry.height()

    def _resolve_window_size(
        self,
        window_size: object,
        *,
        fallback: tuple[int, int],
        minimum_size: Optional[tuple[int, int]] = None,
    ) -> tuple[int, int, bool]:
        """Resolve config-driven window sizing into concrete dimensions.

        ``window_size`` is ``"fullscreen"`` or a ``[width, height]`` list in
        px. Anything else, and a pair that is not two numbers (``.inf``
        included), gives ``fallback``. A pair larger than the whole virtual
        desktop (all monitors together) is clamped to it, since no part of
        such a window could be shown and Qt cannot take a size beyond its
        ``int`` range; every size that fits on the monitors is kept as given.
        """
        if self._is_fullscreen_window_size(window_size):
            width, height = self._target_screen_size()
            return width, height, True

        width, height = fallback
        if isinstance(window_size, list) and len(window_size) == 2:
            try:
                width = int(window_size[0])
                height = int(window_size[1])
            except (TypeError, ValueError, OverflowError):
                width, height = fallback
            else:
                desktop = self._target_screen().virtualGeometry()
                width = min(width, max(1, desktop.width()))
                height = min(height, max(1, desktop.height()))

        if minimum_size is not None:
            width = max(int(minimum_size[0]), width)
            height = max(int(minimum_size[1]), height)

        return width, height, False

    @staticmethod
    def _resolve_area_size(
        window_size: tuple[int, int],
        area_pct: object,
        *,
        min_size: tuple[int, int],
        reserved: tuple[int, int],
    ) -> tuple[int, int]:
        """Resolve an ``[x%, y%]``-of-window area size into clamped pixels.

        ``area_pct`` is an ``[x_percent, y_percent]`` pair (each clamped to
        0..100); the result is that percentage of the window dimensions. It is
        bounded below by ``min_size`` and above by the window size minus
        ``reserved`` (the space taken by margins / surrounding widgets), so the
        area never collapses or overflows the window. This is the single sizing
        rule shared by every listening test (MUSHRA's rating area and the
        N-AFC/ABX content areas).
        """
        win_w, win_h = int(window_size[0]), int(window_size[1])
        min_w, min_h = int(min_size[0]), int(min_size[1])
        max_w = max(min_w, win_w - int(reserved[0]))
        max_h = max(min_h, win_h - int(reserved[1]))
        try:
            x_pct = max(0.0, min(100.0, float(area_pct[0]))) / 100.0  # type: ignore[index]
            y_pct = max(0.0, min(100.0, float(area_pct[1]))) / 100.0  # type: ignore[index]
        except Exception:
            # Not an [x%, y%] pair (a mapping, a string, a number, ...):
            # fill the window, bounded as above, instead of raising.
            x_pct = y_pct = 1.0
        width = max(min_w, min(max_w, int(win_w * x_pct)))
        height = max(min_h, min(max_h, int(win_h * y_pct)))
        return width, height

    @staticmethod
    def _resolve_vertical_offsets(
        window_height: int,
        area_height: int,
        top_share: float,
        *,
        reserved: int,
        max_drop: int = 24,
    ) -> tuple[int, int]:
        """Split the free window height around a content area.

        The free height is what the window has left after the content area
        and ``reserved`` (the outer margins). ``top_share`` (0..1) of it goes
        above the content area. The content box may then extend downward by
        up to ``max_drop`` px, so the progress bar at its bottom edge sits a
        little lower, but only into the free height that the top offset
        leaves. The sum ``reserved + top_offset + area_height + drop`` is thus
        never more than ``window_height`` (given an area that fits the
        window, which ``_resolve_area_size`` ensures), and a fullscreen host
        is never forced to grow. This is the single placement rule shared by
        N-AFC, ABX and scale testing.

        Returns
        -------
        tuple of int
            ``(top_offset, drop)`` in px.
        """
        free = max(0, int(window_height) - int(reserved) - int(area_height))
        share = min(1.0, max(0.0, float(top_share)))
        top_offset = min(free, round(share * free))
        drop = min(int(max_drop), free - top_offset)
        return top_offset, max(0, drop)

    def _move_host_to_screen(
        self, screen: QScreen, center: Optional[QPoint] = None,
    ) -> None:
        """Associate the host window with ``screen`` and center it there.

        ``center`` (global coordinates) replaces the center of the screen's
        available geometry, for example to center a popup on the window that
        opened it. The top-left corner is clamped into the screen's available
        geometry so the window (and its title bar) always stays reachable,
        even when it is larger than the target screen.
        """
        host = self._host
        try:
            # Associate the widget with the screen so the native window is
            # created there (must happen before the first show to be reliable).
            host.setScreen(screen)
        except Exception:
            pass
        handle = host.windowHandle()
        if handle is not None and handle.screen() is not screen:
            try:
                handle.setScreen(screen)
            except Exception:
                pass

        available = screen.availableGeometry()
        frame = host.frameGeometry()
        frame.moveCenter(available.center() if center is None else center)
        x = max(available.left(),
                min(frame.left(), available.right() - frame.width() + 1))
        y = max(available.top(),
                min(frame.top(), available.bottom() - frame.height() + 1))
        host.move(x, y)

    def _show_host_window(
        self,
        *,
        width: Optional[int] = None,
        height: Optional[int] = None,
        fullscreen: bool = False,
        background_color = None,
    ) -> None:
        """Show and activate the host window using the resolved presentation mode.

        The window is always placed on the configured target screen (see
        ``_target_screen()``) so every window of one experiment opens on the
        same monitor, instead of wherever the OS last remembered a window.
        """
        if width is not None and height is not None:
            self._host.resize(width, height)

        # Set window background color
        if background_color:
            self._host.setStyleSheet(f"background-color: {background_color};")

        screen = self._target_screen()
        # Place the window on the target screen while it is still hidden;
        # fullscreen then engages on that screen.
        self._move_host_to_screen(screen)

        if fullscreen:
            self._host.showFullScreen()
            # Failsafe: if the platform still put the fullscreen window on
            # another screen, reassign it via the native window handle (which
            # moves fullscreen windows in Qt 6). Never move() a fullscreen
            # window - that can drop it out of fullscreen on macOS.
            handle = self._host.windowHandle()
            if handle is not None and handle.screen() is not screen:
                try:
                    handle.setScreen(screen)
                except Exception:
                    pass
        else:
            self._host.show()
            # Failsafe: some window managers restore a remembered position on
            # another monitor during show; re-pin after the window exists.
            # (QWidget.screen() unbound: `self.screen` may be the trial dict.)
            if QWidget.screen(self._host) is not screen:
                self._move_host_to_screen(screen)

        self._host.raise_()
        self._host.activateWindow()

    def disable_close_button(self) -> None:
        """Hide the native close button for top-level windows."""
        if self._host is self:
            self.setWindowFlag(Qt.WindowType.WindowCloseButtonHint, False)

    @property
    def released(self) -> bool:
        """Whether Submit or Continue ended this window's wait.

        ``True`` once :meth:`unblock` was called. ``False`` while the window
        waits, and also after :meth:`wait_until_closed` returned because the
        window was closed or was not open: then the participant answered
        nothing, and a caller must not read the results as an answer.
        """
        return self._released

    def wait_until_closed(self) -> bool:
        """Block until the shared host window is closed or explicitly unblocked.

        Returns
        -------
        bool
            ``True`` if :meth:`unblock` ended the wait (see :attr:`released`),
            ``False`` if the window was closed or was not open.

        Raises
        ------
        KeyboardInterrupt
            If the wait was interrupted (the stop button of a notebook,
            Ctrl+C). The window is closed first, also a shared host: a
            participant cannot close it, and the code that would close it
            does not run after the interrupt.
        """
        if not self._host.isVisible():
            return self._released

        if self._wait_loop is None:
            self._wait_loop = QEventLoop(self._host)

        self._host._active_child_loop = self._wait_loop
        with _InterruptGuard(self._wait_loop) as guard:
            self._wait_loop.exec()
        if guard.interrupted:
            try:
                self.close()
            except Exception:
                pass
            raise KeyboardInterrupt
        return self._released

    def unblock(self) -> None:
        """End the trial, mark the wait as released and quit its event loop."""
        self._end_trial()
        if self._host._shown_ui is self:
            self._host._shown_ui = None
        self._released = True
        if self._wait_loop is not None and self._wait_loop.isRunning():
            self._wait_loop.quit()

    def _end_trial(self) -> None:
        """Stop everything of this UI that goes on without its window.

        Called when Submit or Continue ends the trial (``unblock()``) and when
        its window closes, also a shared host (``_end_shown_ui()``). A UI with
        timers or an application-level key filter extends this method; it can
        run more than once.
        """
        self._stop_stimuli_playback()
        self._close_popup()

    def _show_popup(self, info_text: str, *, fontsize: int, fontcolor: str) -> None:
        """Show a small non-blocking window over this one.

        A screen has one popup at most: the same text again brings the open
        popup to the front, another text replaces it. It closes when the
        trial ends, so it never covers the next screen, and Enter closes it
        like its Continue button. All other keys still go to the trial.
        """
        from .info_window import InfoWindow  # it imports this module

        popup = self._popup
        if (popup is not None and popup.isVisible()
                and popup._info_text == info_text):
            popup.raise_()
            popup.activateWindow()
            return
        self._close_popup()
        self._popup = InfoWindow(
            info_text=info_text, fontsize=fontsize, fontcolor=fontcolor,
            blocking=False, screen_of=self)
        # Installed after the filter of the trial, so it gets the keys first.
        QApplication.instance().installEventFilter(self._popup)

    def _close_popup(self) -> None:
        """Close the popup of this window, if it is open."""
        popup, self._popup = self._popup, None
        if popup is not None and popup.isVisible():
            popup.close()

    def _end_shown_ui(self) -> None:
        """End the UI that still waits for its answer in this window.

        This covers every way a trial in a shared host can stop without a
        submit: an error or an interrupt closes the host, and the trial, which
        is no visible window itself, gets no close event.
        """
        shown, self._shown_ui = self._shown_ui, None
        if shown is None:
            return
        try:
            shown._end_trial()
        except Exception:  # an error may have left it half built
            pass

    def _stop_stimuli_playback(self) -> None:
        """Stop ongoing stimulus playback, if this UI has a handler (failsafe).

        No stimulus from a finished trial may keep playing into the next
        screen or past the end of the experiment.
        """
        handler = getattr(self, "stimuli_handler", None)
        if handler is None:
            return
        try:
            handler.stop()
        except Exception:
            pass

    def _play_stimulus(self, stim_id: Any) -> None:
        """Play a stimulus for a test UI; a failure never propagates.

        An error here would raise inside a Qt slot with a participant seated.
        The participant sees nothing and can finish the screen, but the
        experimenter gets a message in the notebook, also without ``debug``.
        """
        try:
            self.stimuli_handler.play(stim_id)
        except Exception as exc:
            try:
                self._report_failed_play(stim_id, exc)
            except Exception:  # e.g. no usable stderr
                pass

    def _report_failed_play(self, stim_id: Any, exc: Exception) -> None:
        """Print which stimulus could not be played, on which screen and why.

        The same failure again in the same window (a whole run) is only
        counted, and printed at the 10th, 100th, ... time, so that a device
        that plays nothing does not flood the notebook.
        """
        reason = f"{type(exc).__name__}: {exc}"
        counts = self._host._failed_plays
        key = (id(self.stimuli_handler), repr(stim_id), reason)
        counts[key] = count = counts.get(key, 0) + 1
        if str(count).strip("0") != "1":  # not 1, 10, 100, ...
            return

        trial = getattr(self, "screen", None)  # the trial dict of a test UI
        progress = trial.get("progress") if isinstance(trial, dict) else None
        where = ""
        if isinstance(progress, dict) and "current" in progress:
            where = f" on screen {progress['current']}"
        times = "" if count == 1 else f" ({count} times now)"
        print(f"WARNING: stimulus {stim_id!r} could not be played{where}"
              f"{times}, the participant heard nothing. {reason}",
              file=sys.stderr, flush=True)

    def close(self) -> None:  # type: ignore[override]
        """Close the host OS window. Must be called explicitly by the caller."""
        self._host._allow_close = True
        # Qt sends no close event to a host that is closed already, but an
        # unanswered trial may have been built in it since.
        self._host._end_shown_ui()
        QMainWindow.close(self._host)

    def closeEvent(self, event: QCloseEvent) -> None:
        """Guard closing and release any nested blocking loops."""
        if not self._allow_close:
            event.ignore()
            return

        if self not in _recently_closed:
            _recently_closed.append(self)
        self._end_trial()
        self._end_shown_ui()
        if self._active_child_loop is not None and self._active_child_loop.isRunning():
            self._active_child_loop.quit()
        if self._wait_loop is not None and self._wait_loop.isRunning():
            self._wait_loop.quit()

        super().closeEvent(event)
