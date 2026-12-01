from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from config import Config
from db_utils import query_db, insert_db, get_db_connection

app = Flask(__name__)
app.config.from_object(Config)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])


def login_required(required_role=None):
    """
    Manages route protection by verifying user sessions and roles.
    This version avoids the @wraps decorator for maximum compatibility.
    """
    def secure_view_wrapper(original_func):
        def validation_logic(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('student_login'))
            
            if required_role and session.get('role') != required_role:
                flash(message=f"Restricted Area: {required_role} access only.", category="danger")
                return redirect(url_for('dashboard'))
                
            return original_func(*args, **kwargs)
        
        validation_logic.__name__ = original_func.__name__
        validation_logic.__doc__ = original_func.__doc__
        return validation_logic
        
    return secure_view_wrapper

@app.context_processor
def global_user_context():
    """Injects common session variables into all templates automatically."""
    return dict(
        current_user=session.get('username'), 
        user_role=session.get('role')
    )

@app.errorhandler(404)
def handle_404_error(err):
    """Render custom 404 page for missing routes."""
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def handle_500_error(err):
    """Render custom 500 page for internal server issues."""
    return render_template('errors/500.html'), 500

@app.errorhandler(413)
def handle_large_file_error(err):
    """Manage cases where user tries to upload excessively large files."""
    flash(message="The uploaded file exceeds the 16MB limit.", category="danger")
    return redirect(request.referrer or url_for('dashboard')), 413

@app.route('/files/download/<path:doc_name>')
@login_required()
def fetch_user_document(doc_name):
    """Securely serve uploaded files from the restricted upload directory."""
    return send_from_directory(directory=app.config['UPLOAD_FOLDER'], path=doc_name)


@app.route('/')
def home_landing():
    """Main landing page of the portal. Redirects active users to their respective dashboards."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

def perform_user_login(user_type):
    """Helper logic to process login requests for different user roles."""
    if request.method == 'POST':
        u_name = request.form.get('u_name')
        u_pass = request.form.get('u_pass')
        
        account = query_db('SELECT * FROM users WHERE username = ?', (u_name,), one=True)
        
        if account and check_password_hash(account['password_hash'], u_pass):
            if account['role'] != user_type:
                flash(message=f"Invalid login. This page is for {user_type}s only.", category="warning")
                return render_template(f'login_{user_type}.html')

            if account['status'] == 'blacklisted':
                flash(message="Account suspended. Please reach out to the system administrator.", category="danger")
                return redirect(url_for(f'{user_type}_login'))
            

            session.update({
                'user_id': account['id'],
                'username': account['username'],
                'role': account['role']
            })
            
            flash(message=f"Welcome back, {u_name}!", category="success")
            return redirect(url_for('dashboard'))
        else:
            flash(message="Login failed. Check your username or password.", category="danger")
            
    return render_template(f'login_{user_type}.html')

@app.route('/auth/student/login', methods=['GET', 'POST'])
def student_login():
    """Entry point for student authentication."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return perform_user_login('student')

@app.route('/auth/partner/login', methods=['GET', 'POST'])
def company_login():
    """Entry point for company/partner authentication."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return perform_user_login('company')

@app.route('/auth/admin/secure-login', methods=['GET', 'POST'])
def admin_login():
    """Restricted entry point for administrative access."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return perform_user_login('admin')

@app.route('/auth/logout')
def process_logout():
    """Clear all session data and sign out the user."""
    session.clear()
    flash(message="You have been signed out successfully.", category="info")
    return redirect(url_for('home_landing'))

@app.route('/portal/gateway')
@login_required()
def dashboard():
    """Main router that directs users to their specific functional dashboard."""
    mapping = {
        'admin': 'admin_dashboard',
        'company': 'company_dashboard',
        'student': 'student_dashboard'
    }
    target_view = mapping.get(session.get('role'), 'home_landing')
    return redirect(url_for(target_view))


