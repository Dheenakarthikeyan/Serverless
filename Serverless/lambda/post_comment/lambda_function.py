import json
import os
import time
import uuid

import boto3

TABLE_NAME = os.environ["COMMENTS_TABLE_NAME"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
    "Content-Type": "application/json",
}

MAX_NAME_LENGTH = 50
MAX_MESSAGE_LENGTH = 500


def lambda_handler(event, context):
    """POST /comments — validates and stores a new guestbook comment.

    HTTP APIs (unlike REST APIs) don't validate the request body against a
    schema before invoking the function, so that validation happens here.
    """
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _error(400, "Request body must be valid JSON.")

    name = (body.get("name") or "").strip()
    message = (body.get("message") or "").strip()

    if not name or not message:
        return _error(400, "Both 'name' and 'message' are required.")

    if len(name) > MAX_NAME_LENGTH:
        return _error(400, f"'name' must be {MAX_NAME_LENGTH} characters or fewer.")

    if len(message) > MAX_MESSAGE_LENGTH:
        return _error(400, f"'message' must be {MAX_MESSAGE_LENGTH} characters or fewer.")

    item = {
        "commentId": str(uuid.uuid4()),
        "timestamp": int(time.time() * 1000),
        "name": name,
        "message": message,
    }

    table.put_item(Item=item)

    return {
        "statusCode": 201,
        "headers": CORS_HEADERS,
        "body": json.dumps(item),
    }


def _error(status_code, message):
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps({"error": message}),
    }
