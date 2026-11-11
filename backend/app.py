from datetime import date, datetime
import smtplib
from threading import Lock

from flask import Flask, jsonify, request
from flask_caching import Cache
from flask_cors import CORS
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    get_jwt_identity,
    jwt_required,
)
from redis.exceptions import RedisError
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

import config
from models import Booking, ExportJob, Trek, User, db

app = Flask(__name__)
app.config.update(
    SECRET_KEY=config.SECRET_KEY,
    SQLALCHEMY_DATABASE_URI=config.SQLALCHEMY_DATABASE_URI,
    SQLALCHEMY_TRACK_MODIFICATIONS=config.SQLALCHEMY_TRACK_MODIFICATIONS,
    JWT_SECRET_KEY=config.JWT_SECRET_KEY,
    JWT_ACCESS_TOKEN_EXPIRES=config.JWT_ACCESS_TOKEN_EXPIRES,
    CACHE_TYPE=config.CACHE_TYPE,
    CACHE_REDIS_URL=config.CACHE_REDIS_URL,
    CACHE_DEFAULT_TIMEOUT=config.CACHE_DEFAULT_TIMEOUT,
    CELERY_BROKER_URL=config.CELERY_BROKER_URL,
    CELERY_RESULT_BACKEND=config.CELERY_RESULT_BACKEND,
    MAIL_SERVER=config.MAIL_SERVER,
    MAIL_PORT=config.MAIL_PORT,
    MAIL_USE_TLS=config.MAIL_USE_TLS,
    MAIL_USERNAME=config.MAIL_USERNAME,
    MAIL_PASSWORD=config.MAIL_PASSWORD,
    MAIL_DEFAULT_SENDER=config.MAIL_DEFAULT_SENDER,
)
CORS(app, resources={r"/api/*": {"origins": "*"}})
db.init_app(app)
jwt = JWTManager(app)
cache = Cache(app)

DIFFICULTIES = {"Easy", "Moderate", "Hard"}
TREK_STATUSES = {"Pending", "Approved", "Open", "Closed", "In Progress", "Completed"}


def current_user(required_role=None):
    identity = get_jwt_identity()
    user = db.session.get(User, int(identity)) if identity else None
    if not user or not user.is_active or (required_role and user.role != required_role):
        return None
    return user


def error(message, status):
    return jsonify({"error": message}), status


def trek_json(trek):
    return {
        "id": trek.id,
        "name": trek.name,
        "location": trek.location,
        "description": trek.description,
        "difficulty": trek.difficulty,
        "duration_days": trek.duration_days,
        "total_slots": trek.total_slots,
        "available_slots": trek.available_slots,
        "staff_id": trek.staff_id,
        "staff_name": trek.staff.name if trek.staff else None,
        "status": trek.status,
        "start_date": trek.start_date.isoformat(),
        "end_date": trek.end_date.isoformat(),
    }


def booking_json(booking):
    return {
        "id": booking.id,
        "user_id": booking.user_id,
        "user_name": booking.user.name,
        "user_email": booking.user.email,
        "trek_id": booking.trek_id,
        "trek_name": booking.trek.name,
        "location": booking.trek.location,
        "start_date": booking.trek.start_date.isoformat(),
        "end_date": booking.trek.end_date.isoformat(),
        "status": booking.status,
        "payment_status": booking.payment_status,
        "booking_date": booking.booking_date.isoformat(),
    }


def clear_cache():
    if not app.testing:
        cache.clear()


@app.errorhandler(RedisError)
def handle_redis_error(exc):
    app.logger.exception("Redis operation failed, verify the configured Redis service.")
    db.session.rollback()
    return jsonify({"error": "Redis is unavailable or incompatible, check the Redis service and URL."}), 503


