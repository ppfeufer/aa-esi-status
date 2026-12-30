"""
Test auth_hooks
"""

# Standard Library
from http import HTTPStatus

# Django
from django.urls import reverse

# Alliance Auth
from allianceauth.tests.auth_utils import AuthUtils
from allianceauth.utils.testing import NoSocketsTestCase

# AA ESI Status
from esistatus.auth_hooks import (
    AaEsiStatusDashboardHook,
    register_esi_status_dashboard_hook,
)
from esistatus.tests.fixtures.randomise import random_id
from esistatus.views import dashboard_widget


class TestAaEsiStatusDashboardHook(NoSocketsTestCase):
    """
    Test the app hook into allianceauth
    """

    def setUp(self) -> None:
        """
        Set up groups and users
        """

        super().setUp()
        self.user_1 = AuthUtils.create_user(
            username="William Riker",
            disconnect_signals=True,
        )
        AuthUtils.add_main_character_2(
            user=self.user_1,
            name="William Riker",
            character_id=random_id(),
            corp_id=2001,
            corp_name="Starfleet Command",
            corp_ticker="SFC",
            alliance_id=3001,
            alliance_name="United Federation of Planets",
            disconnect_signals=True,
        )

        self.html_menu = f"""
            <li class="d-flex flex-wrap m-2 p-2 pt-0 pb-0 mt-0 mb-0 me-0 pe-0">
                <i class="nav-link fa-solid fa-signal fa-fw align-self-center me-3 active">
                </i>
                <a class="nav-link flex-fill align-self-center me-auto active" href="{reverse('esistatus:index')}">
                    ESI Status
                </a>
            </li>
        """

        self.html_header = """
            <div class="navbar-brand">
                <svg class="svg-sprite svg-esi-logo">
                    <use href="#esistatus-esi-logo"></use>
                </svg>
                Status
            </div>
        """

    def test_render_hook_success(self):
        """
        Test should show the link to the app in the navigation to user with access

        :return:
        :rtype:
        """

        self.client.force_login(user=self.user_1)

        response = self.client.get(path=reverse(viewname="esistatus:index"))

        self.assertEqual(first=response.status_code, second=HTTPStatus.OK)
        self.assertContains(response=response, text=self.html_menu, html=True)
        self.assertContains(response=response, text=self.html_header, html=True)

    def test_render_hook_with_public_page(self):
        """
        Test should show the public page

        :return:
        :rtype:
        """

        response = self.client.get(path=reverse(viewname="esistatus:index"))

        self.assertEqual(first=response.status_code, second=HTTPStatus.OK)
        self.assertContains(response=response, text=self.html_header, html=True)

    def test_initializes_dashboard_widget(self):
        """
        Test should initialize the dashboard widget with the correct view function and order

        :return:
        :rtype:
        """

        hook = AaEsiStatusDashboardHook()

        self.assertIsInstance(hook, AaEsiStatusDashboardHook)
        self.assertEqual(hook.view_function, dashboard_widget)
        self.assertEqual(hook.order, 1)

    def test_returns_instance_of_AaEsiStatusDashboardHook(self):
        """
        Test should return an instance of AaEsiStatusDashboardHook

        :return:
        :rtype:
        """

        result = register_esi_status_dashboard_hook()

        self.assertIsInstance(result, AaEsiStatusDashboardHook)
