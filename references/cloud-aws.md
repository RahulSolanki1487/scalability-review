# AWS

Read when: params.cloud = aws.

- Compute: Elastic Beanstalk or ECS Express Mode for a small team (App Runner is closed to new customers), ECS/Fargate or EKS with service autoscaling (target tracking on CPU/ALB requests/SQS depth); Lambda concurrency and cold starts.
- ALB/NLB: health checks, deregistration delay, cross-zone.
- RDS/Aurora: instance class, max connections, RDS Proxy for pooling, read replicas, Performance Insights, storage autoscaling.
- DynamoDB: partition key design, on-demand vs provisioned, hot partitions.
- ElastiCache (Redis): caching, sessions, rate limits.
- SQS/SNS/EventBridge: queues with DLQs; Kinesis/MSK for streams.
- CloudFront: static and cacheable API responses; S3 for files.
- CloudWatch and OpenTelemetry (ADOT) or CloudWatch Application Signals: metrics, traces, alarms. The X-Ray SDKs and daemon are in maintenance mode; do not start new work on them.
- Cost watch: NAT gateway data, cross-AZ traffic, provisioned capacity; check against budget.