def parse_trek_data(data, existing=None):
    data = data or {}
    name = str(data.get("name", existing.name if existing else "")).strip()
    location = str(data.get("location", existing.location if existing else "")).strip()
    difficulty = data.get("difficulty", existing.difficulty if existing else "Moderate")
    description = str(data.get("description", existing.description if existing else "")).strip()
    try:
        start_date = date.fromisoformat(str(data.get(
            "start_date", existing.start_date.isoformat() if existing else ""
        )))
        end_date = date.fromisoformat(str(data.get(
            "end_date", existing.end_date.isoformat() if existing else ""
        )))
        duration_days = int(data.get(
            "duration_days", existing.duration_days if existing else (end_date - start_date).days + 1
        ))
        total_slots = int(data.get("total_slots", existing.total_slots if existing else 0))
    except (TypeError, ValueError):
        raise ValueError("Dates, duration, and total_slots must be valid.")
    if not name or not location:
        raise ValueError("Trek name and location are required.")
    if difficulty not in DIFFICULTIES:
        raise ValueError("Difficulty must be Easy, Moderate, or Hard.")
    if (
        end_date < start_date
        or (start_date < date.today() and (not existing or "start_date" in data))
    ):
        raise ValueError("Trek dates must be valid and cannot start in the past.")
    if duration_days < 1 or total_slots < 1:
        raise ValueError("Duration and total_slots must be positive.")
    return {
        "name": name,
        "location": location,
        "description": description,
        "difficulty": difficulty,
        "duration_days": duration_days,
        "start_date": start_date,
        "end_date": end_date,
        "total_slots": total_slots,
    }


@app.get("/")
def health():
    return jsonify({"message": "Trekking Management Application API is running."})


@app.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not name or not email or len(password) < 8:
        return error("Name, a valid email, and a password of at least 8 characters are required.", 400)
    if User.query.filter_by(email=email).first():
        return error("Email is already registered.", 409)
    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role="user",
        phone=str(data.get("phone", "")).strip() or None,
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error("Email is already registered.", 409)
    return jsonify({"message": "Trekker account created.", "user_id": user.id}), 201


@app.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return error("Invalid email or password.", 401)
    if not user.is_active:
        return error("This account has been deactivated.", 403)
    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify({
        "access_token": token,
        "role": user.role,
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role},
    })


@app.route("/api/auth/profile", methods=["GET", "PUT"])
@jwt_required()
def profile():
    user = current_user()
    if not user:
        return error("Account is unavailable.", 403)
    if request.method == "PUT":
        data = request.get_json(silent=True) or {}
        if "name" in data:
            name = str(data["name"]).strip()
            if not name:
                return error("Name cannot be empty.", 400)
            user.name = name
        if "phone" in data:
            user.phone = str(data["phone"]).strip() or None
        if "date_of_birth" in data:
            date_of_birth = data["date_of_birth"]
            if date_of_birth in (None, ""):
                user.date_of_birth = None
            else:
                try:
                    user.date_of_birth = date.fromisoformat(str(date_of_birth))
                except ValueError:
                    return error("Date of birth must be a valid date.", 400)
                if user.date_of_birth > date.today():
                    return error("Date of birth cannot be in the future.", 400)
        if "blood_group" in data:
            blood_group = str(data["blood_group"]).strip().upper()
            valid_blood_groups = {"A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"}
            if blood_group and blood_group not in valid_blood_groups:
                return error("Blood group must be a valid ABO/Rh type.", 400)
            user.blood_group = blood_group or None
        db.session.commit()
    return jsonify({
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "date_of_birth": user.date_of_birth.isoformat() if user.date_of_birth else None,
        "blood_group": user.blood_group,
        "role": user.role,
        "created_at": user.created_at.isoformat(),
    })


@app.get("/api/treks")
@cache.cached(timeout=60, query_string=True)
def browse_treks():
    query = Trek.query.filter(
        Trek.status.in_(["Approved", "Open"]),
        Trek.start_date >= date.today(),
    )
    search = request.args.get("q", "").strip()
    location = request.args.get("location", "").strip()
    difficulty = request.args.get("difficulty", "").strip()
    duration_arg = request.args.get("duration_days")
    try:
        duration = int(duration_arg) if duration_arg else None
    except ValueError:
        return error("duration_days must be a positive integer.", 400)
    if duration is not None and duration < 1:
        return error("duration_days must be a positive integer.", 400)
    if difficulty and difficulty not in DIFFICULTIES:
        return error("difficulty must be Easy, Moderate, or Hard.", 400)
    if search:
        query = query.filter(db.or_(Trek.name.ilike(f"%{search}%"), Trek.location.ilike(f"%{search}%")))
    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    if duration:
        query = query.filter_by(duration_days=duration)
    treks = query.order_by(Trek.start_date.asc()).all()
    return jsonify({"total": len(treks), "treks": [trek_json(trek) for trek in treks]})


@app.get("/api/admin/dashboard")
@jwt_required()
def admin_dashboard():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    return jsonify({
        "total_treks": Trek.query.count(),
        "total_users": User.query.filter_by(role="user").count(),
        "total_staff": User.query.filter_by(role="staff").count(),
        "total_bookings": Booking.query.count(),
        "active_bookings": Booking.query.filter_by(status="Booked").count(),
    })


