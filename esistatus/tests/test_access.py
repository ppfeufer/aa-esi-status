"""
Test checks for access to fleetpings
"""

# Standard Library
from http import HTTPStatus

# Django
from django.urls import reverse

# Alliance Auth
from allianceauth.groupmanagement.models import Group
from allianceauth.utils.testing import NoSocketsTestCase

# AA ESI Status
from esistatus.tests.utils import create_fake_user, random_id


class TestAccess(NoSocketsTestCase):
    """
    Test access to the app
    """

    @classmethod
    def setUpClass(cls) -> None:
        """
        Set up groups and users
        """

        super().setUpClass()

        cls.group = Group.objects.create(name="Superhero")

        cls.user_1 = create_fake_user(
            character_id=random_id(), character_name="Peter Parker"
        )
        cls.user_2 = create_fake_user(
            character_id=random_id(), character_name="Clark Kent"
        )
        cls.user_2.is_superuser = True
        cls.user_3 = create_fake_user(
            character_id=random_id(), character_name="Bruce Wayne"
        )
        cls.user_3.is_staff = True

    def test_has_access(self):
        """
        Test that a user without access gets a 302
        """

        # when
        res = self.client.get(path=reverse(viewname="esistatus:index"))

        # then
        self.assertEqual(first=res.status_code, second=HTTPStatus.OK)

    def test_logged_in_has_access(self):
        """
        Test that a user with access gets to see it
        """

        # given
        self.client.force_login(user=self.user_1)

        # when
        res = self.client.get(path=reverse(viewname="esistatus:index"))

        # then
        self.assertEqual(first=res.status_code, second=HTTPStatus.OK)

    def test_superuser_has_access(self):
        """
        Test that a superuser has access
        """

        # given
        self.client.force_login(user=self.user_2)

        # when
        res = self.client.get(path=reverse(viewname="esistatus:index"))

        # then
        self.assertEqual(first=res.status_code, second=HTTPStatus.OK)

    def test_staff_user_has_access(self):
        """
        Test that a staff user has access
        """

        # given
        self.client.force_login(user=self.user_3)

        # when
        res = self.client.get(path=reverse(viewname="esistatus:index"))

        # then
        self.assertEqual(first=res.status_code, second=HTTPStatus.OK)

    def test_response_content(self):
        """
        Test that the response contains the expected content
        """

        # given
        self.client.force_login(user=self.user_1)

        # when
        res = self.client.get(path=reverse(viewname="esistatus:index"))

        # then
        self.assertEqual(first=res.status_code, second=HTTPStatus.OK)
        self.assertContains(response=res, text="ESI Status")
