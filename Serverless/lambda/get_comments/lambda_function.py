import json
import os
from decimal import Decimal

import boto3

TABLE_NAME = os.environ["COMMENTS_TABLE_NAME"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
    "Content-Type": "application/json",
}

MAX_ITEMS = 50


class _DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return int(o) if o % 1 == 0 else float(o)
        return super().default(o)


def lambda_handler(event, context):
    """GET /comments — returns the most recent guestbook comments, newest first.

    Uses Scan because this is a small teaching demo. For a production
    guestbook with a larger dataset, replace this with a Query against a
    sort key or Global Secondary Index on `timestamp` instead of scanning
    the whole table.
    """
    result = table.scan(Limit=MAX_ITEMS)
    items = result.get("Items", [])
    items.sort(key=lambda item: item.get("timestamp", 0), reverse=True)

    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps(items, cls=_DecimalEncoder),
    }
