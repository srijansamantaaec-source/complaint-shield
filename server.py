import html
import json
import os
import re
import sqlite3
from datetime import datetime, timezone

import joblib
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "decision_tree_model.pkl")
CSV_PATH = os.path.join(BASE_DIR, "complaints.csv")
METRICS_PATH = os.path.join(BASE_DIR, "metrics.json")
DB_PATH = os.path.join(BASE_DIR, "users.db")
HTML_PATH = os.path.join(BASE_DIR, "index.html")

ALLOWED_TYPES = {
    "Billing & Payments",
    "Account & Security",
    "Technical Issue",
    "Delivery & Service",
    "General Inquiry",
}
ALLOWED_TIERS = {"Free", "Standard", "VIP", "Enterprise"}
ALLOWED_SEVERITIES = {"Low", "Medium", "High", "Critical"}
ALLOWED_URGENCIES = {"Low", "Medium", "High", "Immediate"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

SLA_MAP = {
    "High": "< 2 Hours",
    "Medium": "12-24 Hours",
    "Low": "48-72 Hours",
}

NEGATIVE_WORDS = {
    "hacked", "fraud", "unauthorized", "twice", "double", "failed", "error", "crash",
    "crashes", "crashing", "freeze", "freezes", "broken", "lost", "missing", "delayed",
    "wrong", "bad", "terrible", "awful", "worst", "frustrated", "frustrating", "angry",
    "urgent", "immediately", "locked", "compromised", "damaged", "down", "outage",
    "stuck", "refund", "scam", "cannot", "can't", "unable", "slow", "expired"
}

POSITIVE_WORDS = {
    "love", "loved", "great", "awesome", "good", "nice", "helpful", "appreciate",
    "thank", "thanks", "clean", "smooth", "pleased", "happy", "enjoy"
}

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(24).hex()
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True


def detect_sentiment(text: str) -> str:
    tokens = set(re.findall(r"[a-z']+", text.lower()))
    neg_hits = len(tokens & NEGATIVE_WORDS) + (1 if "!" in text else 0)
    pos_hits = len(tokens & POSITIVE_WORDS)

    if neg_hits > pos_hits and neg_hits >= 1:
        return "Negative"
    if pos_hits > neg_hits and pos_hits >= 1:
        return "Positive"
    return "Neutral"


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                ticket_id TEXT NOT NULL,
                complaint_text TEXT NOT NULL,
                complaint_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                urgency TEXT NOT NULL,
                customer_tier TEXT NOT NULL,
                priority TEXT NOT NULL,
                sentiment TEXT NOT NULL DEFAULT 'Neutral',
                sla_target TEXT NOT NULL,
                confidence REAL NOT NULL,
                needs_review INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(complaints_log)").fetchall()]
        if "sentiment" not in cols:
            conn.execute("ALTER TABLE complaints_log ADD COLUMN sentiment TEXT NOT NULL DEFAULT 'Neutral'")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sent_emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                recipient TEXT NOT NULL,
                subject TEXT NOT NULL,
                html_body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
            """
        )


def load_model():
    if os.path.exists(MODEL_PATH):
        return joblib.load(MODEL_PATH)
    return None


def load_metrics() -> dict:
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


MODEL = load_model()
METRICS = load_metrics()


def parse_bool(value, default: bool = True) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        v = value.strip().lower()
        if v in ("true", "1", "yes"):
            return True
        if v in ("false", "0", "no"):
            return False
    return default


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
    return dict(row) if row else None


def record_email(user_id: int, recipient: str, subject: str, html_body: str) -> dict:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    with get_db() as conn:
        cur = conn.execute(
            """
            INSERT INTO sent_emails (user_id, recipient, subject, html_body, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, recipient, subject, html_body, now_iso),
        )
        email_id = cur.lastrowid
    return {
        "id": email_id,
        "recipient": recipient,
        "subject": subject,
        "html_body": html_body,
        "created_at": now_iso,
    }


def build_signin_receipt(name: str, email: str) -> tuple[str, str]:
    safe_name = html.escape(name)
    safe_email = html.escape(email)
    subject = "Complaint Shield - Sign-In Confirmation Receipt"
    body = (
        f"<div style='font-family:Arial,sans-serif;padding:16px;'>"
        f"<h3>Sign-In Confirmed</h3>"
        f"<p>Hello <strong>{safe_name}</strong> ({safe_email}),</p>"
        f"<p>Your session is active on Complaint Shield.</p>"
        f"</div>"
    )
    return subject, body