@app.route('/register/student', methods=['GET', 'POST'])
def register_student():
    """Handles new student signups and profile creation."""
    if request.method == 'POST':
        u_name = request.form.get('username')
        u_pass = request.form.get('password')
        f_name = request.form.get('full_name')
        u_email = request.form.get('email')
        u_phone = request.form.get('phone')
        u_roll = request.form.get('roll_no')
        u_branch = request.form.get('branch')
        u_cgpa = request.form.get('cgpa')
        u_skills = request.form.get('skills')
        

        if query_db('SELECT id FROM users WHERE username = ?', (u_name,), one=True):
            flash(message="This username is already taken. Try another.", category="danger")
            return redirect(url_for('register_student'))
        
        hashed_pass = generate_password_hash(u_pass)
        new_uid = insert_db('INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
                        (u_name, hashed_pass, 'student'))
        
        insert_db('INSERT INTO students (id, full_name, email, phone, roll_no, branch, cgpa, skills) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                  (new_uid, f_name, u_email, u_phone, u_roll, u_branch, u_cgpa, u_skills))
        
        if request.form.get('admin_redirect'):
            flash(message="Student profile created by admin.", category="success")
            return redirect(url_for('admin_students'))
            
        flash(message="Account created! You can now sign in.", category="success")
        return redirect(url_for('student_login'))
    return render_template('register_student.html')

@app.route('/register/company', methods=['GET', 'POST'])
def register_company():
    """Handles new company partner registrations."""
    if request.method == 'POST':
        u_name = request.form.get('username')
        u_pass = request.form.get('password')
        c_name = request.form.get('company_name')
        c_email = request.form.get('email')
        c_phone = request.form.get('phone')
        c_site = request.form.get('website')
        c_loc = request.form.get('location')
        c_desc = request.form.get('description')
        
        if query_db('SELECT id FROM users WHERE username = ?', (u_name,), one=True):
            flash(message="Username already exists in our system.", category="danger")
            return redirect(url_for('register_company'))
        
        hashed_pass = generate_password_hash(u_pass)
        new_uid = insert_db('INSERT INTO users (username, password_hash, role, status) VALUES (?, ?, ?, ?)',
                        (u_name, hashed_pass, 'company', 'pending'))
        
        insert_db('INSERT INTO companies (id, company_name, email, phone, website, location, description) VALUES (?, ?, ?, ?, ?, ?, ?)',
                  (new_uid, c_name, c_email, c_phone, c_site, c_loc, c_desc))
        
        if request.form.get('admin_redirect'):
            flash(message="Company account added by administrator.", category="success")
            return redirect(url_for('admin_companies'))

        flash(message="Registration sent for approval. We'll notify you soon.", category="info")
        return redirect(url_for('company_login'))
    return render_template('register_company.html')


@app.route('/admin/dashboard')
@login_required('admin')
def admin_dashboard():
    """Compiles key performance metrics and data visualizations for the admin panel."""
    metrics = {
        'total_students': query_db('SELECT COUNT(*) as total FROM students', one=True)['total'],
        'total_companies': query_db('SELECT COUNT(*) as total FROM companies', one=True)['total'],
        'active_drives': query_db('SELECT COUNT(*) as total FROM drives', one=True)['total'],
        'total_apps': query_db('SELECT COUNT(*) as total FROM applications', one=True)['total']
    }
    
    apps_by_drive = [dict(r) for r in query_db('SELECT d.job_role, COUNT(a.id) as app_count FROM drives d LEFT JOIN applications a ON d.id = a.drive_id GROUP BY d.id ORDER BY app_count DESC LIMIT 5')]
    outcome_summary = [dict(r) for r in query_db('SELECT status, COUNT(*) as status_count FROM applications GROUP BY status')]
    company_drive_stats = [dict(r) for r in query_db('SELECT c.company_name, COUNT(d.id) as drive_count FROM companies c LEFT JOIN drives d ON c.id = d.company_id GROUP BY c.id ORDER BY drive_count DESC LIMIT 5')]
    hiring_leaders = query_db("SELECT c.company_name, COUNT(a.id) as success_count FROM companies c JOIN drives d ON c.id = d.company_id JOIN applications a ON d.id = a.drive_id WHERE a.status = 'selected' GROUP BY c.id ORDER BY success_count DESC LIMIT 5")
    
    return render_template('admin/dashboard.html', 
                           stats=metrics, 
                           apps_per_drive=apps_by_drive, 
                           status_dist=outcome_summary, 
                           drives_per_company=company_drive_stats, 
                           top_hiring=hiring_leaders)

@app.route('/admin/companies')
@login_required('admin')
def admin_companies():
    """Retrieves and displays a searchable list of all company partners."""
    keyword = request.args.get('search', '')
    base_sql = 'SELECT c.*, u.status, u.username FROM companies c JOIN users u ON c.id = u.id'
    sql_params = []
    
    if keyword:
        base_sql += ' WHERE c.company_name LIKE ? OR c.email LIKE ? OR c.location LIKE ?'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
        
    company_records = [dict(row) for row in query_db(base_sql, sql_params)]
    return render_template('admin/companies.html', companies=company_records, search=keyword)

@app.route('/admin/manage-company/<int:comp_id>', methods=['GET', 'POST'])
@login_required('admin')
def admin_edit_company(comp_id):
    """Allows administrators to update specific company details."""
    if request.method == 'POST':
        c_name = request.form.get('company_name')
        c_mail = request.form.get('email')
        c_phone = request.form.get('phone')
        c_url = request.form.get('website')
        c_loc = request.form.get('location')
        c_bio = request.form.get('description')
        
        insert_db('UPDATE companies SET company_name=?, email=?, phone=?, website=?, location=?, description=? WHERE id=?',
                  (c_name, c_mail, c_phone, c_url, c_loc, c_bio, comp_id))
        
        flash(message="Company details updated successfully.", category="success")
        return redirect(url_for('admin_companies'))
    
    comp_data = query_db('SELECT * FROM companies WHERE id = ?', (comp_id,), one=True)
    return render_template('admin/edit_company.html', company=dict(comp_data) if comp_data else None)

@app.route('/admin/approve_company/<int:id>/<action>')
@login_required('admin')
def approve_company(id, action):
    status = 'active' if action == 'approve' else 'blacklisted'
    insert_db('UPDATE users SET status = ? WHERE id = ?', (status, id))
    flash(f"Company {action}d successfully.", "success")
    return redirect(url_for('admin_companies'))

@app.route('/admin/students')
@login_required('admin')
def admin_students():
    """Provides a searchable list of all registered students for administrative review."""
    keyword = request.args.get('search', '')
    base_sql = 'SELECT s.*, u.status, u.username FROM students s JOIN users u ON s.id = u.id'
    sql_params = []
    
    if keyword:
        base_sql += ' WHERE s.full_name LIKE ? OR s.email LIKE ? OR s.roll_no LIKE ? OR s.branch LIKE ?'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
        
    student_records = [dict(row) for row in query_db(base_sql, sql_params)]
    return render_template('admin/students.html', students=student_records, search=keyword)

@app.route('/admin/manage-student/<int:stu_id>', methods=['GET', 'POST'])
@login_required('admin')
def admin_edit_student(stu_id):
    """Enables admins to manually adjust student profile information."""
    if request.method == 'POST':
        s_name = request.form.get('full_name')
        s_mail = request.form.get('email')
        s_phone = request.form.get('phone')
        s_dept = request.form.get('branch')
        s_grade = request.form.get('cgpa')
        s_talents = request.form.get('skills')
        
        insert_db('UPDATE students SET full_name=?, email=?, phone=?, branch=?, cgpa=?, skills=? WHERE id=?',
                  (s_name, s_mail, s_phone, s_dept, s_grade, s_talents, stu_id))
        
        flash(message="Student information updated successfully.", category="success")
        return redirect(url_for('admin_students'))
    
    stu_data = query_db('SELECT * FROM students WHERE id = ?', (stu_id,), one=True)
    return render_template('admin/edit_student.html', student=dict(stu_data) if stu_data else None)

@app.route('/admin/toggle_user/<int:id>')
@login_required('admin')
def toggle_user_status(id):
    user = query_db('SELECT status FROM users WHERE id = ?', (id,), one=True)
    new_status = 'blacklisted' if user['status'] == 'active' else 'active'
    insert_db('UPDATE users SET status = ? WHERE id = ?', (new_status, id))
    flash(f"User status updated to {new_status}.", "success")
    return redirect(request.referrer or url_for('admin_dashboard'))

@app.route('/admin/create_user', methods=['GET', 'POST'])
@login_required('admin')
def admin_create_user():
    return render_template('admin/create_user.html')

@app.route('/admin/placements')
@login_required('admin')
def admin_drives():
    """Displays a list of all placement drives with search and filter capabilities."""
    keyword = request.args.get('search', '')
    base_sql = 'SELECT d.*, c.company_name FROM drives d JOIN companies c ON d.company_id = c.id'
    sql_params = []
    
    if keyword:
        base_sql += ' WHERE d.job_role LIKE ? OR c.company_name LIKE ? OR d.location LIKE ?'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
        
    base_sql += ' ORDER BY d.created_at DESC'
    drive_records = [dict(row) for row in query_db(base_sql, sql_params)]
    return render_template('admin/drives.html', drives=drive_records, search=keyword)

@app.route('/admin/manage-placement/<int:drive_id>', methods=['GET', 'POST'])
@login_required('admin')
def admin_edit_drive(drive_id):
    """Allows admins to modify placement drive details posted by companies."""
    if request.method == 'POST':
        d_role = request.form.get('job_role')
        d_exp = request.form.get('experience')
        d_pay = request.form.get('salary')
        d_loc = request.form.get('location')
        d_end = request.form.get('deadline')
        d_info = request.form.get('description')
        
        insert_db('UPDATE drives SET job_role=?, experience_required=?, salary_range=?, location=?, deadline=?, description=? WHERE id=?',
                  (d_role, d_exp, d_pay, d_loc, d_end, d_info, drive_id))
        
        flash(message="Placement drive details updated successfully.", category="success")
        return redirect(url_for('admin_drives'))
    
    drive_data = query_db('SELECT * FROM drives WHERE id = ?', (drive_id,), one=True)
    return render_template('admin/edit_drive.html', drive=dict(drive_data) if drive_data else None)

@app.route('/admin/approve_drive/<int:id>/<action>')
@login_required('admin')
def approve_drive(id, action):
    status = 'approved' if action == 'approve' else 'rejected'
    insert_db('UPDATE drives SET status = ? WHERE id = ?', (status, id))
    flash(f"Drive {action}d successfully.", "success")
    return redirect(url_for('admin_drives'))


@app.route('/partner/hub')
@login_required('company')
def company_dashboard():
    """Corporate dashboard for managing active hiring drives."""
    auth_id = session.get('user_id')
    keyword = request.args.get('search', '')
    
    base_sql = '''
        SELECT d.*, 
        (SELECT COUNT(*) FROM applications WHERE drive_id = d.id) as app_count,
        (SELECT COUNT(*) FROM applications WHERE drive_id = d.id AND status = 'selected') as hire_count
        FROM drives d WHERE company_id = ?
    '''
    sql_params = [auth_id]
    
    if keyword:
        base_sql += ' AND (d.job_role LIKE ? OR d.location LIKE ?)'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%'])
        
    base_sql += ' ORDER BY created_at DESC'
    drive_list = [dict(row) for row in query_db(base_sql, sql_params)]
    return render_template('company/dashboard.html', drives=drive_list, search=keyword)

@app.route('/company/post-job', methods=['GET', 'POST'])
@login_required('company')
def create_drive():
    """Allows companies to create new placement drives."""
    if request.method == 'POST':
        job_title = request.form.get('job_role')
        exp_level = request.form.get('experience')
        package = request.form.get('salary')
        job_loc = request.form.get('location')
        apply_by = request.form.get('deadline')
        job_info = request.form.get('description')
        comp_id = session.get('user_id')
        
        insert_db('INSERT INTO drives (company_id, job_role, experience_required, salary_range, location, deadline, description) VALUES (?, ?, ?, ?, ?, ?, ?)',
                  (comp_id, job_title, exp_level, package, job_loc, apply_by, job_info))
        
        flash(message="Job drive posted successfully! Admin will review it shortly.", category="success")
        return redirect(url_for('company_dashboard'))
    return render_template('company/create_drive.html')

@app.route('/partner/applicants/<int:placement_id>')
@login_required('company')
def view_applicants(placement_id):
    """View and filter candidates who applied for a specific placement drive."""
    drive_info = query_db('SELECT * FROM drives WHERE id = ? AND company_id = ?', (placement_id, session.get('user_id')), one=True)
    if not drive_info:
        flash(message="Unauthorized access to this drive.", category="danger")
        return redirect(url_for('company_dashboard'))
    
    keyword = request.args.get('search', '')
    base_sql = '''
        SELECT a.*, s.full_name, s.email, s.cgpa, s.branch, s.resume_path 
        FROM applications a JOIN students s ON a.student_id = s.id 
        WHERE a.drive_id = ?
    '''
    sql_params = [placement_id]
    
    if keyword:
        base_sql += ' AND (s.full_name LIKE ? OR s.email LIKE ? OR s.branch LIKE ?)'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])
        
    candidate_list = [dict(row) for row in query_db(base_sql, sql_params)]
    return render_template('company/applicants.html', drive=dict(drive_info) if drive_info else None, applicants=candidate_list, search=keyword)

