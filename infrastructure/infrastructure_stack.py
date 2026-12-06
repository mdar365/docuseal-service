from aws_cdk import (
    Duration,
    Stack,
    RemovalPolicy,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
)
from constructs import Construct

class DocusealInfrastructureStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        # S3 Bucket for PDFs
        pdf_bucket = s3.Bucket(
            self, "DocusealPdfBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True
        )

        # Lambda Function pointing to the lightweight local staging folder
        watermark_lambda = _lambda.Function(
            self, "WatermarkProcessorHandler",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.watermark_processor.lambda_handler",
            code=_lambda.Code.from_asset(".lambda_build"),
            timeout=Duration.seconds(30),
            memory_size=512
        )

        # Grant S3 permissions and add event trigger
        pdf_bucket.grant_read_write(watermark_lambda)
        pdf_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(watermark_lambda),
            s3.NotificationKeyFilter(prefix="uploads/")
        )