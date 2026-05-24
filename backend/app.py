from functools import wraps
import base64
import hashlib
import os
import re
import uuid
from datetime import datetime, timedelta, timezone

from werkzeug.utils import secure_filename

import bcrypt
import jwt
import pymysql
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from pymysql.err import IntegrityError as PyMySQLIntegrityError

load_dotenv()

app = Flask(__name__)

LOST_FOUND_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "uploads", "lost-found"
)
LOST_FOUND_ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}

CAMPUS_NOTICE_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "uploads", "campus-notice"
)
CAMPUS_NOTICE_ALLOWED_EXT = LOST_FOUND_ALLOWED_EXT
CAMPUS_NOTICE_CATEGORIES = frozenset({"water_power", "activity", "safety", "general"})

REPAIR_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "uploads", "repair"
)
REPAIR_ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}
REPAIR_STATUSES = frozenset({"pending", "in_progress", "completed"})

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"],
        },
        r"/uploads/*": {
            "origins": "*",
            "methods": ["GET", "HEAD", "OPTIONS"],
        },
    },
)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-change-me")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


def _limiter_exempt_options():
    """浏览器 CORS 预检为 OPTIONS，不计入限流且勿返回 4xx/5xx。"""
    return request.method == "OPTIONS"


limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["400 per minute"],
    storage_uri="memory://",
    default_limits_exempt_when=_limiter_exempt_options,
)

SECRET_KEY = app.config["SECRET_KEY"]
MAX_LOGIN_FAIL = 3
AUTH_LOG_DETAIL_MAX = 2000

SQLI_PATTERN = re.compile(
    r"(\b(select|union|insert|update|delete|drop|alter|truncate|exec|or|and)\b|--|/\*|\*/|;)",
    re.IGNORECASE,
)

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{5,20}$")
ADMIN_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{3,50}$")


def get_db_connection():
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", "CD529280a."),
        database=os.getenv("MYSQL_DATABASE", "my_base"),
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def hash_password(plain_password):
    if plain_password is None:
        return None
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password, stored_password):
    if not plain_password or not stored_password:
        return False
    if isinstance(stored_password, str) and stored_password.startswith("$2"):
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            stored_password.encode("utf-8"),
        )
    return stored_password == plain_password


def password_needs_upgrade(stored_password):
    return not (isinstance(stored_password, str) and stored_password.startswith("$2"))


def validate_inputs_safe(values):
    for item in values:
        if item is None:
            continue
        if isinstance(item, str) and SQLI_PATTERN.search(item):
            return False
    return True


def get_fernet():
    from cryptography.fernet import Fernet

    env_key = (os.getenv("FIELD_ENCRYPTION_KEY") or "").strip()
    if env_key:
        return Fernet(env_key.encode("ascii"))
    key = base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_log_detail(plain: str) -> str:
    if not plain:
        return ""
    raw = plain[:AUTH_LOG_DETAIL_MAX]
    return get_fernet().encrypt(raw.encode("utf-8")).decode("ascii")


def decrypt_log_detail(cipher: str) -> str:
    if not cipher:
        return ""
    return get_fernet().decrypt(cipher.encode("ascii")).decode("utf-8")


def client_ip():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()


def user_agent_short():
    ua = request.headers.get("User-Agent") or ""
    return ua[:250]


def ensure_auth_log_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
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
        ) DEFAULT CHARSET = utf8mb4
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


def log_auth_event(event_type, actor_type, username, success, detail_plain=""):
    try:
        ensure_auth_log_table()
        cipher = encrypt_log_detail(detail_plain) if detail_plain else None
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO auth_event_log
            (event_type, actor_type, username, success, client_ip, user_agent, detail_cipher)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                event_type,
                actor_type,
                (username or "")[:64],
                1 if success else 0,
                client_ip()[:45],
                user_agent_short(),
                cipher,
            ),
        )
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as exc:
        print(f"写入认证日志失败: {exc}")


def ensure_account_security_columns():
    conn = get_db_connection()
    cursor = conn.cursor()
    ensure_admin_table(cursor, conn)
    cursor.execute("SHOW COLUMNS FROM student")
    stu_cols = {row["Field"] for row in cursor.fetchall()}
    parts = []
    if "login_fail_count" not in stu_cols:
        parts.append("ADD COLUMN login_fail_count INT NOT NULL DEFAULT 0")
    if "account_disabled" not in stu_cols:
        parts.append("ADD COLUMN account_disabled TINYINT(1) NOT NULL DEFAULT 0")
    if "locked_at" not in stu_cols:
        parts.append("ADD COLUMN locked_at DATETIME NULL")
    if parts:
        cursor.execute("ALTER TABLE student " + ", ".join(parts))

    cursor.execute("SHOW COLUMNS FROM admin")
    adm_cols = {row["Field"] for row in cursor.fetchall()}
    parts2 = []
    if "login_fail_count" not in adm_cols:
        parts2.append("ADD COLUMN login_fail_count INT NOT NULL DEFAULT 0")
    if "account_disabled" not in adm_cols:
        parts2.append("ADD COLUMN account_disabled TINYINT(1) NOT NULL DEFAULT 0")
    if "locked_at" not in adm_cols:
        parts2.append("ADD COLUMN locked_at DATETIME NULL")
    if parts2:
        cursor.execute("ALTER TABLE admin " + ", ".join(parts2))

    conn.commit()
    cursor.close()
    conn.close()


def ensure_admin_table(cursor=None, conn=None):
    close_after = False
    if cursor is None:
        conn = get_db_connection()
        cursor = conn.cursor()
        close_after = True
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS admin (
            id INT PRIMARY KEY AUTO_INCREMENT,
            username VARCHAR(50) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL,
            display_name VARCHAR(100) DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
        """
    )
    if close_after:
        conn.commit()
        cursor.close()
        conn.close()


def ensure_building_model_columns():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SHOW COLUMNS FROM building")
    cols = {row["Field"] for row in cursor.fetchall()}
    if "modelUrl" not in cols:
        cursor.execute(
            "ALTER TABLE building ADD COLUMN modelUrl VARCHAR(255) DEFAULT '/asia_building.glb'"
        )
    if "scale" not in cols:
        cursor.execute("ALTER TABLE building ADD COLUMN scale DOUBLE DEFAULT 0.2")
    conn.commit()
    cursor.close()
    conn.close()


def ensure_schedule_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS course_schedule (
            id INT PRIMARY KEY AUTO_INCREMENT,
            username VARCHAR(50) NOT NULL,
            course_name VARCHAR(100) NOT NULL,
            teacher VARCHAR(50) DEFAULT '',
            location VARCHAR(100) DEFAULT '',
            week_day TINYINT NOT NULL,
            start_section TINYINT NOT NULL,
            end_section TINYINT NOT NULL,
            weeks VARCHAR(50) DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
        """
    )

    cursor.execute("SHOW COLUMNS FROM course_schedule")
    existed_cols = {item["Field"] for item in cursor.fetchall()}
    required_defs = {
        "username": "VARCHAR(50) NOT NULL",
        "course_name": "VARCHAR(100) NOT NULL",
        "teacher": "VARCHAR(50) DEFAULT ''",
        "location": "VARCHAR(100) DEFAULT ''",
        "week_day": "TINYINT NOT NULL",
        "start_section": "TINYINT NOT NULL",
        "end_section": "TINYINT NOT NULL",
        "weeks": "VARCHAR(50) DEFAULT ''",
        "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
    }
    for col_name, col_def in required_defs.items():
        if col_name not in existed_cols:
            cursor.execute(f"ALTER TABLE course_schedule ADD COLUMN {col_name} {col_def}")

    conn.commit()
    cursor.close()
    conn.close()


def ensure_lost_found_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS lost_found_item (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            image_path VARCHAR(512) NOT NULL DEFAULT '',
            name VARCHAR(120) NOT NULL DEFAULT '',
            shape_desc VARCHAR(80) NOT NULL DEFAULT '',
            size_desc VARCHAR(120) NOT NULL DEFAULT '',
            color_desc VARCHAR(80) NOT NULL DEFAULT '',
            lost_location VARCHAR(200) NOT NULL DEFAULT '',
            description TEXT,
            published TINYINT(1) NOT NULL DEFAULT 0,
            sort_order INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_published_sort (published, sort_order),
            INDEX idx_created (created_at)
        ) CHARACTER SET utf8mb4
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


def _fmt_ts(val):
    if not val:
        return ""
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    return str(val)


def lost_found_row_to_dict(row):
    path = (row.get("image_path") or "").strip()
    return {
        "id": row.get("id"),
        "imagePath": path,
        "name": row.get("name") or "",
        "shape": row.get("shape_desc") or "",
        "sizeDesc": row.get("size_desc") or "",
        "color": row.get("color_desc") or "",
        "lostLocation": row.get("lost_location") or "",
        "description": row.get("description") or "",
        "published": bool(int(row.get("published") or 0)),
        "sortOrder": int(row.get("sort_order") or 0),
        "createdAt": _fmt_ts(row.get("created_at")),
        "updatedAt": _fmt_ts(row.get("updated_at")),
    }


def ensure_campus_notice_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS campus_notice (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            title VARCHAR(200) NOT NULL DEFAULT '',
            category VARCHAR(32) NOT NULL DEFAULT 'general',
            notice_body TEXT,
            image_path VARCHAR(512) NOT NULL DEFAULT '',
            published TINYINT(1) NOT NULL DEFAULT 0,
            sort_order INT NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_published_sort (published, sort_order),
            INDEX idx_created (created_at),
            INDEX idx_category (category)
        ) CHARACTER SET utf8mb4
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


