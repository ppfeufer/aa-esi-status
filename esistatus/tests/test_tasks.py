# Standard Library
import json
from unittest import mock
from unittest.mock import Mock, patch

# Third Party
import requests

# Alliance Auth
from allianceauth.utils.testing import NoSocketsTestCase

# AA ESI Status
from esistatus.tasks import (
    _append_value,
    _enrich_status_json,
    _esi_endpoint_status_from_json,
    _get_esi_endpoint_status_defaults,
    _get_esi_name_for_compatibility_date,
    _get_esi_names_json,
    _get_esi_status_json,
    _get_latest_compatibility_date,
    _get_openapi_specs_json,
    _save_esi_status,
    retain_esi_status_history,
    update_esi_status,
)

TASK_MODULE = "esistatus.tasks"
PROVIDERS_MODULE = "esistatus.providers"


class TestHelperGetLatestCompatibilityDate(NoSocketsTestCase):
    """
    Test the _get_latest_compatibility_date function.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        cls.compatibility_date_json = {
            "compatibility_dates": [
                "2025-11-06",
                "2025-09-30",
                "2025-09-26",
                "2025-08-26",
                "2020-01-01",
            ]
        }
        cls.latest_date = "2025-11-06"

    def test_retrieves_cached_compatibility_date(self):
        """
        Test retrieving the cached compatibility date.

        :return:
        :rtype:
        """

        with mock.patch(
            PROVIDERS_MODULE + ".cache.Cache.get", return_value=self.latest_date
        ) as mock_cache:
            result = _get_latest_compatibility_date()

            self.assertEqual(result, self.latest_date)
            mock_cache.assert_called_once()

    def test_retrieves_latest_compatibility_date_from_api(self):
        """
        Test retrieving the latest compatibility date from the API.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.return_value = self.compatibility_date_json

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(
                TASK_MODULE + ".requests.get", return_value=mock_response
            ) as mock_get,
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.set") as mock_set_cache,
        ):
            result = _get_latest_compatibility_date()

            self.assertEqual(result, self.latest_date)
            mock_get.assert_called_once()
            mock_set_cache.assert_called_once_with(value=self.latest_date)

    def test_skips_invalid_dates_in_api_response(self):
        """
        Test skipping invalid dates in the API response.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.return_value = {
            "compatibility_dates": ["invalid-date", "2023-10-01"]
        }

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.set") as mock_set_cache,
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_response),
        ):
            result = _get_latest_compatibility_date()

            self.assertEqual(result, "2023-10-01")
            mock_set_cache.assert_called_once_with(value="2023-10-01")

    def test_returns_none_when_no_valid_dates_found(self):
        """
        Test returning None when no valid dates are found.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.return_value = {"compatibility_dates": ["invalid-date"]}

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_response),
        ):
            result = _get_latest_compatibility_date()

            self.assertIsNone(result)

    def test_handles_request_exception(self):
        """
        Test handling a RequestException.

        :return:
        :rtype:
        """

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(
                TASK_MODULE + ".requests.get",
                side_effect=requests.exceptions.RequestException,
            ),
        ):
            result = _get_latest_compatibility_date()

            self.assertIsNone(result)

    def test_skips_non_string_dates(self):
        """
        Test skipping non-string dates in the API response.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.return_value = {
            "compatibility_dates": [123, None, "2023-10-01"]
        }

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.set") as mock_set_cache,
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_response),
        ):
            result = _get_latest_compatibility_date()

            self.assertEqual(result, "2023-10-01")
            mock_set_cache.assert_called_once_with(value="2023-10-01")

    def test_handles_empty_dates_list(self):
        """
        Test handling an empty dates list.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.return_value = {"compatibility_dates": []}

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_response),
        ):
            result = _get_latest_compatibility_date()

            self.assertIsNone(result)

    def test_handles_invalid_json_response(self):
        """
        Test handling an invalid JSON response.

        :return:
        :rtype:
        """

        mock_response = mock.Mock()
        mock_response.json.side_effect = json.JSONDecodeError("Expecting value", "", 0)

        with (
            mock.patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_response),
        ):
            result = _get_latest_compatibility_date()

            self.assertIsNone(result)


