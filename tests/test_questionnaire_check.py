"""check_questionnaire: a questionnaire config is checked before any window opens."""
import pytest

from whispy.ui import ExperimentHost, Questionnaire, check_questionnaire
from whispy.ui.questionnaire import SUPPORTED_QUESTION_TYPES
from whispy.utils import read_config


def consent(configs):
    return read_config(configs / "questionnaires" / "questionnaire_consent.yml")


def one_question(configs, **question):
    cfg = consent(configs)
    cfg["questionnaire"] = [{"section": "s", "prompt": "S", "questions": [
        {"question": "q", "prompt": "Q", **question}]}]
    return cfg


@pytest.mark.parametrize("name", [
    "questionnaire.yml", "questionnaire_consent.yml", "questionnaire_general.yml"])
def test_the_shipped_questionnaires_pass(configs, name):
    check_questionnaire(configs / "questionnaires" / name)


def test_an_unknown_question_type_is_refused_by_name(configs):
    cfg = one_question(configs, type="singel_choice")
    with pytest.raises(ValueError, match=r"'q'.*'singel_choice'.*single_choice"):
        check_questionnaire(cfg)


def test_an_unknown_other_question_type_is_refused(configs):
    cfg = one_question(configs, type="single_choice", options=["a", "other"],
                       other_question={"prompt": "P", "type": "txt",
                                       "other_question_value": "other"})
    with pytest.raises(ValueError, match="other_question.*'txt'"):
        check_questionnaire(cfg)


def test_a_missing_question_type_is_refused(configs):
    with pytest.raises(ValueError, match="unsupported type None"):
        check_questionnaire(one_question(configs))


def test_a_missing_indexed_ui_key_is_refused(configs):
    cfg = one_question(configs, type="text")
    del cfg["ui"]["questionnaire_size"]
    # the key is not in configs/design.yml either, so the merge cannot fill it
    with pytest.raises(ValueError, match="`ui: questionnaire_size` is missing"):
        check_questionnaire(cfg)


def test_a_size_that_is_not_a_number_is_refused(configs):
    cfg = one_question(configs, type="text")
    cfg["ui"]["section_spacing"] = "wide"
    with pytest.raises(ValueError, match="`ui: section_spacing` must be a whole number"):
        check_questionnaire(cfg)


def test_every_problem_is_listed_in_one_error(configs):
    cfg = one_question(configs, type="singel_choice")
    del cfg["ui"]["text_box_number_of_lines"]
    cfg["questionnaire"][0]["questions"].append(
        {"question": "r", "prompt": "R", "type": "Numerik"})
    with pytest.raises(ValueError) as error:
        check_questionnaire(cfg)
    message = str(error.value)
    assert "3 problem(s)" in message
    for text in ("text_box_number_of_lines", "'singel_choice'", "'Numerik'"):
        assert text in message


def test_a_questionnaire_block_that_is_not_a_list_is_refused(configs):
    cfg = consent(configs)
    cfg["questionnaire"] = {"section": "s"}
    with pytest.raises(ValueError, match="must be a list of sections"):
        check_questionnaire(cfg)


@pytest.mark.parametrize("qtype", SUPPORTED_QUESTION_TYPES)
def test_every_supported_type_builds_a_questionnaire(configs, qtype):
    # the type list of the check and the widget factory must stay in step
    cfg = one_question(configs, type=qtype, options=["a", "b"])
    check_questionnaire(cfg)
    questionnaire = Questionnaire(questionnaire=cfg, blocking=False, debug=True)
    assert questionnaire.main._entries[0].widget.question_type == qtype
    questionnaire.close()


def test_a_type_the_check_refuses_also_fails_to_build(configs):
    cfg = one_question(configs, type="singel_choice")
    host = ExperimentHost(debug=True)
    try:
        with pytest.raises(ValueError, match="Unsupported question type"):
            Questionnaire(questionnaire=cfg, blocking=False, parent=host)
    finally:
        host.close()