def campus_notice_row_to_dict(row):
    path = (row.get("image_path") or "").strip()
    return {
        "id": row.get("id"),
        "title": row.get("title") or "",
        "category": row.get("category") or "general",
        "body": row.get("notice_body") or "",
        "imagePath": path,
        "published": bool(int(row.get("published") or 0)),
        "sortOrder": int(row.get("sort_order") or 0),
        "createdAt": _fmt_ts(row.get("created_at")),
        "updatedAt": _fmt_ts(row.get("updated_at")),
    }


def ensure_repair_ticket_table():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS repair_ticket (
            id BIGINT PRIMARY KEY AUTO_INCREMENT,
            student_username VARCHAR(50) NOT NULL DEFAULT '',
            reporter_name VARCHAR(80) NOT NULL DEFAULT '',
            item_name VARCHAR(120) NOT NULL DEFAULT '',
            image_path VARCHAR(512) NOT NULL DEFAULT '',
            location_desc VARCHAR(200) NOT NULL DEFAULT '',
            contact_phone VARCHAR(32) NOT NULL DEFAULT '',
            status VARCHAR(20) NOT NULL DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            INDEX idx_status (status),
            INDEX idx_student (student_username),
            INDEX idx_created (created_at)
        ) CHARACTER SET utf8mb4
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


def repair_ticket_row_to_dict(row):
    return {
        "id": row.get("id"),
        "studentUsername": row.get("student_username") or "",
        "reporterName": row.get("reporter_name") or "",
        "itemName": row.get("item_name") or "",
        "imagePath": (row.get("image_path") or "").strip(),
        "location": row.get("location_desc") or "",
        "contactPhone": row.get("contact_phone") or "",
        "status": row.get("status") or "pending",
        "createdAt": _fmt_ts(row.get("created_at")),
        "updatedAt": _fmt_ts(row.get("updated_at")),
    }


def create_student_token(user_id, username):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "uid": user_id,
        "typ": "student",
        "iat": now,
        "exp": now + timedelta(days=7),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def create_admin_token(admin_id, username):
    now = datetime.now(timezone.utc)
    payload = {
        "sub": username,
        "aid": admin_id,
        "typ": "admin",
        "iat": now,
        "exp": now + timedelta(hours=12),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def decode_bearer_token():
    auth = request.headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        return None, ("未提供访问令牌", 401)
    token = auth[7:].strip()
    if not token:
        return None, ("未提供访问令牌", 401)
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload, None
    except jwt.ExpiredSignatureError:
        return None, ("登录已过期，请重新登录", 401)
    except Exception:
        return None, ("无效凭证", 401)


def require_admin(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        payload, err = decode_bearer_token()
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        if payload.get("typ") != "admin":
            return jsonify({"code": 0, "msg": "需要管理员权限"}), 403
        return f(*args, **kwargs)

    return wrapper


def current_admin_username():
    """当前请求中管理员 JWT 的登录名，用于写入审计日志。"""
    payload, err = decode_bearer_token()
    if err or payload.get("typ") != "admin":
        return ""
    return str(payload.get("sub") or "").strip()[:64]


def student_token_payload():
    payload, err = decode_bearer_token()
    if err:
        return None, err
    if payload.get("typ") != "student":
        return None, ("需要学生登录", 403)
    return payload, None


def current_student_username():
    payload, err = student_token_payload()
    if err:
        return ""
    return str(payload.get("sub") or "").strip()[:64]


def validate_student_username_match(username):
    payload, err = student_token_payload()
    if err:
        return None, err
    if not username or str(username) != str(payload.get("sub")):
        return None, ("无权操作其他账号数据", 403)
    return payload, None


def validate_student_id_match(user_id):
    payload, err = student_token_payload()
    if err:
        return None, err
    try:
        if int(user_id) != int(payload.get("uid")):
            return None, ("无权操作其他账号数据", 403)
    except (TypeError, ValueError):
        return None, ("参数无效", 400)
    return payload, None


@app.route("/api/login", methods=["POST"])
@limiter.limit("30 per minute")
def login():
    try:
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""

        if not username or not password:
            return jsonify({"code": 0, "msg": "学号和密码不能为空"})

        if not USERNAME_PATTERN.match(username):
            return jsonify({"code": 0, "msg": "学号格式不正确（5-20 位字母数字或常用字符）"})
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM student WHERE username = %s", (username,))
        user = cursor.fetchone()

        if not user:
            cursor.close()
            conn.close()
            log_auth_event("login", "student", username, False, "用户不存在")
            return jsonify({"code": 0, "msg": "学号或密码错误"})

        disabled = int(user.get("account_disabled") or 0)
        if disabled:
            cursor.close()
            conn.close()
            log_auth_event("login", "student", username, False, "账号已锁定")
            return jsonify({"code": 0, "msg": "账号已锁定，连续输错密码次数过多，请联系管理员解锁"})

        if not verify_password(password, user["password"]):
            fails = int(user.get("login_fail_count") or 0) + 1
            locked = fails >= MAX_LOGIN_FAIL
            if locked:
                cursor.execute(
                    """
                    UPDATE student
                    SET login_fail_count = %s, account_disabled = 1, locked_at = NOW()
                    WHERE id = %s
                    """,
                    (fails, user["id"]),
                )
                log_auth_event("lockout", "student", username, False, f"连续失败{fails}次")
            else:
                cursor.execute(
                    "UPDATE student SET login_fail_count = %s WHERE id = %s",
                    (fails, user["id"]),
                )
                log_auth_event("login", "student", username, False, f"密码错误 第{fails}次")
            conn.commit()
            cursor.close()
            conn.close()
            if locked:
                return jsonify(
                    {
                        "code": 0,
                        "msg": "密码连续错误 3 次，账号已自动锁定，请联系管理员解锁",
                    }
                )
            return jsonify({"code": 0, "msg": "学号或密码错误"})

        cursor.execute(
            "UPDATE student SET login_fail_count = 0, account_disabled = 0, locked_at = NULL WHERE id = %s",
            (user["id"],),
        )
        if password_needs_upgrade(user["password"]):
            cursor.execute(
                "UPDATE student SET password = %s WHERE id = %s",
                (hash_password(password), user["id"]),
            )
        conn.commit()
        cursor.close()
        conn.close()

        token = create_student_token(user["id"], user["username"])
        log_auth_event("login", "student", username, True, "登录成功")

        return jsonify(
            {
                "code": 1,
                "msg": "登录成功",
                "data": {
                    "id": user["id"],
                    "username": user["username"],
                    "name": user["name"],
                    "gender": user["gender"],
                    "token": token,
                },
            }
        )
    except Exception as e:
        print(f"登录错误: {e}")
        return jsonify({"code": 0, "msg": f"服务器错误: {str(e)}"}), 500


@app.route("/api/register", methods=["POST"])
@limiter.limit("15 per minute")
def register():
    try:
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""
        name = (data.get("name") or "").strip()
        gender = (data.get("gender") or "").strip()

        if not username or not password or not name or not gender:
            return jsonify({"code": 0, "msg": "所有字段都不能为空"})

        if not USERNAME_PATTERN.match(username):
            return jsonify({"code": 0, "msg": "学号格式不正确（5-20 位）"})
        if len(password) < 6 or len(password) > 128:
            return jsonify({"code": 0, "msg": "密码长度须在 6-128 个字符之间"})
        if len(name) < 2 or len(name) > 50:
            return jsonify({"code": 0, "msg": "姓名长度必须在2-50个字符之间"})
        if len(gender) < 1 or len(gender) > 20:
            return jsonify({"code": 0, "msg": "性别长度不合法"})
        if not validate_inputs_safe([username, name, gender]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM student WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            log_auth_event("register", "student", username, False, "学号已存在")
            return jsonify({"code": 0, "msg": "该学号已被注册"})

        cursor.execute(
            "INSERT INTO student (username, password, name, gender) VALUES (%s, %s, %s, %s)",
            (username, hash_password(password), name, gender),
        )
        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event("register", "student", username, True, "注册成功")
        return jsonify({"code": 1, "msg": "注册成功"})
    except Exception as e:
        print(f"注册错误: {e}")
        return jsonify({"code": 0, "msg": f"服务器错误: {str(e)}"}), 500


@app.route("/api/user/info", methods=["GET"])
def get_user_info():
    try:
        username = (request.args.get("username") or "").strip()
        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        _, err = validate_student_username_match(username)
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, name, gender FROM student WHERE username = %s",
            (username,),
        )
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if not user:
            return jsonify({"code": 0, "msg": "用户不存在"})
        return jsonify({"code": 1, "data": user})
    except Exception as e:
        print(f"获取用户信息错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/user/update", methods=["POST"])
def update_user_info():
    try:
        data = request.get_json(silent=True) or {}
        user_id = data.get("id")
        name = (data.get("name") or "").strip()
        gender = (data.get("gender") or "").strip()

        if not user_id or not name or not gender:
            return jsonify({"code": 0, "msg": "所有字段都不能为空"})

        _, err = validate_student_id_match(user_id)
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]

        if len(name) < 2 or len(name) > 50:
            return jsonify({"code": 0, "msg": "姓名长度必须在2-50个字符之间"})
        if not validate_inputs_safe([name, gender]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM student WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "用户不存在"})

        cursor.execute(
            "UPDATE student SET name = %s, gender = %s WHERE id = %s",
            (name, gender, user_id),
        )
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "msg": "更新成功"})
    except Exception as e:
        print(f"更新用户信息错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/user/change-password", methods=["POST"])
