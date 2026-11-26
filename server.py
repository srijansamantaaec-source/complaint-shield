import os
import re
import html
import sqlite3
import hashlib
import smtplib
import secrets
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import joblib
import pandas as pd
from flask import Flask, request, jsonify, send_from_directory, session
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from sklearn.feature_extraction.text import CountVectorizer

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "complaint-shield-secret-key-2026")

# Optional real Gmail SMTP (leave as-is for 100% Zero-Account Offline Demo Mode)
SMTP_EMAIL = os.environ.get("SMTP_EMAIL", "YOUR_GMAIL@gmail.com")
SMTP_APP_PASSWORD = os.environ.get("SMTP_APP_PASSWORD", "YOUR_16_CHAR_APP_PASSWORD")

MODEL_PATH = "decision_tree_model.pkl"
DATA_PATH = "complaints.csv"
DB_FILE = "users.db"

model = joblib.load(MODEL_PATH)
df = pd.read_csv(DATA_PATH).drop_duplicates().dropna()

LABELS = ["Low", "Medium", "High"]

SLA_MAP = {
    "High": {
        "sla": "< 2 Hours",
        "action": "Escalate immediately to Tier-2 / On-Call response team."
    },
    "Medium": {
        "sla": "12–24 Hours",
        "action": "Route to standard support queue for same-day resolution."
    },
    "Low": {
        "sla": "48–72 Hours",
        "action": "Schedule for routine support handling or self-service follow-up."
    }
}

