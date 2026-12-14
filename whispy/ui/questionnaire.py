from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Any, Optional

import pandas
from PyQt6.QtCore import QLocale, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QValidator
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from whispy.utils import load_design, read_config
from whispy.utils._markdown import format_markdown

from .base import _BaseUIWindow, style_qpushbutton
from .info_window import InfoWindow

# Directory containing this file.
# Required for loading the default questionnaire config.
FILEPATH = os.path.dirname(os.path.abspath(__file__))


@dataclass
class _QuestionEntry:
    section: str
    widget: _BaseQuestionWidget


class Questionnaire(_BaseUIWindow):
    """Config-driven questionnaire UI.

    Parameters
    ----------
    questionnaire : str or dict, optional
        The questionnaire config (its ``ui:`` and ``questionnaire:`` blocks
        are used) — a YAML path or an already-loaded dict. If ``None``, the
        default ``configs/questionnaires/questionnaire.yml`` file is used.
    blocking : bool, optional
        If ``True``, block execution until the window is closed.
    debug : bool, optional
        If ``False``, the window close button is disabled and the questionnaire
        can only be closed via Continue after all required answers are
        provided.
    parent : QMainWindow, optional
        If provided, reuse that UI's host window instead of opening a new one
        (the host's central widget is swapped in place).
    """

    def __init__(self,
                 *,
                 questionnaire: Optional[str] = None,
                 blocking: Optional[bool] = True,
                 debug: Optional[bool] = False,
                 parent: Optional[QMainWindow] = None) -> None:
        super().__init__(blocking=bool(blocking), debug=bool(debug), parent=parent)

        if questionnaire is None:
            questionnaire = os.path.join(
                FILEPATH, "..", "..", "configs", "questionnaires", "questionnaire.yml")

        cfg = read_config(questionnaire)
        if not isinstance(cfg, dict):
            raise ValueError("Questionnaire config must be a mapping.")

        # The global theme from configs/design.yml is the base; the per-UI
        # `ui:` block only overrides layout/sizing (and optionally colors).
        self._ui_cfg = load_design(cfg.get("ui"))
        self._screen_setting = self._ui_cfg.get("screen")
        self._questionnaire_cfg = cfg.get("questionnaire", [])
        if not isinstance(self._questionnaire_cfg, list):
            raise ValueError("The 'questionnaire' key must be a list.")

        self._continue_info_window: Optional[InfoWindow] = None

        if parent is None:
            self.setWindowTitle("")
            if not debug:
                self.disable_close_button()

        container = QWidget()
        container.setStyleSheet(
            f"background-color: {self._ui_cfg['window_background_color']};"
        )
        layout = QVBoxLayout(container)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.main = _QuestionnaireMain(self._questionnaire_cfg, self._ui_cfg, parent=container)
        self.main.continueClicked.connect(self._on_continue_clicked)
        layout.addWidget(self.main, alignment=Qt.AlignmentFlag.AlignHCenter)

        self._host.setCentralWidget(container)

        window_width, window_height, fullscreen = self._apply_window_size()
        if parent is None:
            self._show_host_window(
                width=window_width,
                height=window_height,
                fullscreen=fullscreen,
            )

        if blocking:
            self.wait_until_closed()

    def _apply_window_size(self) -> tuple[int, int, bool]:
        window_size = self._ui_cfg["window_size"]
        width, height, fullscreen = self._resolve_window_size(
            window_size,
            fallback=(1000, 700),
            minimum_size=(400, 300),
        )
        self._apply_questionnaire_size(width, height)
        return width, height, fullscreen

    def _apply_questionnaire_size(self, window_width: int, window_height: int) -> None:
        questionnaire_size = self._ui_cfg["questionnaire_size"]
        if not isinstance(questionnaire_size, list) or len(questionnaire_size) != 2:
            return

        x_pct = max(0.0, min(100.0, float(questionnaire_size[0]))) / 100.0
        y_pct = max(0.0, min(100.0, float(questionnaire_size[1]))) / 100.0

        min_w, min_h = 320, 240
        max_w = max(min_w, int(window_width) - 28)
        max_h = max(min_h, int(window_height) - 28)

        target_w = max(min_w, min(max_w, int(window_width * x_pct)))
        target_h = max(min_h, min(max_h, int(window_height * y_pct)))
        self.main.setFixedSize(target_w, target_h)

    def _on_continue_clicked(self) -> None:

        # check if questionnaire is complete
        missing = self.main.get_missing_required_labels()

        if missing and not self._debug:
            font_size = max(1, int(self._ui_cfg["question_fontsize"]))
            font_color = str(self._ui_cfg["fontcolor"])
            preview = "\n".join(f"- {label}" for label in missing[:8])
            if len(missing) > 8:
                preview += f"\n- ... and {len(missing) - 8} more"
            self._continue_info_window = InfoWindow(
                info_text=(
                    "Please answer all required questions before continuing.\n"
                    f"Missing answers:\n{preview}"
                ),
                fontsize=font_size,
                fontcolor=font_color,
                blocking=False,
                screen_of=self,
            )
            return

        # Quit the blocking loop so the caller regains control.
        # The window stays open; caller must call .close() explicitly.
        self.unblock()

    def get_results(self) -> pandas.DataFrame:
        """Return the questionnaire responses as a data frame.

        Returns
        -------
        pandas.DataFrame
            A data frame with one row per question containing the section,
            question identifier, prompt, type, required flag, and answer.
        """
        return self.main.collect_results()

