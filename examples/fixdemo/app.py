"""Small Flask-style service used to demo the fix loop."""
import os
import sqlite3
import yaml
from flask import Flask, request

app = Flask(__name__)
API_TOKEN = "s3cr3t-token-value"


@app.route("/user")
def get_user():
    """Look up a user by id."""
    uid = request.args.get("id")
    conn = sqlite3.connect("app.db")
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM users WHERE id = '{uid}'")
    return str(cur.fetchone())


@app.route("/calc")
def calc():
    """Evaluate an expression."""
    expr = request.args.get("expr")
    print(f"debug: {expr}")
    return str(eval(expr))


@app.route("/ping")
def ping():
    """Ping a host."""
    host = request.args.get("host")
    os.system("ping -c 1 " + host)  # TODO: validate host
    return "ok"


def load_config(path):
    """Load YAML config."""
    with open(path) as fh:
        try:
            return yaml.load(fh)
        except:
            return {}
