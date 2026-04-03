import sqlite3
from flask import Flask, request

app = Flask(__name__)


def init_db() -> None:
    conn = sqlite3.connect("/tmp/sqli_demo.db")
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT, secret TEXT)")
    cur.execute("DELETE FROM users")
    cur.execute("INSERT INTO users(username, secret) VALUES ('admin', 'flag{demo_web_flag}')")
    cur.execute("INSERT INTO users(username, secret) VALUES ('guest', 'guest_secret')")
    conn.commit()
    conn.close()


@app.get("/")
def index() -> str:
    username = request.args.get("username", "guest")
    conn = sqlite3.connect("/tmp/sqli_demo.db")
    cur = conn.cursor()

    # intentionally vulnerable for training purposes
    query = f"SELECT username, secret FROM users WHERE username = '{username}'"
    try:
        cur.execute(query)
        row = cur.fetchone()
    except Exception as exc:
        conn.close()
        return f"SQL Error: {exc}"

    conn.close()

    if not row:
        return "No user found"

    return f"Hello {row[0]}, secret={row[1]}"


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8080)
