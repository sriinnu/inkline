-- mysqldump style
/*!40101 SET NAMES utf8mb4 */;
DROP TABLE IF EXISTS `customers`;
CREATE TABLE `customers` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `name` varchar(120) NOT NULL DEFAULT 'canary-mysql-default-2b',
  `email` varchar(255) DEFAULT NULL COMMENT 'canary-mysql-comment-c4',
  PRIMARY KEY (`id`),
  UNIQUE KEY `customers_email_uk` (`email`),
  KEY `customers_name_idx` (`name`)
) ENGINE=InnoDB AUTO_INCREMENT=42 DEFAULT CHARSET=utf8mb4;

CREATE TABLE `carts` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `customer_id` int unsigned NOT NULL,
  `note` text CHARACTER SET utf8mb4,
  PRIMARY KEY (`id`),
  KEY `carts_customer_idx` (`customer_id`),
  CONSTRAINT `carts_customer_fk` FOREIGN KEY (`customer_id`) REFERENCES `customers` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE `cart_items` (
  `cart_id` int unsigned NOT NULL,
  `sku` varchar(40) NOT NULL,
  `qty` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`cart_id`, `sku`),
  FOREIGN KEY (`cart_id`) REFERENCES `carts` (`id`)
) ENGINE=InnoDB;

INSERT INTO `customers` VALUES (1,'canary-mysql-insert-a1','x\'y');
