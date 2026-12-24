terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}

output "lock_demo" {
  value = "State locking demo"
}