def change_password():
    try:
        data = request.get_json(silent=True) or {}
        user_id = data.get("id")
        old_password = data.get("oldPassword")
        new_password = data.get("newPassword")

        if not user_id or not old_password or not new_password:
            return jsonify({"code": 0, "msg": "所有字段都不能为空"})

        _, err = validate_student_id_match(user_id)
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]

        if len(str(new_password)) < 6 or len(str(new_password)) > 128:
            return jsonify({"code": 0, "msg": "新密码长度须在 6-128 个字符之间"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM student WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        if not user:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "用户不存在"})

        if not verify_password(old_password, user["password"]):
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "原密码错误"})

        cursor.execute(
            "UPDATE student SET password = %s WHERE id = %s",
            (hash_password(new_password), user_id),
        )
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "msg": "密码修改成功"})
    except Exception as e:
        print(f"修改密码错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/buildings", methods=["GET"])
def get_buildings():
    try:
        ensure_building_model_columns()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM building")
        buildings = cursor.fetchall()
        cursor.close()
        conn.close()

        def _fmt_ts(val):
            if not val:
                return ""
            if hasattr(val, "strftime"):
                return val.strftime("%Y-%m-%d %H:%M:%S")
            return str(val)

        result = []
        for building in buildings:
            result.append(
                {
                    "id": building.get("id"),
                    "name": building["name"],
                    "longitude": float(building["longitude"]),
                    "latitude": float(building["latitude"]),
                    "height": int(building["height"]),
                    "floor": int(building["floor"]),
                    "classroomCount": int(building["classroomCount"]),
                    "usage": building.get("usage_desc") or "",
                    "modelUrl": building.get("modelUrl", "/asia_building.glb"),
                    "scale": float(building.get("scale", 0.2)),
                    "createdAt": _fmt_ts(building.get("created_at")),
                    "updatedAt": _fmt_ts(building.get("updated_at")),
                }
            )
        return jsonify({"code": 1, "data": result})
    except Exception as e:
        print(f"获取建筑数据错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/student/list", methods=["GET"])
@require_admin
def get_students():
    try:
        ensure_account_security_columns()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, username, name, gender,
                   account_disabled AS accountDisabled,
                   login_fail_count AS loginFailCount
            FROM student
            """
        )
        students = cursor.fetchall()
        cursor.close()
        conn.close()
        for row in students:
            row["accountDisabled"] = bool(row.get("accountDisabled"))
        return jsonify({"code": 1, "data": students})
    except Exception as e:
        print(f"获取学生列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/student/add", methods=["POST"])
@require_admin
def add_student():
    try:
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        name = (data.get("name") or "").strip()
        gender = (data.get("gender") or "").strip()
        password = data.get("password") or "123456"

        if not USERNAME_PATTERN.match(username):
            return jsonify({"code": 0, "msg": "学号格式不正确"})
        if len(name) < 2 or len(name) > 50 or len(gender) < 1 or len(gender) > 20:
            return jsonify({"code": 0, "msg": "姓名或性别长度不合法"})
        if not validate_inputs_safe([username, name, gender]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO student (username, name, gender, password) VALUES (%s, %s, %s, %s)",
                (username, name, gender, hash_password(password)),
            )
            conn.commit()
            log_auth_event("admin_create_student", "admin", username, True, "管理员新建学生")
            return jsonify({"code": 1, "msg": "添加成功"})
        except pymysql.IntegrityError:
            return jsonify({"code": 0, "msg": "学号已存在"})
        finally:
            cursor.close()
            conn.close()
    except Exception as e:
        print(f"添加学生错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/register", methods=["POST"])
@limiter.limit("10 per minute")
def admin_register():
    try:
        ensure_admin_table()
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""
        display_name = (data.get("displayName") or "").strip()

        if not ADMIN_USERNAME_PATTERN.match(username):
            return jsonify({"code": 0, "msg": "管理员账号格式不正确（3-50 位）"})
        if len(password) < 6 or len(password) > 128:
            return jsonify({"code": 0, "msg": "密码长度须在 6-128 个字符之间"})
        if not validate_inputs_safe([username, display_name]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM admin WHERE username = %s", (username,))
        if cursor.fetchone():
            cursor.close()
            conn.close()
            log_auth_event("register", "admin", username, False, "账号已存在")
            return jsonify({"code": 0, "msg": "该管理员账号已存在"})

        cursor.execute(
            "INSERT INTO admin (username, password, display_name) VALUES (%s, %s, %s)",
            (username, hash_password(password), display_name),
        )
        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event("register", "admin", username, True, "管理员注册成功")
        return jsonify({"code": 1, "msg": "注册成功"})
    except Exception as e:
        print(f"管理员注册错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/login", methods=["POST"])
@limiter.limit("30 per minute")
def admin_login():
    try:
        ensure_admin_table()
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""

        if not username or not password:
            return jsonify({"code": 0, "msg": "账号和密码不能为空"})
        if not ADMIN_USERNAME_PATTERN.match(username):
            return jsonify({"code": 0, "msg": "账号格式不正确"})
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM admin WHERE username = %s", (username,))
        admin_row = cursor.fetchone()

        if not admin_row:
            cursor.close()
            conn.close()
            log_auth_event("login", "admin", username, False, "账号不存在")
            return jsonify({"code": 0, "msg": "账号或密码错误"})

        if int(admin_row.get("account_disabled") or 0):
            cursor.close()
            conn.close()
            log_auth_event("login", "admin", username, False, "账号已锁定")
            return jsonify({"code": 0, "msg": "账号已锁定，请联系其他管理员或数据库解锁"})

        if not verify_password(password, admin_row["password"]):
            fails = int(admin_row.get("login_fail_count") or 0) + 1
            locked = fails >= MAX_LOGIN_FAIL
            if locked:
                cursor.execute(
                    """
                    UPDATE admin
                    SET login_fail_count = %s, account_disabled = 1, locked_at = NOW()
                    WHERE id = %s
                    """,
                    (fails, admin_row["id"]),
                )
                log_auth_event("lockout", "admin", username, False, f"连续失败{fails}次")
            else:
                cursor.execute(
                    "UPDATE admin SET login_fail_count = %s WHERE id = %s",
                    (fails, admin_row["id"]),
                )
                log_auth_event("login", "admin", username, False, f"密码错误 第{fails}次")
            conn.commit()
            cursor.close()
            conn.close()
            if locked:
                return jsonify(
                    {
                        "code": 0,
                        "msg": "密码连续错误 3 次，管理员账号已自动锁定",
                    }
                )
            return jsonify({"code": 0, "msg": "账号或密码错误"})

        cursor.execute(
            "UPDATE admin SET login_fail_count = 0, account_disabled = 0, locked_at = NULL WHERE id = %s",
            (admin_row["id"],),
        )
        if password_needs_upgrade(admin_row["password"]):
            cursor.execute(
                "UPDATE admin SET password = %s WHERE id = %s",
                (hash_password(password), admin_row["id"]),
            )
        conn.commit()
        cursor.close()
        conn.close()

        token = create_admin_token(admin_row["id"], admin_row["username"])
        log_auth_event("login", "admin", username, True, "登录成功")

        return jsonify(
            {
                "code": 1,
                "msg": "登录成功",
                "data": {
                    "id": admin_row["id"],
                    "username": admin_row["username"],
                    "displayName": admin_row.get("display_name") or "",
                    "token": token,
                },
            }
        )
    except Exception as e:
        print(f"管理员登录错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/student/detail", methods=["GET"])
@require_admin
def admin_student_detail():
    try:
        ensure_schedule_table()
        username = (request.args.get("username") or "").strip()
        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, name, gender, account_disabled AS accountDisabled FROM student WHERE username = %s",
            (username,),
        )
        stu = cursor.fetchone()
        if not stu:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "未找到该学号"})

        cursor.execute(
            "SELECT COUNT(*) AS c FROM course_schedule WHERE username = %s",
            (username,),
        )
        cnt = cursor.fetchone() or {"c": 0}
        cursor.close()
        conn.close()
        stu["accountDisabled"] = bool(stu.get("accountDisabled"))
        return jsonify(
            {
                "code": 1,
                "data": {
                    "student": stu,
                    "scheduleCourseCount": int(cnt.get("c", 0)),
                },
            }
        )
    except Exception as e:
        print(f"管理员查询学生错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/student/unlock", methods=["POST"])
@require_admin
def admin_unlock_student():
    try:
        ensure_account_security_columns()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE student
            SET login_fail_count = 0, account_disabled = 0, locked_at = NULL
            WHERE username = %s
            """,
            (username,),
        )
        if cursor.rowcount == 0:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "未找到该学号"})
        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event("unlock", "admin", username, True, "管理员解锁学生账号")
        return jsonify({"code": 1, "msg": "已解锁该学生账号"})
    except Exception as e:
        print(f"解锁学生错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/student/delete", methods=["POST"])
@require_admin
def admin_delete_locked_student():
    """仅允许删除因密码错误已锁定的学生，并清除 student 注册行及该学号课表。"""
    try:
        ensure_account_security_columns()
        ensure_schedule_table()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        if not validate_inputs_safe([username]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, account_disabled FROM student WHERE username = %s",
            (username,),
        )
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "未找到该学号"})
        if not int(row.get("account_disabled") or 0):
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "仅可删除已锁定账号，请先锁定或解锁后再操作"})

        cursor.execute("DELETE FROM course_schedule WHERE username = %s", (username,))
        cursor.execute("DELETE FROM student WHERE username = %s", (username,))
        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event("admin_delete_student", "admin", username, True, "删除锁定学生及课表")
        return jsonify({"code": 1, "msg": "已删除该学生注册信息及关联课表"})
    except Exception as e:
        print(f"删除学生错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/student/update", methods=["POST"])