class _QuestionnaireMain(QWidget):
    continueClicked = pyqtSignal()

    def __init__(self, questionnaire_cfg: list[dict[str, Any]], ui_cfg: dict[str, Any], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._ui_cfg = ui_cfg
        self._entries: list[_QuestionEntry] = []

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(10)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)

        content = QWidget(scroll)
        form_layout = QVBoxLayout(content)
        form_layout.setContentsMargins(8, 8, 8, 8)
        form_layout.setSpacing(max(2, int(ui_cfg["question_spacing"])))

        section_font_size = max(1, int(ui_cfg["section_fontsize"]))
        question_font_size = max(1, int(ui_cfg["question_fontsize"]))
        font_color = QColor(str(ui_cfg["fontcolor"])).name()
        response_color = QColor(str(ui_cfg["response_boxes_color"])).name()
        enumerate_enabled = bool(ui_cfg["enumerate"]) if "enumerate" in ui_cfg else False

        section_font = QFont("Helvetica", section_font_size, QFont.Weight.Bold)

        for section_idx, section_cfg in enumerate(questionnaire_cfg, start=1):
            if not isinstance(section_cfg, dict):
                continue

            section_id = str(section_cfg.get("section", ""))
            section_prompt = str(section_cfg.get("prompt", section_id))
            section_label_text = f"{section_idx}. {section_prompt}" if enumerate_enabled else section_prompt
            questions = section_cfg.get("questions", [])
            if not isinstance(questions, list):
                continue

            section_label = QLabel(section_label_text, content)
            section_label.setFont(section_font)
            section_label.setWordWrap(True)
            section_label.setTextFormat(Qt.TextFormat.MarkdownText)
            section_label.setText(format_markdown(section_label_text))
            section_label.setStyleSheet(f"color: {font_color};")
            form_layout.addWidget(section_label)

            for question_idx, question_cfg in enumerate(questions, start=1):
                if not isinstance(question_cfg, dict):
                    continue

                question_cfg_for_widget = dict(question_cfg)
                prompt_text = str(question_cfg_for_widget.get("prompt", ""))
                if enumerate_enabled:
                    prompt_text = f"{section_idx}.{question_idx} {prompt_text}"
                question_cfg_for_widget["prompt"] = prompt_text

                widget = _create_question_widget(
                    question_cfg_for_widget,
                    ui_cfg,
                    question_font_size,
                    font_color,
                    response_color,
                    content,
                )
                form_layout.addWidget(widget)
                self._entries.append(_QuestionEntry(section=section_id, widget=widget))

            form_layout.addSpacing(max(0, int(ui_cfg["section_spacing"])))

        form_layout.addStretch(1)

        self._wire_dependencies()

        scroll.setWidget(content)
        root_layout.addWidget(scroll)

        controls = QHBoxLayout()
        controls.addStretch(1)
        self.continue_button = QPushButton("Continue", self)
        style_qpushbutton(
            self.continue_button, question_font_size,
            ui_cfg.get("button_text_color", "#2b3550"),
            ui_cfg.get("button_background_color", "#ffffff"),
            ui_cfg.get("button_border_radius", "8px"),
            ui_cfg.get("button_hover_background_color"),
            ui_cfg.get("button_border_color"),
        )
        self.continue_button.clicked.connect(self.continueClicked)
        controls.addWidget(self.continue_button)
        root_layout.addLayout(controls)

    def _wire_dependencies(self) -> None:
        """Show/hide questions that declare a `depends_on` on another answer."""
        widgets_by_id = {entry.widget.question_id: entry.widget for entry in self._entries}

        for entry in self._entries:
            depends_on = entry.widget.depends_on
            if depends_on is None:
                continue

            controller = widgets_by_id.get(depends_on["question"])
            if controller is None:
                # Unknown controller id: leave the question visible.
                continue

            dependent = entry.widget

            def update(_=None, controller=controller, dependent=dependent, depends_on=depends_on) -> None:
                satisfied = (
                    controller.is_active()
                    and _dependency_satisfied(controller.get_answer(), depends_on["values"])
                )
                dependent.set_dependency_active(satisfied)

            controller.answerChanged.connect(update)
            update()

    def get_missing_required_labels(self) -> list[str]:
        missing: list[str] = []
        for entry in self._entries:
            widget = entry.widget
            if widget.is_active() and widget.required and not widget.is_answered():
                missing.append(widget.prompt)
        return missing

    def collect_results(self) -> pandas.DataFrame:
        rows: list[dict[str, Any]] = []
        for entry in self._entries:
            rows.append(
                {
                    "section": entry.section,
                    "question": entry.widget.question_id,
                    "prompt": entry.widget.prompt,
                    "type": entry.widget.question_type,
                    "required": entry.widget.required,
                    "answer": entry.widget.get_answer() if entry.widget.is_active() else None,
                }
            )
        return pandas.DataFrame(rows)