def build_ticket_receipt(name: str, email: str, ticket: dict) -> tuple[str, str]:
    safe_name = html.escape(name)
    safe_email = html.escape(email)
    safe_ticket = html.escape(ticket["ticket_id"])
    safe_priority = html.escape(ticket["priority"])
    safe_sentiment = html.escape(ticket["sentiment"])
    safe_sla = html.escape(ticket["sla_target"])
    safe_type = html.escape(ticket["complaint_type"])
    safe_text = html.escape(ticket["complaint_text"])
    subject = f"Complaint Shield - Ticket {safe_ticket} [{safe_priority} Priority]"
    body = (
        f"<div style='font-family:Arial,sans-serif;padding:16px;'>"
        f"<h3>Complaint Receipt ({safe_ticket})</h3>"
        f"<p>Submitted by <strong>{safe_name}</strong> ({safe_email})</p>"
        f"<p><strong>Predicted Priority:</strong> {safe_priority} (SLA: {safe_sla})</p>"
        f"<p><strong>Customer Tone / Sentiment:</strong> {safe_sentiment}</p>"
        f"<p><strong>Category:</strong> {safe_type}</p>"
        f"<p><strong>Details:</strong> {safe_text}</p>"
        f"</div>"
    )
    return subject, body


def validate_register_payload(data):
    if not isinstance(data, dict):
        return None, "Invalid JSON payload."
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")

    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 80:
        return None, "Name must be a non-empty string up to 80 characters."
    if not isinstance(email, str) or not EMAIL_RE.match(email.strip()) or len(email.strip()) > 120:
        return None, "Please enter a valid email address."
    if not isinstance(password, str) or len(password) < 6 or len(password) > 128:
        return None, "Password must be between 6 and 128 characters."

    return {
        "name": name.strip(),
        "email": email.strip().lower(),
        "password_hash": generate_password_hash(password),
    }, None


def validate_complaint_payload(data):
    if not isinstance(data, dict):
        return None, "Invalid JSON payload."

    text = data.get("text") if "text" in data else data.get("complaint_text")
    if not isinstance(text, str) or not text.strip():
        return None, "Complaint text is required."
    text = text.strip()
    if len(text) > 2000:
        return None, "Complaint text must be 2,000 characters or fewer."

    ctype = data.get("complaint_type", "General Inquiry")
    tier = data.get("customer_tier", "Standard")
    severity = data.get("severity", "Medium")
    urgency = data.get("urgency", "Medium")

    if not isinstance(ctype, str) or ctype not in ALLOWED_TYPES:
        return None, "Invalid complaint category."
    if not isinstance(tier, str) or tier not in ALLOWED_TIERS:
        return None, "Invalid customer tier."
    if not isinstance(severity, str) or severity not in ALLOWED_SEVERITIES:
        return None, "Invalid severity level."
    if not isinstance(urgency, str) or urgency not in ALLOWED_URGENCIES:
        return None, "Invalid urgency level."

    return {
        "Complaint_Text": text,
        "Complaint_Type": ctype,
        "Severity": severity,
        "Urgency": urgency,
        "Customer_Tier": tier,
        "file_ticket": parse_bool(data.get("file_ticket"), default=True),
    }, None


@app.route("/")
def index():
    if os.path.exists(HTML_PATH):
        return send_from_directory(BASE_DIR, "index.html")
    return jsonify({"status": "ok", "message": "Complaint Shield API running"}), 200


@app.route("/api/auth/me", methods=["GET"])
def auth_me():
    user = current_user()
    if not user:
        return jsonify({"authenticated": False, "user": None}), 200
    return jsonify({"authenticated": True, "user": user}), 200


@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    data = request.get_json(silent=True)
    clean, err = validate_register_payload(data)
    if err:
        return jsonify({"error": err}), 400

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    try:
        with get_db() as conn:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (clean["name"], clean["email"], clean["password_hash"], now_iso),
            )
            user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        return jsonify({"error": "An account with this email already exists."}), 409

    session["user_id"] = user_id
    return jsonify(
        {
            "user": {
                "id": user_id,
                "name": clean["name"],
                "email": clean["email"],
                "created_at": now_iso,
            }
        }
    ), 201


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON payload."}), 400

    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Email and password are required."}), 400

    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (email.strip().lower(),),
        ).fetchone()

    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_id"] = row["id"]
    subj, body = build_signin_receipt(row["name"], row["email"])
    email_receipt = record_email(row["id"], row["email"], subj, body)

    return jsonify(
        {
            "user": {
                "id": row["id"],
                "name": row["name"],
                "email": row["email"],
                "created_at": row["created_at"],
            },
            "email_receipt": email_receipt,
        }
    ), 200


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.pop("user_id", None)
    return jsonify({"ok": True}), 200


