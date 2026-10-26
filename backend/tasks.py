import csv
import io
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from html import escape

from celery_worker import celery_app
from flask import current_app

from models import Booking, Trek, User, db


def send_email(to_address, subject, body, html=False, attachment=None):
    message = EmailMessage()
    message["To"] = to_address
    message["From"] = current_app.config["MAIL_DEFAULT_SENDER"]
    message["Subject"] = subject
    message.set_content(body if not html else "Please view this message in an HTML-capable email client.")
    if html:
        message.add_alternative(body, subtype="html")
    if attachment:
        filename, content = attachment
        message.add_attachment(
            content.encode("utf-8"),
            maintype="text",
            subtype="csv",
            filename=filename,
        )
    with smtplib.SMTP(
        current_app.config["MAIL_SERVER"], current_app.config["MAIL_PORT"], timeout=20
    ) as smtp:
        if current_app.config["MAIL_USE_TLS"]:
            smtp.starttls()
        username = current_app.config["MAIL_USERNAME"]
        if username:
            smtp.login(username, current_app.config["MAIL_PASSWORD"])
        smtp.send_message(message)


def send_booking_confirmation(booking):
    user = booking.user
    trek = booking.trek
    send_email(
        user.email,
        f"Trek booking confirmed: {trek.name}",
        f"Hello {user.name},\n\n"
        f"Your booking for {trek.name} has been confirmed.\n\n"
        f"Booking ID: {booking.id}\n"
        f"Location: {trek.location}\n"
        f"Start date: {trek.start_date.isoformat()}\n"
        f"End date: {trek.end_date.isoformat()}\n"
        f"Duration: {trek.duration_days} day(s)\n"
        f"Difficulty: {trek.difficulty}\n\n"
        "We look forward to seeing you on the trek.",
    )


@celery_app.task
def send_daily_reminders():
    tomorrow = date.today() + timedelta(days=1)
    upcoming = Trek.query.filter(
        Trek.start_date == tomorrow,
        Trek.status.in_(["Open", "In Progress"]),
    ).all()
    sent = 0
    for trek in upcoming:
        bookings = Booking.query.filter_by(trek_id=trek.id, status="Booked").all()
        for booking in bookings:
            send_email(
                booking.user.email,
                f"Reminder: {trek.name} starts tomorrow",
                f"Hello {booking.user.name},\n\nYour trek to {trek.location} starts "
                f"tomorrow ({trek.start_date.isoformat()}). Duration: {trek.duration_days} day(s).\n\n"
                f"Instructions: {trek.description or 'Follow guidance from your assigned trek staff.'}",
            )
            sent += 1
    return f"Sent {sent} reminder(s) for {len(upcoming)} trek(s)."


@celery_app.task
def send_monthly_report():
    today = date.today()
    month_start = today.replace(day=1)
    previous_month_end = month_start - timedelta(days=1)
    previous_month_start = previous_month_end.replace(day=1)
    admin = User.query.filter_by(role="admin", is_active=True).first()
    if not admin:
        raise RuntimeError("Cannot send monthly report: no active admin account exists.")

    conducted = Trek.query.filter(
        Trek.status == "Completed",
        Trek.end_date >= previous_month_start,
        Trek.end_date <= previous_month_end,
    ).all()
    participants = db.session.query(db.func.count(db.distinct(Booking.user_id))).join(Trek).filter(
        Booking.status == "Completed",
        Trek.end_date >= previous_month_start,
        Trek.end_date <= previous_month_end,
    ).scalar()
    popular = sorted(
        (
            (
                trek,
                Booking.query.filter(
                    Booking.trek_id == trek.id,
                    Booking.status.in_(["Booked", "Completed"]),
                    Booking.booking_date >= datetime.combine(
                        previous_month_start, datetime.min.time()
                    ),
                    Booking.booking_date < datetime.combine(
                        month_start, datetime.min.time()
                    ),
                ).count(),
            )
            for trek in Trek.query.all()
        ),
        key=lambda item: item[1],
        reverse=True,
    )[:5]
    rows = "".join(
        f"<tr><td>{escape(trek.name)}</td><td>{count}</td></tr>"
        for trek, count in popular
    )
    html = (
        f"<h1>Trekking activity report: {previous_month_start:%B %Y}</h1>"
        f"<p>Treks conducted: {len(conducted)} | Participants: {participants}</p>"
        f"<h2>Popular treks</h2><table><tr><th>Trek</th><th>Bookings</th></tr>{rows}</table>"
    )
    send_email(admin.email, "Monthly trekking activity report", html, html=True)
    return f"Monthly report emailed to {admin.email}."


@celery_app.task
def export_booking_history(user_id):
    user = db.session.get(User, user_id)
    if not user or user.role != "user":
        raise ValueError(f"Trekker account {user_id} was not found.")
    bookings = Booking.query.filter_by(user_id=user.id).order_by(Booking.booking_date.asc()).all()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["User ID", "Trek Name", "Location", "Booking Status", "Start Date", "End Date"])
    for booking in bookings:
        writer.writerow([
            user.id,
            booking.trek.name,
            booking.trek.location,
            booking.status,
            booking.trek.start_date.isoformat(),
            booking.trek.end_date.isoformat(),
        ])
    filename = f"trekking_history_{user.id}_{datetime.utcnow():%Y%m%d%H%M%S}.csv"
    send_email(
        user.email,
        "Your trekking history export is ready",
        f"Hello {user.name}, your trekking history CSV is attached.",
        attachment=(filename, output.getvalue()),
    )
    return f"CSV history sent to {user.email}."
