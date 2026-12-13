from .app import create_app, db
from .app.models import Employee

app = create_app()
with app.app_context():
    db.create_all()
    accounts = [
        ("System Administrator", "admin@example.com", "Admin@123", "Admin"),
        ("Demo Employee", "employee@example.com", "Employee@123", "Employee"),
        ("Alex Employee", "alex@example.com", "Employee@123", "Employee"),
        ("Priya Sharma", "priya.sharma@example.com", "Employee@123", "Employee"),
        ("Jordan Lee", "jordan.lee@example.com", "Employee@123", "Employee"),
        ("Morgan Chen", "morgan.chen@example.com", "Employee@123", "Employee"),
        ("Sofia Patel", "sofia.patel@example.com", "Employee@123", "Employee"),
    ]
    for name, email, password, role in accounts:
        if not Employee.query.filter_by(email=email).first():
            employee = Employee(full_name=name, email=email, role=role, is_active=True)
            employee.set_password(password)
            db.session.add(employee)
    db.session.commit()
    print("Database initialized. Demo accounts are documented in README.md.")