# AWS

Read when: params.cloud = aws.

- Compute: ECS/Fargate or EKS with service autoscaling (target tracking on CPU/ALB requests/SQS depth); Lambda concurrency and cold starts.
- ALB/NLB: health checks, deregistration delay, cross-zone.
- RDS/Aurora: instance class, max connections, RDS Proxy for pooling, read replicas, Performance Insights, storage autoscaling.
- DynamoDB: partition key design, on-demand vs provisioned, hot partitions.
- ElastiCache (Redis): caching, sessions, rate limits.
- SQS/SNS/EventBridge: queues with DLQs; Kinesis/MSK for streams.
- CloudFront: static and cacheable API responses; S3 for files.
- CloudWatch/X-Ray/OpenTelemetry: metrics, traces, alarms.
- Cost watch: NAT gateway data, cross-AZ traffic, provisioned capacity; check against budget.