class _BaseQuestionWidget(QWidget):

    # Emitted whenever the answer changes, so dependent questions can update
    # their visibility (see `depends_on`).
    answerChanged = pyqtSignal()

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)

        self._cfg = question_cfg
        self.question_id = str(question_cfg.get("question", ""))
        self.prompt = str(question_cfg.get("prompt", self.question_id))
        self.question_type = str(question_cfg.get("type", ""))
        self.required = bool(question_cfg.get("required", False))
        self.depends_on = _parse_depends_on(question_cfg.get("depends_on"))
        self._dependency_active = True
        self._ui_cfg = ui_cfg
        self._font_color = font_color
        self._response_color = response_color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.prompt_label = QLabel(self.prompt, self)
        self.prompt_label.setWordWrap(True)
        self.prompt_label.setTextFormat(Qt.TextFormat.MarkdownText)
        self.prompt_label.setText(format_markdown(self.prompt))
        self.prompt_label.setStyleSheet(f"color: {font_color};")
        self.prompt_label.setFont(QFont("Helvetica", question_font_size))
        layout.addWidget(self.prompt_label)

        self.input_row = QVBoxLayout()
        self.input_row.setContentsMargins(10, 0, 0, 0)
        self.input_row.setSpacing(4)
        layout.addLayout(self.input_row)

    def is_active(self) -> bool:
        """Whether this question is currently shown (its `depends_on` is met)."""
        return self._dependency_active

    def set_dependency_active(self, active: bool) -> None:
        """Show/hide this question based on whether its `depends_on` is met."""
        active = bool(active)
        if active == self._dependency_active:
            return
        self._dependency_active = active
        self.setVisible(active)
        # Propagate so questions depending on this one can re-evaluate.
        self.answerChanged.emit()

    def is_answered(self) -> bool:
        raise NotImplementedError

    def get_answer(self) -> Any:
        raise NotImplementedError


