from flask import url_for

from app import db



class Employee(db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(50), default="")
    salary = db.Column(db.Numeric(12, 2), default=0)
    hired_date = db.Column(db.Date, nullable=True)
    note = db.Column(db.Text, default="")

    def __repr__(self):
        return f"<Employee {self.id} {self.name}>"
