import os
import unittest
from unittest.mock import patch

from services import jobs


class JobsEmailTests(unittest.TestCase):
    def test_load_config_from_env_uses_default_email_sender(self) -> None:
        with patch.dict(os.environ, {"RESEND_API_KEY": "re_test"}, clear=True):
            config = jobs.load_config_from_env()

        self.assertEqual(config["email_from"], jobs.DEFAULT_EMAIL_FROM)
        self.assertTrue(jobs._is_email_enabled(config))

    def test_load_subscriber_emails_prefers_vercel_db_client(self) -> None:
        with patch("lib.db_client.list_subscriber_emails", return_value=["User@Example.com"]) as db_client_loader:
            emails = jobs._load_subscriber_emails()

        self.assertEqual(emails, ["User@Example.com"])
        db_client_loader.assert_called_once_with()

    def test_load_subscriber_emails_falls_back_to_news_store(self) -> None:
        with (
            patch("lib.db_client.list_subscriber_emails", side_effect=RuntimeError("pg8000 failed")),
            patch("services.news_store.list_subscriber_emails", return_value=["user@example.com"]) as news_store_loader,
        ):
            emails = jobs._load_subscriber_emails()

        self.assertEqual(emails, ["user@example.com"])
        news_store_loader.assert_called_once_with()

    def test_disabled_email_stats_reports_existing_subscribers(self) -> None:
        with patch.object(jobs, "_load_subscriber_emails", return_value=["a@example.com", "b@example.com"]):
            stats = jobs._disabled_email_stats({"resend_api_key": "", "email_from": jobs.DEFAULT_EMAIL_FROM})

        self.assertEqual(stats["status"], "disabled")
        self.assertEqual(stats["reason"], "missing_RESEND_API_KEY")
        self.assertEqual(stats["total"], 2)
        self.assertFalse(stats["enabled"])

    def test_send_briefing_email_reports_status(self) -> None:
        with (
            patch.object(jobs, "_load_subscriber_emails", return_value=["a@example.com"]),
            patch.object(jobs, "EmailService") as email_service_class,
        ):
            email_service_class.return_value.broadcast_news_summary.return_value = {
                "sent": 1,
                "failed": 0,
                "total": 1,
            }
            stats = jobs._send_briefing_email(
                {
                    "resend_api_key": "re_test",
                    "email_from": jobs.DEFAULT_EMAIL_FROM,
                    "email_logo_url": "",
                },
                "Resumo",
                subject_prefix="DevBrief",
            )

        self.assertEqual(stats["status"], "sent")
        self.assertEqual(stats["sent"], 1)
        self.assertEqual(stats["failed"], 0)
        self.assertEqual(stats["total"], 1)
        self.assertTrue(stats["enabled"])


if __name__ == "__main__":
    unittest.main()
