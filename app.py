
from flask import Flask, render_template, request, redirect
import sqlite3
import random
import string
from urllib.parse import urlparse

app = Flask(__name__)


# 1. Connect to database
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


# 2. Create database tables
def create_table():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            original_url TEXT NOT NULL,
            short_code TEXT UNIQUE NOT NULL,
            clicks INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS click_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code TEXT NOT NULL,
            clicked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


# 3. Reset analytics manually when needed
def reset_analytics():
    conn = get_db()

    conn.execute("UPDATE urls SET clicks = 0")
    conn.execute("DELETE FROM click_history")

    conn.commit()
    conn.close()

    print("Analytics reset successfully!")


# 4. Generate unique short code
def generate_code():
    return ''.join(
        random.choices(
            string.ascii_letters + string.digits,
            k=6
        )
    )


# 5. Home page and URL shortening
@app.route("/", methods=["GET", "POST"])
def home():

    short_url = None
    error = None

    if request.method == "POST":

        original_url = request.form.get("url", "").strip()
        parsed = urlparse(original_url)

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            error = "Please enter a valid URL."

        else:
            conn = get_db()
            code = generate_code()

            while conn.execute(
                "SELECT id FROM urls WHERE short_code = ?",
                (code,)
            ).fetchone():
                code = generate_code()

            conn.execute(
                """
                INSERT INTO urls (original_url, short_code)
                VALUES (?, ?)
                """,
                (original_url, code)
            )

            conn.commit()
            conn.close()

            short_url = request.host_url + code

    conn = get_db()

    # Get all shortened URLs
    links = conn.execute(
        "SELECT * FROM urls ORDER BY id DESC"
    ).fetchall()

    # Calculate total links
    total_links = conn.execute(
        "SELECT COUNT(*) FROM urls"
    ).fetchone()[0]

    # Calculate total clicks
    total_clicks = conn.execute(
        "SELECT COALESCE(SUM(clicks), 0) FROM urls"
    ).fetchone()[0]

    # Get top 5 popular links
    popular_links = conn.execute(
        """
        SELECT * FROM urls
        ORDER BY clicks DESC
        LIMIT 5
        """
    ).fetchall()

    # Get daily click analytics
    daily_clicks = conn.execute(
        """
        SELECT
            DATE(clicked_at) AS click_date,
            COUNT(*) AS total
        FROM click_history
        GROUP BY DATE(clicked_at)
        ORDER BY click_date
        """
    ).fetchall()

    conn.close()

    return render_template(
        "index.html",
        short_url=short_url,
        error=error,
        links=links,
        total_links=total_links,
        total_clicks=total_clicks,
        popular_links=popular_links,
        daily_clicks=daily_clicks
    )


# 6. Redirect and record clicks
@app.route("/<code>")
def redirect_url(code):

    conn = get_db()

    link = conn.execute(
        """
        SELECT * FROM urls
        WHERE short_code = ?
        """,
        (code,)
    ).fetchone()

    if link:

        # Increase click count
        conn.execute(
            """
            UPDATE urls
            SET clicks = clicks + 1
            WHERE short_code = ?
            """,
            (code,)
        )

        # Store click date and time
        conn.execute(
            """
            INSERT INTO click_history (short_code, clicked_at)
            VALUES (?, datetime('now', 'localtime'))
            """,
            (code,)
        )

        conn.commit()

        original_url = link["original_url"]
        conn.close()

        return redirect(original_url)

    conn.close()

    return "Short URL not found", 404


# 7. Individual link analytics
@app.route("/analytics/<code>")
def link_analytics(code):

    conn = get_db()

    # Get individual link details
    link = conn.execute(
        """
        SELECT * FROM urls
        WHERE short_code = ?
        """,
        (code,)
    ).fetchone()

    if not link:
        conn.close()
        return "Short URL not found", 404

    # Get click history for this particular link
    history = conn.execute(
        """
        SELECT clicked_at
        FROM click_history
        WHERE short_code = ?
        ORDER BY id DESC
        """,
        (code,)
    ).fetchall()

    conn.close()

    return render_template(
        "analytics.html",
        link=link,
        history=history
    )


# 8. Initialize database tables
# This runs locally and on Render when Gunicorn imports the app.
create_table()


# 9. Start application locally
if __name__ == "__main__":

    # Keep analytics reset disabled.
    # reset_analytics()

    app.run(debug=True)