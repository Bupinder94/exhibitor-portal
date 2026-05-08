from flask import Flask, render_template, request, session, redirect
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "supersecretkey123"


# ---------------------- DATABASE SETUP ----------------------
def init_db():
    conn = sqlite3.connect("exhibitor.db")
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS uploads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT,
            filename TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS checklist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT,
            item TEXT,
            status TEXT
        )
    """)
 # -------------------------
    # CREATE DEFAULT ADMIN USER
    # -------------------------
    cursor.execute("SELECT * FROM users WHERE email=?", ("admin@portal.com",))
    admin_exists = cursor.fetchone()

    if not admin_exists:
        cursor.execute(
            "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
            ("Admin", "admin@portal.com", "admin123", "admin")
        )
    conn.commit()
    conn.close()


init_db()


def get_db_connection():
    conn = sqlite3.connect("exhibitor.db")
    conn.row_factory = sqlite3.Row
    return conn


# ---------------------- LOGIN ----------------------
@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")  # admin or user

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM users WHERE email=? AND password=? AND role=?", 
                       (email, password, role))
        user = cursor.fetchone()

        if user:
            session["user"] = email
            session["role"] = role
            conn.close()
            return redirect("/dashboard")

        conn.close()
        return "Invalid login"

    return render_template("login.html")


# ---------------------- DASHBOARD (ONE PAGE) ----------------------
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/login")

    email = session["user"]
    role = session["role"]

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM users WHERE email=?", (email,))
    user = cursor.fetchone()

    cursor.execute("SELECT * FROM checklist WHERE user_email=?", (email,))
    checklist = cursor.fetchall()

    cursor.execute("SELECT * FROM uploads WHERE user_email=?", (email,))
    files = cursor.fetchall()

    cursor.execute("SELECT * FROM users")
    all_users = cursor.fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        user=user,
        checklist=checklist,
        files=files,
        all_users=all_users,
        role=role
    )


# ---------------------- UPDATE CHECKLIST ----------------------
@app.route("/update_checklist/<int:item_id>/<string:new_status>")
def update_checklist(item_id, new_status):
    if "user" not in session:
        return redirect("/login")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE checklist SET status=? WHERE id=?", (new_status, item_id))
    conn.commit()
    conn.close()

    return redirect("/dashboard")


# ---------------------- FILE UPLOAD ----------------------
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@app.route("/upload_file", methods=["POST"])
def upload_file():
    if "user" not in session:
        return redirect("/login")

    file = request.files["file"]
    if not file.filename:
        return redirect("/dashboard")

    filepath = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(filepath)

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO uploads (user_email, filename) VALUES (?, ?)",
                   (session["user"], file.filename))
    conn.commit()
    conn.close()

    return redirect("/dashboard")


# ---------------------- ADMIN CREATE USER ----------------------
@app.route("/create_user", methods=["POST"])
def create_user():
    if session["role"] != "admin":
        return "Access denied"

    username = request.form.get("username")
    email = request.form.get("email")
    password = request.form.get("password")

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        "INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
        (username, email, password, "user")
    )

    default_items = ["Company Profile", "Upload Documents", "Payment", "Booth Selection"]
    for item in default_items:
        cursor.execute(
            "INSERT INTO checklist (user_email, item, status) VALUES (?, ?, ?)",
            (email, item, "Not Done")
        )

    conn.commit()
    conn.close()

    return redirect("/dashboard")


# ---------------------- LOGOUT ----------------------
@app.route("/logout")
def logout():
    session.pop("user", None)
    session.pop("role", None)
    return redirect("/login")


# ---------------------- RUN APP ----------------------
if __name__ == "__main__":
    app.run(debug=True)
