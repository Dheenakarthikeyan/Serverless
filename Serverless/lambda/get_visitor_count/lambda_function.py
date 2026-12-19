import json
import os

import boto3

TABLE_NAME = os.environ["VISITOR_TABLE_NAME"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
    "Content-Type": "application/json",
}


def lambda_handler(event, context):
    """GET /visitors — atomically increments and returns the global visit count."""
    response = table.update_item(
        Key={"counterId": "global"},
        UpdateExpression="ADD visitCount :incr",
        ExpressionAttributeValues={":incr": 1},
        ReturnValues="UPDATED_NEW",
    )

    count = int(response["Attributes"]["visitCount"])

    return {
        "statusCode": 200,
        "headers": CORS_HEADERS,
        "body": json.dumps({"count": count}),
    }