@app.get("/api/admin/users")
@jwt_required()
def admin_users():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    search = request.args.get("q", "").strip()
    query = User.query.filter(User.role.in_(["user", "staff"]))
    if search:
        term = f"%{search}%"
        query = query.filter(db.or_(User.name.ilike(term), User.email.ilike(term)))
    users = query.order_by(User.created_at.desc()).all()
    return jsonify({"total": len(users), "users": [
        {"id": user.id, "name": user.name, "email": user.email, "phone": user.phone,
         "role": user.role, "is_active": user.is_active}
        for user in users
    ]})


@app.post("/api/admin/staff")
@jwt_required()
def create_staff():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))
    if not name or not email or len(password) < 8:
        return error("Name, email, and a password of at least 8 characters are required.", 400)
    if User.query.filter_by(email=email).first():
        return error("Email is already registered.", 409)
    staff = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role="staff",
        phone=str(data.get("phone", "")).strip() or None,
    )
    db.session.add(staff)
    db.session.commit()
    return jsonify({"message": "Trek staff created.", "id": staff.id}), 201


@app.put("/api/admin/users/<int:user_id>/active")
@jwt_required()
def set_user_active(user_id):
    if not current_user("admin"):
        return error("Admin access required.", 403)
    user = db.session.get(User, user_id)
    if not user or user.role not in ("user", "staff"):
        return error("Trekker or staff account not found.", 404)
    active = (request.get_json(silent=True) or {}).get("is_active")
    if not isinstance(active, bool):
        return error("is_active must be true or false.", 400)
    user.is_active = active
    db.session.commit()
    return jsonify({"message": "Account status updated.", "is_active": user.is_active})


@app.route("/api/admin/treks", methods=["GET", "POST"])
@jwt_required()
def admin_treks():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    if request.method == "GET":
        query = Trek.query
        search = request.args.get("q", "").strip()
        if search:
            term = f"%{search}%"
            query = query.filter(db.or_(Trek.name.ilike(term), Trek.location.ilike(term)))
        treks = query.order_by(Trek.created_at.desc()).all()
        return jsonify({"total": len(treks), "treks": [trek_json(trek) for trek in treks]})
    try:
        data = parse_trek_data(request.get_json(silent=True))
    except ValueError as exc:
        return error(str(exc), 400)
    trek = Trek(**data, available_slots=data["total_slots"], status="Pending")
    db.session.add(trek)
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Trek created and awaiting approval.", "id": trek.id}), 201


@app.route("/api/admin/treks/<int:trek_id>", methods=["PUT", "DELETE"])
@jwt_required()
def manage_trek(trek_id):
    if not current_user("admin"):
        return error("Admin access required.", 403)
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return error("Trek not found.", 404)
    if request.method == "DELETE":
        if Booking.query.filter_by(trek_id=trek.id).first():
            return error("A trek with booking history cannot be deleted.", 409)
        clear_cache()
        db.session.delete(trek)
        db.session.commit()
        return jsonify({"message": "Trek removed."})
    try:
        data = parse_trek_data(request.get_json(silent=True), trek)
    except ValueError as exc:
        return error(str(exc), 400)
    booked_count = Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
    if data["total_slots"] < booked_count:
        return error("Total slots cannot be lower than current bookings.", 400)
    for key, value in data.items():
        setattr(trek, key, value)
    trek.available_slots = data["total_slots"] - booked_count
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Trek updated.", "trek": trek_json(trek)})


@app.put("/api/admin/treks/<int:trek_id>/status")
@jwt_required()
def set_trek_approval(trek_id):
    if not current_user("admin"):
        return error("Admin access required.", 403)
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return error("Trek not found.", 404)
    status = (request.get_json(silent=True) or {}).get("status")
    if status not in ("Approved", "Closed"):
        return error("Admin may set a trek to Approved or Closed.", 400)
    trek.status = status
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Trek status updated.", "status": trek.status})


@app.put("/api/admin/treks/<int:trek_id>/assign")
@jwt_required()
def assign_staff(trek_id):
    if not current_user("admin"):
        return error("Admin access required.", 403)
    trek = db.session.get(Trek, trek_id)
    if not trek:
        return error("Trek not found.", 404)
    staff_id = (request.get_json(silent=True) or {}).get("staff_id")
    staff = db.session.get(User, staff_id) if staff_id is not None else None
    if staff_id is not None and (not staff or staff.role != "staff" or not staff.is_active):
        return error("An active staff account is required.", 400)
    trek.staff = staff
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Staff assignment updated.", "staff_id": trek.staff_id})


