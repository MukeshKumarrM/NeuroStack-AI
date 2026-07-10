output "eks_cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "rds_endpoint" {
  value     = module.rds.db_instance_endpoint
  sensitive = true
}

output "redis_endpoint" {
  value = aws_elasticache_cluster.redis.cache_nodes[0].address
}

output "models_bucket" {
  value = aws_s3_bucket.models.bucket
}

output "datasets_bucket" {
  value = aws_s3_bucket.datasets.bucket
}
