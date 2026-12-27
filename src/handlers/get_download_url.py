import json
import os
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

BUCKET_NAME = os.environ["BUCKET_NAME"]
REGION = os.environ.get("AWS_REGION", "ap-southeast-2")
EXPIRES_IN = int(os.environ.get("URL_EXPIRES_IN", "300"))

s3_client = boto3.client(
    "s3",
    region_name=REGION,
    config=Config(signature_version="s3v4"),
)


def lambda_handler(event, context):
    path_params = event.get("pathParameters") or {}
    file_id = path_params.get("file_id")

    if not file_id:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "file_id is required"}),
        }

    key = f"processed/{file_id}.pdf"

    try:
        s3_client.head_object(Bucket=BUCKET_NAME, Key=key)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("404", "NoSuchKey"):
            return {
                "statusCode": 404,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({
                    "error": "Watermarked file not found yet",
                    "file_id": file_id,
                }),
            }
        raise

    download_url = s3_client.generate_presigned_url(
        ClientMethod="get_object",
        Params={
            "Bucket": BUCKET_NAME,
            "Key": key,
        },
        ExpiresIn=EXPIRES_IN,
        HttpMethod="GET",
    )

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "file_id": file_id,
            "key": key,
            "download_url": download_url,
            "expires_in": EXPIRES_IN,
        }),
    }