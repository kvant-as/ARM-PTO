from app import db


class Department(db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text)
    employees = db.relationship("Employee", back_populates="department", passive_deletes=True)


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
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    department = db.relationship("Department", back_populates="employees")

    def __repr__(self):
        return f"<Employee {self.id} {self.name}>"


class TaskType(db.Model):
    __tablename__ = "task_types"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False)


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    done = db.Column(db.Boolean, nullable=False, server_default=db.false())
    created_at = db.Column(db.DateTime, nullable=False)
    type_id = db.Column(db.Integer, db.ForeignKey("task_types.id", ondelete="SET NULL"))
    task_type = db.relationship("TaskType")
