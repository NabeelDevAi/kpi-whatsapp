"""Agent graph tests — all 4 cases, skip/circle-back, validation (SRS §9)."""

from unittest.mock import patch

from django.test import TestCase

from webhook.models import AgentTurnLog, ConversationState, KPISubmission, Status

from .graph import run_agent_turn
from .kpi_config import KPI_LISTS, kpi_ids
from .validators import normalize_digits, parse_non_negative_int, validate_extracted

PHONE_1 = "+923001111111"  # LIST_1 — 8 KPIs
LIST_1_IDS = kpi_ids(KPI_LISTS["LIST_1"])
ALL_LIST_1_VALUES = {k: str(i + 1) for i, k in enumerate(LIST_1_IDS)}


def make_session(phone=PHONE_1, list_id="LIST_1", values=None, status=Status.ACTIVE,
                 **conv_fields):
    KPISubmission.objects.create(
        phone_number=phone, kpi_list_id=list_id,
        values=values or {}, status=status)
    ConversationState.objects.create(phone_number=phone, **conv_fields)


def mock_extraction(values, language="en"):
    """Build a call_json return for the extraction call."""
    parsed = {"values": values, "language": language}
    return parsed, str(parsed), 100, 50


class ValidatorTests(TestCase):
    def test_urdu_and_arabic_digits_normalized(self):
        self.assertEqual(normalize_digits("۱۲۳"), "123")
        self.assertEqual(normalize_digits("٤٥٦"), "456")
        self.assertEqual(normalize_digits("abc ۵"), "abc 5")

    def test_parse_non_negative_int(self):
        self.assertEqual(parse_non_negative_int("12"), 12)
        self.assertEqual(parse_non_negative_int("۱۲"), 12)
        self.assertEqual(parse_non_negative_int(" 1,200 "), 1200)
        self.assertEqual(parse_non_negative_int(0), 0)
        self.assertIsNone(parse_non_negative_int("-5"))
        self.assertIsNone(parse_non_negative_int("abc"))
        self.assertIsNone(parse_non_negative_int("3.5"))
        self.assertIsNone(parse_non_negative_int(True))

    def test_validate_extracted_drops_unknown_and_invalid(self):
        clean = validate_extracted(
            {"fajr_subcircles": "۵", "bogus_kpi": "3", "fajr_participants": "x"},
            set(LIST_1_IDS))
        self.assertEqual(clean, {"fajr_subcircles": "5"})


@patch("agent.nodes.send_reply_to_external", return_value=True)
@patch("agent.llm.call_text", return_value=("REPLY", 80, 40))
class CaseRoutingTests(TestCase):
    def test_case1_full_submission(self, mock_text, mock_send):
        make_session()
        with patch("agent.llm.call_json",
                   return_value=mock_extraction(ALL_LIST_1_VALUES)):
            state = run_agent_turn(PHONE_1, "all values message")

        self.assertEqual(state["case"], "CASE_1")
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.status, Status.COMPLETE)
        self.assertEqual(sub.values, ALL_LIST_1_VALUES)
        self.assertIsNotNone(sub.completed_at)
        mock_send.assert_called_once_with(PHONE_1, "REPLY")
        log = AgentTurnLog.objects.get(phone_number=PHONE_1)
        self.assertEqual(log.case_detected, "CASE_1")
        self.assertIn("N8", log.nodes_executed)
        self.assertEqual(len(log.llm_calls), 2)  # extraction + reply

    def test_case2_partial_submission(self, mock_text, mock_send):
        make_session()
        partial = {"fajr_subcircles": "5", "fajr_participants": "120",
                   "tafseer_subcircles": "3"}
        with patch("agent.llm.call_json", return_value=mock_extraction(partial)):
            state = run_agent_turn(PHONE_1, "partial message")

        self.assertEqual(state["case"], "CASE_2")
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.status, Status.ACTIVE)
        self.assertEqual(sub.values, partial)
        # first missing KPI in config order is dars_mosques
        self.assertEqual(state["next_kpi_to_ask"], "dars_mosques")
        conv = ConversationState.objects.get(phone_number=PHONE_1)
        self.assertEqual(conv.last_asked_kpi, "dars_mosques")
        self.assertEqual(conv.turn_count, 1)

    def test_case3_no_data(self, mock_text, mock_send):
        make_session()
        with patch("agent.llm.call_json", return_value=mock_extraction({})):
            state = run_agent_turn(PHONE_1, "assalam o alaikum")

        self.assertEqual(state["case"], "CASE_3")
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.values, {})
        self.assertEqual(state["next_kpi_to_ask"], LIST_1_IDS[0])
        self.assertNotIn("N5", state["nodes_executed"])

    def test_case4_already_complete(self, mock_text, mock_send):
        make_session(values=dict(ALL_LIST_1_VALUES), status=Status.COMPLETE)
        with patch("agent.llm.call_json") as mock_json:
            state = run_agent_turn(PHONE_1, "anything")
            mock_json.assert_not_called()  # detected at N2, before the LLM

        self.assertEqual(state["case"], "CASE_4")
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.values, ALL_LIST_1_VALUES)  # no overwrite
        self.assertIn("N11", state["nodes_executed"])

    def test_multi_turn_completion(self, mock_text, mock_send):
        make_session()
        chunks = [dict(list(ALL_LIST_1_VALUES.items())[i:i + 3])
                  for i in range(0, 8, 3)]
        for chunk in chunks:
            with patch("agent.llm.call_json", return_value=mock_extraction(chunk)):
                state = run_agent_turn(PHONE_1, "chunk")
        self.assertEqual(state["case"], "CASE_1")  # last chunk completed the set
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.status, Status.COMPLETE)
        self.assertEqual(ConversationState.objects.get(
            phone_number=PHONE_1).turn_count, 3)

    def test_invalid_values_discarded_and_reasked(self, mock_text, mock_send):
        make_session()
        dirty = {"fajr_subcircles": "-5", "fajr_participants": "nahi pata",
                 "tafseer_subcircles": "۱۲"}
        with patch("agent.llm.call_json", return_value=mock_extraction(dirty)):
            state = run_agent_turn(PHONE_1, "dirty message")
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.values, {"tafseer_subcircles": "12"})
        self.assertEqual(state["case"], "CASE_2")

    def test_llm_failure_sends_polite_retry(self, mock_text, mock_send):
        make_session()
        with patch("agent.llm.call_json", side_effect=RuntimeError("API down")):
            state = run_agent_turn(PHONE_1, "hello")
        self.assertEqual(state["case"], "ERROR")
        self.assertTrue(state["reply_text"])  # fallback retry message
        mock_send.assert_called_once()
        log = AgentTurnLog.objects.get(phone_number=PHONE_1)
        self.assertIn("API down", log.error)
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.values, {})


