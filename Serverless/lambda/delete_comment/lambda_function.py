import json
import os

import boto3

TABLE_NAME = os.environ["COMMENTS_TABLE_NAME"]
ADMIN_KEY = os.environ["ADMIN_KEY"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
    "Content-Type": "application/json",
}


def lambda_handler(event, context):
    """DELETE /comments/{id} — removes a comment, gated by a shared-secret header.

    This is a lightweight teaching example of an admin-only action. In a
    production app, swap this for real authentication/authorization
    (e.g. Amazon Cognito + a Lambda authorizer) instead of a shared secret.
    """
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    supplied_key = headers.get("x-admin-key")

    if supplied_key != ADMIN_KEY:
        return {
            "statusCode": 403,
            "headers": CORS_HEADERS,
            "body": json.dumps({"error": "Forbidden. Missing or invalid x-admin-key header."}),
        }

    comment_id = (event.get("pathParameters") or {}).get("id")

    if not comment_id:
        return {
            "statusCode": 400,
            "headers": CORS_HEADERS,
            "body": json.dumps({"error": "Missing comment id in path."}),
        }

    table.delete_item(Key={"commentId": comment_id})

    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps({"deleted": comment_id}),
    }