@app.route('/company/update_app/<int:app_id>/<status>')
@login_required('company')
def update_app_status(app_id, status):

    drive = query_db('SELECT d.company_id FROM drives d JOIN applications a ON d.id = a.drive_id WHERE a.id = ?', (app_id,), one=True)
    if drive['company_id'] != session['user_id']:
        flash("Unauthorized action.", "danger")
        return redirect(url_for('company_dashboard'))
    
    insert_db('UPDATE applications SET status = ? WHERE id = ?', (status, app_id))
    flash(f"Applicant status updated to {status}.", "success")
    return redirect(request.referrer)

@app.route('/company/profile', methods=['GET', 'POST'])
@login_required('company')
def company_profile():
    cid = session['user_id']
    if request.method == 'POST':
        name = request.form['company_name']
        email = request.form['email']
        phone = request.form['phone']
        website = request.form['website']
        location = request.form['location']
        desc = request.form['description']
        insert_db('UPDATE companies SET company_name=?, email=?, phone=?, website=?, location=?, description=? WHERE id=?',
                  (name, email, phone, website, location, desc, cid))
        flash("Profile updated successfully.", "success")
        return redirect(url_for('company_profile'))
    profile = query_db('SELECT * FROM companies WHERE id = ?', (cid,), one=True)
    return render_template('company/profile.html', profile=dict(profile) if profile else None)


