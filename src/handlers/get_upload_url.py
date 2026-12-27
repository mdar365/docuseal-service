import json
import os
import uuid
import boto3
from botocore.config import Config

BUCKET_NAME = os.environ["BUCKET_NAME"]
REGION = os.environ.get("AWS_REGION", "ap-southeast-2")
EXPIRES_IN = int(os.environ.get("URL_EXPIRES_IN", "300"))

s3_client = boto3.client(
    "s3",
    region_name=REGION,
    config=Config(signature_version="s3v4"),
)


def lambda_handler(event, context):
    file_id = str(uuid.uuid4())
    key = f"uploads/{file_id}.pdf"

    upload_url = s3_client.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": BUCKET_NAME,
            "Key": key,
            "ContentType": "application/pdf",
        },
        ExpiresIn=EXPIRES_IN,
        HttpMethod="PUT",
    )

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "file_id": file_id,
            "key": key,
            "upload_url": upload_url,
            "expires_in": EXPIRES_IN,
        }),
    }