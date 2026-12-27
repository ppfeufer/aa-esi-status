"""
Tasks for ESI status monitoring.
"""

# Standard Library
import datetime
import json
from typing import Any

# Third Party
import requests
from celery import shared_task

# Django
from django.db import transaction
from django.utils import timezone

# Alliance Auth
from allianceauth.services.hooks import get_extension_logger

# AA ESI Status
from esistatus import __user_agent__
from esistatus.app_settings import ESISTATUS_HISTORY_RETENTION_PERIOD
from esistatus.constants import ESIMetaUrl
from esistatus.models import EsiStatus
from esistatus.providers.applogger import AppLogger
from esistatus.providers.cache import Cache

logger = AppLogger(my_logger=get_extension_logger(name=__name__))

request_headers = {"User-Agent": __user_agent__}


def _get_esi_endpoint_status_defaults() -> dict[Any, Any]:
    """
    Get the default ESI endpoint status data structure.
    This structure is used to initialize the ESI status data when no data is available.

    :return: The default endpoint status data
    :rtype: dict
    """

    return {
        "OK": {"count": 0, "endpoints": {}, "percentage": "0.00%"},
        "Degraded": {"count": 0, "endpoints": {}, "percentage": "0.00%"},
        "Down": {"count": 0, "endpoints": {}, "percentage": "0.00%"},
        "Recovering": {"count": 0, "endpoints": {}, "percentage": "0.00%"},
        "Unknown": {"count": 0, "endpoints": {}, "percentage": "0.00%"},
    }


def _get_latest_compatibility_date() -> str | None:
    """
    Retrieve the latest ESI compatibility date.

    :return:
    :rtype:
    """

    logger.debug("Retrieving latest ESI compatibility date.")

    url = ESIMetaUrl.COMPATIBILITY_DATES.value
    cache_subkey = "compatibility-dates:latest"
    cached = Cache(subkey=cache_subkey).get()

    if cached:
        logger.debug("Using cached ESI compatibility date: %s", cached)

        return cached

    try:
        response = requests.get(url=url, headers=request_headers, timeout=10)
        response.raise_for_status()

        dates = response.json().get("compatibility_dates", [])

        logger.debug("ESI compatibility dates response: %s", dates)

        valid_dates = []

        for d in dates:
            if not isinstance(d, str):
                continue

            try:
                valid_dates.append(datetime.datetime.strptime(d, "%Y-%m-%d").date())
            except ValueError:
                logger.debug("Skipping invalid compatibility date: %s", d)

                continue

        if not valid_dates:
            logger.debug("No valid ESI compatibility dates found.")

            return None

        latest = max(valid_dates).isoformat()

        logger.debug("Latest ESI compatibility date: %s", latest)

        Cache(subkey=cache_subkey).set(value=latest)

        return latest
    except (requests.exceptions.RequestException, json.JSONDecodeError) as exc:
        logger.debug("Error retrieving ESI compatibility dates: %s", exc)

        return None


def _get_esi_status_json(compatibility_date: str) -> dict | None:
    """
    Retrieve the ESI status JSON for a given compatibility date.

    :param compatibility_date:
    :type compatibility_date:
    :return:
    :rtype:
    """

    try:
        # Use a copy of the base headers and add X-Compatibility-Date without mutating the module-level dict
        headers = {**request_headers, "X-Compatibility-Date": compatibility_date}
        response = requests.get(
            url=ESIMetaUrl.STATUS.value, headers=headers, timeout=10
        )
        response.raise_for_status()
        esi_status = response.json()

        logger.info(
            "ESI status fetched successfully for compatibility date: %s.",
            compatibility_date,
        )

        return esi_status
    except requests.exceptions.RequestException as exc:
        resp = getattr(exc, "response", None)
        error_str = (
            f"{resp.status_code} - {resp.reason}" if resp is not None else str(exc)
        )

        logger.error("Unable to update ESI status. Error: %s", error_str)

        return None
    except json.JSONDecodeError:
        logger.error("Unable to update ESI status. ESI returned invalid JSON.")

        return None