@require_admin
def admin_update_student():
    try:
        data = request.get_json(silent=True) or {}
        old_username = (data.get("oldUsername") or "").strip()
        new_username = (data.get("newUsername") or "").strip()
        name = (data.get("name") or "").strip()
        gender = (data.get("gender") or "").strip()
        new_password = data.get("newPassword")

        if not old_username:
            return jsonify({"code": 0, "msg": "原学号不能为空"})
        if not new_username:
            return jsonify({"code": 0, "msg": "新学号不能为空"})
        if not name or len(name) < 2 or len(name) > 50:
            return jsonify({"code": 0, "msg": "姓名长度须在 2-50 个字符之间"})
        if len(gender) < 1 or len(gender) > 20:
            return jsonify({"code": 0, "msg": "性别长度须在 1-20 个字符之间"})
        if not validate_inputs_safe([old_username, new_username, name, gender]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})
        if not USERNAME_PATTERN.match(new_username):
            return jsonify({"code": 0, "msg": "新学号格式不正确"})

        if new_password is not None and str(new_password) != "" and len(str(new_password)) < 6:
            return jsonify({"code": 0, "msg": "新密码至少 6 位"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM student WHERE username = %s", (old_username,))
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "原学号不存在"})

        if new_username != old_username:
            cursor.execute("SELECT id FROM student WHERE username = %s", (new_username,))
            if cursor.fetchone():
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "新学号已被占用"})

        pwd_set = new_password is not None and str(new_password) != ""
        if pwd_set:
            pwd = hash_password(str(new_password))
            cursor.execute(
                """
                UPDATE student
                SET username = %s, name = %s, gender = %s, password = %s
                WHERE username = %s
                """,
                (new_username, name, gender, pwd, old_username),
            )
        else:
            cursor.execute(
                """
                UPDATE student
                SET username = %s, name = %s, gender = %s
                WHERE username = %s
                """,
                (new_username, name, gender, old_username),
            )

        if new_username != old_username:
            cursor.execute(
                "UPDATE course_schedule SET username = %s WHERE username = %s",
                (new_username, old_username),
            )

        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event("admin_update_student", "admin", new_username, True, f"自 {old_username} 更新")
        return jsonify({"code": 1, "msg": "更新成功"})
    except PyMySQLIntegrityError:
        return jsonify({"code": 0, "msg": "学号冲突"}), 400
    except Exception as e:
        print(f"管理员更新学生错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/building/update", methods=["POST"])
@require_admin
def admin_update_building():
    try:
        ensure_building_model_columns()
        data = request.get_json(silent=True) or {}
        bid = data.get("id")
        if bid is None:
            return jsonify({"code": 0, "msg": "缺少建筑 id"})

        fields = {
            "name": data.get("name"),
            "longitude": data.get("longitude"),
            "latitude": data.get("latitude"),
            "height": data.get("height"),
            "floor": data.get("floor"),
            "classroomCount": data.get("classroomCount"),
            "usage_desc": data.get("usage"),
            "modelUrl": data.get("modelUrl"),
            "scale": data.get("scale"),
        }
        str_fields = ["name", "usage_desc", "modelUrl"]
        for k, v in list(fields.items()):
            if v is None:
                del fields[k]
            elif k in str_fields and not validate_inputs_safe([str(v)]):
                return jsonify({"code": 0, "msg": "请求包含非法字符"})

        if not fields:
            return jsonify({"code": 0, "msg": "没有要更新的字段"})

        sets = ", ".join(f"`{k}`=%s" for k in fields)
        values = list(fields.values()) + [bid]

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f"UPDATE building SET {sets} WHERE id=%s", values)
        if cursor.rowcount == 0:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "未找到该建筑"})
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "msg": "更新成功"})
    except Exception as e:
        print(f"管理员更新建筑错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/uploads/lost-found/<path:filename>")
def serve_lost_found_upload(filename):
    safe = os.path.basename(filename)
    if not safe:
        return jsonify({"code": 0, "msg": "无效文件"}), 404
    return send_from_directory(LOST_FOUND_UPLOAD_DIR, safe)


@app.route("/api/admin/lost-found/upload", methods=["POST"])
@require_admin
def admin_lost_found_upload():
    adm = current_admin_username()
    try:
        os.makedirs(LOST_FOUND_UPLOAD_DIR, exist_ok=True)
        f = request.files.get("file")
        if not f or not f.filename:
            log_auth_event("lost_found_upload", "admin", adm, False, "未选择文件")
            return jsonify({"code": 0, "msg": "请选择图片文件"})
        ext = secure_filename(f.filename).rsplit(".", 1)
        ext = ext[-1].lower() if len(ext) > 1 else ""
        if ext not in LOST_FOUND_ALLOWED_EXT:
            log_auth_event("lost_found_upload", "admin", adm, False, f"不支持的扩展名: {ext}")
            return jsonify({"code": 0, "msg": "仅支持 png、jpg、jpeg、gif、webp"})
        stored = f"{uuid.uuid4().hex}.{ext}"
        path_fs = os.path.join(LOST_FOUND_UPLOAD_DIR, stored)
        f.save(path_fs)
        rel = f"/uploads/lost-found/{stored}"
        log_auth_event("lost_found_upload", "admin", adm, True, f"path={rel}")
        return jsonify({"code": 1, "msg": "上传成功", "data": {"imagePath": rel}})
    except Exception as e:
        print(f"失物图片上传错误: {e}")
        log_auth_event("lost_found_upload", "admin", adm, False, str(e)[:500])
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/lost-found/list", methods=["GET"])
@require_admin
def admin_lost_found_list():
    try:
        ensure_lost_found_table()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, image_path, name, shape_desc, size_desc, color_desc,
                   lost_location, description, published, sort_order, created_at, updated_at
            FROM lost_found_item
            ORDER BY sort_order ASC, id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [lost_found_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"管理员失物列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/lost-found/list", methods=["GET"])