class _TextQuestionWidget(_BaseQuestionWidget):

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

        self.input = QLineEdit(self)
        self.input.setStyleSheet(
            f"background-color: {response_color}; color: {font_color}; border: 1px solid {font_color};"
        )
        self.input.setFixedWidth(_char_width(self.input.font(), int(ui_cfg["width_text_response"])))
        self.input.textChanged.connect(self.answerChanged)
        self.input_row.addWidget(self.input)

    def is_answered(self) -> bool:
        return bool(self.input.text().strip())

    def get_answer(self) -> str:
        return self.input.text().strip()


class _TextBoxQuestionWidget(_BaseQuestionWidget):

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

        self.input = QPlainTextEdit(self)
        self.input.setStyleSheet(
            f"background-color: {response_color}; color: {font_color}; border: 1px solid {font_color};"
        )
        self.input.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self.input.setFixedWidth(_char_width(self.input.font(), int(ui_cfg["width_text_response"])))
        lines = max(1, int(ui_cfg["text_box_number_of_lines"]))
        line_height = QFontMetrics(self.input.font()).lineSpacing()
        self.input.setFixedHeight(int(line_height * lines + 16))
        self.input.textChanged.connect(self.answerChanged)
        self.input_row.addWidget(self.input)

    def is_answered(self) -> bool:
        return bool(self.input.toPlainText().strip())

    def get_answer(self) -> str:
        return self.input.toPlainText().strip()


def _parse_number(text: str, locale: QLocale) -> Optional[float]:
    """Read a typed number, or return ``None`` when it is not one.

    The text is read with the participant's locale first, so ``1.000`` is
    1000 on a German system and ``1,000`` is 1000 on an English one. Text the
    locale cannot read is tried with the C locale (``.`` as the decimal point)
    and then, with exactly one ``,`` and no ``.``, with ``,`` as the decimal
    point, so ``1.5`` and ``1,5`` give 1.5 on every system. Anything else,
    and any value that is not finite, is not a number.
    """
    text = text.strip()
    if not text:
        return None
    candidates = [(locale, text), (QLocale.c(), text)]
    if text.count(",") == 1 and "." not in text:
        candidates.append((QLocale.c(), text.replace(",", ".")))
    for reader, candidate in candidates:
        value, ok = reader.toDouble(candidate)
        if ok and math.isfinite(value):
            return float(value)
    return None