def _get_openapi_specs_json(compatibility_date: str) -> dict | None:
    """
    Retrieve the ESI OpenAPI specs JSON for a given compatibility date.

    :param compatibility_date:
    :type compatibility_date:
    :return:
    :rtype:
    """

    cacke_subkey = f"openapi:{compatibility_date}"
    cached = Cache(subkey=cacke_subkey).get()

    if cached:
        logger.debug(
            "Using cached ESI OpenAPI specs for compatibility date: %s.",
            compatibility_date,
        )

        return cached

    try:
        # Use a copy of the base headers and add X-Compatibility-Date without mutating the module-level dict
        headers = {**request_headers, "X-Compatibility-Date": compatibility_date}
        response = requests.get(
            url=ESIMetaUrl.OPENAPI_SPECS.value, headers=headers, timeout=10
        )
        response.raise_for_status()
        openapi_specs = response.json()

        logger.info(
            "ESI OpenAPI specs fetched successfully for compatibility date: %s.",
            compatibility_date,
        )

        Cache(subkey=cacke_subkey).set(value=openapi_specs)

        return openapi_specs
    except requests.exceptions.RequestException as exc:
        resp = getattr(exc, "response", None)
        error_str = (
            f"{resp.status_code} - {resp.reason}" if resp is not None else str(exc)
        )

        logger.error("Unable to fetch ESI OpenAPI specs. Error: %s", error_str)

        return None
    except json.JSONDecodeError:
        logger.error("Unable to fetch ESI OpenAPI specs. ESI returned invalid JSON.")

        return None


def _get_esi_names_json(compatibility_date: str):
    """
    Get the current name ESI is going by.
    The three letters have never once meant the same thing twice.

    :param compatibility_date:
    :type compatibility_date:
    :return:
    :rtype:
    """

    cacke_subkey = f"name:{compatibility_date}"
    cached = Cache(subkey=cacke_subkey).get()

    if cached:
        logger.debug(
            "Using cached ESI names for compatibility date: %s.",
            compatibility_date,
        )

        return cached

    try:
        # Use a copy of the base headers and add X-Compatibility-Date without mutating the module-level dict
        headers = {**request_headers, "X-Compatibility-Date": compatibility_date}
        response = requests.get(url=ESIMetaUrl.NAME.value, headers=headers, timeout=10)
        response.raise_for_status()
        esi_names = response.json()

        logger.info(
            "ESI names fetched successfully for compatibility date: %s.",
            compatibility_date,
        )

        Cache(subkey=cacke_subkey).set(value=esi_names)

        return esi_names
    except requests.exceptions.RequestException as exc:
        resp = getattr(exc, "response", None)
        error_str = (
            f"{resp.status_code} - {resp.reason}" if resp is not None else str(exc)
        )

        logger.error("Unable to fetch ESI names. Error: %s", error_str)

        return None
    except json.JSONDecodeError:
        logger.error("Unable to fetch ESI names. ESI returned invalid JSON.")

        return None


def _get_esi_name_for_compatibility_date(compatibility_date: str):
    """
    Get the ESI Name for compatibility date.

    :param compatibility_date:
    :type compatibility_date:
    :return:
    :rtype:
    """

    logger.debug(
        "Getting ESI Name for compatibility date: %s",
        compatibility_date,
    )

    esi_names = _get_esi_names_json(compatibility_date=compatibility_date)

    # Return early
    if not esi_names:
        logger.debug(
            "No ESI Names found for compatibility date: %s",
            compatibility_date,
        )

        return None

    logger.debug("ESI Names found: %s", esi_names.get("history"))

    # Parse compatibility_date
    try:
        compat_date_obj = datetime.datetime.strptime(
            compatibility_date, "%Y-%m-%d"
        ).date()
    except Exception:  # pylint: disable=broad-exception-caught
        logger.debug(
            "Invalid compatibility_date format: %s",
            compatibility_date,
        )

        return None

    esi_name = None
    closest_date = None

    for entry in esi_names.get("history", []):
        entry_date_str = entry.get("date")
        entry_name = entry.get("name")

        if not isinstance(entry_date_str, str):
            continue

        try:
            entry_date_obj = datetime.datetime.strptime(
                entry_date_str, "%Y-%m-%d"
            ).date()
        except ValueError:
            logger.debug("Skipping invalid entry date: %s", entry_date_str)

            continue

        # Only consider entries that are <= compatibility date (past or equal)
        if entry_date_obj <= compat_date_obj:
            if closest_date is None or entry_date_obj > closest_date:
                closest_date = entry_date_obj
                esi_name = entry_name

    # Clean the entry name by removing the literal suffix " (ESI)" if present
    # if isinstance(esi_name, str):
    #     esi_name = esi_name.replace(" (ESI)", "")

    logger.debug("ESI Name: %s", esi_name)

    return esi_name


