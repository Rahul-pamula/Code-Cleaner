"""The same sample after fixing the findings Code Cleaner reported in messy.py."""
import ast
import os
import sqlite3
import subprocess

API_KEY = os.environ.get("APP_API_KEY", "")


def get_user(conn, username):
    """Look up a user with a parameterized query."""
    return conn.execute("SELECT * FROM users WHERE name = ?", (username,)).fetchall()


def backup(path):
    """Archive a directory without going through a shell."""
    if not os.path.isdir(path):
        raise ValueError(f"not a directory: {path}")
    subprocess.run(["tar", "czf", "backup.tgz", "--", path], check=True)


def calc(expr):
    """Evaluate a Python literal safely."""
    try:
        return ast.literal_eval(expr)
    except (ValueError, SyntaxError):
        return None


def handler():
    """Read a user name and a directory, then look up and back up."""
    name = input("user: ")
    with sqlite3.connect("app.db") as conn:
        get_user(conn, name)
    backup(input("dir: "))
