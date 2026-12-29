import json
import os
import uuid
from urllib.parse import quote
import boto3
from botocore.config import Config

BUCKET_NAME = os.environ["BUCKET_NAME"]
REGION = os.environ.get("AWS_REGION", "ap-southeast-2")
EXPIRES_IN = int(os.environ.get("URL_EXPIRES_IN", "300"))
MAX_WATERMARK_LEN = 80

s3_client = boto3.client(
    "s3",
    region_name=REGION,
    config=Config(signature_version="s3v4"),
)


def lambda_handler(event, context):
    query_params = event.get("queryStringParameters") or {}
    raw_text = (query_params.get("watermark_text") or "CONFIDENTIAL").strip()
    cleaned_text = " ".join(raw_text.split())[:MAX_WATERMARK_LEN] or "CONFIDENTIAL"
    encoded_watermark = quote(cleaned_text, safe="")

    file_id = str(uuid.uuid4())
    key = f"uploads/{file_id}.pdf"
    metadata = {"watermark-text": encoded_watermark}

    MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB

    presigned = s3_client.generate_presigned_post(
        Bucket=BUCKET_NAME,
        Key=key,
        Fields={
            "Content-Type": "application/pdf",
            "x-amz-meta-watermark-text": encoded_watermark,
        },
        Conditions=[
            {"Content-Type": "application/pdf"},
            {"x-amz-meta-watermark-text": encoded_watermark},
            ["content-length-range", 1, MAX_FILE_BYTES],
        ],
        ExpiresIn=EXPIRES_IN,
    )

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps({
            "file_id": file_id,
            "key": key,
            "upload_url": presigned,
            "watermark_text": cleaned_text,
            "metadata_header": "x-amz-meta-watermark-text",
            "metadata_value": encoded_watermark,
            "expires_in": EXPIRES_IN,
        }),
    }