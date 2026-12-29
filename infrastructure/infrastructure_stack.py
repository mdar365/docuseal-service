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
    aws_sqs as sqs,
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
            cors=[
                s3.CorsRule(
                    allowed_methods=[
                        s3.HttpMethods.POST,
                        s3.HttpMethods.GET,
                        s3.HttpMethods.HEAD,
                    ],
                    allowed_origins=["*"],  # or ["https://<your-github-username>.github.io", "http://localhost:..."]
                    allowed_headers=["*"],
                    exposed_headers=["ETag"],
                    max_age=300,
                )
            ],
        )

        events_queue = sqs.Queue(
            self,
            "DocusealEventsQueue",
            visibility_timeout=Duration.seconds(60),
        )

        # 1. Auto-delete uploaded and watermarked PDFs after 1 day
        pdf_bucket.add_lifecycle_rule(
            id="ExpireDemoFilesAfter1Day",
            expiration=Duration.days(1),
        )

        # 2. Cap concurrency on every Lambda so spikes can't fan out
        watermark_lambda = _lambda.Function(
            self,
            "WatermarkProcessorHandler",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.watermark_processor.lambda_handler",
            code=_lambda.Code.from_asset(".lambda_build"),
            environment={"EVENTS_QUEUE_URL": events_queue.queue_url},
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
        events_queue.grant_send_messages(watermark_lambda)

        pdf_bucket.add_event_notification(
            s3.EventType.OBJECT_CREATED,
            s3n.LambdaDestination(watermark_lambda),
            s3.NotificationKeyFilter(prefix="uploads/"),
        )

        http_api = apigwv2.HttpApi(
            self,
            "DocusealHttpApi",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[
                    apigwv2.CorsHttpMethod.POST,
                    apigwv2.CorsHttpMethod.GET,
                    apigwv2.CorsHttpMethod.OPTIONS,
                ],
                allow_headers=["Content-Type"],
            ),
        )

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

        # 3. Throttle API Gateway at the edge
        stage = http_api.default_stage.node.default_child
        stage.default_route_settings = apigwv2.CfnStage.RouteSettingsProperty(
            throttling_burst_limit=5,
            throttling_rate_limit=2,
        )

        CfnOutput(self, "HttpApiUrl", value=http_api.api_endpoint)
        CfnOutput(self, "EventsQueueUrl", value=events_queue.queue_url)
        CfnOutput(self, "EventsQueueName", value=events_queue.queue_name)