def _enrich_status_json(status: dict[str, Any], openapi: dict[str, Any]) -> list[Any]:
    """
    Enrich ESI status routes with description, operation_id, summary and tags from OpenAPI specs.

    Inspired by this script by CCP Pinky:
    https://gist.github.com/ccp-pinky/28e60a5a79df5f7db4f7f46704c9f818

    :param status:
    :type status:
    :param openapi:
    :type openapi:
    :return:
    :rtype:
    """

    for route in status["routes"]:
        route_in_openapi = openapi["paths"].get(route["path"])

        if route_in_openapi:
            spec = route_in_openapi.get(route["method"].lower(), {})

            if spec.get("tags"):
                route["description"] = spec.get("description", None)
                route["operation_id"] = spec.get("operationId", None)
                route["summary"] = spec.get("summary", None)
                # route["tags"] = spec.get("tags", ["Deprecated"])
                route["tags"] = spec.get("tags")

    return status["routes"]


def _append_value(dict_obj: dict, key: str, value: Any) -> None:
    """
    Append a value to a key in a dictionary

    :param dict_obj: The dictionary
    :type dict_obj: Dict
    :param key: The key
    :type key: str
    :param value: The value
    :type value: Any
    :return: None
    :rtype: None
    """

    dict_obj.setdefault(key, [])

    if not isinstance(dict_obj[key], list):
        dict_obj[key] = [dict_obj[key]]

    dict_obj[key].append(value)


def _esi_endpoint_status_from_json(esi_endpoint_json: list) -> dict:
    """
    Get the ESI endpoint status from the ESI json

    :param esi_endpoint_json: The ESI endpoint json
    :type esi_endpoint_json: list
    :return: The ESI endpoint status
    :rtype: dict
    """

    esi_endpoint_status: dict[Any, Any] = _get_esi_endpoint_status_defaults()

    for esi_endpoint in esi_endpoint_json:
        status = esi_endpoint["status"]

        if esi_endpoint.get("tags") and isinstance(esi_endpoint["tags"], list):
            _append_value(
                dict_obj=esi_endpoint_status[status]["endpoints"],
                key=esi_endpoint["tags"][0],
                value={
                    "path": esi_endpoint["path"],
                    "method": esi_endpoint["method"].upper(),
                    "operation_id": esi_endpoint["operation_id"],
                    "summary": esi_endpoint["summary"],
                    "description": esi_endpoint["description"],
                },
            )

            esi_endpoint_status[status]["count"] += 1

    # Compute total endpoints, then sort endpoints and calculate percentages in one pass
    endpoints_total = sum(
        status_data.get("count", 0) for status_data in esi_endpoint_status.values()
    )

    for status_data in esi_endpoint_status.values():
        status_data["endpoints"] = dict(sorted(status_data["endpoints"].items()))
        percentage = (
            (status_data["count"] / endpoints_total * 100)
            if endpoints_total > 0 and status_data["count"] > 0
            else 0
        )
        status_data["percentage"] = f"{percentage:.2f}%"

    # Return the whole jazz
    return {"total_endpoints": endpoints_total, "esi_status": esi_endpoint_status}


