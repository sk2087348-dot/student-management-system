-- Student Management System Database Schema
-- Primary setup script: see database_setup.sql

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
