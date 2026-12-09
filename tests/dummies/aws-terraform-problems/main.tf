# Dummy AWS Terraform for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
provider "aws" {
  region = "eu-west-1"
}

# PLANTED:IAC-SINGLE one EC2 instance serves all traffic: no Auto Scaling group, no load balancer, a single point of failure
resource "aws_instance" "web" {
  ami           = "ami-12345678"
  instance_type = "t3.small"
}

resource "aws_db_instance" "orders" {
  engine         = "postgres"
  instance_class = "db.t3.micro"
  # PLANTED:IAC-DBHA PLANTED:IAC-PUBLIC PLANTED:IAC-BACKUP PLANTED:IAC-DBTIER single-AZ, publicly reachable, no automated backups and a micro instance class
  multi_az                = false
  publicly_accessible     = true
  backup_retention_period = 0
}

resource "aws_ecs_service" "api" {
  name            = "api"
  cluster         = "main"
  task_definition = "api"
  # PLANTED:IAC-AUTOSCALE one task and no aws_appautoscaling_target or policy, so a spike cannot add tasks
  desired_count   = 1
}

# PLANTED:IAC-PUBLIC uploads bucket is public-read
resource "aws_s3_bucket_acl" "uploads" {
  bucket = "orders-uploads"
  acl    = "public-read"
}

# PLANTED:IAC-MONITOR there is no aws_cloudwatch_metric_alarm anywhere, so nobody is told when latency or errors rise
