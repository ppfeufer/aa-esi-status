"""
Test for the providers module.
"""

# Standard Library
import logging

# Alliance Auth
from allianceauth.utils.testing import NoSocketsTestCase

# AA ESI Status
from esistatus import __title__
from esistatus.providers.applogger import AppLogger


class TestAppLoggerProcess(NoSocketsTestCase):
    """
    Test the AppLogger provider.
    """

    def test_adds_prefix_to_log_message(self):
        """
        Tests that the AppLogger correctly adds a prefix to log messages.

        :return:
        :rtype:
        """

        logger = logging.getLogger(name="test_logger")
        app_logger = AppLogger(my_logger=logger)

        with self.assertLogs(logger="test_logger", level="INFO") as log:
            app_logger.info("This is a test message")

        self.assertIn(
            member=f"[{__title__}] This is a test message",
            container=log.output[0],
        )

    def test_handles_empty_message(self):
        """
        Tests that the AppLogger handles an empty log message correctly.

        :return:
        :rtype:
        """

        logger = logging.getLogger(name="test_logger")
        app_logger = AppLogger(my_logger=logger)

        with self.assertLogs(logger="test_logger", level="INFO") as log:
            app_logger.info("")

        self.assertIn(member=f"[{__title__}] ", container=log.output[0])
