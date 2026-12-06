from datetime import datetime

from werkzeug.security import generate_password_hash, check_password_hash

from extensions import db


class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(200))

    service = db.Column(db.String(100))
    status = db.Column(db.String(30), default="Active")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(200))

    service = db.Column(db.String(100), nullable=False)
    preferred_date = db.Column(db.Date)
    notes = db.Column(db.Text)

    status = db.Column(db.String(30), default="New")
    created_at = db.Column(db.DateTime, default=datetime.now)
