import os
from datetime import date
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session
from extensions import db, migrate

app = Flask(__name__)

# Configuration
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-to-a-long-random-string")

# Use DATABASE_URL (e.g. a Neon/Vercel Postgres database) when it is set.
# Locally, fall back to a SQLite file. On Vercel the project folder is
# read-only, so SQLite there has to live in /tmp (and is wiped regularly).
database_url = os.environ.get("DATABASE_URL")
if database_url:
    # Use the psycopg (version 3) driver for Postgres.
    for prefix in ("postgres://", "postgresql://"):
        if database_url.startswith(prefix):
            database_url = "postgresql+psycopg://" + database_url[len(prefix):]
            break
elif os.environ.get("VERCEL"):
    database_url = "sqlite:////tmp/landscaping.db"
else:
    database_url = "sqlite:///landscaping.db"
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize extensions
db.init_app(app)
migrate.init_app(app, db)

# Import models after db is initialized
from models import Booking, Client, User


def ensure_admin():
    """Create the admin account if it does not exist yet."""
    username = os.environ.get("ADMIN_USERNAME", "Admin")
    if User.query.filter_by(username=username).first():
        return False
    user = User(username=username)
    user.set_password(os.environ.get("ADMIN_PASSWORD", "Admin123"))
    db.session.add(user)
    db.session.commit()
    return True


# On Vercel there is no terminal to run migrations or create-admin,
# so create the tables and the admin account when the app starts.
if os.environ.get("VERCEL"):
    with app.app_context():
        db.create_all()
        ensure_admin()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped


# Public pages

@app.route('/', methods=['GET'])
def home():
    booked = request.args.get('booked') == '1'
    return render_template('index.html', booked=booked)


@app.route('/book', methods=['POST'])
def book():
    name = request.form.get('name', '').strip()
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    service = request.form.get('service', '')

    # A booking needs a name, a service, and a way to contact the customer.
    if not name or not service or not (phone or email):
        error = "Please enter your name, pick a service, and give a phone number or email."
        return render_template('index.html', booking_error=error, form=request.form), 400

    # The date box sends text like "2026-12-20"; turn it into a real date.
    preferred_date = None
    date_text = request.form.get('preferred_date', '')
    if date_text:
        try:
            preferred_date = date.fromisoformat(date_text)
        except ValueError:
            preferred_date = None

    booking = Booking(
        name=name,
        phone=phone,
        email=email,
        address=request.form.get('address', '').strip(),
        service=service,
        preferred_date=preferred_date,
        notes=request.form.get('notes', '').strip(),
    )
    db.session.add(booking)
    db.session.commit()
    return redirect(url_for('home', booked=1) + '#book')


@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session.clear()
            session['user_id'] = user.id
            return redirect(url_for('dashboard'))
        error = "Invalid username or password."
    return render_template('login.html', error=error)


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


# Admin pages (login required)

@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    clients = Client.query.all()
    active_clients = Client.query.filter_by(status="Active").count()
    bookings = Booking.query.order_by(Booking.created_at.desc()).all()
    new_bookings = Booking.query.filter_by(status="New").count()
    return render_template('dashboard.html', clients=clients, active_clients=active_clients,
                           bookings=bookings, new_bookings=new_bookings)


@app.route('/add-client', methods=['POST'])
@login_required
def add_client():
    client = Client(
        name=request.form['name'],
        phone=request.form.get('phone'),
        email=request.form.get('email'),
        address=request.form.get('address'),
        service=request.form.get('service'),
        status=request.form.get('status', 'Active'),
    )
    db.session.add(client)
    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/edit-client/<int:client_id>', methods=['GET', 'POST'])
@login_required
def edit_client(client_id):
    client = db.get_or_404(Client, client_id)

    if request.method == 'POST':
        client.name = request.form['name']
        client.phone = request.form.get('phone')
        client.email = request.form.get('email')
        client.address = request.form.get('address')
        client.service = request.form.get('service')
        client.status = request.form.get('status', 'Active')
        db.session.commit()
        return redirect(url_for('dashboard'))

    return render_template('edit_client.html', client=client)


@app.route('/delete-client/<int:client_id>', methods=['POST'])
@login_required
def delete_client(client_id):
    client = db.get_or_404(Client, client_id)
    db.session.delete(client)
    db.session.commit()
    return redirect(url_for('dashboard'))


@app.route('/update-booking/<int:booking_id>', methods=['POST'])
@login_required
def update_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    booking.status = request.form.get('status', booking.status)
    db.session.commit()
    return redirect(url_for('dashboard') + '#bookings-heading')


@app.route('/delete-booking/<int:booking_id>', methods=['POST'])
@login_required
def delete_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    db.session.delete(booking)
    db.session.commit()
    return redirect(url_for('dashboard') + '#bookings-heading')


# Command: flask create-admin
@app.cli.command("create-admin")
def create_admin():
    """Create the admin account (Admin / Admin123 unless ADMIN_* env vars are set)."""
    if ensure_admin():
        print("Admin account created.")
    else:
        print("Admin account already exists.")


if __name__ == "__main__":
    app.run(debug=True)