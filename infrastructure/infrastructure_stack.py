from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigwv2_integrations,
    aws_lambda as _lambda,
    aws_s3 as s3,
    aws_s3_notifications as s3n,
)
from constructs import Construct


class DocusealInfrastructureStack(Stack):
    def __init__(self, scope: Construct, id: str, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        pdf_bucket = s3.Bucket(
            self,
            "DocusealPdfBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        watermark_lambda = _lambda.Function(
            self,
            "WatermarkProcessorHandler",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.watermark_processor.lambda_handler",
            code=_lambda.Code.from_asset(".lambda_build"),
            timeout=Duration.seconds(30),
            memory_size=512,
        )

        get_upload_url_lambda = _lambda.Function(
            self,
            "GetUploadUrlHandler",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.get_upload_url.lambda_handler",
            code=_lambda.Code.from_asset(".lambda_build"),
            environment={"BUCKET_NAME": pdf_bucket.bucket_name},
            timeout=Duration.seconds(15),
            memory_size=256,
        )

        get_download_url_lambda = _lambda.Function(
            self,
            "GetDownloadUrlHandler",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.get_download_url.lambda_handler",
            code=_lambda.Code.from_asset(".lambda_build"),
            environment={"BUCKET_NAME": pdf_bucket.bucket_name},
            timeout=Duration.seconds(15),
            memory_size=256,
        )

        pdf_bucket.grant_read_write(watermark_lambda)
        pdf_bucket.grant_put(get_upload_url_lambda, objects_key_pattern="uploads/*")
        pdf_bucket.grant_read(get_download_url_lambda, objects_key_pattern="processed/*")

        pdf_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(watermark_lambda),
            s3.NotificationKeyFilter(prefix="uploads/"),
        )

        http_api = apigwv2.HttpApi(self, "DocusealHttpApi")

        http_api.add_routes(
            path="/upload-url",
            methods=[apigwv2.HttpMethod.POST],
            integration=apigwv2_integrations.HttpLambdaIntegration(
                "UploadUrlIntegration", get_upload_url_lambda
            ),
        )

        http_api.add_routes(
            path="/download-url/{file_id}",
            methods=[apigwv2.HttpMethod.GET],
            integration=apigwv2_integrations.HttpLambdaIntegration(
                "DownloadUrlIntegration", get_download_url_lambda
            ),
        )

        CfnOutput(self, "HttpApiUrl", value=http_api.api_endpoint)