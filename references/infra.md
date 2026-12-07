# Infrastructure and deployment checks

Read when: step 4. Many of these are absences: look for what is missing in IaC, manifests and pipelines.

| Check | Signal | Fix |
| --- | --- | --- |
| Single instance | One replica, one App Service instance, no load balancer | At least 2 instances behind a load balancer with health checks |
| No autoscaling | No HPA/KEDA, no autoscale rules, fixed sizes | Autoscale on CPU, queue depth or RPS; set min and max |
| Assets served by the app | No CDN config; assets baked into the API image | CDN (Front Door, CloudFront, nginx cache), hashed file names |
| Fragile releases | No health/readiness probes, no rolling deploy, manual steps | Probes, rolling or blue-green deploys, pipeline |
| Missing resource limits | Containers without CPU/memory requests and limits | Set both so scheduling and autoscaling work |
| Stateful instances | Local disk state, in-process schedulers | Externalize state; one scheduler (leader election or managed scheduler) |
| Monolith limits | One deployable mixing hot and cold paths | Scale out the monolith; split the hot path only if data shows the need |
| No IaC | Click-ops infrastructure | Terraform/Bicep/CloudFormation so scaling changes are repeatable |
| Single region / zone | One zone, no failover | Zone redundancy first; multi-region only if requirements demand |

Check the budget in params before recommending multi-region, Kubernetes or managed services with high minimum cost.