@app.get("/api/admin/bookings")
@jwt_required()
def admin_bookings():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    return jsonify({"total": len(bookings), "bookings": [booking_json(item) for item in bookings]})


@app.get("/api/admin/reports")
@jwt_required()
def admin_reports():
    if not current_user("admin"):
        return error("Admin access required.", 403)
    popular_treks = [
        {
            "trek_id": trek.id,
            "name": trek.name,
            "bookings": Booking.query.filter_by(trek_id=trek.id).count(),
        }
        for trek in Trek.query.all()
    ]
    popular_treks.sort(key=lambda item: item["bookings"], reverse=True)
    return jsonify({
        "treks_by_status": {
            status: Trek.query.filter_by(status=status).count() for status in sorted(TREK_STATUSES)
        },
        "bookings_by_status": {
            status: Booking.query.filter_by(status=status).count()
            for status in ("Booked", "Cancelled", "Completed")
        },
        "popular_treks": popular_treks[:10],
    })


@app.get("/api/staff/treks")
@jwt_required()
def staff_treks():
    staff = current_user("staff")
    if not staff:
        return error("Trek staff access required.", 403)
    treks = Trek.query.filter_by(staff_id=staff.id).order_by(Trek.start_date.asc()).all()
    result = []
    for trek in treks:
        item = trek_json(trek)
        item["registered_users"] = Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
        result.append(item)
    return jsonify({"total": len(result), "treks": result})


@app.get("/api/staff/treks/<int:trek_id>/bookings")
@jwt_required()
def staff_trek_bookings(trek_id):
    staff = current_user("staff")
    trek = db.session.get(Trek, trek_id)
    if not staff:
        return error("Trek staff access required.", 403)
    if not trek or trek.staff_id != staff.id:
        return error("Assigned trek not found.", 404)
    bookings = Booking.query.filter_by(trek_id=trek_id).order_by(Booking.booking_date.desc()).all()
    return jsonify({"total": len(bookings), "bookings": [booking_json(item) for item in bookings]})


@app.put("/api/staff/treks/<int:trek_id>")
@jwt_required()
def update_staff_trek(trek_id):
    staff = current_user("staff")
    trek = db.session.get(Trek, trek_id)
    if not staff:
        return error("Trek staff access required.", 403)
    if not trek or trek.staff_id != staff.id:
        return error("Assigned trek not found.", 404)
    data = request.get_json(silent=True) or {}
    status = data.get("status", trek.status)
    if status not in ("Open", "Closed", "In Progress", "Completed"):
        return error("Status must be Open, Closed, In Progress, or Completed.", 400)
    if status == "Open" and trek.status not in ("Approved", "Open", "Closed"):
        return error("A trek must be approved before staff can open it.", 409)
    if "available_slots" in data:
        try:
            available = int(data["available_slots"])
        except (TypeError, ValueError):
            return error("available_slots must be a non-negative integer.", 400)
        occupied = Booking.query.filter_by(trek_id=trek.id, status="Booked").count()
        if available < 0:
            return error("available_slots cannot be negative.", 400)
        trek.available_slots = available
        trek.total_slots = occupied + available
    trek.status = status
    if status == "Completed":
        Booking.query.filter_by(trek_id=trek.id, status="Booked").update(
            {"status": "Completed"}, synchronize_session=False
        )
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Assigned trek updated.", "trek": trek_json(trek)})


@app.get("/api/user/bookings")
@jwt_required()
def user_bookings():
    user = current_user("user")
    if not user:
        return error("Trekker access required.", 403)
    bookings = Booking.query.filter_by(user_id=user.id).order_by(Booking.booking_date.desc()).all()
    return jsonify({"total": len(bookings), "bookings": [booking_json(item) for item in bookings]})


