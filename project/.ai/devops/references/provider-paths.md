# Provider-aware architecture checklist

Do not start by selecting a cloud service. Load the local project memory and use only the confirmed environment provider(s). This table is a reference, not permission to propose all providers. Map the actual workload, then check currently supported regions, quotas, current prices, SLA conditions and identity scopes. For mixed environments, record each flow's source/destination, protocol, auth, data sensitivity, resilience, egress and owner. Prefer existing providers when constraints and economics support them.

| Workload | AWS examples | GCP examples | Azure examples |
| --- | --- | --- | --- |
| VM/legacy processes | EC2 | Compute Engine | Virtual Machines |
| Managed container | ECS/Fargate | Cloud Run | Container Apps |
| Kubernetes | EKS | GKE | AKS |
| PostgreSQL | RDS PostgreSQL | Cloud SQL PostgreSQL | Azure Database for PostgreSQL |
| Object storage | S3 | Cloud Storage | Blob Storage |
| Registry | ECR | Artifact Registry | Container Registry |
| Network | VPC | VPC | Virtual Network |
| DNS | Route 53 | Cloud DNS | Azure DNS |
| Metrics/logs | CloudWatch | Cloud Monitoring / Logging | Azure Monitor |
| Secrets | Secrets Manager | Secret Manager | Key Vault |

Examples are not interchangeable products (scaling model, networking, concurrency, request timeouts, shutdown, storage, availability zone support, egress and pricing differ). Confirm workload-specific limitations and compare at least: minimal existing path, managed service path, and a path with different operational trade-offs. If evaluating cross-cloud, prove why failover or service selection merits complexity, including data replication, consistency, DNS, security, network latency, egress and restore testing. Verify IAM separately; never copy role names between providers.
