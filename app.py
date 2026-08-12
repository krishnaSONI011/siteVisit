import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, session
import pyodbc

template_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), 'templates'))
app = Flask(__name__, template_folder=template_dir)

app.secret_key = 'your_secret_key_here'  
app.permanent_session_lifetime = timedelta(days=30)

def get_db_connection():
    conn = pyodbc.connect(
        'DRIVER={ODBC Driver 17 for SQL Server};'
        'SERVER=3.109.200.76,1433;'
        'DATABASE=EmployeeMonitoring;'
        'UID=emp;'
        'PWD=My954999;'
        'Timeout=3;'
    )
    return conn

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT username, password, role FROM SiteBill_Users WHERE username = ? AND password = ?", (username, password))
            user = cursor.fetchone()
            conn.close()
        except Exception as e:
            return f"Database Connection Error: {str(e)}"
        
        if user:
            # Session ko permanent banaya gaya hai taaki login remove na ho
            session.permanent = True
            session['user'] = username
            user_role = str(user[2]).strip().lower() if len(user) > 2 and user[2] else 'user'
            
            if username.strip().lower() == 'admin' or user_role == 'admin':
                session['role'] = 'admin'
                return redirect(url_for('dashboard'))
            else:
                session['role'] = 'user'
                return redirect(url_for('user_dashboard'))
        else:
            return render_template('login.html', error="Invalid Username or Password")
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        company_name = request.form.get('company_name')
        if company_name:
            cursor.execute("INSERT INTO SiteBill_Companies (company_name) VALUES (?)", (company_name,))
            conn.commit()
            conn.close()
            return redirect(url_for('dashboard'))
            
    cursor.execute("SELECT company_id, company_name FROM SiteBill_Companies")
    companies = cursor.fetchall()
    conn.close()
    
    return render_template('dashboard.html', companies=companies)

