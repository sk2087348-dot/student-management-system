"""Unit tests for input validation helpers."""

from validators import (
    escape_like_pattern,
    validate_age,
    validate_city,
    validate_department,
    validate_gender,
    validate_name,
    validate_student_id,
    validate_student_payload,
)


def test_validate_student_id():
    assert validate_student_id(1) == (1, None)
    assert validate_student_id("42") == (42, None)
    assert validate_student_id(0)[1] is not None
    assert validate_student_id(-5)[1] is not None
    assert validate_student_id(True)[1] is not None
    assert validate_student_id("abc")[1] is not None


def test_validate_name_and_normalization():
    assert validate_name("  test   student  ") == ("Test Student", None)
    assert validate_name("Dr. Al-Hamd O'Connor") == ("Dr. Al-Hamd O'Connor", None)
    assert validate_name("")[1] is not None
    assert validate_name("<script>alert(1)</script>")[1] is not None
    assert validate_name("12345")[1] is not None


def test_validate_age_edge_cases():
    assert validate_age(5) == (5, None)
    assert validate_age(100) == (100, None)
    assert validate_age("21") == (21, None)
    assert validate_age(20.0) == (20, None)
    assert validate_age(20.5)[1] is not None
    assert validate_age(True)[1] is not None
    assert validate_age(0)[1] is not None
    assert validate_age(4)[1] is not None
    assert validate_age(101)[1] is not None


def test_validate_gender_city_department():
    assert validate_gender("male") == ("Male", None)
    assert validate_gender("FEMALE") == ("Female", None)
    assert validate_gender("other") == ("Other", None)
    assert validate_gender("unknown")[1] is not None

    assert validate_city("  new  lahore ") == ("New Lahore", None)
    assert validate_department("ai & data science") == ("Ai & Data Science", None)


def test_validate_student_payload():
    cleaned, err = validate_student_payload(
        {
            "student_id": 10,
            "name": "Test Student Alpha",
            "age": 20,
            "gender": "Male",
            "city": "Lahore",
            "department": "Artificial Intelligence",
        },
        allow_student_id=True,
    )
    assert err is None
    assert cleaned["student_id"] == 10
    assert cleaned["name"] == "Test Student Alpha"

    _, bad_err = validate_student_payload(["not", "a", "dict"])
    assert bad_err == "Request body must be a JSON object."


def test_escape_like_pattern():
    assert escape_like_pattern("100%_test\\") == "100\\%\\_test\\\\"