@app.route('/student/my-portal')
@login_required('student')
def student_dashboard():
    """Student's personalized dashboard showing their job applications."""
    auth_id = session.get('user_id')
    keyword = request.args.get('search', '')
    
    base_sql = '''
        SELECT a.*, d.job_role, c.company_name 
        FROM applications a 
        JOIN drives d ON a.drive_id = d.id 
        JOIN companies c ON d.company_id = c.id 
        WHERE a.student_id = ?
    '''
    sql_params = [auth_id]
    
    if keyword:
        base_sql += ' AND (d.job_role LIKE ? OR c.company_name LIKE ?)'
        sql_params.extend([f'%{keyword}%', f'%{keyword}%'])
        
    base_sql += ' ORDER BY a.applied_at DESC'
    app_records = [dict(r) for r in query_db(base_sql, sql_params)]
    
    profile_data = query_db('SELECT * FROM students WHERE id = ?', (auth_id,), one=True)
    if not profile_data:
        flash(message="Welcome! Please complete your professional profile to proceed.", category="info")
        return redirect(url_for('student_profile'))
        
    return render_template('student/dashboard.html', 
                           applications=app_records, 
                           student=dict(profile_data), 
                           search=keyword)

@app.route('/student/drives')
@login_required('student')
def student_view_drives():
    sid = session['user_id']
    search = request.args.get('search', '')
    location = request.args.get('location', '')
    
    query = "SELECT d.*, c.company_name, (SELECT COUNT(*) FROM applications WHERE student_id = ? AND drive_id = d.id) as has_applied, (SELECT COUNT(*) FROM bookmarks WHERE student_id = ? AND drive_id = d.id) as is_bookmarked FROM drives d JOIN companies c ON d.company_id = c.id WHERE d.status = 'approved'"
    params = [sid, sid]
    
    if search:
        query += " AND (d.job_role LIKE ? OR c.company_name LIKE ?)"
        params.extend([f'%{search}%', f'%{search}%'])
    if location:
        query += " AND d.location LIKE ?"
        params.append(f'%{location}%')
        
    drives_rows = query_db(query, params)
    drives = [dict(row) for row in drives_rows]
    return render_template('student/view_drives.html', drives=drives)

@app.route('/student/apply/<int:drive_id>')
@login_required('student')
def apply_drive(drive_id):
    sid = session['user_id']
    try:
        insert_db('INSERT INTO applications (student_id, drive_id) VALUES (?, ?)', (sid, drive_id))
        flash("Applied successfully!", "success")
    except:
        flash("Already applied or error occurred.", "warning")
    return redirect(url_for('student_view_drives'))

@app.route('/student/bookmark/<int:drive_id>')
@login_required('student')
def toggle_bookmark(drive_id):
    sid = session['user_id']
    existing = query_db('SELECT id FROM bookmarks WHERE student_id = ? AND drive_id = ?', (sid, drive_id), one=True)
    if existing:
        insert_db('DELETE FROM bookmarks WHERE student_id = ? AND drive_id = ?', (sid, drive_id))
        flash("Removed from bookmarks.", "info")
    else:
        insert_db('INSERT INTO bookmarks (student_id, drive_id) VALUES (?, ?)', (sid, drive_id))
        flash("Added to bookmarks.", "success")
    return redirect(request.referrer or url_for('student_view_drives'))

@app.route('/student/bookmarks')
@login_required('student')
def student_bookmarks():
    sid = session['user_id']
    bookmarks_rows = query_db('''
        SELECT d.*, c.company_name FROM drives d 
        JOIN companies c ON d.company_id = c.id 
        JOIN bookmarks b ON d.id = b.drive_id 
        WHERE b.student_id = ?
    ''', (sid,))
    bookmarks = [dict(row) for row in bookmarks_rows]
    return render_template('student/bookmarks.html', bookmarks=bookmarks)