# --- DATABASE SETUP ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaints_log (
            ticket_id TEXT PRIMARY KEY,
            user_email TEXT NOT NULL,
            user_name TEXT NOT NULL,
            category TEXT NOT NULL,
            tier TEXT NOT NULL,
            complaint_text TEXT NOT NULL,
            priority TEXT NOT NULL,
            confidence REAL NOT NULL,
            sla TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sent_emails (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT NOT NULL,
            email_type TEXT NOT NULL,
            subject TEXT NOT NULL,
            html_body TEXT NOT NULL,
            delivery_mode TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def clean_text(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()

# --- OFFLINE IN-APP MAILBOX + OPTIONAL SMTP ---
def dispatch_email(to_email: str, email_type: str, subject: str, html_body: str) -> dict:
    created_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    delivery_mode = "Offline Demo Mailbox"
    note = f"Receipt delivered to in-app mailbox for {to_email}"
    from_addr = "Complaint Shield <noreply@complaintshield.local>"

    smtp_configured = (
        SMTP_EMAIL
        and "YOUR_GMAIL" not in SMTP_EMAIL
        and SMTP_APP_PASSWORD
        and "YOUR_16_CHAR" not in SMTP_APP_PASSWORD
    )

    if smtp_configured:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"Complaint Shield <{SMTP_EMAIL}>"
        msg["To"] = to_email
        msg.attach(MIMEText(html_body, "html"))
        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=8) as smtp:
                smtp.login(SMTP_EMAIL, SMTP_APP_PASSWORD.replace(" ", ""))
                smtp.send_message(msg)
            delivery_mode = "Gmail SMTP + In-App Copy"
            note = f"Email sent to {to_email} & saved in viewer"
            from_addr = f"Complaint Shield <{SMTP_EMAIL}>"
        except Exception:
            delivery_mode = "Offline Demo Mailbox"
            note = f"Delivered to in-app mailbox for {to_email}"

    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO sent_emails (user_email, email_type, subject, html_body, delivery_mode, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (to_email, email_type, subject, html_body, delivery_mode, created_at))
    email_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {
        "id": email_id,
        "to": to_email,
        "from": from_addr,
        "email_type": email_type,
        "subject": subject,
        "html_body": html_body,
        "delivery_mode": delivery_mode,
        "created_at": created_at,
        "note": note
    }

def send_signin_email(user_name: str, user_email: str) -> dict:
    now = datetime.now().strftime("%d %b %Y, %I:%M %p")
    safe_name = html.escape(user_name)
    safe_email = html.escape(user_email)
    body = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:20px;background:#F9F7F7;font-family:'Segoe UI',Arial,sans-serif;color:#112D4E;">
      <div style="max-width:560px;margin:auto;background:#FFFFFF;border:1px solid #DBE2EF;border-radius:14px;overflow:hidden;">
        <div style="background:#112D4E;color:#F9F7F7;padding:24px 28px;">
          <div style="font-size:11px;letter-spacing:1.6px;color:#DBE2EF;text-transform:uppercase;font-weight:700;">Security &amp; Access Alert</div>
          <h2 style="margin:6px 0 0;font-size:20px;font-weight:700;">Sign-In Confirmed</h2>
        </div>
        <div style="padding:26px 28px;">
          <p style="margin-top:0;font-size:15px;">Hi <strong>{safe_name}</strong>,</p>
          <p style="font-size:14px;line-height:1.6;color:#334E68;">
            Your account (<strong>{safe_email}</strong>) successfully signed in to <strong>Complaint Shield</strong>.
          </p>
          <div style="background:#F9F7F7;border:1px solid #DBE2EF;border-radius:10px;padding:14px 16px;margin:18px 0;font-size:13px;">
            <div style="margin-bottom:6px;"><strong style="color:#3F72AF;">Session Time:</strong> {now}</div>
            <div><strong style="color:#3F72AF;">Active Engine:</strong> Decision Tree + TF-IDF Priority Classifier</div>
          </div>
          <p style="font-size:13px;line-height:1.6;color:#4A607A;margin-bottom:0;">
            Every customer complaint you file during this session will automatically receive a priority classification, target SLA, and an email confirmation receipt.
          </p>
        </div>
        <div style="background:#DBE2EF;padding:12px 28px;font-size:11px;color:#112D4E;text-align:center;">
          Complaint Shield · Automated Priority Intelligence Desk
        </div>
      </div>
    </body>
    </html>
    """
    return dispatch_email(user_email, "Sign-In Alert", "Sign-In Confirmed — Complaint Shield", body)

def send_complaint_email(ticket: dict) -> dict:
    badge_colors = {
        "High": ("#FEF2F2", "#C81E1E", "#FECACA"),
        "Medium": ("#FFFBEB", "#B45309", "#FDE68A"),
        "Low": ("#F0FDF4", "#15803D", "#BBF7D0")
    }
    bg, fg, bd = badge_colors.get(ticket["priority"], ("#DBE2EF", "#112D4E", "#C5D2E6"))
    safe_name = html.escape(ticket["user_name"])
    safe_text = html.escape(ticket["complaint_text"])
    safe_cat = html.escape(ticket["category"])
    safe_tier = html.escape(ticket["tier"])

    body = f"""
    <!DOCTYPE html>
    <html>
    <body style="margin:0;padding:20px;background:#F9F7F7;font-family:'Segoe UI',Arial,sans-serif;color:#112D4E;">
      <div style="max-width:600px;margin:auto;background:#FFFFFF;border:1px solid #DBE2EF;border-radius:14px;overflow:hidden;">
        <div style="background:#112D4E;color:#F9F7F7;padding:24px 28px;">
          <div style="font-size:11px;letter-spacing:1.6px;color:#DBE2EF;text-transform:uppercase;font-weight:700;">Complaint Registration Receipt</div>
          <h2 style="margin:6px 0 0;font-size:21px;">Ticket #{ticket['ticket_id']} Logged</h2>
        </div>
        <div style="padding:26px 28px;">
          <p style="margin-top:0;font-size:15px;">Hello <strong>{safe_name}</strong>,</p>
          <p style="font-size:14px;line-height:1.6;color:#334E68;">
            Your complaint has been recorded and analyzed by our <strong>Decision Tree Priority Classifier</strong>. Here is your official triage summary:
          </p>

          <table style="width:100%;border-collapse:collapse;margin:18px 0;background:#F9F7F7;border:1px solid #DBE2EF;border-radius:10px;font-size:13.5px;">
            <tr>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;color:#3F72AF;font-weight:700;width:38%;">Ticket ID</td>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;font-weight:700;">{ticket['ticket_id']}</td>
            </tr>
            <tr>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;color:#3F72AF;font-weight:700;">Predicted Priority</td>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;">
                <span style="display:inline-block;background:{bg};color:{fg};border:1px solid {bd};padding:4px 12px;border-radius:999px;font-weight:700;font-size:12px;letter-spacing:0.6px;">
                  {ticket['priority'].upper()} PRIORITY
                </span>
              </td>
            </tr>
            <tr>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;color:#3F72AF;font-weight:700;">Model Confidence</td>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;">{ticket['confidence']}%</td>
            </tr>
            <tr>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;color:#3F72AF;font-weight:700;">Category &amp; Tier</td>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;">{safe_cat} · {safe_tier}</td>
            </tr>
            <tr>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;color:#3F72AF;font-weight:700;">Target Response SLA</td>
              <td style="padding:11px 14px;border-bottom:1px solid #DBE2EF;"><strong>{ticket['sla']}</strong></td>
            </tr>
            <tr>
              <td style="padding:11px 14px;color:#3F72AF;font-weight:700;">Registered At</td>
              <td style="padding:11px 14px;">{ticket['created_at']}</td>
            </tr>
          </table>

          <div style="background:#DBE2EF;padding:15px 18px;border-radius:10px;margin-bottom:16px;">
            <div style="font-size:11px;text-transform:uppercase;letter-spacing:1.2px;color:#112D4E;font-weight:700;margin-bottom:6px;">Filed Complaint Description</div>
            <div style="font-size:14px;line-height:1.6;color:#112D4E;">{safe_text}</div>
          </div>

          <p style="font-size:13.5px;line-height:1.55;color:#3F72AF;margin-bottom:0;">
            <strong>Routing Action:</strong> {ticket['action']}
          </p>
        </div>
        <div style="background:#DBE2EF;padding:12px 28px;font-size:11px;color:#112D4E;text-align:center;">
          Complaint Shield · Decision Tree NLP Triage System
        </div>
      </div>
    </body>
    </html>
    """
    return dispatch_email(
        ticket["user_email"],
        "Complaint Receipt",
        f"[{ticket['priority'].upper()} Priority] Complaint #{ticket['ticket_id']} Registered",
        body
    )

# --- MODEL METRICS ---
def compute_model_metrics():
    X = df[["Complaint_Text", "Complaint_Type", "Customer_Tier"]]
    y = df["Priority"]
    _, X_test, _, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)
    y_pred = model.predict(X_test)
    return {
        "accuracy": round(accuracy_score(y_test, y_pred) * 100, 2),
        "precision": round(precision_score(y_test, y_pred, average="weighted", zero_division=0) * 100, 2),
        "recall": round(recall_score(y_test, y_pred, average="weighted", zero_division=0) * 100, 2),
        "f1": round(f1_score(y_test, y_pred, average="weighted", zero_division=0) * 100, 2),
        "dataset_rows": int(len(df)),
        "test_rows": int(len(X_test))
    }

MODEL_METRICS = compute_model_metrics()

# --- ROUTES ---
@app.route("/")
def index():
    return send_from_directory(".", "index.html")

@app.route("/api/health")
def health():
    return jsonify({"status": "connected", "rows": len(df), **MODEL_METRICS})

@app.route("/api/auth/me")
def auth_me():
    if "user_email" in session:
        return jsonify({
            "authenticated": True,
            "name": session["user_name"],
            "email": session["user_email"]
        })
    return jsonify({"authenticated": False})

@app.route("/api/auth/register", methods=["POST"])
def auth_register():
    data = request.get_json(force=True)
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify({"error": "All fields are required."}), 400
    if "@" not in email or "." not in email:
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    conn = sqlite3.connect(DB_FILE)
    try:
        conn.execute(
            "INSERT INTO users (email, name, password_hash) VALUES (?, ?, ?)",
            (email, name, hash_password(password))
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "An account with this email already exists."}), 409
    conn.close()
    return jsonify({"message": "Account created! Sign in to continue."})

@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(force=True)
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    conn = sqlite3.connect(DB_FILE)
    row = conn.execute(
        "SELECT name, email FROM users WHERE email = ? AND password_hash = ?",
        (email, hash_password(password))
    ).fetchone()
    conn.close()

    if not row:
        return jsonify({"error": "Invalid email or password."}), 401

    session["user_name"] = row[0]
    session["user_email"] = row[1]

    email_preview = send_signin_email(row[0], row[1])
    return jsonify({
        "authenticated": True,
        "name": row[0],
        "email": row[1],
        "email_preview": email_preview
    })

@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"ok": True})

@app.route("/api/predict", methods=["POST"])
def predict():
    if "user_email" not in session:
        return jsonify({"error": "Please sign in first."}), 401

    data = request.get_json(force=True)
    text = (data.get("text") or "").strip()
    category = data.get("category") or "Technical Issue"
    tier = data.get("tier") or "Standard"
    file_ticket = bool(data.get("file_ticket", True))

    if not text:
        return jsonify({"error": "Complaint description cannot be empty."}), 400

    input_df = pd.DataFrame([{
        "Complaint_Text": text,
        "Complaint_Type": category,
        "Customer_Tier": tier
    }])

    prediction = model.predict(input_df)[0]
    probs = model.predict_proba(input_df)[0]
    classes = list(model.classes_)
    prob_map = {cls: round(float(p) * 100, 1) for cls, p in zip(classes, probs)}
    confidence = round(float(max(probs)) * 100, 1)

    ticket_id = f"CS-{datetime.now().strftime('%y%m%d')}-{secrets.token_hex(2).upper()}"
    created_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
    sla = SLA_MAP[prediction]["sla"]
    action = SLA_MAP[prediction]["action"]

    email_preview = None
    if file_ticket:
        conn = sqlite3.connect(DB_FILE)
        conn.execute("""
            INSERT INTO complaints_log
            (ticket_id, user_email, user_name, category, tier, complaint_text, priority, confidence, sla, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticket_id, session["user_email"], session["user_name"],
            category, tier, text, prediction, confidence, sla, created_at
        ))
        conn.commit()
        conn.close()

        email_preview = send_complaint_email({
            "ticket_id": ticket_id,
            "user_email": session["user_email"],
            "user_name": session["user_name"],
            "category": category,
            "tier": tier,
            "complaint_text": text,
            "priority": prediction,
            "confidence": confidence,
            "sla": sla,
            "action": action,
            "created_at": created_at
        })

    return jsonify({
        "ticket_id": ticket_id,
        "priority": prediction,
        "confidence": confidence,
        "probabilities": {
            "High": prob_map.get("High", 0.0),
            "Medium": prob_map.get("Medium", 0.0),
            "Low": prob_map.get("Low", 0.0)
        },
        "cleaned_text": clean_text(text),
        "sla": sla,
        "action": action,
        "created_at": created_at,
        "email_preview": email_preview
    })