def public_lost_found_list():
    try:
        ensure_lost_found_table()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, image_path, name, shape_desc, size_desc, color_desc,
                   lost_location, description, published, sort_order, created_at, updated_at
            FROM lost_found_item
            WHERE published = 1
            ORDER BY sort_order ASC, id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [lost_found_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"失物公开列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


def _unlink_lost_found_stored_file(image_path):
    if not image_path or "/uploads/lost-found/" not in image_path:
        return
    fn = os.path.basename(image_path.split("/")[-1])
    if not fn or ".." in fn:
        return
    full = os.path.join(LOST_FOUND_UPLOAD_DIR, fn)
    try:
        if os.path.isfile(full):
            os.remove(full)
    except OSError:
        pass


@app.route("/api/admin/lost-found/create", methods=["POST"])
@require_admin
def admin_lost_found_create():
    try:
        ensure_lost_found_table()
        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        image_path = (data.get("imagePath") or "").strip()
        shape = (data.get("shape") or "").strip()
        size_desc = (data.get("sizeDesc") or "").strip()
        color_desc = (data.get("color") or "").strip()
        lost_location = (data.get("lostLocation") or "").strip()
        description = (data.get("description") or "").strip()
        published = 1 if data.get("published") else 0
        sort_order = int(data.get("sortOrder") or 0)

        if not name or len(name) > 120:
            return jsonify({"code": 0, "msg": "物品名称不能为空且不超过120字"})
        if not image_path or len(image_path) > 512:
            return jsonify({"code": 0, "msg": "请先上传物品图片"})
        if not validate_inputs_safe([name, shape, size_desc, color_desc, lost_location, description]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})
        if len(shape) > 80 or len(size_desc) > 120 or len(color_desc) > 80 or len(lost_location) > 200:
            return jsonify({"code": 0, "msg": "字段长度超出限制"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO lost_found_item
            (image_path, name, shape_desc, size_desc, color_desc, lost_location, description, published, sort_order)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                image_path,
                name,
                shape,
                size_desc,
                color_desc,
                lost_location,
                description,
                published,
                sort_order,
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        cursor.close()
        conn.close()
        log_auth_event(
            "lost_found_create",
            "admin",
            current_admin_username(),
            True,
            f"id={new_id} name={name} published={published}",
        )
        return jsonify({"code": 1, "msg": "已创建", "data": {"id": new_id}})
    except Exception as e:
        print(f"管理员创建失物错误: {e}")
        log_auth_event(
            "lost_found_create",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/lost-found/update", methods=["POST"])
@require_admin
def admin_lost_found_update():
    try:
        ensure_lost_found_table()
        data = request.get_json(silent=True) or {}
        item_id = data.get("id")
        if item_id is None:
            return jsonify({"code": 0, "msg": "缺少 id"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT image_path FROM lost_found_item WHERE id = %s",
            (item_id,),
        )
        old = cursor.fetchone()
        if not old:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})

        fields = {}
        if "name" in data:
            name = (data.get("name") or "").strip()
            if not name or len(name) > 120:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "物品名称不合法"})
            fields["name"] = name
        if "imagePath" in data:
            image_path = (data.get("imagePath") or "").strip()
            if not image_path or len(image_path) > 512:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "图片路径不合法"})
            fields["image_path"] = image_path
        if "shape" in data:
            fields["shape_desc"] = (data.get("shape") or "").strip()[:80]
        if "sizeDesc" in data:
            fields["size_desc"] = (data.get("sizeDesc") or "").strip()[:120]
        if "color" in data:
            fields["color_desc"] = (data.get("color") or "").strip()[:80]
        if "lostLocation" in data:
            fields["lost_location"] = (data.get("lostLocation") or "").strip()[:200]
        if "description" in data:
            fields["description"] = (data.get("description") or "").strip()
        if "published" in data:
            fields["published"] = 1 if data.get("published") else 0
        if "sortOrder" in data:
            fields["sort_order"] = int(data.get("sortOrder") or 0)

        check_vals = []
        for k, v in fields.items():
            if isinstance(v, str):
                check_vals.append(v)
        if check_vals and not validate_inputs_safe(check_vals):
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        if not fields:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "没有要更新的字段"})

        new_path = fields.get("image_path")
        old_path = (old.get("image_path") or "").strip()
        if new_path and new_path != old_path:
            _unlink_lost_found_stored_file(old_path)

        sets = ", ".join(f"`{k}`=%s" for k in fields)
        values = list(fields.values()) + [item_id]
        cursor.execute(f"UPDATE lost_found_item SET {sets} WHERE id=%s", values)
        conn.commit()
        cursor.close()
        conn.close()
        keys = ",".join(sorted(fields.keys()))
        log_auth_event(
            "lost_found_update",
            "admin",
            current_admin_username(),
            True,
            f"id={item_id} fields={keys}",
        )
        return jsonify({"code": 1, "msg": "更新成功"})
    except Exception as e:
        print(f"管理员更新失物错误: {e}")
        log_auth_event(
            "lost_found_update",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/lost-found/delete", methods=["POST"])
@require_admin
def admin_lost_found_delete():
    try:
        ensure_lost_found_table()
        data = request.get_json(silent=True) or {}
        item_id = data.get("id")
        if item_id is None:
            return jsonify({"code": 0, "msg": "缺少 id"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT image_path, name FROM lost_found_item WHERE id = %s",
            (item_id,),
        )
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})
        img = (row.get("image_path") or "").strip()
        item_name = (row.get("name") or "").strip()[:200]
        cursor.execute("DELETE FROM lost_found_item WHERE id = %s", (item_id,))
        conn.commit()
        cursor.close()
        conn.close()
        _unlink_lost_found_stored_file(img)
        log_auth_event(
            "lost_found_delete",
            "admin",
            current_admin_username(),
            True,
            f"id={item_id} name={item_name}",
        )
        return jsonify({"code": 1, "msg": "已删除"})
    except Exception as e:
        print(f"管理员删除失物错误: {e}")
        log_auth_event(
            "lost_found_delete",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/uploads/campus-notice/<path:filename>")
def serve_campus_notice_upload(filename):
    safe = os.path.basename(filename)
    if not safe:
        return jsonify({"code": 0, "msg": "无效文件"}), 404
    return send_from_directory(CAMPUS_NOTICE_UPLOAD_DIR, safe)


@app.route("/api/admin/campus-notice/upload", methods=["POST"])
@require_admin
def admin_campus_notice_upload():
    adm = current_admin_username()
    try:
        os.makedirs(CAMPUS_NOTICE_UPLOAD_DIR, exist_ok=True)
        f = request.files.get("file")
        if not f or not f.filename:
            log_auth_event("campus_notice_upload", "admin", adm, False, "未选择文件")
            return jsonify({"code": 0, "msg": "请选择图片文件"})
        ext = secure_filename(f.filename).rsplit(".", 1)
        ext = ext[-1].lower() if len(ext) > 1 else ""
        if ext not in CAMPUS_NOTICE_ALLOWED_EXT:
            log_auth_event("campus_notice_upload", "admin", adm, False, f"不支持的扩展名: {ext}")
            return jsonify({"code": 0, "msg": "仅支持 png、jpg、jpeg、gif、webp"})
        stored = f"{uuid.uuid4().hex}.{ext}"
        path_fs = os.path.join(CAMPUS_NOTICE_UPLOAD_DIR, stored)
        f.save(path_fs)
        rel = f"/uploads/campus-notice/{stored}"
        log_auth_event("campus_notice_upload", "admin", adm, True, f"path={rel}")
        return jsonify({"code": 1, "msg": "上传成功", "data": {"imagePath": rel}})
    except Exception as e:
        print(f"校园通知图片上传错误: {e}")
        log_auth_event("campus_notice_upload", "admin", adm, False, str(e)[:500])
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/campus-notice/list", methods=["GET"])
@require_admin
def admin_campus_notice_list():
    try:
        ensure_campus_notice_table()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, title, category, notice_body, image_path, published, sort_order, created_at, updated_at
            FROM campus_notice
            ORDER BY sort_order ASC, id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [campus_notice_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"管理员校园通知列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/campus-notice/list", methods=["GET"])
def public_campus_notice_list():
    try:
        ensure_campus_notice_table()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, title, category, notice_body, image_path, published, sort_order, created_at, updated_at
            FROM campus_notice
            WHERE published = 1
            ORDER BY sort_order ASC, id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [campus_notice_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"校园通知公开列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


def _unlink_campus_notice_stored_file(image_path):
    if not image_path or "/uploads/campus-notice/" not in image_path:
        return
    fn = os.path.basename(image_path.split("/")[-1])
    if not fn or ".." in fn:
        return
    full = os.path.join(CAMPUS_NOTICE_UPLOAD_DIR, fn)
    try:
        if os.path.isfile(full):
            os.remove(full)
    except OSError:
        pass


@app.route("/api/admin/campus-notice/create", methods=["POST"])
@require_admin
def admin_campus_notice_create():
    try:
        ensure_campus_notice_table()
        data = request.get_json(silent=True) or {}
        title = (data.get("title") or "").strip()
        category = (data.get("category") or "general").strip()
        body = (data.get("body") or "").strip()
        image_path = (data.get("imagePath") or "").strip()
        published = 1 if data.get("published") else 0
        sort_order = int(data.get("sortOrder") or 0)

        if category not in CAMPUS_NOTICE_CATEGORIES:
            return jsonify({"code": 0, "msg": "通知类型不合法"})
        if not title or len(title) > 200:
            return jsonify({"code": 0, "msg": "标题不能为空且不超过200字"})
        if not body or len(body) > 20000:
            return jsonify({"code": 0, "msg": "正文不能为空且不超过20000字"})
        if len(image_path) > 512:
            return jsonify({"code": 0, "msg": "图片路径过长"})
        if not validate_inputs_safe([title, body, image_path]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO campus_notice
            (title, category, notice_body, image_path, published, sort_order)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (title, category, body, image_path, published, sort_order),
        )
        conn.commit()
        new_id = cursor.lastrowid
        cursor.close()
        conn.close()
        log_auth_event(
            "campus_notice_create",
            "admin",
            current_admin_username(),
            True,
            f"id={new_id} title={title[:80]} published={published}",
        )
        return jsonify({"code": 1, "msg": "已创建", "data": {"id": new_id}})
    except Exception as e:
        print(f"管理员创建校园通知错误: {e}")
        log_auth_event(
            "campus_notice_create",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/campus-notice/update", methods=["POST"])
@require_admin
def admin_campus_notice_update():
    try:
        ensure_campus_notice_table()
        data = request.get_json(silent=True) or {}
        item_id = data.get("id")
        if item_id is None:
            return jsonify({"code": 0, "msg": "缺少 id"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT image_path FROM campus_notice WHERE id = %s",
            (item_id,),
        )
        old = cursor.fetchone()
        if not old:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})

        fields = {}
        if "title" in data:
            title = (data.get("title") or "").strip()
            if not title or len(title) > 200:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "标题不合法"})
            fields["title"] = title
        if "category" in data:
            category = (data.get("category") or "general").strip()
            if category not in CAMPUS_NOTICE_CATEGORIES:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "通知类型不合法"})
            fields["category"] = category
        if "body" in data:
            body = (data.get("body") or "").strip()
            if not body or len(body) > 20000:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "正文不合法"})
            fields["notice_body"] = body
        if "imagePath" in data:
            image_path = (data.get("imagePath") or "").strip()
            if len(image_path) > 512:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "图片路径不合法"})
            fields["image_path"] = image_path
        if "published" in data:
            fields["published"] = 1 if data.get("published") else 0
        if "sortOrder" in data:
            fields["sort_order"] = int(data.get("sortOrder") or 0)

        check_vals = []
        for k, v in fields.items():
            if isinstance(v, str):
                check_vals.append(v)
        if check_vals and not validate_inputs_safe(check_vals):
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        if not fields:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "没有要更新的字段"})

        new_path = fields.get("image_path")
        old_path = (old.get("image_path") or "").strip()
        if new_path is not None and new_path != old_path:
            _unlink_campus_notice_stored_file(old_path)

        sets = ", ".join(f"`{k}`=%s" for k in fields)
        values = list(fields.values()) + [item_id]
        cursor.execute(f"UPDATE campus_notice SET {sets} WHERE id=%s", values)
        conn.commit()
        cursor.close()
        conn.close()
        keys = ",".join(sorted(fields.keys()))
        log_auth_event(
            "campus_notice_update",
            "admin",
            current_admin_username(),
            True,
            f"id={item_id} fields={keys}",
        )
        return jsonify({"code": 1, "msg": "更新成功"})
    except Exception as e:
        print(f"管理员更新校园通知错误: {e}")
        log_auth_event(
            "campus_notice_update",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/campus-notice/delete", methods=["POST"])
@require_admin
def admin_campus_notice_delete():
    try:
        ensure_campus_notice_table()
        data = request.get_json(silent=True) or {}
        item_id = data.get("id")
        if item_id is None:
            return jsonify({"code": 0, "msg": "缺少 id"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT image_path, title FROM campus_notice WHERE id = %s",
            (item_id,),
        )
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})
        img = (row.get("image_path") or "").strip()
        item_title = (row.get("title") or "").strip()[:200]
        cursor.execute("DELETE FROM campus_notice WHERE id = %s", (item_id,))
        conn.commit()
        cursor.close()
        conn.close()
        _unlink_campus_notice_stored_file(img)
        log_auth_event(
            "campus_notice_delete",
            "admin",
            current_admin_username(),
            True,
            f"id={item_id} title={item_title}",
        )
        return jsonify({"code": 1, "msg": "已删除"})
    except Exception as e:
        print(f"管理员删除校园通知错误: {e}")
        log_auth_event(
            "campus_notice_delete",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


def _seven_day_series(count_by_date):
    """count_by_date: { 'YYYY-MM-DD': int } → 最近 7 天有序列表。"""
    out = []
    today = datetime.now().date()
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        key = d.isoformat()
        c = count_by_date.get(key)
        if c is None:
            for k, v in count_by_date.items():
                if str(k)[:10] == key:
                    c = v
                    break
        out.append(
            {
                "date": f"{d.month:02d}-{d.day:02d}",
                "fullDate": key,
                "count": int(c or 0),
            }
        )
    return out


@app.route("/api/admin/dashboard/overview", methods=["GET"])
@require_admin
def admin_dashboard_overview():
    """校园运行总览：注册、建筑、活跃估算、报修趋势、失物构成、通知发布量（近7日）。"""
    try:
        ensure_lost_found_table()
        ensure_campus_notice_table()
        ensure_repair_ticket_table()
        ensure_auth_log_table()
        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) AS c FROM student")
        register_count = int((cursor.fetchone() or {}).get("c") or 0)

        cursor.execute("SELECT COUNT(*) AS c FROM building")
        building_count = int((cursor.fetchone() or {}).get("c") or 0)

        online_estimate = 0
        try:
            cursor.execute(
                """
                SELECT COUNT(DISTINCT username) AS c FROM auth_event_log
                WHERE event_type = 'login' AND actor_type = 'student' AND success = 1
                  AND created_at >= (NOW() - INTERVAL 30 MINUTE)
                """
            )
            online_estimate = int((cursor.fetchone() or {}).get("c") or 0)
        except Exception:
            online_estimate = 0

        cursor.execute(
            "SELECT COUNT(*) AS c FROM repair_ticket WHERE DATE(created_at) = CURDATE()"
        )
        repair_today = int((cursor.fetchone() or {}).get("c") or 0)

        cursor.execute(
            """
            SELECT DATE(created_at) AS d, COUNT(*) AS c FROM repair_ticket
            WHERE created_at >= (CURDATE() - INTERVAL 6 DAY)
            GROUP BY DATE(created_at)
            """
        )
        repair_by_date = {}
        for r in cursor.fetchall() or []:
            dk = r.get("d")
            key = dk.isoformat() if hasattr(dk, "isoformat") else str(dk)[:10]
            repair_by_date[key] = int(r.get("c") or 0)

        cursor.execute(
            """
            SELECT published, COUNT(*) AS c FROM lost_found_item GROUP BY published
            """
        )
        lost_published = 0
        lost_unpublished = 0
        for r in cursor.fetchall() or []:
            if int(r.get("published") or 0):
                lost_published = int(r.get("c") or 0)
            else:
                lost_unpublished = int(r.get("c") or 0)

        cursor.execute(
            """
            SELECT DATE(created_at) AS d, COUNT(*) AS c FROM campus_notice
            WHERE published = 1 AND created_at >= (CURDATE() - INTERVAL 6 DAY)
            GROUP BY DATE(created_at)
            """
        )
        notice_by_date = {}
        for r in cursor.fetchall() or []:
            dk = r.get("d")
            key = dk.isoformat() if hasattr(dk, "isoformat") else str(dk)[:10]
            notice_by_date[key] = int(r.get("c") or 0)

        cursor.execute("SELECT COUNT(*) AS c FROM campus_notice WHERE published = 1")
        notice_published_total = int((cursor.fetchone() or {}).get("c") or 0)

        cursor.close()
        conn.close()

        repair_series = _seven_day_series(repair_by_date)
        notice_series = _seven_day_series(notice_by_date)

        return jsonify(
            {
                "code": 1,
                "data": {
                    "registerCount": register_count,
                    "onlineEstimate": online_estimate,
                    "buildingCount": building_count,
                    "repairToday": repair_today,
                    "repairSeries": repair_series,
                    "lostFoundPie": [
                        {"name": "已发布", "value": lost_published},
                        {"name": "未发布", "value": lost_unpublished},
                    ],
                    "noticePublishedTotal": notice_published_total,
                    "noticeSeries": notice_series,
                },
            }
        )
    except Exception as e:
        print(f"管理员总览统计错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


def _db_operation_log_table_name():
    """环境变量 DB_OPERATION_LOG_TABLE 可覆盖表名；默认 auth_event_log（与 log_auth_event 一致）。"""
    t = (os.getenv("DB_OPERATION_LOG_TABLE") or "auth_event_log").strip()
    if not re.match(r"^[A-Za-z0-9_]{1,64}$", t):
        return "auth_event_log"
    return t


def _serialize_db_log_cell(val):
    from decimal import Decimal

    if val is None:
        return None
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (bytes, bytearray)):
        try:
            return val.decode("utf-8", errors="replace")[:8000]
        except Exception:
            return str(val)[:8000]
    if hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(val, (dict, list)):
        return val
    if isinstance(val, (int, float, str, bool)):
        return val
    return str(val)[:8000]


