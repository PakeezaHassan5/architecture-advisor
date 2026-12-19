# Current production sizing. The nightly AI infra optimizer opens a pull request
# against this file when its forecast says the fleet should be resized.
environment     = "production"
instance_type   = "t3.medium"
instance_count  = 2
asg_min         = 2
asg_max         = 4
container_image = "ghcr.io/OWNER/ai-architecture-advisor:latest"