@app.route("/api/emails")
def get_emails():
    if "user_email" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_FILE)
    rows = conn.execute("""
        SELECT id, user_email, email_type, subject, html_body, delivery_mode, created_at
        FROM sent_emails
        WHERE user_email = ?
        ORDER BY id DESC
        LIMIT 30
    """, (session["user_email"],)).fetchall()
    conn.close()
    return jsonify([
        {
            "id": r[0],
            "to": r[1],
            "from": "Complaint Shield <noreply@complaintshield.local>",
            "email_type": r[2],
            "subject": r[3],
            "html_body": r[4],
            "delivery_mode": r[5],
            "created_at": r[6]
        } for r in rows
    ])

@app.route("/api/my-complaints")
def my_complaints():
    if "user_email" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    conn = sqlite3.connect(DB_FILE)
    rows = conn.execute("""
        SELECT ticket_id, category, tier, complaint_text, priority, confidence, sla, created_at
        FROM complaints_log
        WHERE user_email = ?
        ORDER BY rowid DESC
        LIMIT 25
    """, (session["user_email"],)).fetchall()
    conn.close()
    return jsonify([
        {
            "ticket_id": r[0], "category": r[1], "tier": r[2],
            "text": r[3], "priority": r[4], "confidence": r[5],
            "sla": r[6], "created_at": r[7]
        } for r in rows
    ])

