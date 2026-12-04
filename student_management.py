"""Command-line interface for the Student Management System."""

import mysql.connector

from db import get_connection
from validators import (
    escape_like_pattern,
    validate_age,
    validate_city,
    validate_department,
    validate_gender,
    validate_name,
    validate_student_id,
)

STUDENT_COLUMNS = (
    "student_id, name, age AS age, gender AS gender, city AS city, department"
)


def print_students_table(students):
    """Display a list of student tuples in a formatted CLI table."""
    if not students:
        print("No students found!")
        return

    print(
        "\nID   Name                 Age   Gender   "
        "City                 Department"
    )
    print("-" * 78)
    for student in students:
        print(
            f"{student[0]:<4} "
            f"{str(student[1]):<20} "
            f"{student[2]:<5} "
            f"{str(student[3]):<8} "
            f"{str(student[4]):<20} "
            f"{student[5]}"
        )


def prompt_validated(prompt_text, validator_fn):
    """Repeatedly prompt the user until validator_fn returns no error."""
    while True:
        raw_value = input(prompt_text)
        cleaned, error = validator_fn(raw_value)
        if not error:
            return cleaned
        print(error)


def student_exists(student_id):
    """Return True if a student with student_id exists in MySQL."""
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT student_id FROM students WHERE student_id = %s",
            (student_id,),
        )
        return cursor.fetchone() is not None
    except mysql.connector.Error as error:
        print("Database error:", error)
        return False
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def add_student():
    """Prompt for student details and insert a new record."""
    name = prompt_validated("Enter the name: ", validate_name)
    age = prompt_validated("Enter the age: ", validate_age)
    gender = prompt_validated("Enter the gender (Male/Female/Other): ", validate_gender)
    city = prompt_validated("Enter the city: ", validate_city)
    department = prompt_validated("Enter the department: ", validate_department)

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO students (name, age, gender, city, department)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, age, gender, city, department),
        )
        connection.commit()
        print(f"Student added successfully! (ID: {cursor.lastrowid})")
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def view_students():
    """Fetch and print all students ordered by ID."""
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(f"SELECT {STUDENT_COLUMNS} FROM students ORDER BY student_id ASC")
        print_students_table(cursor.fetchall())
    except mysql.connector.Error as error:
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def search_student(name):
    """Search students by partial name."""
    escaped = escape_like_pattern(name.strip())
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            f"""
            SELECT {STUDENT_COLUMNS}
            FROM students
            WHERE name LIKE %s ESCAPE '\\\\'
            ORDER BY student_id ASC
            """,
            (f"%{escaped}%",),
        )
        print_students_table(cursor.fetchall())
    except mysql.connector.Error as error:
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def search_student_by_id(student_id):
    """Search for a single student by ID."""
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            f"SELECT {STUDENT_COLUMNS} FROM students WHERE student_id = %s",
            (student_id,),
        )
        student = cursor.fetchone()
        if student:
            print_students_table([student])
        else:
            print("Student ID not found!")
    except mysql.connector.Error as error:
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def update_field(student_id, column_name, new_value, label):
    """Update a single validated field on a student record."""
    allowed_columns = {"name", "age", "gender", "city", "department"}
    if column_name not in allowed_columns:
        raise ValueError("Invalid column name.")

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            f"UPDATE students SET {column_name} = %s WHERE student_id = %s",
            (new_value, student_id),
        )
        connection.commit()
        print(f"Student {label} updated successfully!")
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def delete_student(student_id):
    """Delete a student record after user confirmation."""
    if not student_exists(student_id):
        print("Student ID not found!")
        return

    while True:
        confirm = input(
            "Are you sure you want to delete this student? (y/n): "
        ).strip().lower()
        if confirm == "y":
            break
        if confirm == "n":
            print("Delete cancelled!")
            return
        print("Please enter y or n!")

    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "DELETE FROM students WHERE student_id = %s",
            (student_id,),
        )
        connection.commit()
        if cursor.rowcount > 0:
            print("Student deleted successfully!")
        else:
            print("Student was not deleted!")
    except mysql.connector.Error as error:
        if connection:
            connection.rollback()
        print("Database error:", error)
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


def search_menu():
    """Interactive menu for searching students."""
    while True:
        print("\n1. Search by Name")
        print("2. Search by ID")
        print("3. Back to Main Menu")
        choice = input("Enter your choice: ").strip()

        if choice == "1":
            name = prompt_validated("Enter name: ", validate_name)
            search_student(name)
        elif choice == "2":
            student_id = prompt_validated("Enter student ID: ", validate_student_id)
            search_student_by_id(student_id)
        elif choice == "3":
            break
        else:
            print("Invalid choice!")


def update_menu():
    """Interactive menu for updating student fields."""
    student_id = prompt_validated("Enter student ID: ", validate_student_id)
    if not student_exists(student_id):
        print("Student ID not found!")
        return

    field_actions = {
        "1": ("name", "Enter new name: ", validate_name, "name"),
        "2": ("age", "Enter new age: ", validate_age, "age"),
        "3": ("gender", "Enter new gender (Male/Female/Other): ", validate_gender, "gender"),
        "4": ("city", "Enter new city: ", validate_city, "city"),
        "5": ("department", "Enter new department: ", validate_department, "department"),
    }

    while True:
        print("\n1. Update Name")
        print("2. Update Age")
        print("3. Update Gender")
        print("4. Update City")
        print("5. Update Department")
        print("6. Back to Main Menu")
        choice = input("Enter your choice: ").strip()

        if choice == "6":
            break
        if choice in field_actions:
            col, prompt_text, validator_fn, label = field_actions[choice]
            new_val = prompt_validated(prompt_text, validator_fn)
            update_field(student_id, col, new_val, label)
        else:
            print("Invalid choice!")


def main_menu():
    """Run the interactive CLI menu loop."""
    try:
        conn = get_connection()
        conn.close()
        print("Database connected successfully!")
    except (mysql.connector.Error, RuntimeError) as error:
        print("Database connection failed:", error)
        return

    while True:
        print("\n" + "=" * 45)
        print("       STUDENT MANAGEMENT SYSTEM")
        print("=" * 45)
        print("\n1. Add Student")
        print("2. View Students")
        print("3. Search Student")
        print("4. Update Student")
        print("5. Delete Student")
        print("6. Exit")

        choice = input("Enter your choice: ").strip()
        if choice == "1":
            add_student()
        elif choice == "2":
            view_students()
        elif choice == "3":
            search_menu()
        elif choice == "4":
            update_menu()
        elif choice == "5":
            student_id = prompt_validated("Enter student ID: ", validate_student_id)
            delete_student(student_id)
        elif choice == "6":
            print("THANK YOU! Program exited.")
            break
        else:
            print("Invalid choice! Please enter 1 to 6.")


if __name__ == "__main__":
    main_menu()