@app.route('/delete-company/<int:company_id>')
def delete_company(company_id):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM SiteBill_Sites WHERE company_id = ?", (company_id,))
    cursor.execute("DELETE FROM SiteBill_Companies WHERE company_id = ?", (company_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/admin/company/<int:company_id>', methods=['GET', 'POST'])
def admin_company_sites(company_id):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if request.method == 'POST':
        site_name = request.form['site_name']
        start_date = request.form['start_date']
        end_date = request.form['end_date']
        
        cursor.execute("""
            INSERT INTO SiteBill_Sites (company_id, site_name, start_date, end_date, status) 
            VALUES (?, ?, ?, ?, 'Pending')
        """, (company_id, site_name, start_date, end_date))
        conn.commit()
        conn.close()
        return redirect(url_for('admin_company_sites', company_id=company_id))
        
    cursor.execute("SELECT * FROM SiteBill_Companies WHERE company_id = ?", (company_id,))
    company = cursor.fetchone()
    
    cursor.execute("SELECT * FROM SiteBill_Sites WHERE company_id = ?", (company_id,))
    sites = cursor.fetchall()
    
    conn.close()
    return render_template('company_sites.html', company=company, sites=sites)  

@app.route('/delete-site/<int:company_id>/<int:site_id>')
def delete_site(company_id, site_id):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM SiteBill_Sites WHERE site_id = ?", (site_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_company_sites', company_id=company_id))

# ==========================================
# ADMIN MONTHS & EDIT ROUTES
# ==========================================
@app.route('/admin/site/<int:site_id>/months')
def admin_site_months(site_id):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM SiteBill_Sites WHERE site_id = ?", (site_id,))
    site = cursor.fetchone()
    
    cursor.execute("SELECT month FROM SiteBill_MonthlyData WHERE site_id = ?", (site_id,))
    filled_months = [row[0] for row in cursor.fetchall()]
    
    conn.close()
    
    months = ['January', 'February', 'March', 'April', 'May', 'June', 
              'July', 'August', 'September', 'October', 'November', 'December']
              
    company_id = site[1] if site else 1 

    return render_template('admin_site_months.html', site=site, months=months, filled_months=filled_months, company_id=company_id)

@app.route('/admin/site/<int:site_id>/edit/<string:month>', methods=['GET', 'POST'])
def admin_edit_monthly_form(site_id, month):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT site_id, site_name FROM SiteBill_Sites WHERE site_id = ?", (site_id,))
    site = cursor.fetchone()
    
    if request.method == 'POST':
        salary_paid = request.form.get('salary_paid')
        salary_date = request.form.get('salary_date') if salary_paid == 'Yes' else None
        
        esi_paid = request.form.get('esi_paid')
        esi_date = request.form.get('esi_date') if esi_paid == 'Yes' else None
        
        pf_paid = request.form.get('pf_paid')
        pf_date = request.form.get('pf_date') if pf_paid == 'Yes' else None
        
        bill_post = request.form.get('bill_post')
        bill_post_date = request.form.get('bill_post_date') if bill_post == 'Yes' else None
        
        posted_name = request.form.get('posted_name')
        tracking_id = request.form.get('tracking_id')
        
        payment_received = request.form.get('payment_received')
        payment_received_date = request.form.get('payment_received_date') if payment_received == 'Yes' else None
        
        cursor.execute("SELECT id FROM SiteBill_MonthlyData WHERE site_id = ? AND month = ?", (site_id, month))
        existing = cursor.fetchone()
        
        if existing:
            cursor.execute("""
                UPDATE SiteBill_MonthlyData 
                SET salary_paid = ?, salary_date = ?, esi_paid = ?, esi_date = ?, 
                    pf_paid = ?, pf_date = ?, bill_post = ?, bill_post_date = ?, 
                    posted_name = ?, tracking_id = ?, payment_received = ?, payment_received_date = ?
                WHERE site_id = ? AND month = ?
            """, (salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, 
                payment_received, payment_received_date, site_id, month))
        else:
            cursor.execute("""
                INSERT INTO SiteBill_MonthlyData 
                (site_id, month, salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, payment_received, payment_received_date, is_locked)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (site_id, month, salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, 
                payment_received, payment_received_date))
            
        conn.commit()
        conn.close()
        return redirect(url_for('admin_site_months', site_id=site_id))
        
    cursor.execute("""
        SELECT salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
            bill_post, bill_post_date, posted_name, tracking_id, 
            payment_received, payment_received_date
        FROM SiteBill_MonthlyData 
        WHERE site_id = ? AND month = ?
    """, (site_id, month))
    form_data = cursor.fetchone()
    conn.close()
    
    return render_template('admin_edit_form.html', site=site, month=month, form_data=form_data)

# ==========================================
# USER ROUTES
# ==========================================
@app.route('/user/dashboard')
def user_dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT company_id, company_name FROM SiteBill_Companies")
    companies = cursor.fetchall()
    conn.close()
    return render_template('user_dashboard.html', companies=companies)

@app.route('/company/<int:company_id>/sites')
def company_sites(company_id):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT company_id, company_name FROM SiteBill_Companies WHERE company_id = ?", (company_id,))
    company = cursor.fetchone()
    
    cursor.execute("SELECT site_id, site_name, start_date, end_date, status FROM SiteBill_Sites WHERE company_id = ?", (company_id,))
    sites = cursor.fetchall()
    
    conn.close()
    return render_template('user_company_sites.html', company=company, sites=sites)

@app.route('/site/<int:site_id>/months')
def site_months(site_id):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM SiteBill_Sites WHERE site_id = ?", (site_id,))
    site = cursor.fetchone()
    conn.close()
    
    months = ['January', 'February', 'March', 'April', 'May', 'June', 
              'July', 'August', 'September', 'October', 'November', 'December']
    
    company_id = site[1] if site else 1 

    return render_template('site_months.html', site=site, months=months, company_id=company_id)

@app.route('/site/<int:site_id>/form/<string:month>', methods=['GET', 'POST'])
def monthly_form(site_id, month):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT site_id, site_name FROM SiteBill_Sites WHERE site_id = ?", (site_id,))
    site = cursor.fetchone()
    
    if request.method == 'POST':
        salary_paid = request.form.get('salary_paid')
        salary_date = request.form.get('salary_date') if salary_paid == 'Yes' else None
        
        esi_paid = request.form.get('esi_paid')
        esi_date = request.form.get('esi_date') if esi_paid == 'Yes' else None
        
        pf_paid = request.form.get('pf_paid')
        pf_date = request.form.get('pf_date') if pf_paid == 'Yes' else None
        
        bill_post = request.form.get('bill_post')
        bill_post_date = request.form.get('bill_post_date') if bill_post == 'Yes' else None
        
        posted_name = request.form.get('posted_name')
        tracking_id = request.form.get('tracking_id')
        
        payment_received = request.form.get('payment_received')
        payment_received_date = request.form.get('payment_received_date') if payment_received == 'Yes' else None
        
        cursor.execute("SELECT id FROM SiteBill_MonthlyData WHERE site_id = ? AND month = ?", (site_id, month))
        existing = cursor.fetchone()
        
        if existing:
            cursor.execute("""
                UPDATE SiteBill_MonthlyData 
                SET salary_paid = ?, salary_date = ?, esi_paid = ?, esi_date = ?, 
                    pf_paid = ?, pf_date = ?, bill_post = ?, bill_post_date = ?, 
                    posted_name = ?, tracking_id = ?, payment_received = ?, payment_received_date = ?, is_locked = 1
                WHERE site_id = ? AND month = ?
            """, (salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, 
                payment_received, payment_received_date, site_id, month))
        else:
            cursor.execute("""
                INSERT INTO SiteBill_MonthlyData 
                (site_id, month, salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, payment_received, payment_received_date, is_locked)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """, (site_id, month, salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
                bill_post, bill_post_date, posted_name, tracking_id, 
                payment_received, payment_received_date))
            
        conn.commit()
        conn.close()
        return redirect(url_for('site_months', site_id=site_id))
        
    cursor.execute("""
        SELECT salary_paid, salary_date, esi_paid, esi_date, pf_paid, pf_date, 
            bill_post, bill_post_date, posted_name, tracking_id, 
            payment_received, payment_received_date
        FROM SiteBill_MonthlyData 
        WHERE site_id = ? AND month = ?
    """, (site_id, month))
    form_data = cursor.fetchone()
    conn.close()
    
    return render_template('site_monthly_form.html', site=site, month=month, form_data=form_data)

@app.route('/users', methods=['GET', 'POST'])
def users_management():
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()  
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username and password:
            cursor.execute("INSERT INTO SiteBill_Users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            conn.close()
            return redirect(url_for('users_management'))
            
    cursor.execute("SELECT user_id, username, password FROM SiteBill_Users")
    users = cursor.fetchall()
    conn.close()
    
    return render_template('users.html', users=users)

@app.route('/delete-user/<int:user_id>')
def delete_user(user_id):
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM SiteBill_Users WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('users_management'))

@app.route('/complete_work')
def complete_work():
    if 'user' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.site_id, c.company_name, s.site_name, s.status 
        FROM SiteBill_Sites s
        JOIN SiteBill_Companies c ON s.company_id = c.company_id
        WHERE s.status = 'Paid'
    """)
    completed_works = cursor.fetchall()
    conn.close()
    
    return render_template('complete_work.html', completed_works=completed_works)



@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM SiteBill_Users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user:
            return redirect(url_for('reset_password', username=username))
        else:
            error = "Username not found in our database!"
            
    return render_template('forgot_password.html', error=error)

@app.route('/reset-password/<username>', methods=['GET', 'POST'])
def reset_password(username):
    if 'user' not in session:
        return redirect(url_for('login'))
        
    if request.method == 'POST':
        new_password = request.form['new_password']
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE SiteBill_Users SET password = ? WHERE username = ?", (new_password, username))
        conn.commit()
        conn.close()
        return redirect(url_for('login'))
        
    return render_template('reset_password.html', username=username)

if __name__ == '__main__':
    app.run(debug=True, port=5000)