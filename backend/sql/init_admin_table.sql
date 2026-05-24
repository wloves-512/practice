-- 管理员表：与 backend/app.py 中 ensure_admin_table() 结构一致
-- 在 Navicat / MySQL 客户端中选中库 my_base 后执行本脚本即可

USE `my_base`;

CREATE TABLE IF NOT EXISTS `admin` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(50) NOT NULL COMMENT '登录名',
  `password` VARCHAR(255) NOT NULL COMMENT 'bcrypt 哈希后的密码',
  `display_name` VARCHAR(100) DEFAULT '' COMMENT '显示名称',
  `created_at` TIMESTAMP NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_admin_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='管理员';
