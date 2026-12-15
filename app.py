
from flask import Flask, request, jsonify
from flask_cors import CORS
from database import get_connection, create_tables
from werkzeug.security import generate_password_hash, check_password_hash
import re

app = Flask(__name__)
CORS(app)

create_tables()


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Welcome to TravelGo Backend!",
        "status": "Running successfully"
    })


# ---------------- SIGNUP ----------------

@app.route("/api/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"message": "All fields are required"}), 400

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify({"message": "Please enter a valid email"}), 400

    if len(password) < 8:
        return jsonify({
            "message": "Password must be at least 8 characters"
        }), 400

    hashed_password = generate_password_hash(password)
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO users (name, email, password)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (name, email, hashed_password)
            )

        connection.commit()

        return jsonify({
            "message": "Account created successfully!",
            "name": name
        }), 201

    except Exception as error:
        connection.rollback()

        if getattr(error, "pgcode", None) == "23505":
            return jsonify({
                "message": "Email already registered"
            }), 409

        app.logger.exception("Signup failed")
        return jsonify({"message": "Signup failed"}), 500

    finally:
        connection.close()


# ---------------- LOGIN ----------------

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({
            "message": "Email and password are required"
        }), 400

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM users WHERE email = %s",
                (email,)
            )
            user = cursor.fetchone()

        if user and check_password_hash(user["password"], password):
            return jsonify({
                "message": "Login successful!",
                "user": {
                    "id": user["id"],
                    "name": user["name"],
                    "email": user["email"]
                }
            }), 200

        return jsonify({
            "message": "Invalid email or password"
        }), 401

    finally:
        connection.close()


# ---------------- USER PROFILE ----------------

@app.route("/api/profile", methods=["GET"])
def profile():
    email = request.args.get("email", "").strip().lower()

    if not email:
        return jsonify({"message": "Email is required"}), 400

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, email FROM users WHERE email = %s",
                (email,)
            )
            user = cursor.fetchone()

        if not user:
            return jsonify({"message": "User not found"}), 404

        return jsonify({
            "user": {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"]
            }
        }), 200

    finally:
        connection.close()

@app.route("/api/bookings", methods=["POST"])
def create_booking():
    data = request.get_json(silent=True) or {}

    hotel_name = data.get("hotel_name", "").strip()
    location = data.get("location", "").strip()
    guest_name = data.get("guest_name", "").strip()
    guest_email = data.get("guest_email", "").strip().lower()
    check_in = data.get("check_in", "")
    check_out = data.get("check_out", "")
    guests = data.get("guests")

    if not all([hotel_name, location, guest_name, guest_email,
                check_in, check_out, guests]):
        return jsonify({"message": "Please fill all fields"}), 400

    try:
        from datetime import date

        check_in_date = date.fromisoformat(check_in)
        check_out_date = date.fromisoformat(check_out)
        guests = int(guests)

        if check_in_date >= check_out_date or guests < 1:
            return jsonify({"message": "Invalid booking dates or guests"}), 400

    except (ValueError, TypeError):
        return jsonify({"message": "Please enter valid booking details"}), 400

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                INSERT INTO bookings
                (hotel_name, location, guest_name, guest_email,
                 check_in, check_out, guests)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                hotel_name, location, guest_name, guest_email,
                check_in_date, check_out_date, guests
            ))

            booking = cursor.fetchone()

        connection.commit()

        return jsonify({
            "message": "Booking request submitted successfully!",
            "booking_id": booking["id"],
            "status": "Pending"
        }), 201

    except Exception:
        connection.rollback()
        app.logger.exception("Booking creation failed")
        return jsonify({"message": "Booking request failed"}), 500

    finally:
        connection.close()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
