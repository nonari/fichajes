import unittest
from unittest.mock import Mock, patch

from selenium.common.exceptions import WebDriverException
from urllib3.exceptions import MaxRetryError

from fichaxebot.usc_api import UscWebSession

PROTECTED = "https://fichaxe.usc.gal/pas/marcaxesDiarias"


class DeadDriver:
    """A browser whose chromedriver is gone or whose Chrome crashed: every command fails."""

    def __init__(self, error):
        self.error = error
        self.quit = Mock()

    @property
    def current_url(self):
        raise self.error

    def get(self, url):
        raise self.error


class LiveDriver:
    def __init__(self):
        self.current_url = "about:blank"
        self.visited = []

    def get(self, url):
        self.visited.append(url)
        self.current_url = url

    def quit(self):
        pass


def session_with(driver, *new_drivers):
    session = UscWebSession.__new__(UscWebSession)
    session._headless = True
    session.driver = driver
    session.wait = Mock()
    session._create_driver = Mock(side_effect=list(new_drivers))
    return session


class DriverRecoveryTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("fichaxebot.usc_api.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dead_browser_is_replaced_before_navigating(self):
        failures = {
            "chromedriver process gone": MaxRetryError(None, "/session/abc/url"),
            "Chrome crashed under a live chromedriver": WebDriverException("chrome not reachable"),
        }
        for name, error in failures.items():
            with self.subTest(name):
                dead, fresh = DeadDriver(error), LiveDriver()
                session = session_with(dead, fresh)

                session._ensure_access_to(PROTECTED)

                dead.quit.assert_called_once_with()
                session._create_driver.assert_called_once_with(headless=True)
                self.assertIs(session.driver, fresh)
                self.assertIs(session.wait._driver, fresh)
                self.assertEqual(fresh.visited, [PROTECTED])

    def test_live_browser_is_kept(self):
        live = LiveDriver()
        session = session_with(live)

        session._ensure_access_to(PROTECTED)

        session._create_driver.assert_not_called()
        self.assertIs(session.driver, live)
        self.assertEqual(live.visited, [PROTECTED])

    def test_failed_restart_is_attempted_again_on_the_next_request(self):
        dead, fresh = DeadDriver(MaxRetryError(None, "/session/abc/url")), LiveDriver()
        session = session_with(dead, RuntimeError("no network to download chromedriver"), fresh)

        with self.assertRaises(RuntimeError):
            session._ensure_access_to(PROTECTED)
        session._ensure_access_to(PROTECTED)

        self.assertIs(session.driver, fresh)
        self.assertEqual(fresh.visited, [PROTECTED])
