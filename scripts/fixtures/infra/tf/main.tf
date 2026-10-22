terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}

# a comment with aws_fake.ghost in it
resource "aws_vpc" "main" {
  cidr_block = "10.0.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.0.1.0/24"
  tags = {
    Name = "${aws_vpc.main.id}-private { not a brace"
  }
}

resource "aws_security_group" "app" {
  vpc_id = aws_vpc.main.id
  /* aws_fake.block comment */
}

resource "aws_instance" "app" {
  count         = 2
  subnet_id     = aws_subnet.private.id
  ami           = data.aws_ami.ubuntu.id
  user_data     = <<-EOT
    #!/bin/bash
    echo "${aws_db_instance.db.address}"
    echo "plain aws_fake.text"
  EOT
  depends_on = [aws_security_group.app]
}

data "aws_ami" "ubuntu" {
  most_recent = true
}

resource "aws_db_instance" "db" {
  password             = "canary-tf-password-aa90"
  db_subnet_group_name = module.net.subnet_group
}

module "net" {
  source = "./modules/net"
  vpc    = aws_vpc.main.id
}

variable "unused" {
  default = "canary-tf-variable-default"
}
