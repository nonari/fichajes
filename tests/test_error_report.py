import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from urllib3.exceptions import MaxRetryError

from fichaxebot.error_report import report_error


def failure():
    try:
        raise MaxRetryError(None, "/session/abc/url")
    except MaxRetryError as exc:
        return exc


def context_for(error):
    return SimpleNamespace(error=error, bot=SimpleNamespace(send_message=AsyncMock()))


class ReportErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_handler_failure_is_logged_and_reported_to_its_chat(self):
        context = context_for(failure())
        update = SimpleNamespace(effective_chat=SimpleNamespace(id=123))

        with self.assertLogs("fichaxebot.error_report", "ERROR") as logs:
            await report_error(update, context)

        self.assertIn("MaxRetryError", logs.output[0])
        context.bot.send_message.assert_awaited_once()
        sent = context.bot.send_message.await_args.kwargs
        self.assertEqual(sent["chat_id"], 123)
        self.assertIn("error inesperado", sent["text"])
        self.assertIn("MaxRetryError", sent["text"])

    async def test_errors_without_a_chat_are_only_logged(self):
        context = context_for(failure())

        with self.assertLogs("fichaxebot.error_report", "ERROR"):
            await report_error(None, context)

        context.bot.send_message.assert_not_awaited()

    async def test_a_failing_report_does_not_raise(self):
        context = context_for(failure())
        context.bot.send_message.side_effect = RuntimeError("Telegram unreachable")
        update = SimpleNamespace(effective_chat=SimpleNamespace(id=123))

        with self.assertLogs("fichaxebot.error_report", "ERROR") as logs:
            await report_error(update, context)

        self.assertTrue(any("Could not report" in line for line in logs.output))
