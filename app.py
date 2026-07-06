import os
import socket
import hmac
import time
import qrcode

from datetime import datetime
from flask import Flask, render_template, request, send_from_directory, redirect, url_for, session
from werkzeug.utils import secure_filename
from qrcode.constants import ERROR_CORRECT_M

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
QR_FOLDER = os.path.join("static", "qr_codes")

MAX_FILE_SIZE_MB = MAX_FILE_SIZE_MB = 4096
FILE_EXPIRY_HOURS = 24

ALLOWED_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "gif",
    "pdf",
    "zip",
    "txt",
    "docx",
    "xlsx",
    "pptx",
    "mp4",
}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["QR_FOLDER"] = QR_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE_MB * 1024 * 1024

app.secret_key = "change-this-secret-key"
ACCESS_CODE = "1234"


@app.before_request
def require_login():
    if request.endpoint in ["login"]:
        return None

    if session.get("authenticated"):
        return None

    return redirect(url_for("login", next=request.path))


def get_local_ip():
    try:
        test_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        test_socket.connect(("8.8.8.8", 80))
        local_ip = test_socket.getsockname()[0]
        test_socket.close()
        return local_ip
    except Exception:
        return "127.0.0.1"


def allowed_file(filename):
    extension = os.path.splitext(filename)[1].lower().replace(".", "")
    return extension in ALLOWED_EXTENSIONS


def format_file_size(size_bytes):
    if size_bytes < 1024:
        return f"{size_bytes} B"

    if size_bytes < 1024 * 1024:
        return f"{round(size_bytes / 1024, 2)} KB"

    return f"{round(size_bytes / (1024 * 1024), 2)} MB"


def format_time_left(seconds_left):
    if seconds_left <= 0:
        return "Expired"

    hours = seconds_left // 3600
    minutes = (seconds_left % 3600) // 60

    if hours > 0:
        return f"{hours}h {minutes}m left"

    return f"{minutes}m left"


def cleanup_expired_files():
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(QR_FOLDER, exist_ok=True)

    current_time = time.time()
    expiry_seconds = FILE_EXPIRY_HOURS * 60 * 60

    for filename in os.listdir(app.config["UPLOAD_FOLDER"]):
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

        if not os.path.isfile(file_path):
            continue

        file_age = current_time - os.path.getmtime(file_path)

        if file_age > expiry_seconds:
            qr_path = os.path.join(app.config["QR_FOLDER"], f"{filename}.png")

            if os.path.exists(file_path):
                os.remove(file_path)

            if os.path.exists(qr_path):
                os.remove(qr_path)


def generate_qr_code(download_url, filename):
    os.makedirs(QR_FOLDER, exist_ok=True)

    qr_filename = f"{filename}.png"
    qr_path = os.path.join(app.config["QR_FOLDER"], qr_filename)

    qr = qrcode.QRCode(
        version=1,
        error_correction=ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )

    qr.add_data(download_url)
    qr.make(fit=True)

    image = qr.make_image(fill_color="black", back_color="white")

    with open(qr_path, "wb") as file:
        image.save(file)

    return qr_filename


def get_display_name(filename):
    parts = filename.split("_", 1)

    if len(parts) == 2:
        return parts[1]

    return filename


def get_uploaded_files(server_url):
    cleanup_expired_files()

    files = []
    current_time = time.time()
    expiry_seconds = FILE_EXPIRY_HOURS * 60 * 60

    for filename in os.listdir(app.config["UPLOAD_FOLDER"]):
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)

        if not os.path.isfile(file_path):
            continue

        size = os.path.getsize(file_path)
        modified_time = os.path.getmtime(file_path)

        expiry_time = modified_time + expiry_seconds
        seconds_left = int(expiry_time - current_time)

        uploaded_at = datetime.fromtimestamp(modified_time).strftime("%d/%m/%Y %H:%M")
        expires_at = datetime.fromtimestamp(expiry_time).strftime("%d/%m/%Y %H:%M")

        download_url = f"{server_url}/download/{filename}"
        qr_code = generate_qr_code(download_url, filename)

        files.append({
            "name": filename,
            "display_name": get_display_name(filename),
            "size": format_file_size(size),
            "uploaded_at": uploaded_at,
            "expires_at": expires_at,
            "time_left": format_time_left(seconds_left),
            "sort_time": modified_time,
            "download_url": download_url,
            "qr_code": qr_code,
        })

    files.sort(key=lambda item: item["sort_time"], reverse=True)
    return files


def get_settings(server_url):
    return {
        "max_file_size": f"{MAX_FILE_SIZE_MB} MB",
        "file_expiry": f"{FILE_EXPIRY_HOURS} hours",
        "access_protection": "Enabled",
        "allowed_extensions": [f".{extension}" for extension in sorted(ALLOWED_EXTENSIONS)],
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None

    if request.method == "POST":
        entered_code = request.form.get("access_code", "").strip()

        if hmac.compare_digest(entered_code, ACCESS_CODE):
            session["authenticated"] = True

            next_page = request.args.get("next")

            if not next_page or not next_page.startswith("/"):
                next_page = url_for("index")

            return redirect(next_page)

        error = "Incorrect access code."

    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
def index():
    cleanup_expired_files()

    local_ip = get_local_ip()
    server_url = f"http://{local_ip}:5000"
    error = None

    if request.method == "POST":
        file = request.files.get("file")

        if file is None or file.filename is None or file.filename.strip() == "":
            error = "No file selected."
        elif not allowed_file(file.filename):
            error = "File type not allowed."
        else:
            safe_filename = secure_filename(file.filename)

            if safe_filename == "":
                error = "Invalid filename."
            else:
                timestamp = datetime.now().strftime("%Y%m%d%H%M%S%f")
                final_filename = f"{timestamp}_{safe_filename}"

                save_path = os.path.join(app.config["UPLOAD_FOLDER"], final_filename)
                file.save(save_path)

                return redirect(url_for("index"))

    uploaded_files = get_uploaded_files(server_url)
    settings = get_settings(server_url)

    return render_template(
        "index.html",
        server_url=server_url,
        uploaded_files=uploaded_files,
        settings=settings,
        error=error,
    )


@app.route("/download/<filename>")
def download_file(filename):
    cleanup_expired_files()

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename,
        as_attachment=True,
    )


@app.route("/delete/<filename>", methods=["POST"])
def delete_file(filename):
    safe_filename = secure_filename(filename)

    file_path = os.path.join(app.config["UPLOAD_FOLDER"], safe_filename)
    qr_path = os.path.join(app.config["QR_FOLDER"], f"{safe_filename}.png")

    if os.path.exists(file_path):
        os.remove(file_path)

    if os.path.exists(qr_path):
        os.remove(qr_path)

    return redirect(url_for("index"))


@app.errorhandler(413)
def file_too_large(error):
    local_ip = get_local_ip()
    server_url = f"http://{local_ip}:5000"

    uploaded_files = get_uploaded_files(server_url)
    settings = get_settings(server_url)

    return render_template(
        "index.html",
        server_url=server_url,
        uploaded_files=uploaded_files,
        settings=settings,
        error=f"File is too large. Maximum allowed size is {MAX_FILE_SIZE_MB} MB.",
    ), 413


if __name__ == "__main__":
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(QR_FOLDER, exist_ok=True)

    app.run(host="0.0.0.0", port=5000, debug=False)