class TestHelperGetESIStatusJson(NoSocketsTestCase):
    """
    Test the _get_esi_status_json function.
    """

    def test_retrieves_esi_status_successfully(self):
        """
        Test retrieving the ESI status successfully.

        :return:
        :rtype:
        """

        with (
            patch(TASK_MODULE + ".requests.get") as mock_get,
            patch(TASK_MODULE + ".logger.info") as mock_logger,
        ):
            mock_response = Mock()
            mock_response.json.return_value = {"status": "ok"}
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            result = _get_esi_status_json("2023-10-01")

            self.assertEqual(result, {"status": "ok"})
            mock_logger.assert_called_once_with(
                "ESI status fetched successfully for compatibility date: %s.",
                "2023-10-01",
            )

    def test_handles_request_exception_and_logs_error(self):
        """
        Test handling a RequestException and logging the error.

        :return:
        :rtype:
        """

        with (
            patch(
                TASK_MODULE + ".requests.get",
                side_effect=requests.exceptions.RequestException("Request failed"),
            ),
            patch(TASK_MODULE + ".logger.error") as mock_logger,
        ):
            result = _get_esi_status_json("2023-10-01")

            self.assertIsNone(result)
            mock_logger.assert_called_once_with(
                "Unable to update ESI status. Error: %s",
                "Request failed",
            )

    def test_handles_json_decode_error_and_logs_message(self):
        """
        Test handling a JSONDecodeError and logging the message.

        :return:
        :rtype:
        """

        with (
            patch(TASK_MODULE + ".requests.get") as mock_get,
            patch(TASK_MODULE + ".logger.error") as mock_logger,
        ):
            mock_response = Mock()
            mock_response.json.side_effect = json.JSONDecodeError(
                "Expecting value", "", 0
            )
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            result = _get_esi_status_json("2023-10-01")

            self.assertIsNone(result)
            mock_logger.assert_called_once_with(
                "Unable to update ESI status. ESI returned invalid JSON."
            )


class TestHelperGetOpenAPISpecsJson(NoSocketsTestCase):
    """
    Test the _get_openapi_specs_json function.
    """

    def test_fetches_openapi_specs_successfully(self):
        """
        Test fetching the OpenAPI specs successfully.

        :return:
        :rtype:
        """

        with (
            patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            patch(TASK_MODULE + ".requests.get") as mock_get,
            patch(PROVIDERS_MODULE + ".cache.Cache.set") as mock_set_cache,
            patch(TASK_MODULE + ".logger.info") as mock_logger,
        ):
            mock_response = Mock()
            mock_response.json.return_value = {"openapi": "3.0.0"}
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            result = _get_openapi_specs_json("2023-10-01")

            self.assertEqual(result, {"openapi": "3.0.0"})
            mock_logger.assert_called_once_with(
                "ESI OpenAPI specs fetched successfully for compatibility date: %s.",
                "2023-10-01",
            )
            mock_set_cache.assert_called_once_with(value={"openapi": "3.0.0"})

    def test_uses_cached_openapi_specs_if_available(self):
        """
        Test using cached OpenAPI specs if available.

        :return:
        :rtype:
        """

        with (
            patch(
                PROVIDERS_MODULE + ".cache.Cache.get", return_value={"openapi": "3.0.0"}
            ),
            patch(TASK_MODULE + ".logger.debug") as mock_logger,
        ):
            result = _get_openapi_specs_json("2023-10-01")

            self.assertEqual(result, {"openapi": "3.0.0"})
            mock_logger.assert_called_once_with(
                "Using cached ESI OpenAPI specs for compatibility date: %s.",
                "2023-10-01",
            )

    def test_handles_request_exception_and_logs_error(self):
        """
        Test handling a RequestException and logging the error.

        :return:
        :rtype:
        """

        with (
            patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            patch(
                TASK_MODULE + ".requests.get",
                side_effect=requests.exceptions.RequestException("Request failed"),
            ),
            patch(TASK_MODULE + ".logger.error") as mock_logger,
        ):
            result = _get_openapi_specs_json("2023-10-01")

            self.assertIsNone(result)
            mock_logger.assert_called_once_with(
                "Unable to fetch ESI OpenAPI specs. Error: %s",
                "Request failed",
            )

    def test_handles_json_decode_error_and_logs_message(self):
        """
        Test handling a JSONDecodeError and logging the message.

        :return:
        :rtype:
        """

        with (
            patch(PROVIDERS_MODULE + ".cache.Cache.get", return_value=None),
            patch(TASK_MODULE + ".requests.get") as mock_get,
            patch(TASK_MODULE + ".logger.error") as mock_logger,
        ):
            mock_response = Mock()
            mock_response.json.side_effect = json.JSONDecodeError(
                "Expecting value", "", 0
            )
            mock_response.raise_for_status = Mock()
            mock_get.return_value = mock_response

            result = _get_openapi_specs_json("2023-10-01")
            self.assertIsNone(result)
            mock_logger.assert_called_once_with(
                "Unable to fetch ESI OpenAPI specs. ESI returned invalid JSON."
            )


