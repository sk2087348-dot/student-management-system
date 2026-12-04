"""Shared input validation helpers for the Flask API and CLI."""

import re

VALID_GENDERS = {
    "male": "Male",
    "female": "Female",
    "other": "Other",
}

# Allow letters, spaces, periods, apostrophes, and hyphens (e.g., "Dr. Al-Hamd O'Connor")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}$")
CITY_PATTERN = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}$")
DEPARTMENT_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9 &.'/-]{1,99}$")


def normalize_spaces(text):
    """Collapse repeated whitespace and strip leading/trailing spaces."""
    return " ".join(text.strip().split())


def validate_student_id(value):
    """Validate that a student ID is a positive integer."""
    if value is None or isinstance(value, bool):
        return None, "Student ID must be a positive integer."

    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None, "Student ID is required."

    try:
        student_id = int(value)
    except (TypeError, ValueError):
        return None, "Student ID must be a valid integer."

    if student_id <= 0 or student_id > 2_147_483_647:
        return None, "Student ID must be greater than 0."

    return student_id, None


def validate_name(value):
    """Validate and normalize a student name."""
    if not isinstance(value, str):
        return None, "Name must be a text string."

    cleaned = normalize_spaces(value)
    if not cleaned:
        return None, "Student name is required."

    if not NAME_PATTERN.match(cleaned):
        return None, (
            "Name must be 2 to 100 characters and start with a letter "
            "(letters, spaces, hyphens, apostrophes, and periods allowed)."
        )

    return cleaned.title(), None


def validate_age(value):
    """Validate that age is an integer between 5 and 100."""
    if value is None or isinstance(value, bool):
        return None, "Age is required."

    if isinstance(value, float) and not value.is_integer():
        return None, "Age must be a whole number."

    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None, "Age is required."

    try:
        age = int(value)
    except (TypeError, ValueError):
        return None, "Age must be a valid number."

    if age < 5 or age > 100:
        return None, "Age must be between 5 and 100."

    return age, None


def validate_gender(value):
    """Validate and normalize gender."""
    if not isinstance(value, str):
        return None, "Gender is required."

    cleaned = normalize_spaces(value).lower()
    if not cleaned:
        return None, "Gender is required."

    normalized = VALID_GENDERS.get(cleaned)
    if not normalized:
        return None, "Gender must be Male, Female, or Other."

    return normalized, None


def validate_city(value):
    """Validate and normalize a city name."""
    if not isinstance(value, str):
        return None, "City must be a text string."

    cleaned = normalize_spaces(value)
    if not cleaned:
        return None, "City is required."

    if not CITY_PATTERN.match(cleaned):
        return None, (
            "City must be 2 to 100 characters and start with a letter."
        )

    return cleaned.title(), None


def validate_department(value):
    """Validate and normalize a department name."""
    if not isinstance(value, str):
        return None, "Department must be a text string."

    cleaned = normalize_spaces(value)
    if not cleaned:
        return None, "Department is required."

    if not DEPARTMENT_PATTERN.match(cleaned):
        return None, (
            "Department must be 2 to 100 characters and start with a letter."
        )

    return cleaned.title(), None


def validate_student_payload(data, allow_student_id=False):
    """Validate all fields in a student JSON payload."""
    if not isinstance(data, dict):
        return None, "Request body must be a JSON object."

    cleaned = {}

    if allow_student_id and data.get("student_id") not in (None, ""):
        student_id, error = validate_student_id(data.get("student_id"))
        if error:
            return None, error
        cleaned["student_id"] = student_id

    name, error = validate_name(data.get("name"))
    if error:
        return None, error
    cleaned["name"] = name

    age, error = validate_age(data.get("age"))
    if error:
        return None, error
    cleaned["age"] = age

    gender, error = validate_gender(data.get("gender"))
    if error:
        return None, error
    cleaned["gender"] = gender

    city, error = validate_city(data.get("city"))
    if error:
        return None, error
    cleaned["city"] = city

    department, error = validate_department(data.get("department"))
    if error:
        return None, error
    cleaned["department"] = department

    return cleaned, None


def escape_like_pattern(text):
    """Escape SQL LIKE wildcard characters (%, _, \\)."""
    return (
        text.replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )
