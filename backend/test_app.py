import unittest
import csv
import io
from datetime import date, datetime, time, timedelta
from unittest.mock import patch

from sqlalchemy import create_engine

from app import app, initialize_database, seed_admin
from flask_jwt_extended import create_access_token
from models import Booking, ExportJob, Trek, User, db
from werkzeug.security import generate_password_hash


class TrekkingApiTests(unittest.TestCase):
    def setUp(self):
        app.config.update(
            TESTING=True,
            SQLALCHEMY_DATABASE_URI="sqlite://",
            JWT_SECRET_KEY="test-secret-key-at-least-32-bytes-long",
            CACHE_TYPE="SimpleCache",
        )
        with app.app_context():
            for engine in db.engines.values():
                engine.dispose()
            db.engines[None] = create_engine("sqlite://")
            app.extensions.pop("database_initialized", None)
            db.drop_all()
            db.create_all()
            admin = seed_admin()
            trekker = User(
                name="Test Trekker",
                email="trekker@example.com",
                password_hash=generate_password_hash("password123"),
                role="user",
            )
            staff = User(
                name="Test Staff",
                email="staff@example.com",
                password_hash=generate_password_hash("password123"),
                role="staff",
            )
            db.session.add_all([trekker, staff])
            db.session.flush()
            trek = Trek(
                name="Pine Ridge",
                location="North Valley",
                description="A test route",
                difficulty="Easy",
                duration_days=2,
                total_slots=1,
                available_slots=1,
                staff_id=staff.id,
                status="Open",
                start_date=date.today() + timedelta(days=10),
                end_date=date.today() + timedelta(days=11),
            )
            db.session.add(trek)
            db.session.commit()
            self.admin_id = admin.id
            self.trekker_id = trekker.id
            self.staff_id = staff.id
            self.trek_id = trek.id
            self.admin_headers = self.auth_headers(admin.id)
            self.user_headers = self.auth_headers(trekker.id)
            self.staff_headers = self.auth_headers(staff.id)
        self.client = app.test_client()

    def tearDown(self):
        with app.app_context():
            db.session.remove()
            db.drop_all()

    @staticmethod
    def auth_headers(user_id):
        token = create_access_token(identity=str(user_id))
        return {"Authorization": f"Bearer {token}"}

    def test_seed_admin_is_unique_and_registration_cannot_create_admin(self):
        with app.app_context():
            db.drop_all()
            initialize_database()
            initialize_database()
            seed_admin()
            self.assertEqual(User.query.filter_by(role="admin").count(), 1)
        response = self.client.post("/api/auth/register", json={
            "name": "Fake Admin",
            "email": "fake-admin@example.com",
            "password": "password123",
            "role": "admin",
        })
        self.assertEqual(response.status_code, 201)
        with app.app_context():
            created = User.query.filter_by(email="fake-admin@example.com").one()
            self.assertEqual(created.role, "user")

    def test_login_returns_role_and_token(self):
        response = self.client.post("/api/auth/login", json={
            "email": "trekker@example.com",
            "password": "password123",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["role"], "user")
        self.assertIn("access_token", response.json)

    def test_trekker_can_update_date_of_birth_and_blood_group(self):
        response = self.client.put(
            "/api/auth/profile",
            headers=self.user_headers,
            json={"date_of_birth": "1995-04-12", "blood_group": "ab+"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["date_of_birth"], "1995-04-12")
        self.assertEqual(response.json["blood_group"], "AB+")

        updated = self.client.get("/api/auth/profile", headers=self.user_headers)
        self.assertEqual(updated.json["date_of_birth"], "1995-04-12")
        self.assertEqual(updated.json["blood_group"], "AB+")

    def test_profile_rejects_invalid_date_of_birth_and_blood_group(self):
        invalid_date = self.client.put(
            "/api/auth/profile",
            headers=self.user_headers,
            json={"date_of_birth": "not-a-date"},
        )
        self.assertEqual(invalid_date.status_code, 400)

        future_date = self.client.put(
            "/api/auth/profile",
            headers=self.user_headers,
            json={"date_of_birth": (date.today() + timedelta(days=1)).isoformat()},
        )
        self.assertEqual(future_date.status_code, 400)

        invalid_group = self.client.put(
            "/api/auth/profile",
            headers=self.user_headers,
            json={"blood_group": "XYZ"},
        )
        self.assertEqual(invalid_group.status_code, 400)

    def test_login_initializes_database_when_started_without_python_main(self):
        with app.app_context():
            db.drop_all()
        app.extensions.pop("database_initialized", None)

        response = self.client.post("/api/auth/login", json={
            "email": "staff2@trek.com",
            "password": "not-the-password",
        })

        self.assertEqual(response.status_code, 401)
        with app.app_context():
            self.assertEqual(User.query.filter_by(role="admin").count(), 1)

    def test_auth_recreates_missing_tables_when_initialization_was_cached(self):
        with app.app_context():
            db.drop_all()
            app.extensions["database_initialized"] = True

        registration = self.client.post("/api/auth/register", json={
            "name": "New Trekker",
            "email": "new-trekker@example.com",
            "password": "password123",
        })
        self.assertEqual(registration.status_code, 201)

        login = self.client.post("/api/auth/login", json={
            "email": "new-trekker@example.com",
            "password": "password123",
        })
        self.assertEqual(login.status_code, 200)
        with app.app_context():
            self.assertEqual(User.query.filter_by(role="admin").count(), 1)

    def test_admin_can_create_and_approve_trek(self):
        response = self.client.post("/api/admin/treks", headers=self.admin_headers, json={
            "name": "Lake Loop",
            "location": "East Range",
            "difficulty": "Moderate",
            "duration_days": 3,
            "total_slots": 8,
            "start_date": (date.today() + timedelta(days=30)).isoformat(),
            "end_date": (date.today() + timedelta(days=32)).isoformat(),
        })
        self.assertEqual(response.status_code, 201)
        trek_id = response.json["id"]
        approval = self.client.put(
            f"/api/admin/treks/{trek_id}/status",
            headers=self.admin_headers,
            json={"status": "Approved"},
        )
        self.assertEqual(approval.status_code, 200)

    def test_staff_only_manages_assigned_treks(self):
        response = self.client.put(
            f"/api/staff/treks/{self.trek_id}",
            headers=self.staff_headers,
            json={"status": "In Progress", "available_slots": 1},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["trek"]["status"], "In Progress")
        self.assertEqual(
            self.client.get("/api/admin/treks", headers=self.staff_headers).status_code,
            403,
        )

    @patch("tasks.send_email")
    def test_booking_prevents_duplicates_and_overbooking(self, send_email_mock):
        response = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )
        self.assertEqual(response.status_code, 201)
        send_email_mock.assert_called_once()
        duplicate = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )
        self.assertEqual(duplicate.status_code, 409)
        with app.app_context():
            other = User(
                name="Second Trekker",
                email="second@example.com",
                password_hash=generate_password_hash("password123"),
                role="user",
            )
            db.session.add(other)
            db.session.commit()
            other_headers = self.auth_headers(other.id)
        full = self.client.post(
            "/api/user/bookings",
            headers=other_headers,
            json={"trek_id": self.trek_id},
        )
        self.assertEqual(full.status_code, 409)
        with app.app_context():
            self.assertEqual(db.session.get(Trek, self.trek_id).available_slots, 0)
            self.assertEqual(Booking.query.filter_by(status="Booked").count(), 1)

    @patch("tasks.send_email")
    def test_cancel_restores_slot_and_retains_history(self, send_email_mock):
        created = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )
        booking_id = created.json["booking_id"]
        response = self.client.put(
            f"/api/user/bookings/{booking_id}/cancel",
            headers=self.user_headers,
        )
        self.assertEqual(response.status_code, 200)
        with app.app_context():
            self.assertEqual(db.session.get(Booking, booking_id).status, "Cancelled")
            self.assertEqual(db.session.get(Trek, self.trek_id).available_slots, 1)
        rebooked = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )
        self.assertEqual(rebooked.status_code, 201)
        self.assertEqual(send_email_mock.call_count, 2)
        with app.app_context():
            self.assertEqual(Booking.query.filter_by(user_id=self.trekker_id).count(), 2)

    @patch("tasks.send_email")
    def test_booking_sends_confirmation_with_trek_details(self, send_email_mock):
        response = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json["email_sent"])
        self.assertEqual(
            response.json["message"],
            "Trek booked successfully. A confirmation email has been sent.",
        )
        send_email_mock.assert_called_once()
        recipient, subject, body = send_email_mock.call_args.args[:3]
        self.assertEqual(recipient, "trekker@example.com")
        self.assertEqual(subject, "Trek booking confirmed: Pine Ridge")
        self.assertIn("Booking ID: " + str(response.json["booking_id"]), body)
        self.assertIn("Location: North Valley", body)
        self.assertIn(
            f"Start date: {(date.today() + timedelta(days=10)).isoformat()}",
            body,
        )
        self.assertIn("Duration: 2 day(s)", body)

    @patch("tasks.send_email", side_effect=OSError("MailHog is unavailable"))
    def test_booking_succeeds_and_reports_when_confirmation_email_fails(
        self, send_email_mock
    ):
        response = self.client.post(
            "/api/user/bookings",
            headers=self.user_headers,
            json={"trek_id": self.trek_id},
        )

        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.json["email_sent"])
        self.assertIn("confirmation email could not be sent", response.json["message"])
        send_email_mock.assert_called_once()
        with app.app_context():
            self.assertEqual(
                Booking.query.filter_by(user_id=self.trekker_id, status="Booked").count(),
                1,
            )
            self.assertEqual(db.session.get(Trek, self.trek_id).available_slots, 0)

    def test_deactivated_account_cannot_reuse_existing_token(self):
        with app.app_context():
            staff = db.session.get(User, self.staff_id)
            staff.is_active = False
            db.session.commit()
        response = self.client.get("/api/staff/treks", headers=self.staff_headers)
        self.assertEqual(response.status_code, 403)

    @patch("tasks.export_booking_history.apply_async")
    def test_export_job_status_is_only_visible_to_requesting_user(self, apply_async):
        apply_async.return_value.id = "export-task-123"
        queued = self.client.post("/api/user/export-csv", headers=self.user_headers)
        self.assertEqual(queued.status_code, 202)
        self.assertEqual(queued.json["task_id"], "export-task-123")

        with app.app_context():
            second_user = User(
                name="Second Trekker",
                email="second@example.com",
                password_hash=generate_password_hash("password123"),
                role="user",
            )
            db.session.add(second_user)
            db.session.commit()
            second_user_headers = self.auth_headers(second_user.id)

        with patch("celery_worker.celery_app.AsyncResult") as async_result:
            hidden = self.client.get(
                "/api/user/export-csv/export-task-123",
                headers=second_user_headers,
            )
            self.assertEqual(hidden.status_code, 404)
            async_result.assert_not_called()

            with app.app_context():
                db.session.add(ExportJob(task_id="owned-task", user_id=self.trekker_id))
                db.session.commit()
            async_result.return_value.state = "PENDING"
            visible = self.client.get(
                "/api/user/export-csv/owned-task",
                headers=self.user_headers,
            )
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(visible.json["state"], "PENDING")

    @patch("tasks.send_email")
    def test_monthly_report_excludes_cancelled_bookings_from_popular_treks(self, send_email_mock):
        import tasks

        today = date.today()
        month_start = today.replace(day=1)
        previous_month_end = month_start - timedelta(days=1)
        previous_month_start = previous_month_end.replace(day=1)
        with app.app_context():
            report_trek = Trek(
                name="Previous Month Trek",
                location="Report Range",
                description="Test",
                difficulty="Easy",
                duration_days=1,
                total_slots=3,
                available_slots=0,
                status="Completed",
                start_date=previous_month_start,
                end_date=previous_month_end,
            )
            db.session.add(report_trek)
            db.session.flush()
            booking_date = datetime.combine(previous_month_start, time.min)
            db.session.add_all([
                Booking(
                    user_id=self.trekker_id,
                    trek_id=report_trek.id,
                    booking_date=booking_date,
                    status="Completed",
                ),
                Booking(
                    user_id=self.staff_id,
                    trek_id=report_trek.id,
                    booking_date=booking_date,
                    status="Cancelled",
                ),
            ])
            db.session.commit()

            result = tasks.send_monthly_report.run()

        self.assertIn("Monthly report emailed to", result)
        send_email_mock.assert_called_once()
        self.assertEqual(send_email_mock.call_args.args[0], "admin@sangsafar.com")
        html = send_email_mock.call_args.args[2]
        self.assertIn("Treks conducted: 1 | Participants: 1", html)
        self.assertIn("<td>Previous Month Trek</td><td>1</td>", html)

    @patch("tasks.send_email")
    def test_daily_reminders_email_booked_trekker(self, send_email_mock):
        import tasks

        with app.app_context():
            reminder_trek = Trek(
                name="Tomorrow Trek",
                location="Reminder Range",
                description="Bring water",
                difficulty="Easy",
                duration_days=1,
                total_slots=2,
                available_slots=1,
                status="Open",
                start_date=date.today() + timedelta(days=1),
                end_date=date.today() + timedelta(days=1),
            )
            db.session.add(reminder_trek)
            db.session.flush()
            db.session.add(Booking(
                user_id=self.trekker_id,
                trek_id=reminder_trek.id,
                status="Booked",
            ))
            db.session.commit()

            result = tasks.send_daily_reminders.run()

        self.assertIn("Sent 1 reminder(s)", result)
        send_email_mock.assert_called_once()
        self.assertIn("Tomorrow Trek starts tomorrow", send_email_mock.call_args.args[1])
        self.assertIn("Bring water", send_email_mock.call_args.args[2])

    @patch("tasks.send_email")
    def test_booking_history_export_emails_csv_with_expected_columns(self, send_email_mock):
        import tasks

        with app.app_context():
            db.session.add(Booking(
                user_id=self.trekker_id,
                trek_id=self.trek_id,
                status="Completed",
            ))
            db.session.commit()

            result = tasks.export_booking_history.run(self.trekker_id)

        self.assertIn("CSV history sent to trekker@example.com", result)
        send_email_mock.assert_called_once()
        attachment = send_email_mock.call_args.kwargs["attachment"]
        self.assertTrue(attachment[0].startswith("trekking_history_"))
        rows = list(csv.reader(io.StringIO(attachment[1])))
        self.assertEqual(rows[0], [
            "User ID",
            "Trek Name",
            "Location",
            "Booking Status",
            "Start Date",
            "End Date",
        ])
        self.assertEqual(rows[1], [
            str(self.trekker_id),
            "Pine Ridge",
            "North Valley",
            "Completed",
            (date.today() + timedelta(days=10)).isoformat(),
            (date.today() + timedelta(days=11)).isoformat(),
        ])


if __name__ == "__main__":
    unittest.main()
