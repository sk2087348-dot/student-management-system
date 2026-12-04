-- ==============================================
-- Student Management System - Database Setup SQL
-- ==============================================

CREATE DATABASE IF NOT EXISTS management_system
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE management_system;

CREATE TABLE IF NOT EXISTS students (
    student_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    age INT NOT NULL,
    gender VARCHAR(20) NOT NULL,
    city VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    PRIMARY KEY (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Optional synthetic sample records for initial testing (fictional names only).
-- Uncomment and run once if you want sample data in a fresh database:
--
-- INSERT INTO students (name, age, gender, city, department) VALUES
-- ('Sample Student One', 20, 'Male', 'Lahore', 'Artificial Intelligence'),
-- ('Sample Student Two', 21, 'Female', 'Islamabad', 'Computer Science'),
-- ('Sample Student Three', 19, 'Male', 'Karachi', 'Software Engineering');
