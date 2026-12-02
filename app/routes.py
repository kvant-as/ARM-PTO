import os
from app import parse_form, db 
from app.models import Employee
from flask import (
    Flask, render_template, request, redirect, url_for, flash, Blueprint
)
from flask_sqlalchemy import SQLAlchemy

main_bp = Blueprint(
    "main",
    __name__
    
)

@main_bp.route("/")
def index():
    search = request.args.get("q", "").strip()
    query = Employee.query
    if search:
        like = f"%{search}%"
        query = query.filter(
            db.or_(
                Employee.name.ilike(like),
                Employee.position.ilike(like),
                Employee.email.ilike(like),
            )
        )
    employees = query.order_by(Employee.name.asc()).all()
    return render_template("index.html", employees=employees, search=search)


@main_bp.route("/employee/<int:emp_id>")
def view_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    return render_template("view.html", employee=employee)


@main_bp.route("/add", methods=["GET", "POST"])
def add_employee():
    if request.method == "POST":
        data, errors = parse_form(request.form)
        if not errors and Employee.query.filter_by(email=data["email"]).first():
            errors.append("Сотрудник с таким e-mail уже существует.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("form.html", employee=None, form=data)

        emp = Employee(
            name=data["name"],
            position=data["position"],
            email=data["email"],
            phone=data["phone"],
            salary=data["salary"],
            hired_date=data["hired_date"] or None,
            note=data["note"],
        )
        db.session.add(emp)
        db.session.commit()
        flash(f"Сотрудник «{emp.name}» добавлен.", "success")
        return redirect(url_for("main.view_employee", emp_id=emp.id))
    return render_template("form.html", employee=None, form=None)


@main_bp.route("/edit/<int:emp_id>", methods=["GET", "POST"])
def edit_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    if request.method == "POST":
        data, errors = parse_form(request.form)
        dup = Employee.query.filter(
            Employee.email == data["email"], Employee.id != emp_id
        ).first()
        if dup:
            errors.append("Сотрудник с таким e-mail уже существует.")
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("form.html", employee=employee, form=data)

        employee.name = data["name"]
        employee.position = data["position"]
        employee.email = data["email"]
        employee.phone = data["phone"]
        employee.salary = data["salary"]
        employee.hired_date = data["hired_date"] or None
        employee.note = data["note"]
        db.session.commit()
        flash("Изменения сохранены.", "success")
        return redirect(url_for("main.view_employee", emp_id=employee.id))
    return render_template("form.html", employee=employee, form=None)


@main_bp.route("/delete/<int:emp_id>", methods=["POST"])
def delete_employee(emp_id):
    employee = Employee.query.get_or_404(emp_id)
    name = employee.name
    db.session.delete(employee)
    db.session.commit()
    flash(f"Запись «{name}» удалена.", "warning")
    return redirect(url_for("main.index"))

