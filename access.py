"""Login for students and staff, plus the visitor question inbox."""

import hashlib
import hmac
import re
import secrets
import time
import db

DEMO_PASSWORDS = {
    "student@example.test": "StudentDemo9!",
    "student2@example.test": "StudentDemo9!",
    "mariam.demo@example.test": "StudentDemo9!",
    "staff@example.test": "StaffDemo9!",
}


def password_hash(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 600_000
    ).hex()


def initialize():
    with db.connect() as connection:
        connection.executescript("""
        CREATE TABLE IF NOT EXISTS credentials (
            user_id INTEGER PRIMARY KEY REFERENCES users(id), salt TEXT NOT NULL,
            password_hash TEXT NOT NULL, failed_attempts INTEGER NOT NULL DEFAULT 0,
            locked_until REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS visitor_inquiries (
            id INTEGER PRIMARY KEY, reference_hash TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL, email TEXT NOT NULL DEFAULT '', topic TEXT NOT NULL,
            question TEXT NOT NULL, reply TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'New', created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, staff_id INTEGER REFERENCES users(id)
        );
        """)
        for email, password in DEMO_PASSWORDS.items():
            row = connection.execute(
                "SELECT id FROM users WHERE email=?", (email,)
            ).fetchone()
            if (
                row
                and not connection.execute(
                    "SELECT 1 FROM credentials WHERE user_id=?", (row["id"],)
                ).fetchone()
            ):
                salt = secrets.token_hex(16)
                connection.execute(
                    "INSERT INTO credentials(user_id,salt,password_hash) VALUES(?,?,?)",
                    (row["id"], salt, password_hash(password, salt)),
                )


def current_user(user_id):
    if type(user_id) != int:
        return None
    with db.connect() as connection:
        row = connection.execute(
            "SELECT id,name,email,role FROM users WHERE id=?", (user_id,)
        ).fetchone()
        return dict(row) if row else None


def authenticate(email, password, expected_role):
    if expected_role not in ("student", "staff"):
        raise ValueError("Choose Student or Staff.")
    now = time.time()
    with db.connect() as connection:
        row = connection.execute(
            """SELECT u.id,u.name,u.email,u.role,c.* FROM users u
            JOIN credentials c ON c.user_id=u.id WHERE lower(u.email)=?""",
            (email.strip().lower(),),
        ).fetchone()
        if not row:
            # hash a dummy password anyway so a wrong email takes the same time
            # as a wrong password
            password_hash(password, "0" * 32)
            raise ValueError("Email, password or selected account type is incorrect.")
        if row["locked_until"] > now:
            raise ValueError("Too many attempts. Please try again in five minutes.")
        if (
            not hmac.compare_digest(
                password_hash(password, row["salt"]), row["password_hash"]
            )
            or row["role"] != expected_role
        ):
            failed = (row["failed_attempts"] if row["locked_until"] == 0 else 0) + 1
            connection.execute(
                "UPDATE credentials SET failed_attempts=?,locked_until=? WHERE user_id=?",
                (failed, now + 300 if failed >= 5 else 0, row["id"]),
            )
            # commit before raising, otherwise the rollback would erase the
            # failed attempt count and the lock
            connection.commit()
            raise ValueError("Email, password or selected account type is incorrect.")
        connection.execute(
            "UPDATE credentials SET failed_attempts=0,locked_until=0 WHERE user_id=?",
            (row["id"],),
        )
        return {k: row[k] for k in ("id", "name", "email", "role")}


def register_student(name, email, password):
    name = name.strip()
    email = email.strip().lower()
    if not 2 <= len(name) <= 80:
        raise ValueError("Enter a name of 2–80 characters.")
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Enter a valid email address.")
    if len(password) < 10 or len(password) > 128:
        raise ValueError("Use a password of 10–128 characters.")
    with db.connect() as connection:
        if connection.execute(
            "SELECT 1 FROM users WHERE lower(email)=?", (email,)
        ).fetchone():
            raise ValueError("This email already has an account. Please sign in.")
        uid = connection.execute(
            "INSERT INTO users(name,email,role) VALUES(?,?,'student')", (name, email)
        ).lastrowid
        salt = secrets.token_hex(16)
        connection.execute(
            "INSERT INTO credentials(user_id,salt,password_hash) VALUES(?,?,?)",
            (uid, salt, password_hash(password, salt)),
        )
        return uid


def submit_inquiry(name, email, topic, question, consent):
    name = name.strip()
    email = email.strip()
    question = question.strip()
    if not consent:
        raise ValueError("Please agree to share this question with the staff team.")
    if not 2 <= len(name) <= 80 or not 10 <= len(question) <= 2000:
        raise ValueError("Enter your name and a question of 10–2000 characters.")
    if email and (
        len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
    ):
        raise ValueError("Enter a valid contact email or leave it blank.")
    if topic not in (
        "Housing registration",
        "Rooms and facilities",
        "Tours and visits",
        "Fees",
        "Other",
    ):
        raise ValueError("Choose a valid topic.")
    reference = "VIS-" + secrets.token_hex(16).upper()
    token_hash = hashlib.sha256(reference.encode()).hexdigest()
    with db.connect() as connection:
        when = db.timestamp()
        connection.execute(
            """INSERT INTO visitor_inquiries(reference_hash,name,email,topic,question,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?)""",
            (token_hash, name, email, topic, question, when, when),
        )
    return reference


def inquiry_by_reference(reference):
    normalized = reference.strip().upper()
    if not re.fullmatch(r"VIS-[A-F0-9]{32}", normalized):
        return None
    token_hash = hashlib.sha256(normalized.encode()).hexdigest()
    with db.connect() as connection:
        row = connection.execute(
            """SELECT topic,question,reply,status,created_at,updated_at
            FROM visitor_inquiries WHERE reference_hash=?""",
            (token_hash,),
        ).fetchone()
        return dict(row) if row else None


def staff_inquiries(staff_id):
    with db.connect() as connection:
        db.require_role(connection, staff_id, "staff")
        return [
            dict(r)
            for r in connection.execute(
                """SELECT id,name,email,topic,question,reply,status,created_at,updated_at
            FROM visitor_inquiries ORDER BY id DESC"""
            )
        ]


def reply_to_inquiry(staff_id, inquiry_id, reply, status):
    reply = reply.strip()
    if status not in ("Under review", "Answered", "Closed"):
        raise ValueError("Choose a valid status.")
    if len(reply) > 4000 or (status in ("Answered", "Closed") and not reply):
        raise ValueError(
            "Enter a staff reply of up to 4000 characters before answering or closing."
        )
    with db.connect() as connection:
        db.require_role(connection, staff_id, "staff")
        if not connection.execute(
            "SELECT 1 FROM visitor_inquiries WHERE id=?", (inquiry_id,)
        ).fetchone():
            raise ValueError("Question not found.")
        connection.execute(
            "UPDATE visitor_inquiries SET reply=?,status=?,staff_id=?,updated_at=? WHERE id=?",
            (reply, status, staff_id, db.timestamp(), inquiry_id),
        )