def _serialize_db_log_row(row):
    return {k: _serialize_db_log_cell(v) for k, v in row.items()}


LOG_VIEW_CATEGORIES = frozenset(
    {
        "all",
        "student_login",
        "admin_login",
        "repair",
        "lost_found",
        "campus_notice",
        "account",
    }
)


def _db_log_category_where(category, fields):
    """
    仅当表含 event_type（及登录类所需的 actor_type）时追加 WHERE。
    分类与 log_auth_event 的 event_type 一致。
    """
    if category == "all" or "event_type" not in fields:
        return "", []
    et = "`event_type`"
    has_actor = "actor_type" in fields
    at = "`actor_type`"
    if category == "student_login" and has_actor:
        return f" WHERE {at} = %s AND {et} = %s", ["student", "login"]
    if category == "admin_login" and has_actor:
        return f" WHERE {at} = %s AND {et} = %s", ["admin", "login"]
    if category == "repair":
        return (
            f" WHERE {et} IN ('repair_upload','repair_submit','repair_status','repair_delete')",
            [],
        )
    if category == "lost_found":
        return (
            f" WHERE {et} IN ('lost_found_upload','lost_found_create','lost_found_update','lost_found_delete')",
            [],
        )
    if category == "campus_notice":
        return (
            f" WHERE {et} IN ('campus_notice_upload','campus_notice_create','campus_notice_update','campus_notice_delete')",
            [],
        )
    if category == "account":
        return (
            f" WHERE {et} IN ('register','lockout','admin_create_student','unlock','admin_delete_student','admin_update_student')",
            [],
        )
    return "", []