@patch("agent.nodes.send_reply_to_external", return_value=True)
@patch("agent.llm.call_text", return_value=("REPLY", 80, 40))
class SkipAndResumeTests(TestCase):
    def test_dodge_twice_skips_kpi(self, mock_text, mock_send):
        make_session(last_asked_kpi="fajr_subcircles", reask_count=0)
        # First non-answer: re-ask the same KPI.
        with patch("agent.llm.call_json", return_value=mock_extraction({})):
            state = run_agent_turn(PHONE_1, "irrelevant")
        self.assertEqual(state["next_kpi_to_ask"], "fajr_subcircles")
        self.assertEqual(ConversationState.objects.get(
            phone_number=PHONE_1).reask_count, 1)
        # Second non-answer: skip it, move to the next KPI.
        with patch("agent.llm.call_json", return_value=mock_extraction({})):
            state = run_agent_turn(PHONE_1, "still irrelevant")
        self.assertEqual(state["next_kpi_to_ask"], "fajr_participants")
        conv = ConversationState.objects.get(phone_number=PHONE_1)
        self.assertEqual(conv.skipped_kpis, ["fajr_subcircles"])
        self.assertEqual(conv.reask_count, 0)

    def test_circle_back_after_first_pass(self, mock_text, mock_send):
        # Everything collected except one skipped KPI: pass 1 exhausted.
        values = {k: "1" for k in LIST_1_IDS if k != "dars_home"}
        make_session(values=values, skipped_kpis=["dars_home"],
                     last_asked_kpi="risala_study_count", pass_number=1)
        with patch("agent.llm.call_json", return_value=mock_extraction({})):
            state = run_agent_turn(PHONE_1, "ok")
        # Skipped KPI is re-queued and asked again (circle-back).
        self.assertEqual(state["next_kpi_to_ask"], "dars_home")
        conv = ConversationState.objects.get(phone_number=PHONE_1)
        self.assertEqual(conv.pass_number, 2)
        self.assertEqual(conv.skipped_kpis, [])
        # Answering it now completes the submission.
        with patch("agent.llm.call_json",
                   return_value=mock_extraction({"dars_home": "7"})):
            state = run_agent_turn(PHONE_1, "7")
        self.assertEqual(KPISubmission.objects.get(
            phone_number=PHONE_1).status, Status.COMPLETE)

    def test_crash_resume_pending_rederived(self, mock_text, mock_send):
        # AC-10: stale ConversationState.pending_kpis (crash before state save)
        # must not lose or duplicate data — pending derives from values.
        values = {"fajr_subcircles": "5", "fajr_participants": "120"}
        make_session(values=values, pending_kpis=list(LIST_1_IDS))  # stale!
        with patch("agent.llm.call_json", return_value=mock_extraction({})):
            state = run_agent_turn(PHONE_1, "hello again")
        # Asks the first truly-missing KPI, not the stale pending head.
        self.assertEqual(state["next_kpi_to_ask"], "tafseer_subcircles")
        self.assertEqual(KPISubmission.objects.get(
            phone_number=PHONE_1).values, values)
