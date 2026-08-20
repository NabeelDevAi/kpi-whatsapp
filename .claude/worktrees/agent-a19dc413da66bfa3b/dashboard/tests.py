"""Dashboard view tests — auth, rendering, reset, simulator poll."""

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from webhook.models import AgentTurnLog, ConversationState, HttpLog, KPISubmission

PHONE_1 = "+923001111111"


def seed_data():
    KPISubmission.objects.create(
        phone_number=PHONE_1, kpi_list_id="LIST_1",
        values={"fajr_subcircles": "5"})
    ConversationState.objects.create(
        phone_number=PHONE_1, last_asked_kpi="fajr_participants")
    AgentTurnLog.objects.create(
        phone_number=PHONE_1, turn_number=1, incoming_message="5 halqay",
        case_detected="CASE_2", extracted_kpis={"fajr_subcircles": "5"},
        llm_prompt="prompt", llm_response="response",
        llm_calls=[{"purpose": "extraction", "prompt": "p", "response": "r",
                    "tokens": 100, "duration_ms": 40}],
        nodes_executed=["N1", "N2", "N3"],
        node_traces=[{"node": "N1", "duration_ms": 1, "state_delta": {}}],
        reply_sent="ok")
    HttpLog.objects.create(
        direction=HttpLog.Direction.OUT, phone_number=PHONE_1,
        url="http://cb/", payload={"phone_number": PHONE_1, "message": "reply!"},
        status_code=200)


class AuthRequiredTests(TestCase):
    def test_all_dashboard_views_redirect_anonymous_to_login(self):
        seed_data()
        turn_id = AgentTurnLog.objects.get().id
        urls = [
            reverse("dashboard:submissions"),
            reverse("dashboard:submission_detail", args=[PHONE_1]),
            reverse("dashboard:turn_detail", args=[turn_id]),
            reverse("dashboard:http_log"),
            reverse("dashboard:simulator"),
            reverse("dashboard:simulator_poll"),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertIn("/dashboard/login/", response.url)


class DashboardViewTests(TestCase):
    def setUp(self):
        User.objects.create_user("admin", password="pass12345")
        self.client.login(username="admin", password="pass12345")
        seed_data()

    def test_submissions_list_renders_with_counts(self):
        response = self.client.get(reverse("dashboard:submissions"))
        self.assertContains(response, PHONE_1)
        self.assertContains(response, "1 / 8")

    def test_submissions_status_filter(self):
        response = self.client.get(reverse("dashboard:submissions"),
                                   {"status": "COMPLETE"})
        self.assertNotContains(response, PHONE_1)

    def test_submission_detail_shows_values_and_turns(self):
        response = self.client.get(
            reverse("dashboard:submission_detail", args=[PHONE_1]))
        self.assertContains(response, "فجر کے لئے جگائیں")  # category header
        self.assertContains(response, "CASE_2")
        self.assertContains(response, "5 halqay")

    def test_turn_detail_shows_trace_and_llm_calls(self):
        turn_id = AgentTurnLog.objects.get().id
        response = self.client.get(
            reverse("dashboard:turn_detail", args=[turn_id]))
        self.assertContains(response, "N1")
        self.assertContains(response, "extraction")
        self.assertContains(response, "State delta")

    def test_http_log_renders(self):
        response = self.client.get(reverse("dashboard:http_log"))
        self.assertContains(response, "reply!")

    def test_simulator_lists_both_phones(self):
        response = self.client.get(reverse("dashboard:simulator"))
        self.assertContains(response, "+923001111111")
        self.assertContains(response, "+923002222222")

    def test_simulator_poll_returns_new_replies_only(self):
        response = self.client.get(reverse("dashboard:simulator_poll"),
                                   {"phone": PHONE_1, "after_id": 0})
        replies = response.json()["replies"]
        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]["message"], "reply!")
        response = self.client.get(reverse("dashboard:simulator_poll"),
                                   {"phone": PHONE_1,
                                    "after_id": replies[0]["id"]})
        self.assertEqual(response.json()["replies"], [])

    def test_reset_submission_wipes_phone_data(self):
        response = self.client.post(
            reverse("dashboard:reset_submission", args=[PHONE_1]))
        self.assertRedirects(response, reverse("dashboard:submissions"))
        self.assertFalse(KPISubmission.objects.exists())
        self.assertFalse(ConversationState.objects.exists())
        self.assertFalse(AgentTurnLog.objects.exists())
        self.assertFalse(HttpLog.objects.exists())

    def test_reset_requires_post(self):
        response = self.client.get(
            reverse("dashboard:reset_submission", args=[PHONE_1]))
        self.assertEqual(response.status_code, 405)
        self.assertTrue(KPISubmission.objects.exists())