@app.route('/student/profile', methods=['GET', 'POST'])
@login_required('student')
def student_profile():
    sid = session['user_id']
    if request.method == 'POST':
        full_name = request.form['full_name']
        email = request.form['email']
        phone = request.form['phone']
        branch = request.form['branch']
        cgpa = request.form['cgpa']
        skills = request.form['skills']
        
        resume = request.files.get('resume')
        resume_path = None
        if resume and resume.filename:
            if allowed_file(resume.filename):
                filename = secure_filename(f"resume_{sid}_{resume.filename}")
                save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                resume.save(save_path)
                resume_path = filename
            else:
                flash("Invalid file type. Allowed: PDF, DOC, DOCX", "danger")
                return redirect(url_for('student_profile'))
            
        exists = query_db('SELECT id FROM students WHERE id = ?', (sid,), one=True)
        
        if resume_path:
            if exists:
                insert_db('UPDATE students SET full_name=?, email=?, phone=?, branch=?, cgpa=?, skills=?, resume_path=? WHERE id=?',
                          (full_name, email, phone, branch, cgpa, skills, resume_path, sid))
            else:
                insert_db('INSERT INTO students (id, full_name, email, phone, branch, cgpa, skills, resume_path) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                          (sid, full_name, email, phone, branch, cgpa, skills, resume_path))
        else:
            if exists:
                insert_db('UPDATE students SET full_name=?, email=?, phone=?, branch=?, cgpa=?, skills=? WHERE id=?',
                          (full_name, email, phone, branch, cgpa, skills, sid))
            else:
                insert_db('INSERT INTO students (id, full_name, email, phone, branch, cgpa, skills) VALUES (?, ?, ?, ?, ?, ?, ?)',
                          (sid, full_name, email, phone, branch, cgpa, skills))
                          
        flash("Profile updated!", "success")
        return redirect(url_for('student_profile'))
        
    student_row = query_db('SELECT * FROM students WHERE id = ?', (sid,), one=True)
    student = dict(student_row) if student_row else None
    return render_template('student/profile.html', student=student)

if __name__ == '__main__':
    app.run(debug=True)