@app.route("/api/admin/db-operation-logs", methods=["GET"])
@require_admin
def admin_db_operation_logs():
    """分页读取日志表；query: category=all|student_login|admin_login|repair|lost_found|campus_notice|account"""
    table = _db_operation_log_table_name()
    try:
        page = max(1, int(request.args.get("page") or 1))
        page_size = min(100, max(1, int(request.args.get("pageSize") or 20)))
        offset = (page - 1) * page_size
        category = (request.args.get("category") or "all").strip().lower()
        if category not in LOG_VIEW_CATEGORIES:
            category = "all"

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES LIKE %s", (table,))
        if not cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify(
                {
                    "code": 0,
                    "msg": (
                        f"当前库中不存在日志表 `{table}`。请确认已执行建表（如启动过 Flask 或 sql/init_auth_event_log.sql），"
                        "或设置环境变量 DB_OPERATION_LOG_TABLE 为实际表名。"
                    ),
                    "data": {"list": [], "total": 0, "columns": [], "table": table, "category": category},
                }
            )

        cursor.execute(f"SHOW COLUMNS FROM `{table}`")
        col_info = cursor.fetchall() or []
        fields = [c["Field"] for c in col_info if c.get("Field")]
        if not fields:
            cursor.close()
            conn.close()
            return jsonify(
                {
                    "code": 0,
                    "msg": "日志表无字段",
                    "data": {"list": [], "total": 0, "columns": [], "category": category},
                }
            )

        order_col = "id" if "id" in fields else ("log_id" if "log_id" in fields else fields[0])
        if not re.match(r"^[A-Za-z0-9_]{1,64}$", order_col):
            order_col = fields[0]

        where_sql, where_params = _db_log_category_where(category, fields)
        filter_applied = bool(where_sql)

        cursor.execute(f"SELECT COUNT(*) AS c FROM `{table}`" + where_sql, where_params)
        total = int((cursor.fetchone() or {}).get("c") or 0)

        cursor.execute(
            f"SELECT * FROM `{table}`" + where_sql + f" ORDER BY `{order_col}` DESC LIMIT %s OFFSET %s",
            (*where_params, page_size, offset),
        )
        rows = cursor.fetchall() or []
        cursor.close()
        conn.close()

        return jsonify(
            {
                "code": 1,
                "data": {
                    "list": [_serialize_db_log_row(r) for r in rows],
                    "total": total,
                    "columns": fields,
                    "table": table,
                    "orderBy": order_col,
                    "page": page,
                    "pageSize": page_size,
                    "category": category,
                    "categoryFilterApplied": filter_applied,
                },
            }
        )
    except Exception as e:
        print(f"数据库操作日志查询错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


def _unlink_repair_stored_file(image_path):
    if not image_path or "/uploads/repair/" not in image_path:
        return
    fn = os.path.basename(image_path.split("/")[-1])
    if not fn or ".." in fn:
        return
    full = os.path.join(REPAIR_UPLOAD_DIR, fn)
    try:
        if os.path.isfile(full):
            os.remove(full)
    except OSError:
        pass


def _repair_phone_ok(phone_raw):
    p = re.sub(r"\s+", "", (phone_raw or "").strip())
    if len(p) < 7 or len(p) > 22:
        return False
    if not re.match(r"^[\d\+\-\(\)]+$", p):
        return False
    digits = re.sub(r"\D", "", p)
    return 7 <= len(digits) <= 15


@app.route("/uploads/repair/<path:filename>")
def serve_repair_upload(filename):
    safe = os.path.basename(filename)
    if not safe:
        return jsonify({"code": 0, "msg": "无效文件"}), 404
    return send_from_directory(REPAIR_UPLOAD_DIR, safe)


@app.route("/api/repair/upload", methods=["POST"])
@limiter.limit("30 per minute")
def student_repair_upload():
    stu = current_student_username()
    try:
        payload, err = student_token_payload()
        if err:
            log_auth_event("repair_upload", "student", stu, False, (err[0] or "")[:200])
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        os.makedirs(REPAIR_UPLOAD_DIR, exist_ok=True)
        f = request.files.get("file")
        if not f or not f.filename:
            log_auth_event("repair_upload", "student", stu, False, "未选择文件")
            return jsonify({"code": 0, "msg": "请选择图片文件"})
        ext = secure_filename(f.filename).rsplit(".", 1)
        ext = ext[-1].lower() if len(ext) > 1 else ""
        if ext not in REPAIR_ALLOWED_EXT:
            log_auth_event("repair_upload", "student", stu, False, f"扩展名: {ext}")
            return jsonify({"code": 0, "msg": "仅支持 png、jpg、jpeg、gif、webp"})
        stored = f"{uuid.uuid4().hex}.{ext}"
        path_fs = os.path.join(REPAIR_UPLOAD_DIR, stored)
        f.save(path_fs)
        rel = f"/uploads/repair/{stored}"
        log_auth_event("repair_upload", "student", stu, True, f"path={rel}")
        return jsonify({"code": 1, "msg": "上传成功", "data": {"imagePath": rel}})
    except Exception as e:
        print(f"报修图片上传错误: {e}")
        log_auth_event("repair_upload", "student", stu, False, str(e)[:500])
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/repair/submit", methods=["POST"])
@limiter.limit("20 per minute")
def student_repair_submit():
    stu = current_student_username()
    try:
        payload, err = student_token_payload()
        if err:
            log_auth_event("repair_submit", "student", stu, False, (err[0] or "")[:200])
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        ensure_repair_ticket_table()
        data = request.get_json(silent=True) or {}
        reporter_name = (data.get("reporterName") or "").strip()
        item_name = (data.get("itemName") or "").strip()
        image_path = (data.get("imagePath") or "").strip()
        location_desc = (data.get("location") or "").strip()
        contact_phone = (data.get("contactPhone") or "").strip()

        if len(reporter_name) < 2 or len(reporter_name) > 80:
            return jsonify({"code": 0, "msg": "报修人姓名长度须在 2-80 字之间"})
        if len(item_name) < 2 or len(item_name) > 120:
            return jsonify({"code": 0, "msg": "报修物品名称长度须在 2-120 字之间"})
        if not image_path or len(image_path) > 512:
            return jsonify({"code": 0, "msg": "请先上传报修现场图片"})
        if len(location_desc) < 2 or len(location_desc) > 200:
            return jsonify({"code": 0, "msg": "报修位置描述长度须在 2-200 字之间"})
        if not _repair_phone_ok(contact_phone):
            return jsonify({"code": 0, "msg": "联系电话格式不正确（7-15 位数字，可含区号横线）"})
        if not validate_inputs_safe([reporter_name, item_name, image_path, location_desc, contact_phone]):
            return jsonify({"code": 0, "msg": "请求包含非法字符"})

        student_username = str(payload.get("sub") or "").strip()[:50]
        phone_store = re.sub(r"\s+", "", contact_phone)[:32]
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO repair_ticket
            (student_username, reporter_name, item_name, image_path, location_desc, contact_phone, status)
            VALUES (%s, %s, %s, %s, %s, %s, 'pending')
            """,
            (
                student_username,
                reporter_name,
                item_name,
                image_path,
                location_desc,
                phone_store,
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        cursor.close()
        conn.close()
        log_auth_event(
            "repair_submit",
            "student",
            student_username,
            True,
            f"id={new_id} item={item_name[:80]}",
        )
        return jsonify({"code": 1, "msg": "报修已提交", "data": {"id": new_id}})
    except Exception as e:
        print(f"学生报修提交错误: {e}")
        log_auth_event("repair_submit", "student", stu, False, str(e)[:500])
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/repair/my-list", methods=["GET"])
def student_repair_my_list():
    try:
        payload, err = student_token_payload()
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        ensure_repair_ticket_table()
        username = str(payload.get("sub") or "").strip()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, student_username, reporter_name, item_name, image_path, location_desc,
                   contact_phone, status, created_at, updated_at
            FROM repair_ticket
            WHERE student_username = %s
            ORDER BY id DESC
            """,
            (username,),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [repair_ticket_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"学生报修列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/repair/list", methods=["GET"])
@require_admin
def admin_repair_list():
    try:
        ensure_repair_ticket_table()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, student_username, reporter_name, item_name, image_path, location_desc,
                   contact_phone, status, created_at, updated_at
            FROM repair_ticket
            ORDER BY id DESC
            """
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": [repair_ticket_row_to_dict(r) for r in rows]})
    except Exception as e:
        print(f"管理员报修列表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/repair/update-status", methods=["POST"])
@require_admin
def admin_repair_update_status():
    try:
        ensure_repair_ticket_table()
        data = request.get_json(silent=True) or {}
        tid = data.get("id")
        status = (data.get("status") or "").strip()
        if tid is None:
            return jsonify({"code": 0, "msg": "缺少 id"})
        if status not in REPAIR_STATUSES:
            return jsonify({"code": 0, "msg": "状态无效"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM repair_ticket WHERE id = %s", (tid,))
        if not cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})
        cursor.execute(
            "UPDATE repair_ticket SET status = %s WHERE id = %s",
            (status, tid),
        )
        conn.commit()
        cursor.close()
        conn.close()
        log_auth_event(
            "repair_status",
            "admin",
            current_admin_username(),
            True,
            f"id={tid} status={status}",
        )
        return jsonify({"code": 1, "msg": "已更新状态"})
    except Exception as e:
        print(f"管理员更新报修状态错误: {e}")
        log_auth_event(
            "repair_status",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/admin/repair/delete", methods=["POST"])
@require_admin
def admin_repair_delete():
    try:
        ensure_repair_ticket_table()
        data = request.get_json(silent=True) or {}
        tid = data.get("id")
        if tid is None:
            return jsonify({"code": 0, "msg": "缺少 id"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT image_path, status, item_name FROM repair_ticket WHERE id = %s",
            (tid,),
        )
        row = cursor.fetchone()
        if not row:
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "记录不存在"})
        if (row.get("status") or "") != "completed":
            cursor.close()
            conn.close()
            return jsonify({"code": 0, "msg": "仅「已完成」的报修可删除"})
        img = (row.get("image_path") or "").strip()
        item_name = (row.get("item_name") or "").strip()[:120]
        cursor.execute("DELETE FROM repair_ticket WHERE id = %s", (tid,))
        conn.commit()
        cursor.close()
        conn.close()
        _unlink_repair_stored_file(img)
        log_auth_event(
            "repair_delete",
            "admin",
            current_admin_username(),
            True,
            f"id={tid} item={item_name}",
        )
        return jsonify({"code": 1, "msg": "已删除"})
    except Exception as e:
        print(f"管理员删除报修错误: {e}")
        log_auth_event(
            "repair_delete",
            "admin",
            current_admin_username(),
            False,
            str(e)[:500],
        )
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/schedule/import", methods=["POST"])
def import_schedule():
    try:
        ensure_schedule_table()
        data = request.get_json(silent=True) or {}
        username = (data.get("username") or "").strip()
        courses = data.get("courses", [])

        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        _, err = validate_student_username_match(username)
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]
        if not isinstance(courses, list) or len(courses) == 0:
            return jsonify({"code": 0, "msg": "课表数据不能为空"})
        if len(courses) > 200:
            return jsonify({"code": 0, "msg": "单次导入条数过多"})

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM course_schedule WHERE username = %s", (username,))

        insert_sql = """
            INSERT INTO course_schedule
            (username, course_name, teacher, location, week_day, start_section, end_section, weeks)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        for item in courses:
            course_name = (item.get("courseName") or "").strip()
            teacher = (item.get("teacher") or "")[:50]
            location = (item.get("location") or "")[:100]
            week_day = int(item.get("weekDay", 0))
            start_section = int(item.get("startSection", 0))
            end_section = int(item.get("endSection", 0))
            weeks = (item.get("weeks") or "")[:50]

            if not course_name:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "课程名称不能为空"})
            if not validate_inputs_safe([course_name, teacher, location, weeks]):
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "课表字段包含非法字符"})
            if week_day < 1 or week_day > 7:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "星期必须在1-7之间"})
            if start_section < 1 or end_section < start_section or end_section > 20:
                cursor.close()
                conn.close()
                return jsonify({"code": 0, "msg": "节次范围不正确"})

            cursor.execute(
                insert_sql,
                (
                    username,
                    course_name,
                    teacher,
                    location,
                    week_day,
                    start_section,
                    end_section,
                    weeks,
                ),
            )

        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "msg": "课表导入成功"})
    except Exception as e:
        print(f"导入课表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/schedule/list", methods=["GET"])
