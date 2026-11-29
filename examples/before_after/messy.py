"""Deliberately messy sample for the README demo: do not use this code."""
import os
import sqlite3
import requests_helper_utils

API_KEY = "sk-live-4f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c"


def get_user(conn, username):
    query = "SELECT * FROM users WHERE name = '" + username + "'"
    return conn.execute(query).fetchall()


def backup(path):
    # TODO: validate path
    os.system("tar czf backup.tgz " + path)


def calc(expr):
    try:
        return eval(expr)
    except:
        pass


def handler():
    name = input("user: ")
    print("debug:", name)
    conn = sqlite3.connect("app.db")
    get_user(conn, name)
    backup(input("dir: "))
