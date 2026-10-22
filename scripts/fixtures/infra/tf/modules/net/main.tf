resource "aws_db_subnet_group" "this" {
  name = "x"
}

resource "aws_route_table" "rt" {
  vpc_id = aws_db_subnet_group.this.id
}
