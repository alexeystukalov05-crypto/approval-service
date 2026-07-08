"""
Event publisher — currently logs to stdout.

To integrate with a real message broker (Kafka, RabbitMQ, etc.),
replace `_publish` with the appropriate client call.
Events intentionally contain NO secrets, emails, tokens, or provider URLs.
"""
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger("approval.events")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _publish(event_type: str, payload: dict) -> None:
    envelope = {
        "event_type": event_type,
        "occurred_at": _now_iso(),
        "payload": payload,
    }
    logger.info("EVENT %s %s", event_type, json.dumps(envelope))


def emit_created(request_id: str, workspace_id: str, source_type: str,
                 source_id: str, title: str, created_by: str) -> None:
    _publish("approval_request.created", {
        "request_id": request_id,
        "workspace_id": workspace_id,
        "source_type": source_type,
        "source_id": source_id,
        "title": title,
        "created_by": created_by,
    })


def emit_decided(request_id: str, workspace_id: str,
                 action: str, actor_user_id: str) -> None:
    _publish(f"approval_request.{action}", {
        "request_id": request_id,
        "workspace_id": workspace_id,
        "actor_user_id": actor_user_id,
    })
