import os
import pandas as pd
import smtplib
import sqlite3
from datetime import datetime
from email.message import EmailMessage
from PIL import Image, ImageDraw, ImageFont

from flask import Flask, redirect, request, render_template
from flask_login import LoginManager, UserMixin, login_user, login_required

SENDER_EMAIL = os.getenv("ashmithpraveerkumar@gmail.com")
APP_PASSWORD = os.getenv("djhaojvxnbexkeaw")

DB_NAME = "certificates.db"
UPLOAD_FOLDER = "uploads"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs("static/certificates", exist_ok=True)

# ---------------- DATABASE ----------------
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS certificates(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        usn TEXT,
        email TEXT,
        area TEXT,
        file_path TEXT,
        created_at TEXT
    )
    """)
    conn.commit()
    conn.close()

def save_certificate_record(name, usn, email, area, file_path):
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
    INSERT INTO certificates(name,usn,email,area,file_path,created_at)
    VALUES(?,?,?,?,?,?)
    """, (name, usn, email, area, file_path, now))
    conn.commit()
    conn.close()

# ---------------- FONT ----------------
def get_fonts(size=32):
    try:
        regular = ImageFont.truetype("arial.ttf", size)
        bold = ImageFont.truetype("arialbd.ttf", size)
    except:
        regular = ImageFont.load_default()
        bold = regular
    return regular, bold

# ---------------- TEXT ENGINE ----------------
def measure_word(draw, word, font):
    bbox = draw.textbbox((0, 0), word, font=font)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]

def measure_space(draw, font):
    bbox = draw.textbbox((0, 0), " ", font=font)
    return bbox[2] - bbox[0]

def draw_justified_rich_text(draw, segments, x, y, max_width, line_spacing=10):
    words = []
    for text, font in segments:
        for token in text.split():
            words.append((token, font))

    lines = []
    current_line = []
    current_width = 0

    for word, font in words:
        w, _ = measure_word(draw, word, font)
        sp = measure_space(draw, font)

        if not current_line:
            current_line.append((word, font))
            current_width = w
        else:
            if current_width + sp + w <= max_width:
                current_line.append((word, font))
                current_width += sp + w
            else:
                lines.append((current_line, current_width))
                current_line = [(word, font)]
                current_width = w

    if current_line:
        lines.append((current_line, current_width))

    for i, (line, line_width) in enumerate(lines):
        num_gaps = len(line) - 1
        is_last = i == len(lines) - 1

        word_widths = [measure_word(draw, w, f)[0] for w, f in line]

        if not is_last and num_gaps > 0:
            extra_space = max_width - sum(word_widths)
            gap = extra_space / num_gaps
        else:
            gap = measure_space(draw, line[0][1])

        cur_x = x
        for j, (word, font) in enumerate(line):
            draw.text((cur_x, y), word, fill="black", font=font)
            cur_x += word_widths[j] + gap

        y += 40

    return y

# ---------------- CERTIFICATE ----------------
def generate_certificate(name, usn, college, duration, doj, doe, mentor, area, p1, p2, p3, p4, p5, index):
    template_path = "static/templates/dummyy.png"
    img = Image.open(template_path).convert("RGB")
    draw = ImageDraw.Draw(img)

    regular, bold = get_fonts(32)

    LEFT = 130
    RIGHT = 130
    MAX_WIDTH = img.size[0] - LEFT - RIGHT

    y = 620

    # Line 1
    line1 = [
        ("This is to certify that Mr./Ms. ", regular),
        (f"{name} ({usn}) ", regular),
    ]

    # Main paragraph
    main = [
        ("from ", regular),
        (f"{college}, ", regular),

        ("has successfully completed ", regular),
        (f"{duration} ", regular),

        ("internship as student intern at ", regular),

        ("MAHE-ISAC Centre of Excellence for Cybersecurity, ", regular),
        ("Manipal Academy of Higher Education, Manipal from ", regular),

        (f"{doj} to {doe}, ", regular),

        ("under the mentorship of ", regular),
        (f"{mentor}. ", regular),

        ("During ", regular),
        (f"{p2} ", regular),
        ("internship, ", regular),
        (f"{p1} ", regular),
        ("made significant contributions specifically in the areas of ", regular),

        (f"{area}.", regular),
    ]

    # Closing
    closing = [
        ("Congratulations on ", regular),
        (f"{p4} ", regular),
        ("achievements, and we wish ", regular),
        (f"{p3} ", regular),
        ("continued success in ", regular),
        (f"{p2} ", regular),
        ("journey within the cybersecurity domain.", regular),
    ]

    y = draw_justified_rich_text(draw, line1, LEFT, y, MAX_WIDTH)
    y = draw_justified_rich_text(draw, main, LEFT, y, MAX_WIDTH)

    y += 30

    draw_justified_rich_text(draw, closing, LEFT, y, MAX_WIDTH)

    file_path = f"static/certificates/{name.replace(' ','_')}_{index}.png"
    img.save(file_path)

    return file_path

# ---------------- EMAIL ----------------
def send_email(to_email, name, file_path):
    try:
        msg = EmailMessage()
        msg["Subject"] = "Internship Certificate"
        msg["From"] = SENDER_EMAIL
        msg["To"] = to_email

        msg.set_content(f"Hello {name}, your certificate is attached.")

        with open(file_path, "rb") as f:
            msg.add_attachment(f.read(), maintype="image", subtype="png",
                               filename=os.path.basename(file_path))

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SENDER_EMAIL, APP_PASSWORD)
            smtp.send_message(msg)

    except Exception as e:
        print("Email error:", e)

# ---------------- PROCESS ----------------
def format_date(v):
    try:
        return pd.to_datetime(v).strftime("%d-%m-%Y")
    except:
        return str(v)

def generate_certificates_from_excel(path):
    df = pd.read_excel(path)
    df.columns = df.columns.str.strip().str.upper()

    for i, row in df.iterrows():
        try:
            name = row["NAME"]
            usn = row["USN"]
            college = row["COLLEGE"]
            duration = row["DURATION"]
            gender = str(row["GENDER"]).lower()

            if gender == "male":
                p1, p2, p3, p4, p5 = "he", "his", "him", "his", "his"
            else:
                p1, p2, p3, p4, p5 = "she", "her", "her", "her", "her"

            doj = format_date(row["DOJ"])
            doe = format_date(row["DOE"])
            mentor = row["MENTOR"]
            area = row["AREA"]
            email = row["EMAIL"]

            file = generate_certificate(
                name, usn, college, duration, doj, doe,
                mentor, area, p1, p2, p3, p4, p5, i
            )

            send_email(email, name, file)
            save_certificate_record(name, usn, email, area, file)

        except Exception as e:
            print("Error:", e)

# ---------------- FLASK ----------------
app = Flask(__name__)
app.secret_key = "secret123"

login_manager = LoginManager(app)
login_manager.login_view = "login"

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)

@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        if request.form["username"] == "admin" and request.form["password"] == "123":
            login_user(User("admin"))
            return redirect("/dashboard")
    return render_template("login.html")

@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("generate.html")

@app.route("/generate", methods=["POST"])
@login_required
def generate():
    file = request.files["file"]
    path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(path)

    generate_certificates_from_excel(path)
    return "Certificates Generated Successfully "

# ---------------- RUN ----------------
if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=10000)