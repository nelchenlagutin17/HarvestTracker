from flask import Flask, request, jsonify, redirect
import os
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)


# Connect to Supabase PostgreSQL
def get_db_connection():
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    return psycopg.connect(
        database_url,
        row_factory=dict_row,
        prepare_threshold=None
    )


# Display dashboard
@app.route("/")
def dashboard():
    return redirect("/index.html")


# Receive ESP32 harvest data
@app.route("/api/data", methods=["POST"])
def receive_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "status": "error",
            "message": "Invalid JSON data"
        }), 400

    required_fields = [
        "device_id",
        "harvest_events",
        "current_weight_calibrated_units",
        "productivity_calibrated_units_per_hour",
        "rfid_uid",
        "uptime_seconds"
    ]

    missing = [
        field for field in required_fields
        if field not in data
    ]

    if missing:
        return jsonify({
            "status": "error",
            "message": "Missing required fields",
            "fields": missing
        }), 400

    try:
        with get_db_connection() as conn:
            conn.execute("""
                INSERT INTO public.harvests (
                    device_id,
                    harvest_events,
                    weight,
                    productivity,
                    rfid_uid,
                    uptime_seconds
                )
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                str(data["device_id"]),
                int(data["harvest_events"]),
                float(data["current_weight_calibrated_units"]),
                float(data["productivity_calibrated_units_per_hour"]),
                str(data["rfid_uid"]),
                int(data["uptime_seconds"])
            ))

        return jsonify({
            "status": "success",
            "message": "Harvest data received successfully"
        }), 201

    except (ValueError, TypeError):
        return jsonify({
            "status": "error",
            "message": "Invalid field values"
        }), 400

    except Exception:
        app.logger.exception("Failed to save harvest data")
        return jsonify({
            "status": "error",
            "message": "Database operation failed"
        }), 500


# Get latest harvest reading
@app.route("/api/latest", methods=["GET"])
def latest_data():

    try:
        with get_db_connection() as conn:
            row = conn.execute("""
                SELECT
                    id,
                    device_id,
                    harvest_events,
                    weight AS current_weight_calibrated_units,
                    productivity AS productivity_calibrated_units_per_hour,
                    rfid_uid,
                    uptime_seconds,
                    recorded_at AS timestamp
                FROM public.harvests
                ORDER BY id DESC
                LIMIT 1
            """).fetchone()

        return jsonify(row or {})

    except Exception:
        app.logger.exception("Failed to retrieve latest harvest data")
        return jsonify({
            "status": "error",
            "message": "Could not retrieve latest harvest data"
        }), 500


# Get harvest history
@app.route("/api/history", methods=["GET"])
def history():

    try:
        with get_db_connection() as conn:
            rows = conn.execute("""
                SELECT
                    id,
                    device_id,
                    harvest_events,
                    weight AS current_weight_calibrated_units,
                    productivity AS productivity_calibrated_units_per_hour,
                    rfid_uid,
                    uptime_seconds,
                    recorded_at AS timestamp
                FROM public.harvests
                ORDER BY id DESC
                LIMIT 50
            """).fetchall()

        return jsonify(rows)

    except Exception:
        app.logger.exception("Failed to retrieve harvest history")
        return jsonify({
            "status": "error",
            "message": "Could not retrieve harvest history"
        }), 500


# Test Supabase database connection
@app.route("/api/test-db", methods=["GET"])
def test_db():

    try:
        with get_db_connection() as conn:
            result = conn.execute(
                "SELECT NOW() AS database_time"
            ).fetchone()

        return jsonify({
            "status": "success",
            "message": "Supabase connected successfully",
            "database_time": result["database_time"].isoformat()
        })

    except Exception:
        app.logger.exception("Database connection test failed")
        return jsonify({
            "status": "error",
            "message": "Database connection failed"
        }), 500


# Start application locally
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