@app.route("/api/analytics")
def analytics():
    if "user_email" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    dist = df["Priority"].value_counts().to_dict()
    class_dist = {k: int(dist.get(k, 0)) for k in LABELS}

    vec = CountVectorizer(stop_words="english", max_features=10)
    X_counts = vec.fit_transform(df["Complaint_Text"].astype(str))
    term_sums = X_counts.sum(axis=0).A1
    terms = sorted(zip(vec.get_feature_names_out(), term_sums), key=lambda x: x[1], reverse=True)

    cat_counts = df.groupby(["Complaint_Type", "Priority"]).size().unstack(fill_value=0)
    categories = list(cat_counts.index)
    cat_breakdown = {
        "categories": categories,
        "High": [int(cat_counts.loc[c, "High"]) if "High" in cat_counts.columns else 0 for c in categories],
        "Medium": [int(cat_counts.loc[c, "Medium"]) if "Medium" in cat_counts.columns else 0 for c in categories],
        "Low": [int(cat_counts.loc[c, "Low"]) if "Low" in cat_counts.columns else 0 for c in categories]
    }

    return jsonify({
        "total": int(len(df)),
        "class_distribution": class_dist,
        "frequent_terms": [{"term": t, "count": int(c)} for t, c in terms],
        "category_breakdown": cat_breakdown
    })

if __name__ == "__main__":
    print("Starting Complaint Shield Flask server at http://127.0.0.1:5000")
    app.run(debug=True, port=5000)