#!/usr/bin/env python3

"""

独立运行：从数据库读取 auth_event_log，解密 detail 字段，一键导出为 CSV。

用法（在项目 backend 目录下）:

  python export_auth_logs.py

  python export_auth_logs.py --out D:/logs/auth_events.csv



依赖：与主项目相同的 .env（MYSQL_*、SECRET_KEY 或 FIELD_ENCRYPTION_KEY）

"""



from __future__ import annotations



import argparse

import base64

import csv

import hashlib

import os

import sys

from datetime import datetime



import pymysql

from dotenv import load_dotenv



load_dotenv()





def get_fernet():

    from cryptography.fernet import Fernet



    secret = os.getenv("SECRET_KEY", "dev-secret-change-me")

    env_key = (os.getenv("FIELD_ENCRYPTION_KEY") or "").strip()

    if env_key:

        return Fernet(env_key.encode("ascii"))

    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())

    return Fernet(key)





def decrypt_detail(cipher: str) -> str:

    if not cipher:

        return ""

    try:

        return get_fernet().decrypt(cipher.encode("ascii")).decode("utf-8")

    except Exception:

        return "<解密失败>"





def connect():

    return pymysql.connect(

        host=os.getenv("MYSQL_HOST", "localhost"),

        user=os.getenv("MYSQL_USER", "root"),

        password=os.getenv("MYSQL_PASSWORD", "CD529280a."),

        database=os.getenv("MYSQL_DATABASE", "my_base"),

        charset="utf8mb4",

        cursorclass=pymysql.cursors.DictCursor,

    )





def main():

    parser = argparse.ArgumentParser(description="导出注册/登录审计日志为 CSV")

    parser.add_argument(

        "--out",

        default="",

        help="输出 CSV 路径，默认为当前目录 auth_event_log_export_时间戳.csv",

    )

    args = parser.parse_args()



    out_path = args.out

    if not out_path:

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")

        out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"auth_event_log_export_{ts}.csv")



    try:

        conn = connect()

    except Exception as e:

        print(f"数据库连接失败: {e}", file=sys.stderr)

        sys.exit(1)



    try:

        with conn.cursor() as cur:

            cur.execute("SHOW TABLES LIKE 'auth_event_log'")

            if not cur.fetchone():

                print(

                    "表 auth_event_log 不存在。请先启动一次后端 Flask（会自动建表）后再导出。",

                    file=sys.stderr,

                )

                sys.exit(2)

            cur.execute(

                """

                SELECT id, event_type, actor_type, username, success, client_ip,

                       user_agent, detail_cipher, created_at

                FROM auth_event_log

                ORDER BY id ASC

                """

            )

            rows = cur.fetchall()

    finally:

        conn.close()



    fieldnames = [

        "id",

        "event_type",

        "actor_type",

        "username",

        "success",

        "client_ip",

        "user_agent",

        "detail",

        "created_at",

    ]



    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:

        w = csv.DictWriter(f, fieldnames=fieldnames)

        w.writeheader()

        for r in rows:

            w.writerow(

                {

                    "id": r["id"],

                    "event_type": r["event_type"],

                    "actor_type": r["actor_type"],

                    "username": r["username"],

                    "success": r["success"],

                    "client_ip": r["client_ip"],

                    "user_agent": r["user_agent"],

                    "detail": decrypt_detail(r.get("detail_cipher") or ""),

                    "created_at": r["created_at"].strftime("%Y-%m-%d %H:%M:%S")

                    if hasattr(r["created_at"], "strftime")

                    else str(r["created_at"]),

                }

            )



    print(f"已导出 {len(rows)} 条记录到: {out_path}")





if __name__ == "__main__":

    main()

