from __future__ import annotations

import weakref
from typing import Optional, Union

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget

from whispy.utils import load_design

from .base import _BaseUIWindow


# The host that a later one replaces, see `_replace_open_host()`. A weak
# reference: it must not keep a window, its last screen and its sounds alive.
_open_host: Optional[weakref.ref[ExperimentHost]] = None


class ExperimentHost(_BaseUIWindow):
    """Persistent window hosting every screen of one experiment.

    Open the host once at the start of a full experiment and pass it as
    ``parent=`` to every UI shown afterwards (``InfoWindow``,
    ``Questionnaire``, ``DragAndDropMUSHRA``, ``NAFC``, ``ABX``,
    ``ScaleTest``). Each UI then swaps its content into this window instead
    of opening (and closing) an OS window of its own, so the participant
    never sees the desktop between two screens. Call ``close()`` once after
    the last screen. It also ends a trial that is still shown in the window.
    An interrupt of the notebook while a screen waits closes the window too.

    A new host closes the one that is still open, for example when the welcome
    cell of a notebook is run again: nothing in the notebook could close the
    earlier window any more. A screen that waits in the earlier window ends
    without an answer, as with ``close()``.

    Parameters
    ----------
    design : str or dict, optional
        Overrides for the global theme (``configs/design.yml``) — a YAML
        path or an already-loaded dict, merged the same way every UI merges
        its design. The host uses the ``window_background_color``,
        ``window_size`` and ``screen`` keys.
    debug : bool, optional
        If ``False`` (the default), the native close button is disabled and
        the window can only be closed by calling ``close()``.
    replace_open : bool, optional
        If ``True`` (the default), close the host that is still open once this
        one is visible. ``False`` is for a window that its own code always
        closes again, such as the one of a run function without ``parent``: it
        leaves the open host alone, and a later host does not close it.
    """

    def __init__(
        self,
        *,
        design: Optional[Union[str, dict]] = None,
        debug: bool = False,
        replace_open: bool = True,
    ) -> None:
        super().__init__(blocking=False, debug=bool(debug))

        cfg = load_design(design)
        self._screen_setting = cfg.get("screen")
        background_color = str(cfg.get("window_background_color", "#2b2b2b"))

        self.setWindowTitle("")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        if not debug:
            self.disable_close_button()

        # Blank, theme-colored content shown until the first UI swaps its
        # own central widget in.
        placeholder = QWidget()
        placeholder.setStyleSheet(f"background-color: {background_color};")
        self.setCentralWidget(placeholder)

        width, height, fullscreen = self._resolve_window_size(
            cfg.get("window_size", "fullscreen"),
            fallback=(1000, 700),
            minimum_size=(400, 300),
        )
        self._show_host_window(
            width=width,
            height=height,
            fullscreen=fullscreen,
            background_color=background_color,
        )
        if replace_open:
            self._replace_open_host()

    def _replace_open_host(self) -> None:
        """Close the host that is still open, now that this one covers it.

        In this order the desktop does not show between the two, and Qt does
        not see its last window close, which can end the application.
        """
        global _open_host
        previous = _open_host() if _open_host is not None else None
        _open_host = weakref.ref(self)
        if previous is None:
            return
        try:
            previous.close()
        except RuntimeError:  # Qt has deleted the window already
            pass
