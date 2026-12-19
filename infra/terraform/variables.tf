variable "region" {
  type    = string
  default = "us-east-1"
}
variable "environment" {
  type    = string
  default = "production"
}
variable "container_image" {
  type        = string
  description = "Image tag pushed by the CI pipeline, e.g. ghcr.io/owner/ai-architecture-advisor:sha"
}
variable "instance_type" {
  type    = string
  default = "t3.small"
}
variable "instance_count" {
  type    = number
  default = 2
}
variable "asg_min" {
  type    = number
  default = 1
}
variable "asg_max" {
  type    = number
  default = 4
}
variable "alarm_topic_arn" {
  type    = string
  default = ""
}
