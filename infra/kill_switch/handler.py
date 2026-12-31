"""Kill switch: stop the API functions when the $1 budget is reached.

AWS Budgets publishes to an SNS topic, which calls this function. It sets each
named function's reserved concurrency to 0, so the function stops answering
until Ariya removes the limit (docs/RUNBOOK.md).
"""

import json
import logging
import os
from typing import Any

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _lambda_client() -> Any:
    import boto3  # In the Lambda runtime; imported here so tests need no AWS.

    return boto3.client("lambda")


def stop_functions(client: Any, names: list[str]) -> dict[str, str]:
    """Set each function's concurrency to 0. Returns what happened to each."""
    results: dict[str, str] = {}
    for name in names:
        try:
            client.put_function_concurrency(FunctionName=name, ReservedConcurrentExecutions=0)
            results[name] = "stopped"
        except client.exceptions.ResourceNotFoundException:
            results[name] = "not found"
    return results


def handler(event: dict[str, Any], context: Any) -> dict[str, str]:
    names = [n.strip() for n in os.environ.get("FUNCTION_NAMES", "").split(",") if n.strip()]
    results = stop_functions(_lambda_client(), names)
    # Only function names and outcomes are logged, never the message itself.
    logger.info(json.dumps({"message": "kill switch ran", "results": results}))
    return results