@app.post("/api/user/bookings")
@jwt_required()
def create_booking():
    user = current_user("user")
    if not user:
        return error("Trekker access required.", 403)
    data = request.get_json(silent=True) or {}
    try:
        trek_id = int(data.get("trek_id"))
    except (TypeError, ValueError):
        return error("A valid trek_id is required.", 400)
    trek = db.session.get(Trek, trek_id)
    if not trek or trek.status != "Open" or trek.start_date < date.today():
        return error("Only upcoming open treks can be booked.", 409)
    active_booking = Booking.query.filter_by(
        user_id=user.id, trek_id=trek.id, status="Booked"
    ).first()
    if active_booking:
        return error("You already have a booking for this trek.", 409)
    changed = Trek.query.filter(
        Trek.id == trek.id, Trek.status == "Open", Trek.available_slots > 0
    ).update({Trek.available_slots: Trek.available_slots - 1}, synchronize_session=False)
    if not changed:
        db.session.rollback()
        return error("No slots are available for this trek.", 409)
    booking = Booking(user_id=user.id, trek_id=trek.id, status="Booked")
    db.session.add(booking)
    try:
        clear_cache()
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error("You already have a booking for this trek.", 409)
    from tasks import send_booking_confirmation

    try:
        send_booking_confirmation(booking)
    except (OSError, smtplib.SMTPException):
        app.logger.exception(
            "Booking %s was saved, but its confirmation email could not be sent.",
            booking.id,
        )
        return jsonify({
            "message": (
                "Trek booked successfully, but the confirmation email could not be sent. "
                "Please contact support."
            ),
            "booking_id": booking.id,
            "email_sent": False,
        }), 201
    return jsonify({
        "message": "Trek booked successfully. A confirmation email has been sent.",
        "booking_id": booking.id,
        "email_sent": True,
    }), 201


@app.put("/api/user/bookings/<int:booking_id>/cancel")
@jwt_required()
def cancel_booking(booking_id):
    user = current_user("user")
    if not user:
        return error("Trekker access required.", 403)
    booking = db.session.get(Booking, booking_id)
    if not booking or booking.user_id != user.id:
        return error("Booking not found.", 404)
    changed = Booking.query.filter_by(
        id=booking.id, user_id=user.id, status="Booked"
    ).update({"status": "Cancelled"}, synchronize_session=False)
    if not changed:
        return error("Only active bookings can be cancelled.", 409)
    trek = db.session.get(Trek, booking.trek_id)
    trek.available_slots = min(trek.total_slots, trek.available_slots + 1)
    clear_cache()
    db.session.commit()
    return jsonify({"message": "Booking cancelled."})


@app.post("/api/user/export-csv")
@jwt_required()
def export_history():
    user = current_user("user")
    if not user:
        return error("Trekker access required.", 403)
    from tasks import export_booking_history

    task = export_booking_history.apply_async(args=[user.id])
    db.session.add(ExportJob(task_id=task.id, user_id=user.id))
    db.session.commit()
    return jsonify({"message": "Booking history export queued.", "task_id": task.id}), 202


@app.get("/api/user/export-csv/<task_id>")
@jwt_required()
def export_history_status(task_id):
    user = current_user("user")
    if not user:
        return error("Trekker access required.", 403)
    job = ExportJob.query.filter_by(task_id=task_id, user_id=user.id).first()
    if not job:
        return error("Export job not found.", 404)
    from celery_worker import celery_app

    result = celery_app.AsyncResult(task_id)
    return jsonify({
        "task_id": task_id,
        "state": result.state,
        "result": str(result.result) if result.ready() and result.failed() else (
            result.result if result.ready() else None
        ),
    })


def seed_admin():
    admin = User.query.filter_by(role="admin").first()
    if admin:
        return admin
    admin = User(
        name=config.ADMIN_NAME,
        email=config.ADMIN_EMAIL.strip().lower(),
        password_hash=generate_password_hash(config.ADMIN_PASSWORD),
        role="admin",
    )
    db.session.add(admin)
    db.session.commit()
    return admin


def initialize_database():
    db.create_all()
    user_columns = {column["name"] for column in inspect(db.engine).get_columns("users")}
    with db.engine.begin() as connection:
        if "date_of_birth" not in user_columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN date_of_birth DATE"))
        if "blood_group" not in user_columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN blood_group VARCHAR(3)"))
    seed_admin()


_database_initialization_lock = Lock()


@app.before_request
def ensure_database_initialized():
    with _database_initialization_lock:
        with app.app_context():
            inspector = inspect(db.engine)
            existing_tables = set(inspector.get_table_names())
            required_tables = set(db.metadata.tables)
            has_profile_columns = (
                "users" in existing_tables
                and {"date_of_birth", "blood_group"}
                <= {column["name"] for column in inspector.get_columns("users")}
            )
            if (
                app.extensions.get("database_initialized")
                and required_tables <= existing_tables
                and has_profile_columns
            ):
                return
            else:
                initialize_database()
                app.extensions["database_initialized"] = True


if __name__ == "__main__":
    ensure_database_initialized()
    app.run(debug=config.DEBUG)
