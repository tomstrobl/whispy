from __future__ import annotations

import os
import re
from typing import Any, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from whispy.utils import load_design, read_config
from whispy.utils._markdown import format_markdown

from .base import _BaseUIWindow, style_qpushbutton
from .info_window import InfoWindow

# Directory containing this file.
# Required for loading the default participant_id config.
FILEPATH = os.path.dirname(os.path.abspath(__file__))
_DEFAULT_CONFIG = os.path.join(
    FILEPATH, "..", "..", "configs", "participant_id.yml")


class ParticipantID(_BaseUIWindow):
    """Prompt once for a participant ID before the experiment starts.

    A single text field is shown by default. If the config defines a ``fields:``
    list, one labeled text field is shown per entry and the id is the answers
    joined by ``separator`` — e.g. first letters of names plus a birthday digit
    build an anonymous code. The id is returned by :meth:`get_id`, e.g. to pass
    as ``participant_id=`` to :func:`whispy.utils.save_results` (which bakes it
    into the result file name). Like the other whispy UIs the look is inherited
    from ``configs/design.yml`` and may be overridden under the ``ui:`` block of
    ``configs/participant_id.yml``.

    The full experiment notebooks show this window after the welcome screen
    and before the consent questionnaire, so the id is separate from the
    consent answers. Check the config in the setup cell with
    :func:`check_participant_id`.

    Parameters
    ----------
    participant_id_config : str, os.PathLike, dict or None, optional
        The config: a YAML path or an already-loaded dict. If ``None``, the
        default ``configs/participant_id.yml`` is used.
    blocking : bool, optional
        If ``True``, block until a valid id is submitted.
    debug : bool, optional
        If ``False``, the native close button is disabled and the window can
        only be left by submitting a valid id (empty / malformed ids are
        rejected). If ``True`` validation is skipped.
    parent : QMainWindow, optional
        If provided, reuse the host window instead of creating a new one.
    """

    def __init__(
        self,
        *,
        participant_id_config: Any = None,
        blocking: bool = True,
        debug: bool = False,
        parent: Optional[QMainWindow] = None,
    ) -> None:
        super().__init__(blocking=bool(blocking), debug=bool(debug), parent=parent)

        if participant_id_config is None:
            participant_id_config = _DEFAULT_CONFIG
        cfg = read_config(participant_id_config)
        cfg = cfg if isinstance(cfg, dict) else {}
        # The global theme from configs/design.yml is the base; the per-UI
        # `ui:` block only overrides wording, window size, or individual colors.
        self._ui_cfg = load_design(cfg.get("ui"))
        self._screen_setting = self._ui_cfg.get("screen")

        self._participant_id: Optional[str] = None
        self._info_window: Optional[InfoWindow] = None
        self._resolve_config()

        if parent is None:
            self.setWindowTitle("")
            if not self._debug:
                self.disable_close_button()

        window_size = self._ui_cfg.get("window_size", [640, 320])
        self._window_width, self._window_height, self._fullscreen = self._resolve_window_size(
            window_size, fallback=(640, 320), minimum_size=(360, 200))

        self._build_ui()

        if parent is None:
            # Grow the window to fit the content if the configured size is too
            # small, and stop it being resized smaller than the content (which
            # would clip the prompt / submit button).
            if not self._fullscreen:
                min_w, min_h = self._content_min_size
                self._window_width = max(self._window_width, min_w)
                self._window_height = max(self._window_height, min_h)
                self._host.setMinimumSize(min_w, min_h)
            self._show_host_window(
                width=self._window_width, height=self._window_height,
                fullscreen=self._fullscreen,
                background_color=self._background_color)

        if blocking:
            self.wait_until_closed()

    # ------------------------------------------------------------------ setup
    def _resolve_config(self) -> None:
        """Read all UI config values once into named attributes."""
        ui = self._ui_cfg
        self._fontcolor = str(ui.get("fontcolor", "#2b2f38"))
        self._background_color = str(ui.get("window_background_color", "#eef1f7"))
        self._response_color = str(ui.get("response_boxes_color", "#ffffff"))
        self._input_text_color = str(ui.get("button_text_color", "#2b3550"))
        self._prompt = str(ui.get("prompt", "Please enter the participant ID:"))
        self._placeholder = str(ui.get("placeholder", ""))
        self._submit_button_text = str(ui.get("submit_button_text", "Start"))
        # Optional regex the id must fully match; empty accepts any non-empty id.
        self._pattern = str(ui.get("pattern", "") or "")
        self._invalid_hint = str(ui.get(
            "invalid_hint", "Please enter a valid participant ID."))
        self._task_fontsize = max(1, int(ui.get("task_fontsize", 16)))
        # Optional multi-part id: a list of ``{prompt, placeholder, pattern}``.
        # When given, one labeled text field is shown per entry and the id is the
        # answers joined by ``separator`` (so e.g. first letters + a digit build
        # an anonymous code). Without it, a single field is shown using the
        # top-level ``prompt``/``placeholder``/``pattern``.
        fields = ui.get("fields")
        self._fields = fields if isinstance(fields, list) and fields else None
        self._separator = str(ui.get("separator", ""))

    def _build_ui(self) -> None:
        """Build the central widget: prompt, text field, submit button.

        The widgets are added directly to the window-filling layout (with top /
        bottom stretches to center them vertically). A word-wrapped label nested
        in a centered, size-hint-constrained widget is computed for the wrong
        width by Qt and gets clipped, so we avoid that nesting here — the same
        pattern the NAFC/ABX prompts use.
        """
        container = QWidget(self)
        container.setStyleSheet(f"background-color: {self._background_color};")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        layout.addStretch(1)

        # Heading (the top-level prompt). Bold when it sits above several fields.
        heading = QLabel(format_markdown(self._prompt), container)
        heading.setTextFormat(Qt.TextFormat.MarkdownText)
        heading.setWordWrap(True)
        heading.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        heading.setStyleSheet(f"color: {self._fontcolor};")
        heading.setFont(QFont("Helvetica", self._task_fontsize,
                              QFont.Weight.Bold if self._fields else QFont.Weight.Normal))
        # Fills the full width, so word-wrap height is measured correctly.
        layout.addWidget(heading)

        # One text field per id part (multi-field), or a single field.
        self._inputs: list[QLineEdit] = []
        if self._fields:
            field_fontsize = max(1, self._task_fontsize - 2)
            for field in self._fields:
                fp = field.get("prompt") if isinstance(field, dict) else None
                if fp:
                    fl = QLabel(format_markdown(str(fp)), container)
                    fl.setTextFormat(Qt.TextFormat.MarkdownText)
                    fl.setWordWrap(True)
                    fl.setAlignment(Qt.AlignmentFlag.AlignHCenter)
                    fl.setStyleSheet(f"color: {self._fontcolor};")
                    fl.setFont(QFont("Helvetica", field_fontsize))
                    layout.addWidget(fl)
                placeholder = field.get("placeholder", "") if isinstance(field, dict) else ""
                inp = self._make_input(str(placeholder))
                layout.addWidget(inp, alignment=Qt.AlignmentFlag.AlignHCenter)
                self._inputs.append(inp)
        else:
            inp = self._make_input(self._placeholder)
            layout.addWidget(inp, alignment=Qt.AlignmentFlag.AlignHCenter)
            self._inputs.append(inp)

        # Enter moves to the next field, and submits from the last one.
        for earlier, later in zip(self._inputs, self._inputs[1:]):
            earlier.returnPressed.connect(later.setFocus)
        self._inputs[-1].returnPressed.connect(self._on_submit_clicked)

        self._submit_button = QPushButton(self._submit_button_text, container)
        style_qpushbutton(
            self._submit_button, self._task_fontsize,
            self._ui_cfg.get("button_text_color", "#2b3550"),
            self._ui_cfg.get("button_background_color", "#ffffff"),
            self._ui_cfg.get("button_border_radius", "8px"),
            self._ui_cfg.get("button_hover_background_color"),
            self._ui_cfg.get("button_border_color"),
        )
        self._submit_button.clicked.connect(self._on_submit_clicked)
        layout.addWidget(self._submit_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch(1)

        self._host.setCentralWidget(container)
        self._inputs[0].setFocus()

        # Remember the size the content needs (incl. margins) so the window can
        # be grown to fit it. Without this a small configured window clips the
        # prompt and submit button on high-DPI screens or with large fonts.
        container.adjustSize()
        hint = container.sizeHint()
        self._content_min_size = (hint.width(), hint.height())

    def _make_input(self, placeholder: str) -> QLineEdit:
        """Create a styled, fixed-width text field for one id part."""
        inp = QLineEdit(self)
        if placeholder:
            inp.setPlaceholderText(placeholder)
        inp.setStyleSheet(
            f"QLineEdit {{ background-color: {self._response_color};"
            f" color: {self._input_text_color}; border: 1px solid {self._fontcolor};"
            f" border-radius: 6px; padding: 6px 8px; }}"
        )
        inp.setFont(QFont("Helvetica", self._task_fontsize))
        inp.setFixedWidth(280)
        return inp

    # --------------------------------------------------------------- handlers
    def _on_submit_clicked(self) -> None:
        """Validate every field and finish, or show a hint if invalid."""
        parts = [inp.text().strip() for inp in self._inputs]

        if not self._debug:
            # every field is required
            if any(part == "" for part in parts):
                self._show_invalid_hint()
                return
            # optional per-field pattern (multi-field) or overall pattern (single)
            if self._fields:
                patterns = [field.get("pattern") if isinstance(field, dict) else None
                            for field in self._fields]
            else:
                patterns = [self._pattern]
            if not all(_matches(pattern, part)
                       for pattern, part in zip(patterns, parts)):
                self._show_invalid_hint()
                return

        self._participant_id = self._separator.join(parts)

        # Standalone window: close it so the simple `ParticipantID().get_id()`
        # usage leaves no lingering window. When a host is reused, just unblock.
        if self._host is self:
            self._released = True
            self.close()
        else:
            self.unblock()

    def _show_invalid_hint(self) -> None:
        """Pop up a non-blocking reminder to enter a valid id."""
        self._info_window = InfoWindow(
            info_text=self._invalid_hint,
            fontsize=self._task_fontsize,
            fontcolor=self._fontcolor,
            blocking=False,
            screen_of=self,
        )

    def get_id(self) -> Optional[str]:
        """Return the submitted participant id (``None`` if none was entered)."""
        return self._participant_id


def _matches(pattern: object, text: str) -> bool:
    """Return whether ``text`` fully matches ``pattern``.

    No pattern accepts every text. A pattern that is not a valid regular
    expression accepts every text too: :func:`check_participant_id` reports it
    before the experiment, and at run time it must not stop the participant.
    """
    pattern = str(pattern or "")
    if not pattern:
        return True
    try:
        return re.fullmatch(pattern, text) is not None
    except re.error:
        return True


def check_participant_id(participant_id_config: Any = None) -> None:
    """Check a participant id config before any window is opened.

    Call it in the setup cell of a notebook, so that a mistake in the config
    stops the notebook before the participant sees anything.

    Parameters
    ----------
    participant_id_config : str, os.PathLike, dict or None, optional
        The config, as given to ``ParticipantID``: a YAML path or an
        already-loaded dict. If ``None``, the default
        ``configs/participant_id.yml`` is checked.

    Raises
    ------
    ValueError
        One error that lists every problem found: a ``ui:`` block or a
        ``fields:`` entry that is not a mapping, a ``fields:`` value that is
        not a list, and a ``pattern`` that is not a valid regular expression.
    """
    if participant_id_config is None:
        participant_id_config = _DEFAULT_CONFIG
    cfg = read_config(participant_id_config)
    if not isinstance(cfg, dict):
        raise ValueError(
            f"Participant id config {participant_id_config}: must be a mapping.")

    problems: list[str] = []
    ui = cfg.get("ui")
    if ui is None:
        ui = {}
    elif not isinstance(ui, dict):
        problems.append("`ui:` must be a mapping of settings.")
        ui = {}

    patterns = {"`ui: pattern`": ui.get("pattern")}
    fields = ui.get("fields")
    if fields is not None and not isinstance(fields, list):
        problems.append("`ui: fields` must be a list with one entry for each text field.")
        fields = None
    for number, field in enumerate(fields or [], start=1):
        if not isinstance(field, dict):
            problems.append(
                f"`ui: fields`, entry {number}: must be a mapping (`prompt`, `pattern`).")
            continue
        patterns[f"`ui: fields`, entry {number}: `pattern`"] = field.get("pattern")
    for where, pattern in patterns.items():
        if pattern in (None, ""):
            continue
        try:
            re.compile(str(pattern))
        except re.error as error:
            problems.append(
                f"{where} is not a valid regular expression ({error}): {pattern!r}.")

    if problems:
        raise ValueError(
            f"Participant id config {participant_id_config}:\n- "
            + "\n- ".join(problems))