class _NumericValidator(QValidator):
    """Accept exactly the text that :func:`_parse_number` reads as a number.

    Characters that cannot be part of a number are refused while typing;
    any other text that is not (yet) a number is intermediate, so the field
    keeps it and the question counts as not answered.
    """

    def __init__(self, locale: QLocale, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._number_locale = locale
        self._allowed = set("0123456789+-.,") | {
            locale.decimalPoint(),
            locale.groupSeparator(),
            locale.negativeSign(),
            locale.positiveSign(),
        }

    def validate(self, text: str, pos: int):
        if any(char not in self._allowed for char in text):
            return QValidator.State.Invalid, text, pos
        if _parse_number(text, self._number_locale) is None:
            return QValidator.State.Intermediate, text, pos
        return QValidator.State.Acceptable, text, pos


class _NumericQuestionWidget(_BaseQuestionWidget):

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

        self.input = QLineEdit(self)
        self.input.setStyleSheet(
            f"background-color: {response_color}; color: {font_color}; border: 1px solid {font_color};"
        )
        # The field and the stored answer read the text with one rule, so a
        # number the field accepts is exactly the number that is saved.
        self._locale = QLocale()
        self.input.setValidator(_NumericValidator(self._locale, self))
        self.input.setFixedWidth(_char_width(self.input.font(), int(ui_cfg["width_numeric_response"])))
        self.input.textChanged.connect(self.answerChanged)
        self.input_row.addWidget(self.input)

    def _parse_numeric(self) -> Optional[float]:
        return _parse_number(self.input.text(), self._locale)

    def is_answered(self) -> bool:
        return self._parse_numeric() is not None

    def get_answer(self) -> Optional[float]:
        return self._parse_numeric()


class _SingleChoiceQuestionWidget(_BaseQuestionWidget):

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

        options = question_cfg.get("options", [])
        if not isinstance(options, list):
            options = []

        selected_color = QColor(
            str(ui_cfg.get("button_selected_background_color", "#5cb874"))
        ).name()

        self._group = QButtonGroup(self)
        self._buttons: list[QRadioButton] = []
        indicator_size = 14
        for idx, option in enumerate(options):
            text = _as_option_text(option)
            button = QRadioButton(text, self)
            button.setStyleSheet(
                f"QRadioButton {{ color: {font_color}; }}"
                f"QRadioButton::indicator {{ background-color: {response_color}; border: 1px solid {font_color}; border-radius: {indicator_size // 2}px; width: {indicator_size}px; height: {indicator_size}px; }}"
                f"QRadioButton::indicator:checked {{ background-color: {selected_color}; border: 1px solid {font_color}; }}"
            )
            button.setFont(QFont("Helvetica", question_font_size))
            button.setMinimumHeight(max(button.sizeHint().height(), indicator_size + 8))
            self._group.addButton(button, idx)
            self._buttons.append(button)
            self.input_row.addWidget(button)

        self._group.buttonClicked.connect(self.answerChanged)

        self._other_cfg = question_cfg.get("other_question", None)
        self._other_widget: Optional[_BaseQuestionWidget] = None
        if isinstance(self._other_cfg, dict):
            other_prompt = str(self._other_cfg.get("prompt", "Please specify"))
            other_type = str(self._other_cfg.get("type", "text"))
            other_cfg = {
                "question": f"{self.question_id}__other",
                "prompt": other_prompt,
                "type": other_type,
                "required": True,
            }
            self._other_widget = _create_question_widget(
                other_cfg,
                ui_cfg,
                question_font_size,
                font_color,
                response_color,
                self,
            )
            self._other_widget.hide()
            self.input_row.addWidget(self._other_widget)
            self._group.buttonClicked.connect(self._update_other_visibility)

    def _selected_text(self) -> Optional[str]:
        checked = self._group.checkedButton()
        if checked is None:
            return None
        return checked.text()

    def _update_other_visibility(self) -> None:
        if self._other_widget is None or not isinstance(self._other_cfg, dict):
            return

        bind_value = _as_option_text(self._other_cfg.get("other_question_value", ""))
        selected = self._selected_text()
        self._other_widget.setVisible(selected == bind_value)

    def is_answered(self) -> bool:
        selected = self._selected_text()
        if not selected:
            return False

        if self._other_widget is None or not isinstance(self._other_cfg, dict):
            return True

        bind_value = _as_option_text(self._other_cfg.get("other_question_value", ""))
        if selected != bind_value:
            return True

        return self._other_widget.is_answered()

    def get_answer(self) -> Any:
        selected = self._selected_text()
        if selected is None:
            return None

        if self._other_widget is None or not isinstance(self._other_cfg, dict):
            return selected

        bind_value = _as_option_text(self._other_cfg.get("other_question_value", ""))
        if selected != bind_value:
            return selected

        other_answer = self._other_widget.get_answer()
        if _has_value(other_answer):
            return other_answer

        return selected


class _MultipleChoiceQuestionWidget(_BaseQuestionWidget):

    def __init__(
        self,
        question_cfg: dict[str, Any],
        ui_cfg: dict[str, Any],
        question_font_size: int,
        font_color: str,
        response_color: str,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

        options = question_cfg.get("options", [])
        if not isinstance(options, list):
            options = []

        selected_color = QColor(
            str(ui_cfg.get("button_selected_background_color", "#5cb874"))
        ).name()
        indicator_size = 14

        self._checks: list[QCheckBox] = []
        for option in options:
            text = _as_option_text(option)
            checkbox = QCheckBox(text, self)
            checkbox.setStyleSheet(
                f"QCheckBox {{ color: {font_color}; }}"
                f"QCheckBox::indicator {{ background-color: {response_color}; border: 1px solid {font_color}; width: {indicator_size}px; height: {indicator_size}px; }}"
                f"QCheckBox::indicator:checked {{ background-color: {selected_color}; border: 1px solid {font_color}; }}"
            )
            checkbox.setFont(QFont("Helvetica", question_font_size))
            checkbox.toggled.connect(self.answerChanged)
            self._checks.append(checkbox)
            self.input_row.addWidget(checkbox)

    def is_answered(self) -> bool:
        return any(chk.isChecked() for chk in self._checks)

    def get_answer(self) -> list[str]:
        return [chk.text() for chk in self._checks if chk.isChecked()]


def _create_question_widget(
    question_cfg: dict[str, Any],
    ui_cfg: dict[str, Any],
    question_font_size: int,
    font_color: str,
    response_color: str,
    parent: Optional[QWidget] = None,
) -> _BaseQuestionWidget:
    qtype = str(question_cfg.get("type", "")).strip().lower()

    if qtype == "text":
        return _TextQuestionWidget(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)
    if qtype == "text_box":
        return _TextBoxQuestionWidget(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)
    if qtype == "single_choice":
        return _SingleChoiceQuestionWidget(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)
    if qtype == "multiple_choice":
        return _MultipleChoiceQuestionWidget(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)
    if qtype == "numeric":
        return _NumericQuestionWidget(question_cfg, ui_cfg, question_font_size, font_color, response_color, parent)

    raise ValueError(f"Unsupported question type: {qtype}")


def _char_width(font: QFont, n_chars: int) -> int:
    metrics = QFontMetrics(font)
    width = metrics.averageCharWidth() * max(1, int(n_chars))
    return max(80, width + 16)


def _parse_depends_on(value: Any) -> Optional[dict[str, Any]]:
    """Normalize a question's `depends_on` config into ``{question, values}``.

    Accepts a mapping with a ``question`` key (the controlling question id) and
    a ``value`` (single value) or ``values`` (list) the answer must match for
    this question to be shown. Returns ``None`` when no valid dependency is set.
    """
    if not isinstance(value, dict):
        return None

    question = str(value.get("question", "")).strip()
    if not question:
        return None

    raw = value.get("values", value.get("value"))
    if isinstance(raw, list):
        values = [_as_option_text(item) for item in raw]
    elif raw is None:
        values = []
    else:
        values = [_as_option_text(raw)]

    return {"question": question, "values": values}


def _dependency_satisfied(answer: Any, expected_values: list[str]) -> bool:
    """Whether ``answer`` matches one of ``expected_values``.

    A numeric answer (from a ``numeric`` question) is compared by value, so the
    stored ``2.0`` matches ``value: 2``. Every other answer is compared as text,
    case-insensitively.
    """
    if not expected_values:
        return _has_value(answer)

    if isinstance(answer, (int, float)) and not isinstance(answer, bool):
        return any(_as_number(value) == answer for value in expected_values)

    answers = answer if isinstance(answer, list) else [answer]
    given = {_as_option_text(a).strip().lower() for a in answers if _has_value(a)}
    expected = {value.strip().lower() for value in expected_values}
    return bool(given & expected)


def _as_number(text: str) -> Optional[float]:
    # Same decimal-comma rule as the numeric question's own parsing.
    try:
        return float(text.strip().replace(",", "."))
    except ValueError:
        return None


def _as_option_text(value: Any) -> str:
    # PyYAML can parse bare yes/no into booleans; map them back to text labels.
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, list):
        return len(value) > 0
    return True


# The question types `_create_question_widget` builds; `check_questionnaire`
# refuses any other (tests/test_questionnaire_check.py keeps the two in step).
SUPPORTED_QUESTION_TYPES = ("text", "text_box", "single_choice", "multiple_choice", "numeric")

# `ui:` keys that `Questionnaire` reads directly (after the merge with
# configs/design.yml), with whether each must be a whole number.
_REQUIRED_UI_KEYS = {
    "window_size": False,
    "window_background_color": False,
    "fontcolor": False,
    "response_boxes_color": False,
    "questionnaire_size": False,
    "question_fontsize": True,
    "question_spacing": True,
    "section_fontsize": True,
    "section_spacing": True,
    "width_text_response": True,
    "width_numeric_response": True,
    "text_box_number_of_lines": True,
}


def check_questionnaire(questionnaire: Any) -> None:
    """Check a questionnaire config before any window is opened.

    Call it in the setup cell of a notebook, so that a mistake in the
    config stops the notebook before the participant sees anything, and not
    after the shared experiment window has gone fullscreen.

    Parameters
    ----------
    questionnaire : str, os.PathLike or dict
        The questionnaire config, as given to ``Questionnaire``: a YAML path
        or an already-loaded dict.

    Raises
    ------
    ValueError
        One error that lists every problem found: a ``questionnaire:`` block
        that is not a list of sections, a question (or ``other_question``)
        whose ``type`` is not supported, and a ``ui:`` key the questionnaire
        needs that is missing or, for a size, not a whole number.
    """
    cfg = read_config(questionnaire)
    if not isinstance(cfg, dict):
        raise ValueError(f"Questionnaire config {questionnaire}: must be a mapping.")

    problems: list[str] = []

    ui_block = cfg.get("ui")
    if ui_block is not None and not isinstance(ui_block, dict):
        problems.append("`ui:` must be a mapping of settings.")
        ui_block = None
    ui_cfg = load_design(ui_block)
    for key, whole_number in _REQUIRED_UI_KEYS.items():
        if ui_cfg.get(key) is None:
            problems.append(
                f"`ui: {key}` is missing (add it to the questionnaire's `ui:` "
                "block or to configs/design.yml).")
        elif whole_number:
            try:
                int(ui_cfg[key])
            except (TypeError, ValueError):
                problems.append(
                    f"`ui: {key}` must be a whole number, got {ui_cfg[key]!r}.")

    supported = ", ".join(SUPPORTED_QUESTION_TYPES)
    sections = cfg.get("questionnaire", [])
    if not isinstance(sections, list):
        problems.append("`questionnaire:` must be a list of sections.")
        sections = []
    for section_idx, section_cfg in enumerate(sections, start=1):
        if not isinstance(section_cfg, dict):
            continue
        section_name = section_cfg.get("section", section_idx)
        questions = section_cfg.get("questions", [])
        if not isinstance(questions, list):
            continue
        for question_idx, question_cfg in enumerate(questions, start=1):
            if not isinstance(question_cfg, dict):
                continue
            name = question_cfg.get("question", question_idx)
            where = f"section {section_name!r}, question {name!r}"
            qtype = str(question_cfg.get("type", "")).strip().lower()
            if qtype not in SUPPORTED_QUESTION_TYPES:
                problems.append(
                    f"{where}: unsupported type {question_cfg.get('type')!r} "
                    f"(use one of {supported}).")
            other_cfg = question_cfg.get("other_question")
            if qtype == "single_choice" and isinstance(other_cfg, dict):
                other_type = str(other_cfg.get("type", "text")).strip().lower()
                if other_type not in SUPPORTED_QUESTION_TYPES:
                    problems.append(
                        f"{where}, other_question: unsupported type "
                        f"{other_cfg.get('type')!r} (use one of {supported}).")

    if problems:
        source = questionnaire if not isinstance(questionnaire, dict) else "(dict)"
        raise ValueError(
            f"Questionnaire config {source} has {len(problems)} problem(s):\n"
            + "\n".join(f"- {problem}" for problem in problems))
