from flask import Flask, request, jsonify, redirect

app = Flask(__name__)

# Display the dashboard
@app.route("/")
def dashboard():
    return redirect("/index.html")
DB_NAME = "harvest.db"


# Initialize the database
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS harvests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT,
                harvest_events INTEGER,
                weight REAL,
                productivity REAL,
                rfid_uid TEXT,
                uptime_seconds INTEGER,
                recorded_at TEXT
            )
        """)


# Display the dashboard
@app.route("/")
def dashboard():
    return send_from_directory(".", "index.html")


# Receive JSON data from ESP32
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
        with sqlite3.connect(DB_NAME) as conn:
            conn.execute("""
                INSERT INTO harvests (
                    device_id,
                    harvest_events,
                    weight,
                    productivity,
                    rfid_uid,
                    uptime_seconds,
                    recorded_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                str(data["device_id"]),
                int(data["harvest_events"]),
                float(data["current_weight_calibrated_units"]),
                float(data["productivity_calibrated_units_per_hour"]),
                str(data["rfid_uid"]),
                int(data["uptime_seconds"]),
                datetime.now(timezone.utc).isoformat()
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


# Get the latest harvest reading
@app.route("/api/latest", methods=["GET"])
def latest_data():

    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row

        row = conn.execute("""
            SELECT * FROM harvests
            ORDER BY id DESC
            LIMIT 1
        """).fetchone()

    if row:
        return jsonify(dict(row))

    return jsonify({})


# Get harvest history
@app.route("/api/history", methods=["GET"])
def history():

    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row

        rows = conn.execute("""
            SELECT * FROM harvests
            ORDER BY id DESC
            LIMIT 50
        """).fetchall()

    return jsonify([dict(row) for row in rows])


# Start the application
init_db()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )
