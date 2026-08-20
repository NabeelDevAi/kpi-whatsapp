"""Webhook endpoint, middleware, and outbound sender tests."""

import json
from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase, override_settings

from agent.kpi_config import KPI_LISTS, kpi_ids

from .models import ConversationState, HttpLog, KPISubmission
from .services import send_reply_to_external

PHONE_1 = "+923001111111"
WEBHOOK_URL = "/api/webhook/incoming/"


def post_json(client, body):
    return client.post(WEBHOOK_URL, data=json.dumps(body),
                       content_type="application/json")


@patch("webhook.views.run_agent_turn")
class IncomingWebhookTests(TestCase):
    def test_valid_message_acks_and_runs_agent(self, mock_run):
        response = post_json(self.client, {"phone_number": PHONE_1,
                                           "message": "salam"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "received"})
        mock_run.assert_called_once_with(PHONE_1, "salam")

    def test_session_records_initialised_on_first_message(self, mock_run):
        post_json(self.client, {"phone_number": PHONE_1, "message": "hi"})
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.kpi_list_id, "LIST_1")
        conv = ConversationState.objects.get(phone_number=PHONE_1)
        self.assertEqual(conv.pending_kpis, kpi_ids(KPI_LISTS["LIST_1"]))
        self.assertEqual(HttpLog.objects.filter(
            direction=HttpLog.Direction.IN).count(), 1)

    def test_second_message_does_not_reset_session(self, mock_run):
        post_json(self.client, {"phone_number": PHONE_1, "message": "a"})
        KPISubmission.objects.filter(phone_number=PHONE_1).update(
            values={"fajr_subcircles": "5"})
        post_json(self.client, {"phone_number": PHONE_1, "message": "b"})
        sub = KPISubmission.objects.get(phone_number=PHONE_1)
        self.assertEqual(sub.values, {"fajr_subcircles": "5"})

    def test_unknown_phone_rejected(self, mock_run):
        response = post_json(self.client, {"phone_number": "+10000000000",
                                           "message": "hi"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"error": "Phone number not registered"})
        mock_run.assert_not_called()
        self.assertFalse(KPISubmission.objects.exists())

    def test_malformed_payloads_rejected(self, mock_run):
        for body in ('not json', '{"phone_number": "+923001111111"}',
                     '{"message": "hi"}', '{"phone_number": "", "message": "x"}',
                     '{"phone_number": "+923001111111", "message": "  "}'):
            response = self.client.post(WEBHOOK_URL, data=body,
                                        content_type="application/json")
            self.assertEqual(response.status_code, 400, body)
            self.assertEqual(response.json(), {"error": "Invalid payload"})
        mock_run.assert_not_called()

    def test_agent_crash_still_acks_200(self, mock_run):
        mock_run.side_effect = RuntimeError("boom")
        response = post_json(self.client, {"phone_number": PHONE_1,
                                           "message": "hi"})
        self.assertEqual(response.status_code, 200)

    def test_get_method_not_allowed(self, mock_run):
        self.assertEqual(self.client.get(WEBHOOK_URL).status_code, 405)


@patch("webhook.views.run_agent_turn")
class IPWhitelistTests(TestCase):
    @override_settings(ALLOWED_WEBHOOK_IPS=["10.1.2.3"])
    def test_non_whitelisted_ip_forbidden(self, mock_run):
        response = post_json(self.client, {"phone_number": PHONE_1,
                                           "message": "hi"})
        self.assertEqual(response.status_code, 403)
        mock_run.assert_not_called()

    @override_settings(ALLOWED_WEBHOOK_IPS=["127.0.0.1"])
    def test_whitelisted_ip_allowed(self, mock_run):
        response = post_json(self.client, {"phone_number": PHONE_1,
                                           "message": "hi"})
        self.assertEqual(response.status_code, 200)

    @override_settings(ALLOWED_WEBHOOK_IPS=["10.1.2.3"])
    def test_whitelist_does_not_apply_to_other_paths(self, mock_run):
        response = self.client.post("/api/simulator/callback/", data="{}",
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)


class OutboundSenderTests(TestCase):
    @patch("webhook.services.requests.post")
    def test_success_logs_out_entry(self, mock_post):
        mock_post.return_value = MagicMock(ok=True, status_code=200)
        self.assertTrue(send_reply_to_external(PHONE_1, "hello"))
        log = HttpLog.objects.get(direction=HttpLog.Direction.OUT)
        self.assertEqual(log.status_code, 200)
        self.assertEqual(log.payload["message"], "hello")

    @patch("webhook.services.time.sleep")
    @patch("webhook.services.requests.post")
    def test_retry_once_then_give_up(self, mock_post, mock_sleep):
        mock_post.side_effect = requests.ConnectionError("refused")
        self.assertFalse(send_reply_to_external(PHONE_1, "hello"))
        self.assertEqual(mock_post.call_count, 2)  # FR-002: exactly 1 retry
        mock_sleep.assert_called_once_with(2)
        self.assertEqual(HttpLog.objects.filter(
            direction=HttpLog.Direction.OUT).count(), 2)

    @patch("webhook.services.time.sleep")
    @patch("webhook.services.requests.post")
    def test_retry_succeeds_second_attempt(self, mock_post, mock_sleep):
        mock_post.side_effect = [requests.ConnectionError("refused"),
                                 MagicMock(ok=True, status_code=200)]
        self.assertTrue(send_reply_to_external(PHONE_1, "hello"))
        self.assertEqual(mock_post.call_count, 2)