@app.route("/api/predict", methods=["POST"])
def predict():
    user = current_user()
    if not user:
        return jsonify({"error": "Authentication required."}), 401

    if MODEL is None:
        return jsonify({"error": "Trained model not found. Run train_model.py first."}), 503

    data = request.get_json(silent=True)
    clean, err = validate_complaint_payload(data)
    if err:
        return jsonify({"error": err}), 400

    row_df = pd.DataFrame(
        [
            {
                "Complaint_Text": clean["Complaint_Text"],
                "Complaint_Type": clean["Complaint_Type"],
                "Severity": clean["Severity"],
                "Urgency": clean["Urgency"],
                "Customer_Tier": clean["Customer_Tier"],
            }
        ]
    )

    if hasattr(MODEL, "predict_proba"):
        probs = MODEL.predict_proba(row_df)[0]
        classes = list(MODEL.classes_)
        best_idx = int(probs.argmax())
        priority = classes[best_idx]
        confidence = round(float(probs[best_idx]), 4)
        prob_map = {cls: round(float(p), 4) for cls, p in zip(classes, probs)}
    else:
        priority = str(MODEL.predict(row_df)[0])
        confidence = 1.0
        prob_map = {priority: 1.0}

    sentiment = detect_sentiment(clean["Complaint_Text"])
    needs_review = confidence < 0.60
    sla_target = SLA_MAP.get(priority, "24 Hours")
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    ticket_payload = {
        "ticket_id": None,
        "complaint_text": clean["Complaint_Text"],
        "complaint_type": clean["Complaint_Type"],
        "severity": clean["Severity"],
        "urgency": clean["Urgency"],
        "customer_tier": clean["Customer_Tier"],
        "priority": priority,
        "sentiment": sentiment,
        "sla_target": sla_target,
        "confidence": confidence,
        "needs_review": needs_review,
        "created_at": now_iso,
    }

    email_receipt = None
    if clean["file_ticket"]:
        with get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO complaints_log (
                    user_id, ticket_id, complaint_text, complaint_type,
                    severity, urgency, customer_tier, priority, sentiment,
                    sla_target, confidence, needs_review, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user["id"],
                    "PENDING",
                    clean["Complaint_Text"],
                    clean["Complaint_Type"],
                    clean["Severity"],
                    clean["Urgency"],
                    clean["Customer_Tier"],
                    priority,
                    sentiment,
                    sla_target,
                    confidence,
                    1 if needs_review else 0,
                    now_iso,
                ),
            )
            row_id = cur.lastrowid
            ticket_id = f"TKT-{1000 + row_id}"
            conn.execute(
                "UPDATE complaints_log SET ticket_id = ? WHERE id = ?",
                (ticket_id, row_id),
            )
        ticket_payload["ticket_id"] = ticket_id
        subj, body = build_ticket_receipt(user["name"], user["email"], ticket_payload)
        email_receipt = record_email(user["id"], user["email"], subj, body)

    return jsonify(
        {
            "priority": priority,
            "sentiment": sentiment,
            "confidence": confidence,
            "probabilities": prob_map,
            "sla_target": sla_target,
            "needs_review": needs_review,
            "ticket": ticket_payload if clean["file_ticket"] else None,
            "email_receipt": email_receipt,
        }
    ), 200


@app.route("/api/tickets", methods=["GET"])
def list_tickets():
    user = current_user()
    if not user:
        return jsonify({"error": "Authentication required."}), 401

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT ticket_id, complaint_text, complaint_type, severity, urgency,
                   customer_tier, priority, sentiment, sla_target, confidence,
                   needs_review, created_at
            FROM complaints_log
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 100
            """,
            (user["id"],),
        ).fetchall()

    tickets = [dict(r) for r in rows]
    for t in tickets:
        t["needs_review"] = bool(t["needs_review"])
    return jsonify({"tickets": tickets}), 200


@app.route("/api/emails", methods=["GET"])
def list_emails():
    user = current_user()
    if not user:
        return jsonify({"error": "Authentication required."}), 401

    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, recipient, subject, html_body, created_at
            FROM sent_emails
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT 100
            """,
            (user["id"],),
        ).fetchall()

    return jsonify({"emails": [dict(r) for r in rows]}), 200


@app.route("/api/analytics", methods=["GET"])
def analytics():
    user = current_user()
    if not user:
        return jsonify({"error": "Authentication required."}), 401

    if not os.path.exists(CSV_PATH):
        return jsonify({"error": "complaints.csv not found."}), 404

    df = pd.read_csv(CSV_PATH)
    priority_counts = df["Priority"].value_counts().to_dict() if "Priority" in df.columns else {}
    type_counts = (
        df["Complaint_Type"].value_counts().to_dict() if "Complaint_Type" in df.columns else {}
    )
    return jsonify(
        {
            "total_rows": int(len(df)),
            "priority_counts": priority_counts,
            "type_counts": type_counts,
            "metrics": METRICS,
        }
    ), 200


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)