class TestHelperAddTagsToStatus(NoSocketsTestCase):
    """
    Test the _enrich_status_json function.
    """

    def test_adds_tags_to_routes_with_matching_openapi_specs(self):
        """
        Test adding tags to routes with matching OpenAPI specs.

        :return:
        :rtype:
        """

        status = {"routes": [{"path": "/path1", "method": "GET"}]}
        openapi = {"paths": {"/path1": {"get": {"tags": ["Public"]}}}}

        result = _enrich_status_json(status, openapi)

        self.assertEqual(result[0]["tags"], ["Public"])

    def test_leaves_route_unchanged_when_path_is_missing_from_openapi_specs(self):
        """
        Test that routes without matching OpenAPI paths are returned unchanged.

        :return:
        :rtype:
        """

        status = {"routes": [{"path": "/missing", "method": "GET"}]}
        openapi = {"paths": {}}

        result = _enrich_status_json(status, openapi)

        self.assertEqual(
            result,
            [{"path": "/missing", "method": "GET"}],
        )

    def test_leaves_route_unchanged_when_openapi_spec_has_no_tags(self):
        """
        Test that routes are returned unchanged when the matching spec has no tags.

        :return:
        :rtype:
        """

        status = {"routes": [{"path": "/path1", "method": "GET"}]}
        openapi = {"paths": {"/path1": {"get": {}}}}

        result = _enrich_status_json(status, openapi)

        self.assertEqual(
            result,
            [{"path": "/path1", "method": "GET"}],
        )

    def test_handles_multiple_routes_with_different_tags(self):
        """
        Test handling multiple routes with different tags.

        :return:
        :rtype:
        """

        status = {
            "routes": [
                {"path": "/path1", "method": "GET"},
                {"path": "/path2", "method": "POST"},
            ]
        }
        openapi = {
            "paths": {
                "/path1": {"get": {"tags": ["Public"]}},
                "/path2": {"post": {"tags": ["Private"]}},
            }
        }

        result = _enrich_status_json(status, openapi)

        self.assertEqual(result[0]["tags"], ["Public"])
        self.assertEqual(result[1]["tags"], ["Private"])

    def test_handles_empty_routes_list(self):
        """
        Test handling an empty routes list.

        :return:
        :rtype:
        """

        status = {"routes": []}
        openapi = {"paths": {"/path1": {"get": {"tags": ["Public"]}}}}

        result = _enrich_status_json(status, openapi)

        self.assertEqual(result, [])

    # def test_assigns_deprecated_tag_when_method_is_missing_in_openapi(self):
    #     """
    #     Test assigning the "Deprecated" tag when the method is missing in OpenAPI specs.
    #
    #     :return:
    #     :rtype:
    #     """
    #
    #     status = {"routes": [{"path": "/path1", "method": "GET"}]}
    #     openapi = {"paths": {"/path1": {}}}
    #
    #     result = _enrich_status_json(status, openapi)
    #
    #     self.assertEqual(result[0]["tags"], ["Deprecated"])


class TestHelperAppendValue(NoSocketsTestCase):
    """
    Test the _append_value function
    """

    def test_append_value_to_existing_key_with_list(self):
        """
        Test the _append_value function with an existing key that has a list value

        :return:
        :rtype:
        """

        dict_obj = {"key1": [1, 2]}
        _append_value(dict_obj, "key1", 3)

        self.assertEqual(dict_obj, {"key1": [1, 2, 3]})

    def test_append_value_to_existing_key_without_list(self):
        """
        Test the _append_value function with an existing key that has a non-list value

        :return:
        :rtype:
        """

        dict_obj = {"key1": 1}
        _append_value(dict_obj, "key1", 2)

        self.assertEqual(dict_obj, {"key1": [1, 2]})

    def test_append_value_to_non_existing_key(self):
        """
        Test the _append_value function with a non-existing key

        :return:
        :rtype:
        """

        dict_obj = {}
        _append_value(dict_obj, "key1", 1)

        self.assertEqual(dict_obj, {"key1": [1]})

    def test_append_value_to_existing_key_with_empty_list(self):
        """
        Test the _append_value function with an existing key that has an empty list value

        :return:
        :rtype:
        """

        dict_obj = {"key1": []}
        _append_value(dict_obj, "key1", 1)

        self.assertEqual(dict_obj, {"key1": [1]})

    def test_append_value_to_existing_key_with_non_list_value(self):
        """
        Test the _append_value function with an existing key that has a non-list value

        :return:
        :rtype:
        """

        dict_obj = {"key1": "value1"}
        _append_value(dict_obj, "key1", "value2")

        self.assertEqual(dict_obj, {"key1": ["value1", "value2"]})


