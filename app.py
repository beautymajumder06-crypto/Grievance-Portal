from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

app = Flask(__name__)
app.secret_key = "replace_this_with_a_random_secret"

# MySQL connection settings
db_config = {
    "host": "localhost",
    "user": "root",
    "password": "",  
    "database": "grievance_db"
}

# Helper function to connect to MySQL
def get_db_connection():
    return mysql.connector.connect(**db_config)

# ------------------- ROUTES -------------------

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/aboutus')
def aboutus():
    return render_template('aboutus.html')

@app.route('/contactus')
def contactus():
    return render_template('contactus.html')

# ------------------- REGISTER -------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        role = request.form.get('role', 'user').strip()

        # Basic validation
        if not name or not email or not password:
            flash("Please fill out all required fields.", "danger")
            return redirect(url_for('register'))
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return redirect(url_for('register'))

        hashed = generate_password_hash(password)

        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT user_id FROM users WHERE email = %s", (email,))
            if cur.fetchone():
                flash("Email already registered. Please login or use a different email.", "danger")
                return redirect(url_for('register'))

            cur.execute(
                "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)",
                (name, email, hashed, role)
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('login'))

        except mysql.connector.Error as e:
            print("MySQL Error:", e)
            flash("Error: Could not register. Try again later.", "danger")
        finally:
            cur.close()
            conn.close()

    return render_template('register.html')

# ------------------- LOGIN -------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return redirect(url_for('login'))

        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute("SELECT * FROM users WHERE email = %s", (email,))
            user = cur.fetchone()
        finally:
            cur.close()
            conn.close()

        if not user:
            flash("Invalid email or password.", "danger")
            return redirect(url_for('login'))

        stored_hash = user.get('password') if isinstance(user, dict) else None

        # Ensure stored hash is valid
        if not stored_hash or not isinstance(stored_hash, str) or stored_hash.strip() == "":
            flash("Invalid password data. Please reset your password or re-register.", "danger")
            return redirect(url_for('login'))

        try:
            if check_password_hash(stored_hash, password):
                session['user_id'] = user['user_id']
                session['name'] = user.get('name')
                session['role'] = user.get('role')
                flash("Login successful!", "success")
                if user.get('role') == 'admin':
                    return redirect(url_for('admin_dashboard'))
                else:
                    return redirect(url_for('dashboard'))
            else:
                flash("Invalid email or password.", "danger")
                return redirect(url_for('login'))
        except ValueError:
            flash("Stored password format is invalid. Please reset your password.", "danger")
            return redirect(url_for('login'))

    return render_template('login.html')

# ------------------- LOGOUT -------------------
@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for('index'))

# ------------------- USER DASHBOARD -------------------
@app.route('/dashboard')
def dashboard():
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT COUNT(*) AS total FROM complaints")
    total_complaints = cur.fetchone()['total']

    cur.execute("SELECT COUNT(*) AS resolved FROM complaints WHERE status = 'Resolved'")
    resolved = cur.fetchone()['resolved']

    cur.execute("SELECT COUNT(*) AS pending FROM complaints WHERE status = 'Pending'")
    pending = cur.fetchone()['pending']

    cur.execute("SELECT COUNT(*) AS in_progress FROM complaints WHERE status = 'In Progress'")
    in_progress = cur.fetchone()['in_progress']

    cur.execute("""
        SELECT complaint_id, user_id, category, title, status, created_at, updated_at
        FROM complaints
        ORDER BY created_at DESC
    """)
    complaints = cur.fetchall()

    cur.close()
    conn.close()

    return render_template(
        'dashboard.html',
        total_complaints=total_complaints,
        resolved=resolved,
        pending=pending,
        in_progress=in_progress,
        complaints=complaints
    )

# ------------------- SUBMIT COMPLAINT -------------------
@app.route('/complaint/new', methods=['GET', 'POST'])
def new_complaint():
    if 'user_id' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    if request.method == 'POST':
        user_id = session['user_id']
        category = request.form.get('category', '')
        title = request.form['title']
        description = request.form['description']

        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            INSERT INTO complaints (user_id, category, title, description)
            VALUES (%s, %s, %s, %s)
        """, (user_id, category, title, description))
        conn.commit()
        cur.close()
        conn.close()
        flash("Complaint submitted successfully!", "success")
        return redirect(url_for('my_complaints'))

    return render_template('complaint_form.html')

# ------------------- MY COMPLAINTS -------------------
@app.route('/my_complaints')
def my_complaints():
    if 'user_id' not in session or session.get('role') != 'user':
        return redirect(url_for('login'))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM complaints WHERE user_id = %s ORDER BY created_at DESC", (session['user_id'],))
    complaints = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('my_complaints.html', complaints=complaints)

# ------------------- ADMIN DASHBOARD -------------------
@app.route('/admin_dashboard')
def admin_dashboard():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM complaints ORDER BY created_at DESC")
    complaints = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('admin_dashboard.html', complaints=complaints)

# ------------------- VIEW SINGLE COMPLAINT -------------------
@app.route('/complaint/<int:c_id>', methods=['GET', 'POST'])
def view_complaint(c_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM complaints WHERE complaint_id = %s", (c_id,))
    complaint = cur.fetchone()

    if not complaint:
        flash("Complaint not found.", "danger")
        cur.close()
        conn.close()
        return redirect(url_for('dashboard'))

    if session.get('role') == 'user' and complaint['user_id'] != session['user_id']:
        flash("Not authorized to view this complaint.", "danger")
        cur.close()
        conn.close()
        return redirect(url_for('dashboard'))

    if request.method == 'POST' and session.get('role') == 'admin':
        admin_reply = request.form.get('admin_reply', '')
        status = request.form.get('status', 'Pending')
        cur.execute("""
            UPDATE complaints SET admin_reply = %s, status = %s WHERE complaint_id = %s
        """, (admin_reply, status, c_id))
        conn.commit()
        flash("Complaint updated successfully!", "success")
        return redirect(url_for('view_complaint', c_id=c_id))

    cur.close()
    conn.close()
    return render_template('view_complaint.html', complaint=complaint)

# ------------------- RUN APP -------------------
if __name__ == '__main__':
    app.run(debug=True, port=8000)