def get_schedule():
    try:
        ensure_schedule_table()
        username = (request.args.get("username") or "").strip()
        if not username:
            return jsonify({"code": 0, "msg": "学号不能为空"})
        _, err = validate_student_username_match(username)
        if err:
            return jsonify({"code": 0, "msg": err[0]}), err[1]

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                id,
                course_name AS courseName,
                teacher,
                location,
                week_day AS weekDay,
                start_section AS startSection,
                end_section AS endSection,
                weeks
            FROM course_schedule
            WHERE username = %s
            ORDER BY week_day, start_section
            """,
            (username,),
        )
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "data": rows})
    except Exception as e:
        print(f"获取课表错误: {e}")
        return jsonify({"code": 0, "msg": str(e)}), 500


@app.route("/api/test", methods=["GET"])
def test():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        return jsonify({"code": 1, "msg": "数据库连接成功", "data": result})
    except Exception as e:
        print(f"数据库测试错误: {e}")
        return jsonify({"code": 0, "msg": f"数据库连接失败: {str(e)}"}), 500


def parse_query_bool(value, default=False):
    """Parse a boolean from a query string value.

    Flask/Werkzeug ``type=bool`` uses Python ``bool(str)``, so ``false`` / ``0``
    become True. Use this for ``is_rainy``, ``has_pe_course``, etc.
    """
    if value is None:
        return default
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def get_schedule_pe_lab_flags_for_weekday(username, week_day):
    """Return (has_pe, has_lab) from DB for the given weekday (1–7, Mon–Sun)."""
    ensure_schedule_table()
    if week_day is None or not (1 <= int(week_day) <= 7):
        week_day = datetime.now().isoweekday()
    else:
        week_day = int(week_day)
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT course_name
                FROM course_schedule
                WHERE username = %s AND week_day = %s
                """,
                (username, week_day),
            )
            rows = cursor.fetchall()
    finally:
        conn.close()
    has_pe = False
    has_lab = False
    for row in rows:
        name = str(row.get("course_name") or "")
        if "体育" in name:
            has_pe = True
        if "实验" in name:
            has_lab = True
    return has_pe, has_lab


def evaluate_travel_condition(condition, weather_data, course_data, user_data):
    """评估出行提示词触发条件"""
    try:
        # 解析条件表达式
        if 'temp>=' in condition:
            temp_threshold = int(condition.split('temp>=')[1].split()[0])
            return weather_data.get('temp', 0) >= temp_threshold
        elif 'temp<' in condition:
            temp_threshold = int(condition.split('temp<')[1].split()[0])
            return weather_data.get('temp', 0) < temp_threshold
        elif 'temp>=' in condition and 'temp<' in condition:
            # 处理范围条件 temp>=25 AND temp<30
            parts = condition.split(' AND ')
            min_temp = int(parts[0].split('temp>=')[1])
            max_temp = int(parts[1].split('temp<')[1])
            temp = weather_data.get('temp', 0)
            return min_temp <= temp < max_temp
        elif 'rain_prob>=' in condition:
            rain_threshold = int(condition.split('rain_prob>=')[1])
            return weather_data.get('rainProb', 0) >= rain_threshold
        elif 'is_rainy' in condition:
            return weather_data.get('isRainy', False)
        elif 'has_pe_course' in condition:
            return course_data.get('hasPeCourse', False)
        elif 'has_lab_course' in condition:
            return course_data.get('hasLabCourse', False)
        elif 'humidity>=' in condition:
            humidity_threshold = int(condition.split('humidity>=')[1])
            return weather_data.get('humidity', 0) >= humidity_threshold
        else:
            return False
    except Exception as e:
        print(f"评估条件失败: {condition}, 错误: {e}")
        return False


def replace_travel_template_variables(content, weather_data, course_data, user_data):
    """替换出行提示词模板变量"""
    try:
        content = content.replace('{temp}', str(weather_data.get('temp', '')))
        content = content.replace('{weather}', weather_data.get('desc', ''))
        content = content.replace('{rain_prob}', str(weather_data.get('rainProb', '')))
        content = content.replace('{humidity}', str(weather_data.get('humidity', '')))
        return content
    except Exception as e:
        print(f"替换模板变量失败: {e}")
        return content


@app.route("/api/travel/reminders", methods=["GET"])
def get_travel_reminders():
    """获取出行提示词"""
    try:
        # 获取请求参数
        temp = request.args.get('temp', type=int)
        weather_desc = request.args.get('weather', '')
        rain_prob = request.args.get('rain_prob', type=int, default=0)
        humidity = request.args.get('humidity', type=int, default=0)
        is_rainy = parse_query_bool(request.args.get("is_rainy"), False)
        gender = request.args.get('gender', '男')
        username = (request.args.get("username") or "").strip()

        if username:
            _, err = validate_student_username_match(username)
            if err:
                return jsonify({"code": 0, "msg": err[0]}), err[1]
            has_pe_course, has_lab_course = get_schedule_pe_lab_flags_for_weekday(
                username, request.args.get("week_day", type=int)
            )
        else:
            has_pe_course = parse_query_bool(request.args.get("has_pe_course"), False)
            has_lab_course = parse_query_bool(request.args.get("has_lab_course"), False)

        # 构建数据
        weather_data = {
            'temp': temp,
            'desc': weather_desc,
            'rainProb': rain_prob,
            'humidity': humidity,
            'isRainy': is_rainy
        }
        course_data = {
            'hasPeCourse': has_pe_course,
            'hasLabCourse': has_lab_course
        }
        user_data = {
            'gender': gender
        }

        # 从数据库获取提示词
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                # 获取启用的提示词
                cursor.execute("""
                    SELECT * FROM travel_reminders 
                    WHERE status = 1 
                    ORDER BY priority DESC
                """)
                reminders = cursor.fetchall()

                # 筛选匹配的提示词并按类型分组
                clothing_reminders = []
                rain_reminders = []
                course_reminders = []
                extra_reminders = []
                
                for reminder in reminders:
                    # 检查性别匹配
                    if reminder['gender'] not in ['all', gender]:
                        continue

                    # 评估触发条件
                    if evaluate_travel_condition(reminder['trigger_condition'], weather_data, course_data, user_data):
                        # 替换模板变量
                        content = replace_travel_template_variables(reminder['content'], weather_data, course_data, user_data)
                        
                        reminder_item = {
                            'type': reminder['reminder_type'],
                            'icon': reminder['icon'],
                            'title': reminder['title'],
                            'text': content,
                            'priority': reminder['priority']
                        }
                        
                        # 按类型分组
                        if reminder['reminder_type'] == 'clothing':
                            clothing_reminders.append(reminder_item)
                        elif reminder['reminder_type'] == 'rain':
                            rain_reminders.append(reminder_item)
                        elif reminder['reminder_type'] in ['sport', 'lab']:
                            course_reminders.append(reminder_item)
                        elif reminder['reminder_type'] == 'clothing_extra':
                            extra_reminders.append(reminder_item)

                # 选择性返回最相关的提示词
                selected_reminders = []
                
                # 1. 穿衣建议：只返回最高优先级的一个
                if clothing_reminders:
                    clothing_reminders.sort(key=lambda x: x['priority'], reverse=True)
                    selected_reminders.append(clothing_reminders[0])
                
                # 2. 降雨提示：只返回最高优先级的一个
                if rain_reminders:
                    rain_reminders.sort(key=lambda x: x['priority'], reverse=True)
                    selected_reminders.append(rain_reminders[0])
                
                # 3. 课程提醒：返回所有匹配的课程提醒（体育课、实验课等）
                if course_reminders:
                    course_reminders.sort(key=lambda x: x['priority'], reverse=True)
                    selected_reminders.extend(course_reminders)
                
                # 4. 额外穿衣建议：只在有穿衣建议时才添加
                if extra_reminders and clothing_reminders:
                    extra_reminders.sort(key=lambda x: x['priority'], reverse=True)
                    selected_reminders.extend(extra_reminders)

                # 按优先级重新排序
                selected_reminders.sort(key=lambda x: x['priority'], reverse=True)

                return jsonify({
                    'code': 1,
                    'msg': '获取成功',
                    'data': selected_reminders
                })

        finally:
            conn.close()

    except Exception as e:
        print(f"获取出行提示词失败: {e}")
        return jsonify({
            'code': 0,
            'msg': f'获取失败: {str(e)}',
            'data': []
        })


if __name__ == "__main__":
    print("启动 Flask 服务器...")
    print("服务器地址: http://localhost:5000")
    try:
        ensure_admin_table()
        ensure_auth_log_table()
        ensure_account_security_columns()
        ensure_lost_found_table()
        ensure_campus_notice_table()
        ensure_repair_ticket_table()
        print("已检查 admin / auth_event_log / 账号安全字段。")
    except Exception as e:
        print(f"初始化数据库结构失败，请检查数据库: {e}")
    app.run(host="0.0.0.0", port=5000, debug=False)