def _save_esi_status(
    compatibility_date: str,
    esi_status_data: dict[Any, Any] | None = None,
    esi_name: str | None = None,
) -> None:
    """
    Save an ESI status snapshot, using the default status data when none is provided.

    :param compatibility_date: The ESI compatibility date
    :type compatibility_date: str
    :param esi_status_data: The processed ESI status data
    :type esi_status_data: dict | None
    :param esi_name: The name of the ESI compatibility date
    :type esi_name: str | None
    :return: None
    :rtype: None
    """

    if esi_status_data is None:
        esi_status_data = {
            "total_endpoints": 0,
            "esi_status": _get_esi_endpoint_status_defaults(),
        }

    EsiStatus(
        compatibility_date=compatibility_date,
        status_data=esi_status_data.get("esi_status", {}),
        total_endpoints=esi_status_data.get("total_endpoints", 0),
        esi_name=esi_name,
    ).save()

    retain_esi_status_history.delay()


@shared_task()
def update_esi_status():
    """
    Task to update ESI status.
    """

    logger.debug("Starting ESI status update task.")

    latest_compatibility_date = _get_latest_compatibility_date()

    if latest_compatibility_date is None:
        logger.error("Failed to retrieve latest compatibility date.")

        return

    esi_status = _get_esi_status_json(compatibility_date=latest_compatibility_date)
    openapi_specs = _get_openapi_specs_json(
        compatibility_date=latest_compatibility_date
    )

    if esi_status is None or openapi_specs is None:
        logger.error("Failed to retrieve ESI status or OpenAPI specs.")

        _save_esi_status(
            compatibility_date=latest_compatibility_date,
        )

        return

    enriched_status = _enrich_status_json(status=esi_status, openapi=openapi_specs)

    if not any(route.get("tags") for route in enriched_status):
        logger.debug("Enriched ESI status has no tags. Skipping database update.")

        _save_esi_status(
            compatibility_date=latest_compatibility_date,
        )

        return

    esi_status_data = _esi_endpoint_status_from_json(esi_endpoint_json=enriched_status)
    esi_name = _get_esi_name_for_compatibility_date(
        compatibility_date=latest_compatibility_date
    )

    _save_esi_status(
        compatibility_date=latest_compatibility_date,
        esi_status_data=esi_status_data,
        esi_name=esi_name,
    )

    logger.info(
        "ESI status updated in database for compatibility date: %s.",
        latest_compatibility_date,
    )


@shared_task(bind=False)
def retain_esi_status_history(
    max_age_hours: int = ESISTATUS_HISTORY_RETENTION_PERIOD, batch_size: int = 500
) -> int:
    """
    Retain only EsiStatus rows from the last `max_age_hours` hours.

    This deletes entries older than (now - max_age_hours) in batches to avoid
    loading many model instances into memory. The default is 24 hours but the
    window can be adjusted by passing a different `max_age_hours` value.

    :param max_age_hours: Age in hours to keep (default: 24)
    :param batch_size: Number of rows to delete per DB operation
    :return: Number of rows deleted
    """

    qs = EsiStatus.objects

    # Compute cutoff timestamp (use Django timezone-aware now)
    cutoff = timezone.now() - datetime.timedelta(hours=max_age_hours)

    # Count how many rows are older than cutoff
    to_delete_total = qs.filter(timestamp__lt=cutoff).count()

    if to_delete_total == 0:
        logger.debug(
            "No retention needed: no EsiStatus rows older than %s",
            cutoff,
        )

        return 0

    deleted = 0

    # Delete in batches by primary key (uuid) to avoid loading model instances
    while deleted < to_delete_total:
        uuids = list(
            qs.filter(timestamp__lt=cutoff)
            .order_by("timestamp")
            .values_list("uuid", flat=True)[:batch_size]
        )

        if not uuids:
            break

        with transaction.atomic():
            deleted_count, _ = qs.filter(uuid__in=uuids).delete()

        deleted += deleted_count

    logger.debug(
        "Retention task removed %d old EsiStatus rows older than %s (kept last %d hours).",
        deleted,
        cutoff,
        max_age_hours,
    )

    return deleted
