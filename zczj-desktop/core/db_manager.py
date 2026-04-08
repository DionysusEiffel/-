import configparser
import os
import pyodbc


CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.ini")


def _conn_str(host, port, database, username, password, driver="ODBC Driver 17 for SQL Server"):
    return (
        f"DRIVER={{{driver}}};"
        f"SERVER={host},{port};"
        f"DATABASE={database};"
        f"UID={username};"
        f"PWD={password};"
        "Connection Timeout=10;"
    )


class DBManager:
    def __init__(self):
        self.config = configparser.ConfigParser()
        self.config.read(CONFIG_PATH, encoding="utf-8")
        self._dest_conn = None

    # ── 目标数据库 ──────────────────────────────────────────────

    def get_dest_config(self):
        if not self.config.has_section("dest_db"):
            return None
        s = self.config["dest_db"]
        return {
            "host": s.get("host", ""),
            "port": int(s.get("port", 1433)),
            "database": s.get("database", ""),
            "username": s.get("username", ""),
            "password": s.get("password", ""),
            "driver": s.get("driver", "ODBC Driver 17 for SQL Server"),
        }

    def dest_connection(self):
        cfg = self.get_dest_config()
        if not cfg:
            raise RuntimeError("未配置存数数据库，请先在设置中配置。")
        return pyodbc.connect(_conn_str(**cfg), autocommit=False)

    def test_dest_connection(self):
        try:
            conn = self.dest_connection()
            conn.close()
            return True, "连接成功"
        except Exception as e:
            return False, str(e)

    def save_dest_config(self, host, port, database, username, password, driver="ODBC Driver 17 for SQL Server"):
        if not self.config.has_section("dest_db"):
            self.config.add_section("dest_db")
        self.config.set("dest_db", "host", host)
        self.config.set("dest_db", "port", str(port))
        self.config.set("dest_db", "database", database)
        self.config.set("dest_db", "username", username)
        self.config.set("dest_db", "password", password)
        self.config.set("dest_db", "driver", driver)
        self._write_config()

    # ── 取数数据库 ──────────────────────────────────────────────

    def get_source_configs(self):
        count = int(self.config.get("source_db_count", "count", fallback="0"))
        sources = []
        for i in range(1, count + 1):
            sec = f"source_db_{i}"
            if self.config.has_section(sec):
                s = self.config[sec]
                sources.append({
                    "index": i,
                    "name": s.get("name", f"取数库{i}"),
                    "host": s.get("host", ""),
                    "port": int(s.get("port", 1433)),
                    "database": s.get("database", ""),
                    "username": s.get("username", ""),
                    "password": s.get("password", ""),
                    "driver": s.get("driver", "ODBC Driver 17 for SQL Server"),
                    "enabled": s.getboolean("enabled", True),
                })
        return sources

    def save_source_configs(self, sources):
        old_count = int(self.config.get("source_db_count", "count", fallback="0"))
        for i in range(1, old_count + 1):
            sec = f"source_db_{i}"
            if self.config.has_section(sec):
                self.config.remove_section(sec)
        if not self.config.has_section("source_db_count"):
            self.config.add_section("source_db_count")
        self.config.set("source_db_count", "count", str(len(sources)))
        for idx, src in enumerate(sources, 1):
            sec = f"source_db_{idx}"
            self.config.add_section(sec)
            self.config.set(sec, "name", src.get("name", f"取数库{idx}"))
            self.config.set(sec, "host", src["host"])
            self.config.set(sec, "port", str(src.get("port", 1433)))
            self.config.set(sec, "database", src["database"])
            self.config.set(sec, "username", src["username"])
            self.config.set(sec, "password", src["password"])
            self.config.set(sec, "driver", src.get("driver", "ODBC Driver 17 for SQL Server"))
            self.config.set(sec, "enabled", str(src.get("enabled", True)).lower())
        self._write_config()

    def source_connections(self):
        conns = []
        for src in self.get_source_configs():
            if src["enabled"]:
                cfg = {k: v for k, v in src.items() if k not in ("index", "name", "enabled")}
                conns.append((src["name"], pyodbc.connect(_conn_str(**cfg), autocommit=True)))
        return conns

    def test_source_connection(self, host, port, database, username, password, driver="ODBC Driver 17 for SQL Server"):
        try:
            conn = pyodbc.connect(_conn_str(host, port, database, username, password, driver), autocommit=True)
            conn.close()
            return True, "连接成功"
        except Exception as e:
            return False, str(e)

    # ── 管理员密码 ──────────────────────────────────────────────

    def verify_admin_password(self, pwd):
        stored = self.config.get("admin", "password", fallback="admin123")
        return pwd == stored

    def set_admin_password(self, pwd):
        if not self.config.has_section("admin"):
            self.config.add_section("admin")
        self.config.set("admin", "password", pwd)
        self._write_config()

    # ── 科室字典（从取数库读取）─────────────────────────────────

    def get_dept_list(self):
        results = []
        try:
            for name, conn in self.source_connections():
                try:
                    cursor = conn.cursor()
                    cursor.execute(
                        "SELECT code, name, py_code FROM zd_unit_code "
                        "WHERE deleted IS NULL OR deleted <> '1' ORDER BY py_code"
                    )
                    for row in cursor.fetchall():
                        code = (row[0] or "").strip()
                        dept_name = (row[1] or "").strip()
                        py = (row[2] or "").strip()
                        if code and dept_name and (code, dept_name) not in [(r["code"], r["name"]) for r in results]:
                            results.append({"code": code, "name": dept_name, "py_code": py})
                except Exception:
                    pass
                finally:
                    conn.close()
        except Exception:
            pass
        return results

    # ── 通用查询 ────────────────────────────────────────────────

    def execute_dest(self, sql, params=None):
        conn = self.dest_connection()
        try:
            cursor = conn.cursor()
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            conn.commit()
            return cursor
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def query_dest(self, sql, params=None):
        conn = self.dest_connection()
        try:
            cursor = conn.cursor()
            if params:
                cursor.execute(sql, params)
            else:
                cursor.execute(sql)
            columns = [desc[0] for desc in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
            return rows
        finally:
            conn.close()

    def _write_config(self):
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            self.config.write(f)


db_manager = DBManager()
