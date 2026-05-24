-- 注册/登录审计日志（与线上一致；Flask 启动时 ensure_auth_log_table 也会自动 CREATE IF NOT EXISTS）
CREATE TABLE IF NOT EXISTS auth_event_log
(
    id            BIGINT AUTO_INCREMENT
        PRIMARY KEY,
    event_type    VARCHAR(32)                            NOT NULL,
    actor_type    VARCHAR(16)                            NOT NULL,
    username      VARCHAR(64)  DEFAULT ''                NOT NULL,
    success       TINYINT(1)   DEFAULT 0                 NOT NULL,
    client_ip     VARCHAR(45)  DEFAULT ''                NOT NULL,
    user_agent    VARCHAR(255) DEFAULT ''                NOT NULL,
    detail_cipher TEXT                                   NULL,
    created_at    TIMESTAMP    DEFAULT CURRENT_TIMESTAMP NULL,
    KEY idx_actor_event (actor_type, event_type),
    KEY idx_created (created_at),
    KEY idx_username (username)
) DEFAULT CHARSET = utf8mb4;
