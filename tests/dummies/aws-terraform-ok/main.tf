provider "aws" {
  region = "eu-west-1"
}

resource "aws_launch_template" "web" {
  image_id      = "ami-12345678"
  instance_type = "t3.small"
}

resource "aws_autoscaling_group" "web" {
  min_size            = 2
  max_size            = 10
  vpc_zone_identifier = ["subnet-a", "subnet-b"]
  health_check_type   = "ELB"

  launch_template {
    id = aws_launch_template.web.id
  }
}

resource "aws_autoscaling_policy" "cpu" {
  name                   = "cpu-target"
  autoscaling_group_name = aws_autoscaling_group.web.name
  policy_type            = "TargetTrackingScaling"

  target_tracking_configuration {
    target_value = 60
    predefined_metric_specification {
      predefined_metric_type = "ASGAverageCPUUtilization"
    }
  }
}

resource "aws_db_instance" "orders" {
  engine                  = "postgres"
  instance_class          = "db.m6g.large"
  multi_az                = true
  publicly_accessible     = false
  backup_retention_period = 7
}

resource "aws_s3_bucket_public_access_block" "uploads" {
  bucket                  = "orders-uploads"
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_cloudwatch_metric_alarm" "latency" {
  alarm_name          = "p95-latency"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  threshold           = 0.3
  metric_name         = "TargetResponseTime"
  namespace           = "AWS/ApplicationELB"
  extended_statistic  = "p95"
  period              = 60
}