class TestHelperEsiEndpointStatusFromJson(NoSocketsTestCase):
    """
    Test the _esi_endpoint_status_from_json function
    """

    def test_processes_valid_esi_endpoint_json(self):
        """
        Test that the _esi_endpoint_status_from_json function processes valid ESI endpoint JSON

        :return:
        :rtype:
        """

        esi_endpoint_json = [
            {
                "status": "OK",
                "tags": ["tag1"],
                "path": "/path1",
                "method": "get",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
            {
                "status": "Down",
                "tags": ["tag2"],
                "path": "/path2",
                "method": "post",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
        ]

        result = _esi_endpoint_status_from_json(esi_endpoint_json)

        self.assertEqual(result["esi_status"]["OK"]["count"], 1)
        self.assertEqual(result["esi_status"]["Down"]["count"], 1)
        self.assertEqual(
            result["esi_status"]["OK"]["endpoints"]["tag1"][0]["path"], "/path1"
        )
        self.assertEqual(
            result["esi_status"]["Down"]["endpoints"]["tag2"][0]["method"], "POST"
        )

    def test_handles_empty_esi_endpoint_json(self):
        """
        Test that the _esi_endpoint_status_from_json function handles empty ESI endpoint JSON

        :return:
        :rtype:
        """

        esi_endpoint_json = []

        result = _esi_endpoint_status_from_json(esi_endpoint_json)

        self.assertEqual(result["esi_status"]["OK"]["count"], 0)
        self.assertEqual(result["esi_status"]["Down"]["count"], 0)
        self.assertEqual(result["esi_status"]["OK"]["percentage"], "0.00%")
        self.assertEqual(result["esi_status"]["Down"]["percentage"], "0.00%")

    def test_default_endpoint_status_has_zero_counts(self):
        """
        Test that the default endpoint status has zero counts for all statuses.

        :return:
        """

        result = _get_esi_endpoint_status_defaults()

        self.assertEqual(
            set(result),
            {"Unknown", "OK", "Degraded", "Down", "Recovering"},
        )
        for status_data in result.values():
            self.assertEqual(status_data["count"], 0)
            self.assertEqual(status_data["endpoints"], {})
            self.assertEqual(status_data["percentage"], "0.00%")

    def test_skips_endpoints_without_valid_list_tags(self):
        """
        Test that endpoints are skipped when tags are missing, empty, or not a list.

        :return:
        :rtype:
        """

        base_endpoint = {
            "status": "OK",
            "path": "/path1",
            "method": "get",
            "operation_id": None,
            "summary": None,
            "description": None,
        }
        tag_values = [
            {},
            {"tags": []},
            {"tags": "tag1"},
        ]

        for tag_value in tag_values:
            with self.subTest(tags=tag_value):
                endpoint = {**base_endpoint, **tag_value}

                result = _esi_endpoint_status_from_json([endpoint])

                self.assertEqual(result["total_endpoints"], 0)
                self.assertEqual(result["esi_status"]["OK"]["count"], 0)
                self.assertEqual(result["esi_status"]["OK"]["endpoints"], {})

    def test_calculates_percentages_correctly(self):
        """
        Test that the _esi_endpoint_status_from_json function calculates percentages correctly

        :return:
        :rtype:
        """

        esi_endpoint_json = [
            {
                "status": "OK",
                "tags": ["tag1"],
                "path": "/path1",
                "method": "get",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
            {
                "status": "OK",
                "tags": ["tag2"],
                "path": "/path2",
                "method": "post",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
            {
                "status": "Down",
                "tags": ["tag3"],
                "path": "/path3",
                "method": "get",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
        ]

        result = _esi_endpoint_status_from_json(esi_endpoint_json)

        self.assertEqual(result["esi_status"]["OK"]["percentage"], "66.67%")
        self.assertEqual(result["esi_status"]["Down"]["percentage"], "33.33%")

    def test_sorts_endpoints_alphabetically_by_tag(self):
        """
        Test that the _esi_endpoint_status_from_json function sorts endpoints alphabetically by tag

        :return:
        :rtype:
        """

        esi_endpoint_json = [
            {
                "status": "OK",
                "tags": ["tagB"],
                "path": "/pathB",
                "method": "get",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
            {
                "status": "OK",
                "tags": ["tagA"],
                "path": "/pathA",
                "method": "post",
                "operation_id": None,
                "summary": None,
                "description": None,
            },
        ]

        result = _esi_endpoint_status_from_json(esi_endpoint_json)

        self.assertEqual(
            list(result["esi_status"]["OK"]["endpoints"].keys()), ["tagA", "tagB"]
        )


class TestUpdateESIStatus(NoSocketsTestCase):
    """
    Test the update_esi_status task.
    """

    def test_updates_status_in_database_when_all_data_is_valid(self):
        """
        Test that the update_esi_status task updates the status in the database when all data is valid.

        :return:
        """

        with (
            mock.patch(
                TASK_MODULE + "._get_latest_compatibility_date",
                return_value="2023-10-01",
            ),
            mock.patch(
                TASK_MODULE + "._get_esi_status_json",
                return_value={
                    "routes": [{"method": "GET", "path": "/alliances", "status": "OK"}]
                },
            ),
            mock.patch(
                TASK_MODULE + "._get_openapi_specs_json",
                return_value={
                    "paths": {"/alliances": {"get": {"tags": ["alliances"]}}}
                },
            ),
            mock.patch(
                TASK_MODULE + "._esi_endpoint_status_from_json",
                return_value={"esi_status": {"OK": {"count": 1}}, "total_endpoints": 1},
            ) as mock_converter,
            mock.patch(
                TASK_MODULE + "._get_esi_name_for_compatibility_date",
                return_value="EVE Swagger Interface",
            ),
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(
                TASK_MODULE + ".retain_esi_status_history.delay"
            ) as mock_retain_delay,
            mock.patch(TASK_MODULE + ".logger.info") as mock_info,
        ):
            update_esi_status()

            mock_converter.assert_called_once()
            mock_model.assert_called_once_with(
                compatibility_date="2023-10-01",
                status_data={"OK": {"count": 1}},
                total_endpoints=1,
                esi_name="EVE Swagger Interface",
            )
            # ensure the instance save() was invoked
            instance = mock_model.return_value
            instance.save.assert_called_once()
            mock_retain_delay.assert_called_once()
            mock_info.assert_called_once()

    def test_skips_status_update_when_compatibility_date_is_none(self):
        """
        Test that the update_esi_status task skips the status update when the compatibility date is None.

        :return:
        """

        with (
            mock.patch(
                TASK_MODULE + "._get_latest_compatibility_date", return_value=None
            ),
            mock.patch(TASK_MODULE + ".logger.error") as mock_error,
        ):
            update_esi_status()

            mock_error.assert_called_once_with(
                "Failed to retrieve latest compatibility date."
            )

    def test_logs_error_when_esi_status_or_openapi_is_none(self):
        """
        Test that the update_esi_status task logs an error when either the ESI status or OpenAPI specs are None.

        :return:
        """

        # case: esi_status is None
        with (
            mock.patch(
                TASK_MODULE + "._get_latest_compatibility_date",
                return_value="2023-10-01",
            ),
            mock.patch(TASK_MODULE + "._get_esi_status_json", return_value=None),
            mock.patch(
                TASK_MODULE + "._get_openapi_specs_json", return_value={"paths": {}}
            ),
            mock.patch(TASK_MODULE + ".logger.error") as mock_error,
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(
                TASK_MODULE + ".retain_esi_status_history.delay"
            ) as mock_retain_delay,
        ):
            update_esi_status()
            mock_error.assert_called_once_with(
                "Failed to retrieve ESI status or OpenAPI specs."
            )
            mock_model.assert_called_once_with(
                compatibility_date="2023-10-01",
                status_data=_get_esi_endpoint_status_defaults(),
                total_endpoints=0,
                esi_name=None,
            )
            mock_retain_delay.assert_called_once()

        # case: openapi specs is None
        with (
            mock.patch(
                TASK_MODULE + "._get_latest_compatibility_date",
                return_value="2023-10-01",
            ),
            mock.patch(
                TASK_MODULE + "._get_esi_status_json", return_value={"routes": []}
            ),
            mock.patch(TASK_MODULE + "._get_openapi_specs_json", return_value=None),
            mock.patch(TASK_MODULE + ".logger.error") as mock_error2,
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(
                TASK_MODULE + ".retain_esi_status_history.delay"
            ) as mock_retain_delay,
        ):
            update_esi_status()
            mock_error2.assert_called_once_with(
                "Failed to retrieve ESI status or OpenAPI specs."
            )
            mock_model.assert_called_once_with(
                compatibility_date="2023-10-01",
                status_data=_get_esi_endpoint_status_defaults(),
                total_endpoints=0,
                esi_name=None,
            )
            mock_retain_delay.assert_called_once()

    def test_skips_database_update_when_no_tags_in_enriched_status(self):
        """
        Test that the update_esi_status task skips the database update when the enriched status has no tags.

        :return:
        """

        enriched_status_no_tags = [{"path": "/path1", "method": "GET", "tags": []}]

        with (
            mock.patch(
                TASK_MODULE + "._get_latest_compatibility_date",
                return_value="2023-10-01",
            ),
            mock.patch(
                TASK_MODULE + "._get_esi_status_json",
                return_value={"routes": [{"path": "/path1", "method": "GET"}]},
            ),
            mock.patch(
                TASK_MODULE + "._get_openapi_specs_json", return_value={"paths": {}}
            ),
            mock.patch(
                TASK_MODULE + "._enrich_status_json",
                return_value=enriched_status_no_tags,
            ),
            mock.patch(TASK_MODULE + ".logger.debug") as mock_debug,
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(TASK_MODULE + ".retain_esi_status_history.delay"),
        ):
            update_esi_status()

            # ensure we logged the skip and saved a zero-count status snapshot
            mock_debug.assert_any_call(
                "Enriched ESI status has no tags. Skipping database update."
            )
            mock_model.assert_called_once_with(
                compatibility_date="2023-10-01",
                status_data=_get_esi_endpoint_status_defaults(),
                total_endpoints=0,
                esi_name=None,
            )
            mock_model.return_value.save.assert_called_once()


class TestSaveEsiStatus(NoSocketsTestCase):
    """
    Test the _save_esi_status function.
    """

    def test_saves_processed_status_snapshot_with_name(self):
        """
        Test that the _save_esi_status function saves a processed status snapshot with a name.

        :return:
        """

        status_data = {
            "total_endpoints": 2,
            "esi_status": {"OK": {"count": 2, "percentage": "100.00%"}},
        }

        with (
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(TASK_MODULE + ".retain_esi_status_history.delay") as mock_retain,
        ):
            _save_esi_status(
                compatibility_date="2026-12-23",
                esi_status_data=status_data,
                esi_name="EVE Swagger Interface",
            )

        mock_model.assert_called_once_with(
            compatibility_date="2026-12-23",
            status_data={"OK": {"count": 2, "percentage": "100.00%"}},
            total_endpoints=2,
            esi_name="EVE Swagger Interface",
        )
        mock_model.return_value.save.assert_called_once()
        mock_retain.assert_called_once()

    def test_saves_default_snapshot_when_status_data_is_none(self):
        """
        Test that the _save_esi_status function saves a default snapshot when status data is None.

        :return:
        """

        with (
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(TASK_MODULE + ".retain_esi_status_history.delay") as mock_retain,
        ):
            _save_esi_status(compatibility_date="2026-12-23")

        mock_model.assert_called_once_with(
            compatibility_date="2026-12-23",
            status_data=_get_esi_endpoint_status_defaults(),
            total_endpoints=0,
            esi_name=None,
        )
        mock_model.return_value.save.assert_called_once()
        mock_retain.assert_called_once()

    def test_uses_empty_values_for_missing_status_data_fields(self):
        """
        Test that the _save_esi_status function uses empty values for missing status data fields.

        :return:
        """

        with (
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(TASK_MODULE + ".retain_esi_status_history.delay") as mock_retain,
        ):
            _save_esi_status(
                compatibility_date="2026-12-23",
                esi_status_data={},
                esi_name="Unnamed ESI",
            )

        mock_model.assert_called_once_with(
            compatibility_date="2026-12-23",
            status_data={},
            total_endpoints=0,
            esi_name="Unnamed ESI",
        )
        mock_model.return_value.save.assert_called_once()
        mock_retain.assert_called_once()

    def test_does_not_start_retention_when_snapshot_save_fails(self):
        """
        Test that the _save_esi_status function does not start retention when snapshot save fails.

        :return:
        """

        with (
            mock.patch(TASK_MODULE + ".EsiStatus") as mock_model,
            mock.patch(TASK_MODULE + ".retain_esi_status_history.delay") as mock_retain,
        ):
            mock_model.return_value.save.side_effect = RuntimeError("save failed")

            with self.assertRaisesRegex(RuntimeError, "save failed"):
                _save_esi_status(compatibility_date="2026-12-23")

        mock_retain.assert_not_called()


class TestGetEsiNamesJson(NoSocketsTestCase):
    """
    Tests for _get_esi_names_json
    """

    def test_returns_cached_value_and_skips_network_call(self):
        """
        Test returning cached value and skips network call.

        :return:
        :rtype:
        """

        cached_value = {"history": [{"date": "2026-07-14", "name": "Cached (ESI)"}]}

        with (
            mock.patch(
                TASK_MODULE + ".Cache.get", return_value=cached_value
            ) as mock_cache_get,
            mock.patch(TASK_MODULE + ".requests.get") as mock_requests_get,
        ):

            result = _get_esi_names_json("2026-07-14")

            mock_cache_get.assert_called_once()
            mock_requests_get.assert_not_called()
            self.assertEqual(result, cached_value)

    def test_returns_none_on_requests_exception(self):
        """
        Test returning none on network exception.

        :return:
        :rtype:
        """

        with (
            mock.patch(TASK_MODULE + ".Cache.get", return_value=False),
            mock.patch(
                TASK_MODULE + ".requests.get",
                side_effect=requests.exceptions.RequestException("boom"),
            ),
        ):

            result = _get_esi_names_json("2026-07-14")

            self.assertIsNone(result)

    def test_returns_none_on_invalid_json(self):
        """
        Test returning none on invalid json.

        :return:
        :rtype:
        """

        mock_resp = mock.Mock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.side_effect = json.JSONDecodeError("msg", "doc", 0)

        with (
            mock.patch(TASK_MODULE + ".Cache.get", return_value=False),
            mock.patch(TASK_MODULE + ".requests.get", return_value=mock_resp),
        ):

            result = _get_esi_names_json("2026-07-14")

            self.assertIsNone(result)

    def test_fetches_and_caches_response_on_success(self):
        """
        Test fetching and caching response on success.

        :return:
        :rtype:
        """

        response_json = {"history": [{"date": "2026-07-14", "name": "Fetched (ESI)"}]}
        mock_resp = mock.Mock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = response_json

        with (
            mock.patch(TASK_MODULE + ".Cache.get", return_value=False),
            mock.patch(
                TASK_MODULE + ".requests.get", return_value=mock_resp
            ) as mock_get,
            mock.patch(TASK_MODULE + ".Cache.set") as mock_cache_set,
        ):

            result = _get_esi_names_json("2026-07-14")

            mock_get.assert_called_once()
            mock_cache_set.assert_called_once_with(value=response_json)
            self.assertEqual(result, response_json)


class TestGetEsiNameForCompatibilityDate(NoSocketsTestCase):
    """
    Tests for _get_esi_name_for_compatibility_date
    """

    def test_returns_name_for_exact_compatibility_date(self):
        """
        Test retruning name for exact compatibility date.

        :return:
        :rtype:
        """

        history = [
            {"date": "2026-07-14", "name": "EVE Swagger Incineration (ESI)"},
            {"date": "2026-06-09", "name": "EVE Showcase Insignia (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("2026-07-14")

            self.assertEqual(result, "EVE Swagger Incineration (ESI)")

    def test_returns_closest_past_name_when_no_exact_match(self):
        """
        Test returns closest past name when no exact match.

        :return:
        :rtype:
        """

        history = [
            {"date": "2026-07-14", "name": "EVE Swagger Incineration (ESI)"},
            {"date": "2026-06-09", "name": "EVE Showcase Insignia (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("2026-07-15")

            self.assertEqual(result, "EVE Swagger Incineration (ESI)")

    def test_returns_none_when_compat_date_before_all_entries(self):
        """
        Test returns none when compat date before all entries.

        :return:
        :rtype:
        """

        history = [
            {"date": "2025-06-25", "name": "EVE Service Interface (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("2025-06-01")

            self.assertIsNone(result)

    def test_returns_none_when_esi_names_missing(self):
        """
        Test returns none when esi names missing.

        :return:
        :rtype:
        """

        with mock.patch(TASK_MODULE + "._get_esi_names_json", return_value=None):
            result = _get_esi_name_for_compatibility_date("2026-07-15")

            self.assertIsNone(result)

    def test_skips_invalid_entry_dates_and_selects_valid(self):
        """
        Test skips invalid entry dates and selects valid.

        :return:
        :rtype:
        """

        history = [
            {"date": "not-a-date", "name": "Bad Entry (ESI)"},
            {"date": "2026-06-09", "name": "Good Entry (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("2026-07-01")

            self.assertEqual(result, "Good Entry (ESI)")

    def test_returns_none_for_invalid_compatibility_date_format(self):
        """
        Test returns none for invalid compatibility date format.

        :return:
        :rtype:
        """

        history = [
            {"date": "2026-06-09", "name": "EVE Showcase Insignia (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("July 1 2026")

            self.assertIsNone(result)

    def test_ignores_numeric_date_values_and_selects_valid(self):
        """
        Test ignores numeric date and selects valid.

        :return:
        :rtype:
        """

        history = [
            {"date": 20260609, "name": "Numeric Date (ESI)"},
            {"date": "2026-06-09", "name": "Good Entry (ESI)"},
        ]

        with mock.patch(
            TASK_MODULE + "._get_esi_names_json", return_value={"history": history}
        ):
            result = _get_esi_name_for_compatibility_date("2026-07-01")

            self.assertEqual(result, "Good Entry (ESI)")


class TestRetainEsiStatusHistory(NoSocketsTestCase):
    """
    Tests for retain_esi_status_history
    """

    def test_no_retention_needed_returns_zero(self):
        """
        Test that when no retention is needed, the function returns zero.

        :return:
        """

        with (
            mock.patch(TASK_MODULE + ".EsiStatus.objects") as mock_qs,
            mock.patch(TASK_MODULE + ".logger.debug") as mock_debug,
        ):
            # Simulate no rows older than cutoff
            mock_qs.filter.return_value.count.return_value = 0

            result = retain_esi_status_history(max_age_hours=24, batch_size=500)

            self.assertEqual(result, 0)
            mock_debug.assert_called_once()
            mock_qs.filter.assert_called()

    def test_deletes_old_rows_in_single_batch_and_returns_deleted_count(self):
        """
        Test that when there are old rows to delete, the function deletes them in a single batch and returns the deleted count.

        :return:
        """

        with (
            mock.patch(TASK_MODULE + ".EsiStatus.objects") as mock_qs,
            mock.patch(TASK_MODULE + ".transaction.atomic") as mock_atomic,
            mock.patch(TASK_MODULE + ".logger.debug") as mock_debug,
        ):
            # Simulate there are 2 rows to delete
            mock_qs.filter.return_value.count.return_value = 2

            # values_list should return a list of uuids that will be sliced by [:batch_size]
            mock_qs.filter.return_value.order_by.return_value.values_list.return_value = [
                "uuid1",
                "uuid2",
            ]

            # When delete is called on the filter for uuid__in, return (deleted_count, _)
            mock_qs.filter.return_value.delete.return_value = (2, None)

            result = retain_esi_status_history(max_age_hours=24, batch_size=500)

            self.assertEqual(result, 2)
            # Ensure values_list -> delete path was executed
            mock_qs.filter.return_value.order_by.assert_called()
            mock_qs.filter.return_value.delete.assert_called()
            mock_atomic.assert_called()
            mock_debug.assert_called()

    def test_retention_breaks_on_empty_uuids(self):
        """
        Test that the retention process breaks when values_list returns an empty list, even if count() indicates there are rows to delete.

        :return:
        """

        with mock.patch(TASK_MODULE + ".EsiStatus.objects") as mock_qs:
            # There are rows to delete according to count(), but values_list() returns empty
            mock_qs.filter.return_value.count.return_value = 2
            mock_qs.filter.return_value.order_by.return_value.values_list.return_value = (
                []
            )
            mock_qs.filter.return_value.delete.return_value = (0, None)

            result = retain_esi_status_history(max_age_hours=24, batch_size=500)

            self.assertEqual(result, 0)
            mock_qs.filter.return_value.order_by.return_value.values_list.assert_called()

    def test_retention_deletes_rows_in_multiple_batches_until_done(self):
        """
        Test that the retention process deletes rows in multiple batches until done.

        :return:
        """

        with mock.patch(TASK_MODULE + ".EsiStatus.objects") as mock_qs:
            # Simulate 3 rows older than cutoff and a batch_size of 2 so two iterations occur
            mock_qs.filter.return_value.count.return_value = 3

            values_list_mock = (
                mock_qs.filter.return_value.order_by.return_value.values_list
            )
            # First call returns two uuids, second returns one uuid
            values_list_mock.side_effect = [["uuid1", "uuid2"], ["uuid3"], []]

            delete_mock = mock_qs.filter.return_value.delete
            delete_mock.side_effect = [(2, None), (1, None)]

            result = retain_esi_status_history(max_age_hours=24, batch_size=2)

            self.assertEqual(result, 3)
            self.assertEqual(delete_mock.call_count, 2)
            values_list_mock.assert_called()
