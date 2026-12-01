import sqlite3
import os
from werkzeug.security import generate_password_hash

def seed_db():
    db_path = os.path.join('instance', 'placement_portal.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    #ADMIN
    admin_pw = generate_password_hash('admin123')
    cursor.execute("INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)",
                   ('admin', admin_pw, 'admin', 'active'))
    
    #COMPANIES
    google_pw = generate_password_hash('google123')
    cursor.execute("INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)",
                   ('google', google_pw, 'company', 'active'))
    google_id = cursor.lastrowid
    cursor.execute("INSERT INTO companies (id, company_name, email, phone, website, location, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (google_id, 'Google', 'hr@google.com', '1234567890', 'https://google.com', 'Bangalore', 'Search engine giant'))
    
    amazon_pw = generate_password_hash('amazon123')
    cursor.execute("INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)",
                   ('amazon', amazon_pw, 'company', 'active'))
    amazon_id = cursor.lastrowid
    cursor.execute("INSERT INTO companies (id, company_name, email, phone, website, location, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (amazon_id, 'Amazon', 'hr@amazon.com', '0987654321', 'https://amazon.com', 'Hyderabad', 'E-commerce leader'))
    
    #STUDENTS
    john_pw = generate_password_hash('john123')
    cursor.execute("INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)",
                   ('john', john_pw, 'student', 'active'))
    john_id = cursor.lastrowid
    cursor.execute("INSERT INTO students (id, full_name, email, phone, roll_no, branch, cgpa, skills) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (john_id, 'John Doe', 'john.doe@university.edu', '1122334455', 'CS001', 'CSE', 9.5, 'Python, SQL, Flask'))
    
    jane_pw = generate_password_hash('jane123')
    cursor.execute("INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)",
                   ('jane', jane_pw, 'student', 'active'))
    jane_id = cursor.lastrowid
    cursor.execute("INSERT INTO students (id, full_name, email, phone, roll_no, branch, cgpa, skills) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (jane_id, 'Jane Smith', 'jane.smith@university.edu', '5544332211', 'IT001', 'IT', 9.2, 'Java, Spring Boot, React'))
    
    #DRIVES
    cursor.execute('''
        INSERT INTO drives (company_id, job_role, experience_required, salary_range, location, deadline, description, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (google_id, 'Software Engineer', '0-2 years', '15-25 LPA', 'Bangalore', '2026-12-31', 'Develop great software at Google.', 'approved'))
    
    cursor.execute('''
        INSERT INTO drives (company_id, job_role, experience_required, salary_range, location, deadline, description, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (amazon_id, 'Systems Architect', '3-5 years', '30-45 LPA', 'Hyderabad', '2026-11-30', 'Scale our systems worldwide.', 'approved'))
    
    #APPLICATIONS
    cursor.execute("INSERT INTO applications (student_id, drive_id, status) VALUES (?, ?, ?)", (john_id, 1, 'applied'))
    cursor.execute("INSERT INTO applications (student_id, drive_id, status) VALUES (?, ?, ?)", (jane_id, 2, 'shortlisted'))
    
    conn.commit()
    conn.close()
    print("Database seeded successfully!")

if __name__ == '__main__':
    seed_db()
