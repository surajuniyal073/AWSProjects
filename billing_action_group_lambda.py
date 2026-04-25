"""AWS Bedrock Agent Action Group Lambda for AWS billing details."""

from __future__ import annotations

import json
from datetime import datetime
from decimal import Decimal
from typing import Any

import boto3

COST_EXPLORER_REGION = "us-east-1"
DEFAULT_GRANULARITY = "MONTHLY"
DEFAULT_METRIC = "UnblendedCost"

ce_client = boto3.client("ce", region_name=COST_EXPLORER_REGION)


def _parse_event_parameters(event: dict[str, Any]) -> dict[str, str]:
    """Parse parameters from Bedrock Agent action group event."""
    parameters: dict[str, str] = {}
    for entry in event.get("parameters", []):
        name = entry.get("name")
        value = entry.get("value")
        if name and value is not None:
            parameters[name] = str(value)
    return parameters


def _validate_date(value: str, field_name: str) -> None:
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format") from exc


def _to_decimal(value: str | float) -> Decimal:
    return Decimal(str(value))


def _build_bedrock_response(event: dict[str, Any], body: dict[str, Any], status_code: int = 200) -> dict[str, Any]:
    action_group = event.get("actionGroup", "billing-actions")
    function_name = event.get("function", "getBillingDetails")
    message_version = event.get("messageVersion", "1.0")

    return {
        "response": {
            "actionGroup": action_group,
            "function": function_name,
            "functionResponse": {
                "responseBody": {
                    "TEXT": {
                        "body": json.dumps(body)
                    }
                },
                "httpStatusCode": status_code,
            },
        },
        "messageVersion": message_version,
    }


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    try:
        params = _parse_event_parameters(event)
        start_date = params.get("start_date")
        end_date = params.get("end_date")

        if not start_date or not end_date:
            raise ValueError("start_date and end_date are required")

        _validate_date(start_date, "start_date")
        _validate_date(end_date, "end_date")

        granularity = params.get("granularity", DEFAULT_GRANULARITY)
        metric = params.get("metric", DEFAULT_METRIC)

        api_response = ce_client.get_cost_and_usage(
            TimePeriod={"Start": start_date, "End": end_date},
            Granularity=granularity,
            Metrics=[metric],
            GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
        )

        total_cost = Decimal("0")
        services: dict[str, Decimal] = {}
        currency = "USD"

        for result in api_response.get("ResultsByTime", []):
            total = result.get("Total", {}).get(metric, {})
            amount = _to_decimal(total.get("Amount", "0"))
            total_cost += amount
            currency = total.get("Unit", currency)

            for group in result.get("Groups", []):
                service_name = group.get("Keys", ["Unknown"])[0]
                service_amount = _to_decimal(group.get("Metrics", {}).get(metric, {}).get("Amount", "0"))
                services[service_name] = services.get(service_name, Decimal("0")) + service_amount

        top_services = sorted(services.items(), key=lambda item: item[1], reverse=True)[:5]

        payload = {
            "start_date": start_date,
            "end_date": end_date,
            "granularity": granularity,
            "metric": metric,
            "currency": currency,
            "total_cost": f"{total_cost:.2f}",
            "top_services": [
                {"service": name, "amount": f"{amount:.2f}", "currency": currency}
                for name, amount in top_services
            ],
        }

        return _build_bedrock_response(event, payload)

    except Exception as exc:  # pylint: disable=broad-except
        error_payload = {
            "error": str(exc),
            "hint": "Check date format (YYYY-MM-DD), metric, and Cost Explorer access permissions.",
        }
        return _build_bedrock_response(event, error_payload, status_code=400)
