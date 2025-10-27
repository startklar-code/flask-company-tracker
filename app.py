from flask import Flask, render_template, request, redirect, url_for, session, jsonify, send_file, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import pandas as pd
import io
from datetime import datetime, timedelta
import smtplib
from email.mime.text import MIMEText
from pathlib import Path
from datetime import datetime
import io
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
import random


app = Flask(__name__)
app.secret_key = 'secret_key_very_secure'


def get_db_connection():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    return conn

from functools import wraps
from flask import session, redirect, url_for, flash, request
from werkzeug.security import generate_password_hash, check_password_hash

# ديكوريتور login_required خاص بك
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("⚠️ يجب تسجيل الدخول أولاً", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

# تسجيل الخروج
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# تسجيل الدخول / إنشاء حساب
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        form_type = request.form.get('form_type')

        # تسجيل الدخول
        if form_type == 'login':
            username = request.form['username']
            password = request.form['password']

            conn = get_db_connection()
            user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
            conn.close()

            if user and check_password_hash(user['password'], password):
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['role'] = user['role']

                if user['role'] == 'worker':
                    return redirect(url_for('page1_worker'))
                else:
                    return redirect(url_for('dashboard'))
            else:
                return render_template('login.html', error="❌ بيانات الدخول غير صحيحة")

        # تسجيل عامل جديد
        elif form_type == 'register':
            username = request.form['new_username']
            password = request.form['new_password']
            role = 'worker'  # دائمًا عامل

            conn = get_db_connection()
            c = conn.cursor()
            existing_user = c.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
            if existing_user:
                conn.close()
                return render_template('login.html', error="❌ اسم المستخدم موجود مسبقًا.")

            hashed_password = generate_password_hash(password)
            c.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
                      (username, hashed_password, role))
            conn.commit()
            conn.close()
            return render_template('login.html', success="✅ تم إنشاء الحساب بنجاح. يمكنك تسجيل الدخول.")

    return render_template('login.html')

from flask import render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash
import sqlite3

def get_db_connection():
    conn = sqlite3.connect("users.db")
    conn.row_factory = sqlite3.Row
    return conn

# إدارة المستخدمين
@app.route('/manage_users', methods=['GET', 'POST'])
def manage_users():
    if 'role' not in session or session['role'] != 'admin':
        flash("⚠️ ليس لديك صلاحية الدخول.", "danger")
        return redirect(url_for('dashboard'))

    conn = get_db_connection()
    c = conn.cursor()
    try:
        # إضافة مستخدم جديد
        if request.method == 'POST' and 'username' in request.form and 'password' in request.form:
            username = request.form['username']
            password = request.form['password']
            role = request.form['role']

            if not username or not password:
                flash("⚠️ يجب إدخال اسم المستخدم وكلمة المرور.", "danger")
            else:
                existing = c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
                if existing:
                    flash("⚠️ اسم المستخدم موجود مسبقًا.", "warning")
                else:
                    hashed_password = generate_password_hash(password)
                    c.execute(
                        "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, datetime('now'))",
                        (username, hashed_password, role))
                    conn.commit()
                    flash(f"✅ تم إضافة {role} بنجاح.", "success")

        # فلترة حسب الاسم والسنة
        selected_username = request.form.get('username')
        selected_year = request.form.get('year')

        query = "SELECT id, username, role, password, created_at FROM users WHERE 1=1"
        params = []

        if selected_username:
            query += " AND username LIKE ?"
            params.append(f"%{selected_username}%")
        if selected_year:
            query += " AND strftime('%Y', created_at) = ?"
            params.append(selected_year)

        users = c.execute(query, params).fetchall()
        return render_template('manage_users.html', users=users,
                               selected_username=selected_username,
                               selected_year=selected_year)
    finally:
        conn.close()


# حذف المستخدم
@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if 'role' in session and session['role'] == 'admin':
        conn = get_db_connection()
        c = conn.cursor()
        try:
            user = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

            if user and user['role'] == 'admin':
                flash("⚠️ لا يمكن حذف مستخدم من نوع admin.", "danger")
            elif user:
                c.execute("DELETE FROM users WHERE id = ?", (user_id,))
                conn.commit()
                flash("✅ تم حذف المستخدم بنجاح.", "success")
        finally:
            conn.close()
    return redirect(url_for('manage_users'))


# تعديل المستخدم
@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
def edit_user(user_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = get_db_connection()
    c = conn.cursor()
    try:
        user = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            flash("⚠️ المستخدم غير موجود.", "danger")
            return redirect(url_for('manage_users'))

        if request.method == 'POST':
            username = request.form['username']
            role = request.form['role']
            password = request.form.get('password')

            if not username:
                flash("⚠️ يجب إدخال اسم المستخدم.", "danger")
                return redirect(url_for('edit_user', user_id=user_id))

            if password:  # لو دخل كلمة مرور جديدة
                hashed_password = generate_password_hash(password)
                c.execute("UPDATE users SET username=?, password=?, role=? WHERE id=?",
                          (username, hashed_password, role, user_id))
            else:
                c.execute("UPDATE users SET username=?, role=? WHERE id=?",
                          (username, role, user_id))
            conn.commit()
            flash("✅ تم تعديل بيانات المستخدم.", "success")
            return redirect(url_for('manage_users'))

        return render_template('edit_user.html', user=user)
    finally:
        conn.close()


# 📌 الصفحة الرئيسية للعامل
@app.route('/page1_worker')
@login_required
def page1_worker():
    if session.get('role') != 'worker':
        return redirect(url_for('login'))

    conn = get_db_conn()
    
    # جلب سجلات العامل
    records = conn.execute("""
        SELECT *
        FROM workers
        WHERE user_id = ?
        ORDER BY work_date ASC
    """, (session['user_id'],)).fetchall()

    # جلب جميع رموز المشاريع من daily_plans
    project_codes = conn.execute("""
        SELECT DISTINCT objekt 
        FROM daily_plans
        ORDER BY objekt
    """).fetchall()

    # قائمة Work Type الثابتة
    work_types = [
        "VorbreitGrundputz", "Grundputz", "vorbreitWeissputz",
        "WeissputzDecke", "WeissputzWand", "GipserAbrieb",
        "Constration", "Peplanken", "Nitz", "FassadaAbrieb",
        "Abtiecken", "Strichen"
    ]

    # جلب إجازات العامل نفسه
    leaves = conn.execute("""
        SELECT date_from, date_to
        FROM leaves
        WHERE user_id = ?
    """, (session['user_id'],)).fetchall()

    conn.close()
    
    return render_template(
        'page1_worker.html', 
        records=records, 
        project_codes=project_codes,
        work_types=work_types,
        leaves=[dict(l) for l in leaves],   # 👈 تحويل إلى dict ليستعملها Jinja → JSON
        username=session['username']
    )

# ➕ إضافة عمل جديد
@app.route('/add_work', methods=['POST'])
def add_work():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    project_name = request.form['project_name']
    project_code = request.form.get('project_code', '')
    work_date = request.form['work_date']
    hours_worked = float(request.form['hours_worked'])
    work_type = request.form.get('work_type', '')
    car_number = request.form.get('car_number', '')
    notes = request.form.get('notes', '')
    hourly_rate = float(request.form.get('hourly_rate', 0))

    conn = get_db_connection()
    c = conn.cursor()

    c.execute("SELECT 1 FROM workers WHERE user_id=? AND work_date=?", (user_id, work_date))
    if c.fetchone():
        conn.close()
        flash("📅 Dieser Tag ist bereits eingetragen.", "warning")
        return redirect(url_for('page1_worker'))

    c.execute('''
        INSERT INTO workers (user_id, project_name, project_code, work_date,
                             hours_worked, work_type, car_number, notes, hourly_rate)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (user_id, project_name, project_code, work_date,
          hours_worked, work_type, car_number, notes, hourly_rate))

    work_id = c.lastrowid
    month = datetime.strptime(work_date, "%Y-%m-%d").month
    year = datetime.strptime(work_date, "%Y-%m-%d").year
    salary = hours_worked * hourly_rate

    c.execute('''
        INSERT INTO salaries (worker_id, month, year, total_hours, hourly_rate, salary)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (work_id, month, year, hours_worked, hourly_rate, salary))

    conn.commit()
    conn.close()
    flash("✅ Arbeit wurde erfolgreich hinzugefügt.", "success")
    return redirect(url_for('page1_worker'))


# ✏️ Arbeit bearbeiten
@app.route('/edit_work/<int:work_id>', methods=['GET', 'POST'])
def edit_work(work_id):
    if 'role' not in session or session['role'] != 'worker':
        return redirect(url_for('login'))

    conn = get_db_connection()
    if request.method == 'POST':
        project_name = request.form['project_name']
        project_code = request.form.get('project_code', '')
        work_date = request.form['work_date']
        hours_worked = float(request.form['hours_worked'])
        work_type = request.form.get('work_type', '')
        car_number = request.form.get('car_number', '')
        notes = request.form.get('notes', '')
        hourly_rate = float(request.form.get('hourly_rate', 0))

        cur = conn.execute("""
            SELECT 1 FROM workers WHERE user_id=? AND work_date=? AND id!=?
        """, (session['user_id'], work_date, work_id))
        if cur.fetchone():
            conn.close()
            flash("📅 Dieses Datum ist bereits eingetragen.", "warning")
            return redirect(url_for('page1_worker'))

        conn.execute('''
            UPDATE workers
            SET project_name=?, project_code=?, work_date=?, hours_worked=?, 
                work_type=?, car_number=?, notes=?, hourly_rate=?
            WHERE id=? AND user_id=?
        ''', (project_name, project_code, work_date, hours_worked,
              work_type, car_number, notes, hourly_rate,
              work_id, session['user_id']))
        
        conn.commit()
        conn.close()
        flash("✅ Datensatz wurde erfolgreich aktualisiert.", "success")
        return redirect(url_for('page1_worker'))

    work = conn.execute('SELECT * FROM workers WHERE id=? AND user_id=?', 
                        (work_id, session['user_id'])).fetchone()
    conn.close()
    if work is None:
        return "⚠️ Datensatz nicht gefunden", 404

    return render_template('edit_work.html', work=work)
# 🗑 حذف عمل
@app.route('/delete_work/<int:work_id>')
def delete_work(work_id):
    if 'role' not in session or session['role'] != 'worker':
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.execute('DELETE FROM workers WHERE id = ? AND user_id = ?', 
                 (work_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('page1_worker'))
@app.route('/export_excel')
def export_excel():
    import io, sqlite3, pandas as pd, os
    from flask import send_file

    db_path = os.path.abspath("users.db")
    conn = sqlite3.connect(db_path)

    df = pd.read_sql_query("""
        SELECT 
            project_name AS 'المكان',
            project_code AS 'كود المشروع',
            work_date AS 'التاريخ',
            hours_worked AS 'ساعات العمل',
            work_type AS 'نوع العمل',
            car_number AS 'السيارة',
            notes AS 'ملاحظات'
        FROM workers
        ORDER BY work_date DESC
    """, conn)
    conn.close()

    if df.empty:
        return "⚠️ Keine Daten", 404

    # تحويل التاريخ لصيغة Excel-friendly
    df['التاريخ'] = pd.to_datetime(df['التاريخ']).dt.strftime('%Y-%m-%d')

    output = io.StringIO()
    df.to_csv(output, index=False, sep=',', encoding='utf-8-sig')
    output.seek(0)

    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8-sig')),
        as_attachment=True,
        download_name="workers.csv",
        mimetype="text/csv"
    )

# صفحة عرض الإجازات
@app.route('/page1_leave')
def page1_leave():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    leaves = conn.execute(
        "SELECT * FROM leaves WHERE user_id = ?", 
        (session['user_id'],)
    ).fetchall()
    conn.close()

    # إضافة حقل days لكل سجل
    leaves_with_days = []
    for leave in leaves:
        days_count = working_days_count(leave['date_from'], leave['date_to'])
        leaves_with_days.append({**dict(leave), 'days': days_count})

    return render_template('page1_leave.html', leaves=leaves_with_days, username=session['username'])


# إضافة إجازة جديدة
@app.route('/add_leave', methods=['POST'])
def add_leave():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    leave_type = request.form['leave_type']
    date_from = request.form['date_from']
    date_to = request.form['date_to']
    notes = request.form.get('notes', '')

    # حساب الأيام بدون السبت والأحد
    days = working_days_count(date_from, date_to)

    conn = get_db_connection()
    try:
        conn.execute("""
            INSERT INTO leaves (user_id, leave_type, date_from, date_to, days, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, leave_type, date_from, date_to, days, notes))
        conn.commit()
    finally:
        conn.close()

    return redirect(url_for('page1_leave'))


# تعديل إجازة موجودة
@app.route('/edit_leave/<int:leave_id>', methods=['GET', 'POST'])
def edit_leave(leave_id):
    conn = get_db_connection()
    leave = conn.execute("SELECT * FROM leaves WHERE id = ? AND user_id = ?", 
                         (leave_id, session.get('user_id'))).fetchone()

    if not leave:
        conn.close()
        return "⚠️ Datensatz nicht gefunden", 404

    if request.method == 'POST':
        leave_type = request.form['leave_type']
        date_from = request.form['date_from']
        date_to = request.form['date_to']
        notes = request.form.get('notes', '')
        days = working_days_count(date_from, date_to)

        conn.execute("""
            UPDATE leaves
            SET leave_type = ?, date_from = ?, date_to = ?, days = ?, notes = ?
            WHERE id = ? AND user_id = ?
        """, (leave_type, date_from, date_to, days, notes, leave_id, session.get('user_id')))
        conn.commit()
        conn.close()
        return redirect(url_for('page1_leave'))  # ✅ الاسم الصحيح

    conn.close()
    return render_template('edit_leave.html', leave=leave)


# حذف إجازة
@app.route('/delete_leave/<int:leave_id>')
def delete_leave(leave_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.execute("DELETE FROM leaves WHERE id = ? AND user_id = ?", 
                 (leave_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('page1_leave'))


# دالة حساب أيام العمل بدون السبت والأحد
from datetime import datetime, timedelta
def working_days_count(date_from, date_to):
    start = datetime.strptime(date_from, "%Y-%m-%d")
    end = datetime.strptime(date_to, "%Y-%m-%d")
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:  # 0=Mon ... 6=Sun
            days += 1
        current += timedelta(days=1)
    return days


@app.route('/extra_hours')
def extra_hours_page():
    if 'role' in session and session['role'] == 'worker':
        conn = get_db_connection()
        # جلب بيانات الساعات الإضافية للعامل
        records = conn.execute(
            "SELECT * FROM extra_hours WHERE user_id = ? ORDER BY work_date ASC",
            (session['user_id'],)
        ).fetchall()
        conn.close()
        return render_template('extra_hours.html', records=records, username=session['username'])
    return redirect(url_for('login'))
# إضافة ساعات إضافية
@app.route('/add_extra_hours', methods=['POST'])
def add_extra_hours():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']
    work_date = request.form['work_date']
    hours = request.form['hours']
    notes = request.form.get('notes', '')

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO extra_hours (user_id, work_date, hours, notes) VALUES (?, ?, ?, ?)",
        (user_id, work_date, hours, notes)
    )
    conn.commit()
    conn.close()

    return redirect(url_for('extra_hours_page'))
# تعديل ساعة إضافية
@app.route('/edit_extra_hours/<int:hour_id>', methods=['GET', 'POST'])
def edit_extra_hours(hour_id):
    if 'role' not in session or session['role'] != 'worker':
        return redirect(url_for('login'))

    conn = get_db_connection()
    record = conn.execute(
        "SELECT * FROM extra_hours WHERE id = ? AND user_id = ?",
        (hour_id, session['user_id'])
    ).fetchone()

    if not record:
        conn.close()
        return "⚠️ السجل غير موجود", 404

    if request.method == 'POST':
        work_date = request.form['work_date']
        hours = request.form['hours']
        notes = request.form.get('notes', '')

        conn.execute(
            "UPDATE extra_hours SET work_date = ?, hours = ?, notes = ? WHERE id = ? AND user_id = ?",
            (work_date, hours, notes, hour_id, session['user_id'])
        )
        conn.commit()
        conn.close()
        return redirect(url_for('extra_hours_page'))

    conn.close()
    return render_template('edit_extra_hours.html', record=record, username=session['username'])

# حذف ساعة إضافية

    return redirect(url_for('extra_hours_page'))
@app.route('/delete_extra_hours/<int:hour_id>')
def delete_extra_hours(hour_id):
    if 'role' not in session or session['role'] != 'worker':
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.execute("DELETE FROM extra_hours WHERE id = ? AND user_id = ?", (hour_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('extra_hours_page'))




# لوحة تحكم الأدمن
@app.route('/admin_dashboard', methods=['GET', 'POST'])
def admin_dashboard():
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    selected_month = request.form.get('month')
    selected_year = request.form.get('year')

    conn = get_db_connection()
    if selected_month and selected_year:
        total_salaries = conn.execute('''
            SELECT u.username, s.month, s.year,
                   SUM(s.total_hours) AS total_hours,
                   SUM(s.salary) AS total_salary
            FROM salaries s
            JOIN workers w ON s.worker_id = w.id
            JOIN users u ON w.user_id = u.id
            WHERE s.month = ? AND s.year = ?
            GROUP BY u.username, s.year, s.month
            ORDER BY s.year DESC, s.month DESC
        ''', (selected_month, selected_year)).fetchall()
    else:
        total_salaries = conn.execute('''
            SELECT u.username, s.month, s.year,
                   SUM(s.total_hours) AS total_hours,
                   SUM(s.salary) AS total_salary
            FROM salaries s
            JOIN workers w ON s.worker_id = w.id
            JOIN users u ON w.user_id = u.id
            GROUP BY u.username, s.year, s.month
            ORDER BY s.year DESC, s.month DESC
        ''').fetchall()

    salaries = conn.execute('''
        SELECT s.id, u.username, w.project_name, s.month, s.year,
               s.total_hours, s.hourly_rate, s.remaining_vacation, s.salary
        FROM salaries s
        JOIN workers w ON s.worker_id = w.id
        JOIN users u ON w.user_id = u.id
        ORDER BY s.year DESC, s.month DESC
    ''').fetchall()

    conn.close()

    return render_template('admin_dashboard.html', salaries=salaries, total_salaries=total_salaries,
                           selected_month=selected_month, selected_year=selected_year)

from datetime import datetime

# 📦 صفحة عرض المخزون
@app.route('/stores', methods=['GET', 'POST'])
def stores():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    if request.method == 'POST':
        item_name = request.form['item_name']
        quantity = int(request.form['quantity'])
        unit = request.form['unit']
        price = float(request.form['price'])
        operation_type = request.form['operation_type']
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        if operation_type == 'in':
            c.execute("SELECT * FROM stores WHERE item_name = ?", (item_name,))
            row = c.fetchone()
            if row:
                new_qty = row['quantity'] + quantity
                c.execute("UPDATE stores SET quantity = ?, unit = ?, price = ?, last_updated = ? WHERE item_name = ?",
                          (new_qty, unit, price, now, item_name))
            else:
                c.execute("INSERT INTO stores (item_name, quantity, unit, price, last_updated) VALUES (?, ?, ?, ?, ?)",
                          (item_name, quantity, unit, price, now))
        elif operation_type == 'out':
            c.execute("SELECT * FROM stores WHERE item_name = ?", (item_name,))
            row = c.fetchone()
            if row and row['quantity'] >= quantity:
                new_qty = row['quantity'] - quantity
                c.execute("UPDATE stores SET quantity = ?, last_updated = ? WHERE item_name = ?",
                          (new_qty, now, item_name))
            else:
                conn.close()
                return "❌ كمية غير كافية أو المادة غير موجودة"

        # سجل العمليات
        c.execute("""
            INSERT INTO store_logs (item_name, operation_type, quantity, unit, price, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (item_name, operation_type, quantity, unit, price, now))

        conn.commit()

    # استرجاع البيانات
    c.execute("SELECT * FROM stores")
    stock = c.fetchall()

    c.execute("SELECT * FROM store_logs ORDER BY timestamp DESC")
    logs = c.fetchall()

    conn.close()
    return render_template('stores.html', stock=stock, logs=logs)


# ✂️ تقليل المخزون
@app.route('/use_store/<int:item_id>', methods=['POST'])
def use_store(item_id):
    quantity = int(request.form['quantity'])
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    conn = sqlite3.connect('users.db')
    c = conn.cursor()

    c.execute('SELECT quantity FROM stores WHERE id = ?', (item_id,))
    item = c.fetchone()
    if item and item[0] >= quantity:
        c.execute('UPDATE stores SET quantity = quantity - ?, last_updated = ? WHERE id = ?', (quantity, now, item_id))
        conn.commit()

    conn.close()
    return redirect(url_for('stores'))


# 📝 تعديل مادة
@app.route('/stores/edit/<int:item_id>', methods=['GET', 'POST'])
def edit_item(item_id):
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    if request.method == 'POST':
        new_name = request.form['item_name']
        new_quantity = float(request.form['quantity'])
        new_unit = request.form['unit']
        new_price = float(request.form['price'])
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        c.execute("""
            UPDATE stores
            SET item_name = ?, quantity = ?, unit = ?, price = ?, last_updated = ?
            WHERE id = ?
        """, (new_name, new_quantity, new_unit, new_price, now, item_id))

        conn.commit()
        conn.close()
        return redirect(url_for('stores'))

    c.execute("SELECT * FROM stores WHERE id = ?", (item_id,))
    item = c.fetchone()
    conn.close()
    return render_template('edit_store_item.html', item=item)


# 🗑️ حذف مادة
@app.route('/stores/delete/<int:item_id>')
def delete_item(item_id):
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute("DELETE FROM stores WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('stores'))

@app.route('/export/stores/excel')
def export_stores_excel():
    conn = sqlite3.connect('users.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM stores")
    rows = c.fetchall()
    conn.close()

    # تحويل الصفوف إلى DataFrame
    df = pd.DataFrame(rows, columns=rows[0].keys() if rows else [])

    # تجهيز ملف Excel في الذاكرة
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name="Stores")
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="stores.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

DB_PATH = 'users.db'
# ---------- قاعدة البيانات ----------
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            start_date TEXT,
            end_date TEXT,
            original_price REAL DEFAULT 0,
            raw_material_cost REAL DEFAULT 0,
            hourly_rate REAL DEFAULT 50,
            total_worker_hours REAL DEFAULT 0,
            VorbreitGrundputz REAL DEFAULT 0,
            Grundputz REAL DEFAULT 0,
            vorbreitWeissputz REAL DEFAULT 0,
            WeissputzDecke REAL DEFAULT 0,
            WeissputzWand REAL DEFAULT 0,
            GipserAbrieb REAL DEFAULT 0,
            Constration REAL DEFAULT 0,
            Peplanken REAL DEFAULT 0,
            Nitz REAL DEFAULT 0,
            FassadaAbrieb REAL DEFAULT 0,
            Abtiecken REAL DEFAULT 0,
            Strichen REAL DEFAULT 0
        )
    """)
    conn.commit()
    conn.close()

init_db()

# ---------- صفحة المشاريع ----------
@app.route('/projects', methods=['GET', 'POST'])
def projects():
    conn = get_db_connection()
    c = conn.cursor()

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        start_date = request.form['start_date']
        end_date = request.form['end_date']
        hourly_rate = float(request.form.get('hourly_rate', 50))

        c.execute('''
            INSERT INTO projects (name, description, start_date, end_date, hourly_rate)
            VALUES (?, ?, ?, ?, ?)
        ''', (name, description, start_date, end_date, hourly_rate))

        conn.commit()

    c.execute('SELECT * FROM projects ORDER BY start_date DESC')
    all_projects = c.fetchall()
    conn.close()
    return render_template('projects.html', projects=all_projects)

# ---------- API: جلب المشاريع ----------
@app.route('/api/projects')
def get_projects():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM projects')
    rows = c.fetchall()
    conn.close()

    projects = []
    for row in rows:
        duration = f"{row['start_date']} → {row['end_date']}"
        total_hours = sum([
            row['VorbreitGrundputz'] or 0,
            row['Grundputz'] or 0,
            row['vorbreitWeissputz'] or 0,
            row['WeissputzDecke'] or 0,
            row['WeissputzWand'] or 0,
            row['GipserAbrieb'] or 0,
            row['Constration'] or 0,
            row['Peplanken'] or 0,
            row['Nitz'] or 0,
            row['FassadaAbrieb'] or 0,
            row['Abtiecken'] or 0,
            row['Strichen'] or 0
        ])
        hourly_rate = row['hourly_rate'] or 50
        work_cost = total_hours * hourly_rate
        total_cost = work_cost + (row['raw_material_cost'] or 0)
        profit = (row['original_price'] or 0) - total_cost

        projects.append({
            **dict(row),
            'duration': duration,
            'total_worker_hours': total_hours,
            'work_cost': work_cost,
            'total_cost': total_cost,
            'profit': profit
        })
    return jsonify(projects)

# ---------- API: إضافة مشروع ----------
@app.route('/api/projects', methods=['POST'])
def api_add_project():
    data = request.get_json()
    total_hours = sum([
        data.get('VorbreitGrundputz') or 0,
        data.get('Grundputz') or 0,
        data.get('vorbreitWeissputz') or 0,
        data.get('WeissputzDecke') or 0,
        data.get('WeissputzWand') or 0,
        data.get('GipserAbrieb') or 0,
        data.get('Constration') or 0,
        data.get('Peplanken') or 0,
        data.get('Nitz') or 0,
        data.get('FassadaAbrieb') or 0,
        data.get('Abtiecken') or 0,
        data.get('Strichen') or 0
    ])
    hourly_rate = float(data.get('hourlyRate', 50))

    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO projects (
            name, original_price, raw_material_cost, start_date, end_date,
            VorbreitGrundputz, Grundputz, vorbreitWeissputz, WeissputzDecke,
            WeissputzWand, GipserAbrieb, Constration, Peplanken,
            Nitz, FassadaAbrieb, Abtiecken, Strichen,
            hourly_rate, total_worker_hours
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data.get('name'),
        data.get('originalPrice', 0),
        data.get('rawMaterialCost', 0),
        data.get('startDate'),
        data.get('endDate'),
        data.get('VorbreitGrundputz', 0),
        data.get('Grundputz', 0),
        data.get('vorbreitWeissputz', 0),
        data.get('WeissputzDecke', 0),
        data.get('WeissputzWand', 0),
        data.get('GipserAbrieb', 0),
        data.get('Constration', 0),
        data.get('Peplanken', 0),
        data.get('Nitz', 0),
        data.get('FassadaAbrieb', 0),
        data.get('Abtiecken', 0),
        data.get('Strichen', 0),
        hourly_rate,
        total_hours
    ))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'}), 201

# ---------- API: تعديل مشروع ----------
@app.route('/api/projects/<int:project_id>', methods=['PUT'])
def update_project(project_id):
    data = request.get_json()
    total_hours = sum([
        data.get('VorbreitGrundputz') or 0,
        data.get('Grundputz') or 0,
        data.get('vorbreitWeissputz') or 0,
        data.get('WeissputzDecke') or 0,
        data.get('WeissputzWand') or 0,
        data.get('GipserAbrieb') or 0,
        data.get('Constration') or 0,
        data.get('Peplanken') or 0,
        data.get('Nitz') or 0,
        data.get('FassadaAbrieb') or 0,
        data.get('Abtiecken') or 0,
        data.get('Strichen') or 0
    ])
    hourly_rate = float(data.get('hourlyRate', 50))

    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        UPDATE projects SET
            name=?, original_price=?, raw_material_cost=?,
            start_date=?, end_date=?, VorbreitGrundputz=?, Grundputz=?,
            vorbreitWeissputz=?, WeissputzDecke=?, WeissputzWand=?, GipserAbrieb=?,
            Constration=?, Peplanken=?, Nitz=?, FassadaAbrieb=?, Abtiecken=?,
            Strichen=?, hourly_rate=?, total_worker_hours=?
        WHERE id=?
    ''', (
        data.get('name'),
        data.get('originalPrice', 0),
        data.get('rawMaterialCost', 0),
        data.get('startDate'),
        data.get('endDate'),
        data.get('VorbreitGrundputz', 0),
        data.get('Grundputz', 0),
        data.get('vorbreitWeissputz', 0),
        data.get('WeissputzDecke', 0),
        data.get('WeissputzWand', 0),
        data.get('GipserAbrieb', 0),
        data.get('Constration', 0),
        data.get('Peplanken', 0),
        data.get('Nitz', 0),
        data.get('FassadaAbrieb', 0),
        data.get('Abtiecken', 0),
        data.get('Strichen', 0),
        hourly_rate,
        total_hours,
        project_id
    ))
    conn.commit()
    conn.close()
    return jsonify({'status': 'updated'})

# ---------- API: حذف مشروع ----------
@app.route('/api/projects/<int:project_id>', methods=['DELETE'])
def delete_project(project_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM projects WHERE id=?', (project_id,))
    conn.commit()
    conn.close()
    return '', 204

# ---------- تصدير Excel ----------
@app.route('/export_projects')
def export_projects():
    conn = get_db_connection()
    df = pd.read_sql_query("SELECT * FROM projects", conn)
    conn.close()

    if df.empty:
        return "⚠️ لا توجد بيانات", 404

    # إعادة تسمية الأعمدة بالعربية
    df.rename(columns={
        'name': 'اسم المشروع',
        'description': 'الوصف',
        'start_date': 'تاريخ البداية',
        'end_date': 'تاريخ النهاية',
        'hourly_rate': 'سعر الساعة',
        'original_price': 'السعر الأصلي',
        'raw_material_cost': 'تكلفة المواد',
        'total_worker_hours': 'ساعات العمل الكلية'
    }, inplace=True)

    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name="المشاريع")
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="projects.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


@app.route('/appointments', methods=['GET', 'POST'])
def appointments():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if request.method == 'POST':
        name = request.form.get('name')
        place = request.form.get('place')
        dt = request.form.get('datetime')
        reason = request.form.get('reason', '')
        client_type = 'company'  # يمكنك تعديله حسب الحاجة

        if not name or not place or not dt:
            flash("⚠️ الرجاء تعبئة جميع الحقول بشكل صحيح.", "danger")
        else:
            c.execute("""
                INSERT INTO appointments (client_type, client_name, location, datetime, reason)
                VALUES (?, ?, ?, ?, ?)
            """, (client_type, name, place, dt, reason))
            conn.commit()
            flash("✅ تم حفظ الموعد بنجاح.", "success")
        return redirect(url_for('appointments'))

    # جلب جميع المواعيد
    c.execute("SELECT * FROM appointments ORDER BY datetime ASC")
    rows = c.fetchall()
    appointments_data = []
    now = datetime.now()
    for row in rows:
        appt_dt = datetime.fromisoformat(row[4])
        appointments_data.append({
            'id': row[0],
            'client_type': row[1],
            'name': row[2],
            'place': row[3],
            'display_dt': appt_dt.strftime("%Y-%m-%d %H:%M"),
            'is_past': appt_dt < now,
            'is_soon': now <= appt_dt <= now + timedelta(days=1),
            'reason': row[5]
        })
        


    conn.close()
    return render_template('appointments.html', appointments=appointments_data)


# ====== مسارات تعديل/حذف/تذكير (.ics) للمواعيد ======

def _parse_any_dt(s: str):
    """يحاول تحويل النص من input datetime-local إلى datetime"""
    if not s:
        return None
    s = s.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    # محاولة أخيرة
    try:
        return datetime.fromisoformat(s.replace(" ", "T"))
    except Exception:
        return None

@app.route('/appointments/edit/<int:appt_id>', methods=['GET', 'POST'])
def edit_appointment(appt_id):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        place = request.form.get('place', '').strip()
        dt_str = request.form.get('datetime', '').strip()
        reason = request.form.get('reason', '').strip()
        dt = _parse_any_dt(dt_str)

        if not (name and place and dt):
            conn.close()
            flash("⚠️ الرجاء تعبئة الاسم والمكان والوقت بشكل صحيح.", "danger")
            return redirect(url_for('appointments'))

        # جدولك يستخدم أعمدة: client_name, location, datetime, reason
        cur.execute("""
            UPDATE appointments
            SET client_name = ?, location = ?, datetime = ?, reason = ?
            WHERE id = ?
        """, (name, place, dt.strftime("%Y-%m-%d %H:%M"), reason, appt_id))
        conn.commit()
        conn.close()
        flash("✅ تم تحديث الموعد.", "success")
        return redirect(url_for('appointments'))

    # GET: جلب الموعد لعرضه في النموذج
    cur.execute("SELECT * FROM appointments WHERE id = ?", (appt_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        flash("⚠️ الموعد غير موجود.", "warning")
        return redirect(url_for('appointments'))

    # تجهيز قيم الحقول
    dt = _parse_any_dt(row['datetime'])
    appt = {
        'id': row['id'],
        'name': row['client_name'],
        'place': row['location'],
        'datetime_value': dt.strftime("%Y-%m-%dT%H:%M") if dt else row['datetime'],
        'reason': row['reason'] or ''
    }
    return render_template('edit_appointment.html', appt=appt)

@app.route('/appointments/delete/<int:appt_id>', methods=['POST'])
def delete_appointment(appt_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM appointments WHERE id = ?", (appt_id,))
    conn.commit()
    conn.close()
    flash("🗑️ تم حذف الموعد.", "info")
    return redirect(url_for('appointments'))

@app.route('/appointments/ics/<int:appt_id>')
def appointment_ics(appt_id):
    # جلب الموعد
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM appointments WHERE id = ?", (appt_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        return "Event not found", 404

    # تحويل التاريخ
    dt = _parse_any_dt(row['datetime'])
    if not dt:
        return "Invalid datetime", 400

    # إنشاء محتوى ICS بسيط (ساعة واحدة افتراضيًا)
    dtstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    dtstart = dt.strftime("%Y%m%dT%H%M%S")
    dtend = (dt + timedelta(hours=1)).strftime("%Y%m%dT%H%M%S")
    summary = f"{row['client_name']} - {row['location']}"
    description = (row['reason'] or '').replace("\n", " ")
    location = row['location'] or ''

    ics = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//YourCompany//Appointments//AR\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:appt-{appt_id}@yourapp\r\n"
        f"DTSTAMP:{dtstamp}\r\n"
        f"DTSTART:{dtstart}\r\n"
        f"DTEND:{dtend}\r\n"
        f"SUMMARY:{summary}\r\n"
        f"DESCRIPTION:{description}\r\n"
        f"LOCATION:{location}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )

    return send_file(
        io.BytesIO(ics.encode('utf-8')),
        as_attachment=True,
        download_name=f"appointment_{appt_id}.ics",
        mimetype="text/calendar"
    )
    
@app.route('/warehouses', methods=['GET','POST'])
def warehouses():
    conn = get_db_connection()
    c = conn.cursor()
    if request.method == 'POST':
        item = request.form['item_name']
        qty = int(request.form['quantity'])
        unit = request.form['unit']
        c.execute("INSERT INTO warehouses (item_name, quantity, unit, last_update) VALUES (?, ?, ?, DATE('now'))",
                  (item, qty, unit))
        conn.commit()
    warehouses = c.execute("SELECT * FROM warehouses").fetchall()
    conn.close()
    return render_template("warehouses.html", warehouses=warehouses)

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/accidents")
def accidents():
    conn = get_db_connection()
    accidents = conn.execute("""
        SELECT * FROM accidents ORDER BY accident_date DESC
    """).fetchall()
    conn.close()
    return render_template("accidents.html", accidents=accidents)

@app.route("/add_accident", methods=["POST"])
def add_accident():
    worker_name = request.form.get("worker_name")
    location = request.form.get("location")
    insurance_code = request.form.get("insurance_code")
    hospital_name = request.form.get("hospital_name")
    accident_date = request.form.get("accident_date")
    description = request.form.get("description")
    severity = request.form.get("severity")
    reported_by = session.get("username", "Admin")

    conn = get_db_connection()
    conn.execute("""
        INSERT INTO accidents
        (worker_name, location, insurance_code, hospital_name, accident_date, description, severity, reported_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (worker_name, location, insurance_code, hospital_name, accident_date, description, severity, reported_by))
    conn.commit()
    conn.close()
    flash("✅ Accident added successfully!", "success")
    return redirect(url_for("accidents"))

@app.route("/delete_accident/<int:accident_id>", methods=["POST"])
def delete_accident(accident_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM accidents WHERE id = ?", (accident_id,))
    conn.commit()
    conn.close()
    flash("🗑️ Accident deleted!", "success")
    return redirect(url_for("accidents"))

@app.route('/toggle_language', methods=['POST'])
def toggle_language():
    current = session.get('lang', 'ar')
    session['lang'] = 'en' if current == 'ar' else 'ar'
    return jsonify(lang=session['lang'])

# ======== راوت تبديل اللغة ========
@app.route('/toggle_lang', methods=['POST'])
def toggle_lang():
    current = session.get('lang', 'ar')
    session['lang'] = 'en' if current == 'ar' else 'ar'
    return jsonify(lang=session['lang'])

# ===== تشغيل السيرفر =====



@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    username = session.get('username')
    role = session.get('role')
    return render_template('dashboard.html', username=username, role=role)

import calendar
# -------------------------
# Salaries page route (GET/POST filter)
# -------------------------
@app.route('/salaries', methods=['GET', 'POST'])
@app.route('/salaries_page', methods=['GET', 'POST'])
def salaries_page():
    # demo: simulate admin session if you don't have auth in dev
    # session['role'] = 'admin'  # uncomment for dev if needed
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login')) if 'login' in globals() else "Not authorized", 302

    selected_month = request.form.get('month') or request.args.get('month')
    selected_year = request.form.get('year') or request.args.get('year')
    selected_name = request.form.get('employee_name') or request.args.get('employee_name')

    conn = get_db_connection()

    # ---- total summary ----
    total_query = '''
        SELECT u.username, s.month, s.year,
               SUM(s.total_hours) AS total_hours,
               SUM(s.salary) AS total_salary
        FROM salaries s
        JOIN workers w ON s.worker_id = w.id
        JOIN users u ON w.user_id = u.id
        WHERE 1=1
    '''
    params_total = []
    if selected_month:
        total_query += " AND s.month = ?"
        params_total.append(int(selected_month))
    if selected_year:
        total_query += " AND s.year = ?"
        params_total.append(int(selected_year))
    if selected_name:
        total_query += " AND u.username LIKE ?"
        params_total.append(f"%{selected_name}%")
    total_query += " GROUP BY u.username, s.year, s.month ORDER BY s.year DESC, s.month DESC"
    total_salaries_raw = conn.execute(total_query, params_total).fetchall()

    total_salaries = []
    for r in total_salaries_raw:
        r = dict(r)
        year = int(r['year'])
        month = int(r['month'])
        # working days Mon-Fri
        num_days = sum(1 for i in range(1, calendar.monthrange(year, month)[1]+1)
                       if datetime(year, month, i).weekday() < 5)
        r['mandatory_hours'] = num_days * 8
        total_hours = r['total_hours'] or 0
        total_salary = r['total_salary'] or 0
        r['hourly_rate'] = round(total_salary / total_hours, 2) if total_hours > 0 else 0
        total_salaries.append(r)

    # ---- details ----
    detail_query = '''
        SELECT s.id, u.username, w.project_name, w.work_date, s.worker_id,
               s.month, s.year,
               s.total_hours, s.hourly_rate, s.salary, s.tax, s.notes
        FROM salaries s
        JOIN workers w ON s.worker_id = w.id
        JOIN users u ON w.user_id = u.id
        WHERE 1=1
    '''
    params_detail = []
    if selected_month:
        detail_query += " AND s.month = ?"
        params_detail.append(int(selected_month))
    if selected_year:
        detail_query += " AND s.year = ?"
        params_detail.append(int(selected_year))
    if selected_name:
        detail_query += " AND u.username LIKE ?"
        params_detail.append(f"%{selected_name}%")
    detail_query += " ORDER BY u.username, s.year DESC, s.month DESC, w.work_date ASC"
    salaries_raw = conn.execute(detail_query, params_detail).fetchall()

    # enrich records: day, mandatory_hours, duplicate
    salaries = []
    day_tracker = {}
    for s in salaries_raw:
        s = dict(s)
        work_date = s.get('work_date')
        day = int(work_date.split('-')[2]) if work_date else None
        s['day'] = day
        year = int(s['year'])
        month = int(s['month'])
        num_days = sum(1 for i in range(1, calendar.monthrange(year, month)[1]+1)
                       if datetime(year, month, i).weekday() < 5)
        s['mandatory_hours'] = num_days * 8
        key = (s['username'], year, month)
        if key not in day_tracker:
            day_tracker[key] = []
        s['duplicate'] = day in day_tracker[key]
        day_tracker[key].append(day)
        # ensure tax/notes present
        s['tax'] = s.get('tax') or 0
        s['notes'] = s.get('notes') or ''
        salaries.append(s)

    conn.close()

    return render_template('salaries_page.html',
                           salaries=salaries,
                           total_salaries=total_salaries,
                           selected_month=selected_month,
                           selected_year=selected_year,
                           selected_name=selected_name)

# -------------------------
# Save (update) salaries route -- accept JSON (preferred) or form fallback
# -------------------------
@app.route('/update_salaries', methods=['POST'])
def update_salaries():
    if 'role' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'غير مسموح'}), 403

    conn = get_db_connection()
    try:
        # if JSON payload (AJAX save)
        if request.is_json:
            data = request.get_json()
            items = data.get('salaries', [])
            for item in items:
                sid = int(item.get('id'))
                hours = float(item.get('hours') or 0)
                rate = float(item.get('rate') or 0)
                tax = float(item.get('tax') or 0)
                notes = item.get('notes') or ''
                total_salary = max(0, hours * rate - tax)
                conn.execute('''
                    UPDATE salaries
                    SET total_hours = ?, hourly_rate = ?, tax = ?, salary = ?, notes = ?
                    WHERE id = ?
                ''', (hours, rate, tax, total_salary, notes, sid))
            conn.commit()
            return jsonify({'success': True, 'message': 'تم حفظ التعديلات بنجاح'})
        else:
            # fallback: traditional form submit (keeps backward compatibility)
            salaries_rows = conn.execute('SELECT id FROM salaries').fetchall()
            for r in salaries_rows:
                sid = r['id']
                hours = float(request.form.get(f'hours_{sid}', 0) or 0)
                rate = float(request.form.get(f'rate_{sid}', 0) or 0)
                tax = float(request.form.get(f'tax_{sid}', 0) or 0)
                notes = request.form.get(f'notes_{sid}', '') or ''
                total_salary = max(0, hours * rate - tax)
                conn.execute('''
                    UPDATE salaries
                    SET total_hours = ?, hourly_rate = ?, tax = ?, salary = ?, notes = ?
                    WHERE id = ?
                ''', (hours, rate, tax, total_salary, notes, sid))
            conn.commit()
            return redirect(url_for('salaries_page'))
    except Exception as e:
        conn.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        conn.close()

# -------------------------
# delete and export routes (kept from your code)
# -------------------------
@app.route('/delete_salary/<int:salary_id>', methods=['DELETE'])
def delete_salary(salary_id):
    if 'role' not in session or session['role'] != 'admin':
        return jsonify({'success': False, 'message': 'غير مسموح'}), 403
    conn = get_db_connection()
    conn.execute("DELETE FROM salaries WHERE id = ?", (salary_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'تم حذف الصف بنجاح ✅'})

@app.route('/export_salaries_excel')
def export_salaries_excel():
    conn = get_db_connection()
    df = pd.read_sql_query('SELECT * FROM salaries', conn)
    conn.close()
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Salaries')
    output.seek(0)
    return send_file(output, download_name="salaries.xlsx", as_attachment=True)

@app.route('/workers_summary')
def workers_summary():
    conn = get_db_connection()
    workers = conn.execute('''
        SELECT w.id, w.project_name, w.project_code, w.work_date, 
               w.hours_worked, w.work_type, w.car_number, w.notes,
               u.username AS name
        FROM workers w
        JOIN users u ON u.id = w.user_id
        ORDER BY w.work_date DESC
    ''').fetchall()
    conn.close()
    return render_template('workers_summary.html', workers=workers)
@app.route('/delete_work_summary/<int:work_id>')
def delete_work_summary(work_id):
    # تأكد أن المستخدم مسجل دخول
    if 'role' not in session or session['role'] not in ['admin', 'manager']:
        return redirect(url_for('login'))

    conn = get_db_connection()
    conn.execute("DELETE FROM workers WHERE id = ?", (work_id,))
    conn.commit()
    conn.close()
    flash("🗑️ تم حذف السجل بنجاح.", "success")
    return redirect(url_for('workers_summary'))

@app.route('/update_manager_notes/<int:worker_id>', methods=['POST'])
def update_manager_notes(worker_id):
    notes = request.form['manager_notes']
    conn = get_db_connection()
    conn.execute("UPDATE workers SET manager_notes = ? WHERE id = ?", (notes, worker_id))
    conn.commit()
    conn.close()
    return redirect(url_for('workers_summary'))


def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_conn()
    c = conn.cursor()
    # جدول الخطط اليومية
    c.execute("""
    CREATE TABLE IF NOT EXISTS daily_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        plan_date TEXT NOT NULL,       -- YYYY-MM-DD
        objekt TEXT,
        arbeiter TEXT,
        arbeitsgattung TEXT,
        material TEXT,
        anwsh TEXT,
        bus TEXT,
        nummer33 TEXT
    );
    """)
    conn.commit()
    conn.close()

# تهيئة قاعدة البيانات عند التشغيل
init_db()


@app.route("/")
def index():
    # إعادة التوجيه إلى صفحة الخطة مع تاريخ اليوم
    today = datetime.now().strftime("%Y-%m-%d")
    return redirect(url_for("daily_plan", date=today))


@app.route("/daily_plan")
def daily_plan():
    """
    صفحة الخطة. ?date=YYYY-MM-DD
    إذا لم يُحدد التاريخ، نعرض اليوم.
    """
    date = request.args.get("date", datetime.now().strftime("%Y-%m-%d"))
    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM daily_plans WHERE plan_date = ? ORDER BY id", (date,)).fetchall()
    conn.close()
    # نحول إلى قائمة dicts لسهولة التعامل في Jinja
    items = [dict(r) for r in rows]
    return render_template("daily_plan.html", plan_date=date, items=items)


@app.route("/save_plan", methods=["POST"])
def save_plan():
    """
    يتلقى JSON:
    {
      "date": "YYYY-MM-DD",
      "rows": [
         {"objekt":"...","arbeiter":"...","arbeitsgattung":"...","material":"...","anwsh":"...","bus":"...","nummer33":"..."},
         ...
      ]
    }
    يقوم بحذف أي سجلات لنفس التاريخ ثم إدخال السطور الجديدة.
    """
    data = request.get_json()
    if not data:
        return jsonify({"success": False, "message": "No JSON provided"}), 400

    plan_date = data.get("date")
    rows = data.get("rows", [])

    if not plan_date:
        return jsonify({"success": False, "message": "No date provided"}), 400

    conn = get_db_conn()
    c = conn.cursor()
    try:
        # حذف السجلات القديمة لذلك التاريخ
        c.execute("DELETE FROM daily_plans WHERE plan_date = ?", (plan_date,))
        # إدراج الصفوف الجديدة
        for r in rows:
            c.execute("""
                INSERT INTO daily_plans 
                (plan_date, objekt, arbeiter, arbeitsgattung, material, anwsh, bus, nummer33)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                plan_date,
                r.get("objekt", "").strip(),
                r.get("arbeiter", "").strip(),
                r.get("arbeitsgattung", "").strip(),
                r.get("material", "").strip(),
                r.get("anwsh", "").strip(),
                r.get("bus", "").strip(),
                r.get("nummer33", "").strip()
            ))
        conn.commit()
        return jsonify({"success": True, "message": "Plan saved"})
    except Exception as e:
        conn.rollback()
        return jsonify({"success": False, "message": str(e)}), 500
    finally:
        conn.close()


@app.route("/export_plan")
def export_plan():
    """
    تصدير XLSX من قاعدة البيانات للتاريخ المطلوب:
    ?date=YYYY-MM-DD
    """
    date = request.args.get("date")
    if not date:
        return "Date required", 400

    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM daily_plans WHERE plan_date = ? ORDER BY id", (date,)).fetchall()
    conn.close()

    # إنشاء ملف Excel باستخدام openpyxl مع بعض التنسيقات
    wb = Workbook()
    ws = wb.active
    ws.title = "Tagesplan"

    # إعداد أنماط
    bold = Font(bold=True, size=14)
    header_fill = PatternFill("solid", fgColor="6A11CB")  # بنفسجي
    header_font = Font(bold=True, color="FFFFFF")
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    border = Border(left=Side(style="thin"), right=Side(style="thin"), top=Side(style="thin"), bottom=Side(style="thin"))

    # شعار و عنوان
    ws.merge_cells("A1:G1")
    ws["A1"] = "FASOGIPS AG"
    ws["A1"].font = Font(bold=True, size=18, color="FFFFFF")
    ws["A1"].fill = PatternFill("solid", fgColor="4e54c8")
    ws["A1"].alignment = center

    ws.merge_cells("A2:G2")
    ws["A2"] = f"TAGESPLAN - {date}"
    ws["A2"].font = Font(bold=True, size=12, color="FFFFFF")
    ws["A2"].fill = PatternFill("solid", fgColor="6a11cb")
    ws["A2"].alignment = center

    # صف رؤوس الجدول (A4..G4)
    headers = ["OBJEKT", "ARBEITER", "ARBEITSGATTUNG", "MATERIAL", "ANWsH", "BUS"]
    start_row = 4
    for col_idx, h in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=col_idx, value=h)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center
        cell.border = border

    # إضافة الصفوف
    row_idx = start_row + 1
    for r in rows:
        ws.cell(row=row_idx, column=1, value=r["objekt"])
        ws.cell(row=row_idx, column=2, value=r["arbeiter"])
        ws.cell(row=row_idx, column=3, value=r["arbeitsgattung"])
        ws.cell(row=row_idx, column=4, value=r["material"])
        ws.cell(row=row_idx, column=5, value=r["anwsh"])
        ws.cell(row=row_idx, column=6, value=r["bus"])
        
        # تنسيق كل خلية بالحدود
        for col in range(1, 7):
            c = ws.cell(row=row_idx, column=col)
            c.border = border
            c.alignment = Alignment(wrap_text=True, vertical="top")
        row_idx += 1

    # ضبط عرض الأعمدة تقريبيًا
    widths = [30, 25, 40, 20, 18, 8]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=start_row, column=i).column_letter].width = w

    # حفظ الملف في بايت وإرساله
    bio = io.BytesIO()
    wb.save(bio)
    bio.seek(0)
    filename = f"Tagesplan_{date}.xlsx"
    return send_file(bio, as_attachment=True, download_name=filename, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# إعادة تعيين كلمة السر لأي مستخدم
@app.route('/reset_password/<int:user_id>', methods=['POST'])
def reset_password(user_id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    conn = get_db_connection()
    c = conn.cursor()
    try:
        # كلمة السر الافتراضية الجديدة (يمكنك جعلها عشوائية)
        new_password = "123456"
        hashed_password = generate_password_hash(new_password)
        c.execute("UPDATE users SET password=? WHERE id=?", (hashed_password, user_id))
        conn.commit()
        flash(f"✅ تم إعادة تعيين كلمة السر للمستخدم إلى: {new_password}", "success")
    finally:
        conn.close()
    return redirect(url_for('manage_users'))

from flask import flash, redirect, url_for, render_template
# 🔑 Passwort ändern
@app.route("/change_password", methods=["POST"])
@login_required
def change_password():
    current = request.form.get("current_password", "").strip()
    new = request.form.get("new_password", "").strip()
    confirm = request.form.get("confirm_password", "").strip()

    user_id = session.get("user_id")
    if not user_id:
        flash("⚠️ Bitte zuerst anmelden.", "warning")
        return redirect(url_for("login"))

    conn = get_db_connection()
    c = conn.cursor()
    try:
        user = c.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            flash("⚠️ Benutzer existiert nicht.", "danger")
            return redirect(url_for("login"))

        if not check_password_hash(user["password"], current):
            flash("⚠️ Das aktuelle Passwort ist falsch.", "danger")
            return redirect(url_for("page1_worker", pw_status="error"))

        if new != confirm:
            flash("⚠️ Neue Passwörter stimmen nicht überein.", "danger")
            return redirect(url_for("page1_worker", pw_status="error"))

        hashed = generate_password_hash(new)
        c.execute("UPDATE users SET password = ? WHERE id = ?", (hashed, user_id))
        conn.commit()
        flash("✅ Passwort erfolgreich geändert.", "success")
        return redirect(url_for("page1_worker", pw_status="success"))
    finally:
        conn.close()


# صفحة عرض جميع سجلات الشاحنات
@app.route('/trucks')
def trucks():
    conn = get_db_connection()
    fuel_records = conn.execute("SELECT * FROM fuel").fetchall()
    service_records = conn.execute("SELECT * FROM service").fetchall()
    conn.close()
    return render_template('trucks.html', fuel_records=fuel_records, service_records=service_records)


# ====== وقود ======

@app.route('/fuel/add', methods=['GET', 'POST'])
def add_fuel():
    if request.method == 'POST':
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("""
            INSERT INTO fuel (worker_name, truck_name, truck_number, plate_number, visa_number, date, fuel_qty, amount, km)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            request.form['worker_name'],
            request.form['truck_name'],
            request.form['truck_number'],
            request.form['plate_number'],
            request.form['visa_number'],
            request.form['date'],
            request.form['fuel_qty'],
            request.form['amount'],
            request.form['km']
        ))
        conn.commit()
        conn.close()
        return redirect(url_for('trucks'))
    return render_template('edit_fuel.html', fuel=None)


@app.route('/fuel/edit/<int:id>', methods=['GET', 'POST'])
def edit_fuel(id):
    conn = get_db_connection()
    fuel = conn.execute("SELECT * FROM fuel WHERE id = ?", (id,)).fetchone()
    if request.method == 'POST':
        conn.execute("""
            UPDATE fuel
            SET worker_name=?, truck_name=?, truck_number=?, plate_number=?, visa_number=?, date=?, fuel_qty=?, amount=?, km=?
            WHERE id=?
        """, (
            request.form['worker_name'],
            request.form['truck_name'],
            request.form['truck_number'],
            request.form['plate_number'],
            request.form['visa_number'],
            request.form['date'],
            request.form['fuel_qty'],
            request.form['amount'],
            request.form['km'],
            id
        ))
        conn.commit()
        conn.close()
        return redirect(url_for('trucks'))
    conn.close()
    return render_template('edit_fuel.html', fuel=fuel)


@app.route('/fuel/delete/<int:id>')
def delete_fuel(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM fuel WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('trucks'))


# ====== صرفيس ======

@app.route('/service/add', methods=['GET', 'POST'])
def add_service():
    if request.method == 'POST':
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("""
            INSERT INTO service (truck_name, last_service, next_control, brakes, oil, tires, body, highway_card, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            request.form['truck_name'],
            request.form['last_service'],
            request.form['next_control'],
            request.form['brakes'],
            request.form['oil'],
            request.form['tires'],
            request.form['body'],
            request.form['highway_card'],
            request.form['notes']
        ))
        conn.commit()
        conn.close()
        return redirect(url_for('trucks'))
    return render_template('edit_service.html', service=None)


@app.route('/service/edit/<int:id>', methods=['GET', 'POST'])
def edit_service(id):
    conn = get_db_connection()
    service = conn.execute("SELECT * FROM service WHERE id = ?", (id,)).fetchone()
    if request.method == 'POST':
        conn.execute("""
            UPDATE service
            SET truck_name=?, last_service=?, next_control=?, brakes=?, oil=?, tires=?, body=?, highway_card=?, notes=?
            WHERE id=?
        """, (
            request.form['truck_name'],
            request.form['last_service'],
            request.form['next_control'],
            request.form['brakes'],
            request.form['oil'],
            request.form['tires'],
            request.form['body'],
            request.form['highway_card'],
            request.form['notes'],
            id
        ))
        conn.commit()
        conn.close()
        return redirect(url_for('trucks'))
    conn.close()
    return render_template('edit_service.html', service=service)


@app.route('/service/delete/<int:id>')
def delete_service(id):
    conn = get_db_connection()
    conn.execute("DELETE FROM service WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('trucks'))


# ===== إدارة مواد الخام =====
@app.route('/raw_materials', methods=['GET', 'POST'])
def raw_materials():
    conn = get_db_connection()
    if request.method == 'POST':
        name = request.form['name']
        unit = request.form.get('unit', '')
        quantity = float(request.form.get('quantity', 0))
        price = float(request.form.get('price', 0))
        store = request.form.get('store', '')
        paid = int(request.form.get('paid', 0))
        payment_date = request.form.get('payment_date', '')

        date_added = datetime.now().strftime('%Y-%m-%d')
        conn.execute('''
            INSERT INTO raw_materials (name, unit, quantity, price, store, paid, payment_date, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name, unit, quantity, price, store, paid, payment_date, date_added))
        conn.commit()

    materials = conn.execute("SELECT * FROM raw_materials").fetchall()
    conn.close()

    total_unpaid = sum(m['price'] for m in materials if m['paid'] == 0)
    return render_template('raw_materials.html', materials=materials, total_unpaid=total_unpaid)

# ===== حذف مادة خام =====
@app.route('/raw_materials/delete/<int:material_id>')
def delete_material(material_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM raw_materials WHERE id=?", (material_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('raw_materials'))

# ===== تعديل مادة خام =====
@app.route('/raw_materials/edit/<int:material_id>', methods=['GET', 'POST'])
def edit_material(material_id):
    conn = get_db_connection()
    material = conn.execute("SELECT * FROM raw_materials WHERE id=?", (material_id,)).fetchone()
    if not material:
        return "المادة غير موجودة", 404

    if request.method == 'POST':
        name = request.form['name']
        unit = request.form.get('unit', '')
        quantity = float(request.form.get('quantity', 0))
        price = float(request.form.get('price', 0))
        store = request.form.get('store', '')
        paid = int(request.form.get('paid', 0))
        payment_date = request.form.get('payment_date', '')

        conn.execute('''
            UPDATE raw_materials
            SET name=?, unit=?, quantity=?, price=?, store=?, paid=?, payment_date=?
            WHERE id=?
        ''', (name, unit, quantity, price, store, paid, payment_date, material_id))
        conn.commit()
        return redirect(url_for('raw_materials'))

    conn.close()
    return render_template('edit_material.html', material=material)
@app.route('/export_materials')
def export_materials():
    import pandas as pd
    conn = sqlite3.connect('users.db')
    df = pd.read_sql_query("SELECT * FROM raw_materials", conn)
    conn.close()

    file_path = "raw_materials.xlsx"
    df.to_excel(file_path, index=False)

    from flask import send_file
    return send_file(file_path, as_attachment=True)
# صفحة عرض كل الإجازات للمدير
@app.route('/page_leave')
def page_leave():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('login'))

    conn = get_db_connection()
    leaves = conn.execute("SELECT l.*, u.username FROM leaves l JOIN users u ON l.user_id = u.id").fetchall()
    conn.close()

    # حساب الأيام القادمة، مثال:
    from datetime import datetime, timedelta
    leaves_list = []
    for leave in leaves:
        is_upcoming = datetime.strptime(leave['date_from'], "%Y-%m-%d") <= datetime.now() + timedelta(days=7)
        leaves_list.append({**dict(leave), 'is_upcoming': is_upcoming})

    return render_template("page_leave.html", leaves=leaves_list)

@app.route('/delete_leave_admin/<int:leave_id>')
def delete_leave_admin(leave_id):  # ← نفس الاسم هنا
    ...

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if session.get('role') != 'admin':
        return "⚠️ لا تملك صلاحية الوصول لهذه الصفحة", 403

    conn = get_db_connection()
    conn.execute("DELETE FROM leaves WHERE id = ?", (leave_id,))
    conn.commit()
    conn.close()

    return redirect(url_for('page_leave'))  # المدير يبقى في صفحة المدير




@app.route("/maps")
def maps():
    return render_template("maps.html")
from flask import render_template

@app.route('/projects-chart')
def projects_chart():
    return render_template('projects-chart.html')

# ✅ إدارة المخزون الداخلي
@app.route('/internal_inventory')
def internal_inventory():
    return render_template('internal_inventory.html')

# ✅ الصفحات الفرعية لإدارة المخزون الداخلي

def get_db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_conn()
    c = conn.cursor()
   # ✅ جدول الملابس الجديد
    c.execute("""
    CREATE TABLE IF NOT EXISTS clothes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        worker TEXT NOT NULL,
        date TEXT NOT NULL,
        size TEXT NOT NULL,
        item TEXT NOT NULL
    );
    """)
    
    # ✅ إضافة الحقل count إذا لم يكن موجود
    try:
        c.execute("ALTER TABLE clothes ADD COLUMN count INTEGER DEFAULT 1")
    except sqlite3.OperationalError:
        # الحقل موجود مسبقًا
        pass

    # ✅ إضافة الحقل notes إذا لم يكن موجود
    try:
        c.execute("ALTER TABLE clothes ADD COLUMN notes TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass
    conn.commit()
    conn.close()

# تهيئة قاعدة البيانات عند التشغيل
init_db()


# ✅ صفحة الملابس
@app.route('/clothes')
def clothes():
    return render_template('clothes.html')

# ✅ API: جلب كل السجلات
@app.route('/api/clothes', methods=['GET'])
def get_clothes():
    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM clothes").fetchall()  # تأكد أن fetchall() يأخذ كل الحقول
    conn.close()
    return jsonify([dict(r) for r in rows])

# ✅ API: إضافة سجل
@app.route('/api/clothes', methods=['POST'])
def add_clothes():
    data = request.json
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO clothes (worker, date, size, item, count, notes) VALUES (?,?,?,?,?,?)",
        (
            data['worker'],
            data['date'],
            data['size'],
            data['item'],
            data.get('count', 1),   # العدد
            data.get('notes', '')   # الملاحظات
        )
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

# ✅ API: تعديل سجل
@app.route('/api/clothes/<int:id>', methods=['PUT'])
def update_clothes(id):
    data = request.json
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute(
        "UPDATE clothes SET worker=?, date=?, size=?, item=?, count=?, notes=? WHERE id=?",
        (
            data['worker'],
            data['date'],
            data['size'],
            data['item'],
            data.get('count', 1),
            data.get('notes', ''),
            id
        )
    )
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

# ✅ API: حذف سجل
@app.route('/api/clothes/<int:id>', methods=['DELETE'])
def delete_clothes(id):
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("DELETE FROM clothes WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})


@app.route('/machines')
def machines():
    return render_template('machines.html')


# ✅ جداول الماكينات
def init_db():
    conn = get_db_conn()
    c = conn.cursor()

    # 📦 جدول المشتريات
    c.execute("""
    CREATE TABLE IF NOT EXISTS machines_purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        type TEXT NOT NULL,
        code TEXT,
        count INTEGER DEFAULT 1,
        price REAL DEFAULT 0,
        date TEXT NOT NULL,
        notes TEXT
    )
    """)

    # ⚠️ جدول الأعطال
    c.execute("""
    CREATE TABLE IF NOT EXISTS machines_faults (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        type TEXT NOT NULL,
        code TEXT,
        count INTEGER DEFAULT 1,
        date TEXT NOT NULL,
        notes TEXT
    )
    """)

    # 👷 جدول الاستعمال
    c.execute("""
    CREATE TABLE IF NOT EXISTS machines_usage (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        worker TEXT NOT NULL,
        name TEXT NOT NULL,
        type TEXT NOT NULL,
        count INTEGER DEFAULT 1,
        date TEXT NOT NULL,
        status TEXT CHECK(status IN ('استلام','ترجيع')) NOT NULL,
        notes TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ===========================
# 📦 API: المشتريات
# ===========================
@app.route('/api/purchases', methods=['GET'])
def get_purchases():
    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM machines_purchases ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/purchases', methods=['POST'])
def add_purchase():
    data = request.json
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("""INSERT INTO machines_purchases 
        (name, type, code, count, price, date, notes) 
        VALUES (?,?,?,?,?,?,?)""",
        (data['name'], data['type'], data.get('code',''), data.get('count',1),
         data.get('price',0), data['date'], data.get('notes','')))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/purchases/<int:id>', methods=['PUT'])
def update_purchase(id):
    data = request.json
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("""UPDATE machines_purchases SET 
        name=?, type=?, code=?, count=?, price=?, date=?, notes=? WHERE id=?""",
        (data['name'], data['type'], data.get('code',''), data.get('count',1),
         data.get('price',0), data['date'], data.get('notes',''), id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/purchases/<int:id>', methods=['DELETE'])
def delete_purchase(id):
    conn = get_db_conn()
    conn.execute("DELETE FROM machines_purchases WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})


# ===========================
# ⚠️ API: الأعطال
# ===========================
@app.route('/api/faults', methods=['GET'])
def get_faults():
    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM machines_faults ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/faults', methods=['POST'])
def add_fault():
    data = request.json
    conn = get_db_conn()
    conn.execute("""INSERT INTO machines_faults 
        (name, type, code, count, date, notes) 
        VALUES (?,?,?,?,?,?)""",
        (data['name'], data['type'], data.get('code',''), data.get('count',1),
         data['date'], data.get('notes','')))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/faults/<int:id>', methods=['PUT'])
def update_fault(id):
    data = request.json
    conn = get_db_conn()
    conn.execute("""UPDATE machines_faults SET 
        name=?, type=?, code=?, count=?, date=?, notes=? WHERE id=?""",
        (data['name'], data['type'], data.get('code',''), data.get('count',1),
         data['date'], data.get('notes',''), id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/faults/<int:id>', methods=['DELETE'])
def delete_fault(id):
    conn = get_db_conn()
    conn.execute("DELETE FROM machines_faults WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})


# ===========================
# 👷 API: الاستعمال
# ===========================
@app.route('/api/usages', methods=['GET'])
def get_usages():
    conn = get_db_conn()
    rows = conn.execute("SELECT * FROM machines_usage ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/api/usages', methods=['POST'])
def add_usage():
    data = request.json
    conn = get_db_conn()
    conn.execute("""INSERT INTO machines_usage 
        (worker, name, type, count, date, status, notes) 
        VALUES (?,?,?,?,?,?,?)""",
        (data['worker'], data['name'], data['type'], data.get('count',1),
         data['date'], data['status'], data.get('notes','')))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/usages/<int:id>', methods=['PUT'])
def update_usage(id):
    data = request.json
    conn = get_db_conn()
    conn.execute("""UPDATE machines_usage SET 
        worker=?, name=?, type=?, count=?, date=?, status=?, notes=? WHERE id=?""",
        (data['worker'], data['name'], data['type'], data.get('count',1),
         data['date'], data['status'], data.get('notes',''), id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/usages/<int:id>', methods=['DELETE'])
def delete_usage(id):
    conn = get_db_conn()
    conn.execute("DELETE FROM machines_usage WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/building_management')
def building_management():
    return render_template('building_management.html')

@app.route('/mulda')
def mulda():
    return render_template('mulda.html')





@app.route('/hours_extra')
@login_required
def hours_extra():
    # فلترة بالشهر واسم العامل
    month = request.args.get('month', type=int)
    worker = request.args.get('worker')

    conn = get_db_conn()

    # جلب الساعات الإضافية من جدول workers
    query = """
        SELECT u.username, w.work_date AS date,
               CASE WHEN w.hours_worked > 8 THEN w.hours_worked - 8 ELSE 0 END AS hours,
               w.notes
        FROM workers w
        JOIN users u ON u.id = w.user_id
        WHERE 1=1
    """
    params = []

    # فلترة حسب الشهر إذا محدد
    if month:
        query += " AND strftime('%m', w.work_date) = ?"
        params.append(f"{month:02d}")

    # فلترة حسب العامل إذا محدد
    if worker:
        query += " AND u.username = ?"
        params.append(worker)

    query += " ORDER BY w.work_date ASC"

    extra = conn.execute(query, params).fetchall()

    # جلب قائمة جميع العاملين لفلترة dropdown
    workers = [row['username'] for row in conn.execute("SELECT username FROM users WHERE role='worker'").fetchall()]

    conn.close()

    return render_template("hours_extra.html", extra=extra, workers=workers)

# ✅ Route جديد لزر Arbeiten zur Regie
# ✅ عرض الأعمال

def init_db():
    conn = get_db_conn()
    c = conn.cursor()

    # جدول regie_work
    c.execute("""
    CREATE TABLE IF NOT EXISTS regie_work (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kunde TEXT NOT NULL,
        mitarbeiter TEXT NOT NULL,
        work_type TEXT NOT NULL,
        materialien TEXT,
        hours REAL NOT NULL,
        rate REAL NOT NULL,
        notes TEXT,
        date_created TEXT NOT NULL
    )
    """)
    conn.commit()
    conn.close()

init_db()

# ----------------------------
# Route عرض + إضافة الأعمال
# ----------------------------
@app.route("/regie-work", methods=["GET", "POST"])
def regie_work():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_conn()
    cur = conn.cursor()

    if request.method == "POST":
        kunde = request.form["kunde"]
        mitarbeiter = request.form["mitarbeiter"]
        work_type = request.form["workType"]
        materialien = request.form.get("materialien", "")
        hours = float(request.form["hours"])
        rate = float(request.form["rate"])
        notes = request.form.get("notes", "")
        date_created = datetime.now().strftime("%Y-%m-%d")

        cur.execute("""
            INSERT INTO regie_work (kunde, mitarbeiter, work_type, materialien, hours, rate, notes, date_created)
            VALUES (?,?,?,?,?,?,?,?)
        """, (kunde, mitarbeiter, work_type, materialien, hours, rate, notes, date_created))
        conn.commit()

        return redirect(url_for("regie_work"))

    rows = conn.execute("SELECT * FROM regie_work ORDER BY date_created DESC").fetchall()
    conn.close()

    return render_template("regie_work.html", works=rows)

# ----------------------------
# API: حذف سجل
# ----------------------------
@app.route('/api/regie/<int:id>', methods=['DELETE'])
def api_delete_regie(id):
    conn = get_db_conn()
    conn.execute("DELETE FROM regie_work WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return jsonify({"status":"success"})

# ----------------------------
# مثال تسجيل دخول (اختياري)
# ----------------------------
@app.route('/login', methods=['GET','POST'])
def login_page():
    if request.method=="POST":
        session['user_id']=1
        session['role']='admin'
        return redirect(url_for('regie_work'))
    return "<form method='post'><button>Login</button></form>"


# -------------------------
# Arbeitszeitkontrolle (ساعات العمل)
# -------------------------
@app.route("/arbeitszeitkontrolle", methods=["GET", "POST"])
def arbeitszeitkontrolle():
    selected_name = request.args.get("employee_name")
    selected_month = request.args.get("month", type=int)
    selected_year = request.args.get("year", type=int)

    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("SELECT username FROM users WHERE role='worker'")
    users = [row["username"] for row in cur.fetchall()]
    conn.close()

    days_in_month = 0
    weekdays = {}
    days_hours = {}

    total_hours = 0
    mandatory_hours = 0
    diff_hours = 0

    # ⚠️ تعريف متغيرات السنة مسبقًا لتجنب UndefinedError
    year_required_hours = {m:0 for m in range(1,13)}
    year_total_hours = {m:0 for m in range(1,13)}
    year_diff_hours = {m:0 for m in range(1,13)}

    if selected_month and selected_year:
        days_in_month = calendar.monthrange(selected_year, selected_month)[1]
        for d in range(1, days_in_month+1):
            weekdays[d] = calendar.weekday(selected_year, selected_month, d)

        if selected_name:
            conn = get_db_conn()
            query = """
                SELECT strftime('%d', w.work_date) as day, w.hours_worked
                FROM workers w
                JOIN users u ON w.user_id = u.id
                WHERE u.username = ?
                  AND strftime('%m', w.work_date) = ?
                  AND strftime('%Y', w.work_date) = ?
            """
            rows = conn.execute(query, (selected_name, f"{selected_month:02d}", str(selected_year))).fetchall()
            conn.close()

            days_hours = {int(r["day"]): r["hours_worked"] for r in rows}
            total_hours = sum(days_hours.values())
            workdays = sum(1 for d in range(1, days_in_month+1) if weekdays[d] != 6)
            mandatory_hours = workdays * 8
            diff_hours = total_hours - mandatory_hours

            # === حساب السنة كاملة ===
            for month in range(1,13):
                dim = calendar.monthrange(selected_year, month)[1]
                conn = get_db_conn()
                rows_month = conn.execute("""
                    SELECT strftime('%d', w.work_date) as day, w.hours_worked
                    FROM workers w
                    JOIN users u ON w.user_id = u.id
                    WHERE u.username=? AND strftime('%m', w.work_date)=? AND strftime('%Y', w.work_date)=?
                """, (selected_name, f"{month:02d}", str(selected_year))).fetchall()
                conn.close()
                dh = {int(r["day"]): r["hours_worked"] for r in rows_month}
                year_total_hours[month] = sum(dh.values())
                year_required_hours[month] = sum(8 for d in range(1, dim+1) if calendar.weekday(selected_year, month, d) != 6)
                year_diff_hours[month] = year_total_hours[month] - year_required_hours[month]

    return render_template(
        "arbeitszeitkontrolle.html",
        users=users,
        selected_name=selected_name,
        selected_month=selected_month,
        selected_year=selected_year,
        days_in_month=days_in_month,
        weekdays=weekdays,
        days_hours=days_hours,
        total_hours=total_hours,
        mandatory_hours=mandatory_hours,
        diff_hours=diff_hours,
        year_required_hours=year_required_hours,
        year_total_hours=year_total_hours,
        year_diff_hours=year_diff_hours
    )


@app.route("/update_employee_hours", methods=["POST"])
def update_employee_hours():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 403
    data = request.get_json()
    name = data.get("name")
    month = int(data.get("month"))
    year = int(data.get("year"))
    hours_dict = data.get("hours", {})

    conn = get_db_conn()
    try:
        # احصل على worker_id
        rows = conn.execute("SELECT w.id FROM workers w JOIN users u ON w.user_id=u.id WHERE u.username=? AND strftime('%m', w.work_date)=? AND strftime('%Y', w.work_date)=?",
                            (name, f"{month:02d}", str(year))).fetchall()
        worker_ids = [r["id"] for r in rows]

        for day_str, hours in hours_dict.items():
            day = int(day_str)
            for wid in worker_ids:
                # تحقق من وجود السجل
                exists = conn.execute("SELECT id FROM workers WHERE id=? AND work_date=?", (wid, f"{year}-{month:02d}-{day:02d}")).fetchone()
                if exists:
                    conn.execute("UPDATE workers SET hours_worked=? WHERE id=? AND work_date=?", (hours, wid, f"{year}-{month:02d}-{day:02d}"))
                else:
                    # أضف سجل جديد إذا لم يكن موجود
                    conn.execute("INSERT INTO workers (user_id, work_date, hours_worked) VALUES ((SELECT id FROM users WHERE username=?), ?, ?)",
                                 (name, f"{year}-{month:02d}-{day:02d}", hours))
        conn.commit()
        return jsonify({"success": True})
    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        conn.close()


# -------------------------
# API لإرجاع أيام العمل (بيانات تجريبية مؤقتًا)
# -------------------------
@app.route("/get_employee_days", methods=["GET"])
def get_employee_days():
    if 'user_id' not in session:
        return jsonify({"error": "غير مسموح"}), 403

    name = request.args.get("name")
    month = request.args.get("month")
    year = request.args.get("year")

    if not all([name, month, year]):
        return jsonify({"error": "البيانات ناقصة"}), 400

    conn = get_db_conn()  # ✅ استخدم get_db_conn
    query = """
        SELECT strftime('%d', w.work_date) as day, w.hours_worked
        FROM workers w
        JOIN users u ON w.user_id = u.id
        WHERE u.username = ?
          AND strftime('%m', w.work_date) = ?
          AND strftime('%Y', w.work_date) = ?
    """
    rows = conn.execute(query, (name, f"{int(month):02d}", str(year))).fetchall()
    conn.close()

    days_hours = {int(r['day']): r['hours_worked'] for r in rows}
    return jsonify({"days_hours": days_hours})



@app.route("/alle_rechnungen")
def alle_rechnungen():
    return render_template("alle_rechnungen.html")

@app.route("/save_excel", methods=["POST"])
def save_excel():
    import calendar
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from io import BytesIO
    from flask import send_file, request

    employee = request.form["employee"]
    month = int(request.form["month"])
    year = int(request.form["year"])

    # حساب عدد الأيام في الشهر
    days_in_month = calendar.monthrange(year, month)[1]

    # جلب بيانات ساعات العمل من قاعدة البيانات
    conn = get_db_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT strftime('%d', w.work_date) AS day, w.hours_worked
        FROM workers w
        JOIN users u ON w.user_id = u.id
        WHERE u.username=? AND strftime('%m', w.work_date)=? AND strftime('%Y', w.work_date)=?
    """, (employee, f"{month:02d}", str(year)))
    rows = cur.fetchall()
    conn.close()

    # تحويل البيانات إلى قاموس: اليوم -> الساعات
    days_hours = {int(r[0]): r[1] for r in rows}

    # إنشاء ملف Excel
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Arbeitszeitkontrolle"

    # === 🧭 تنسيق رأس الصفحة بالألمانية ===
    ws["A1"] = "👤 Mitarbeiter"
    ws["B1"] = employee
    ws["A2"] = "📅 Monat"
    ws["B2"] = f"{month:02d}"
    ws["A3"] = "📆 Jahr"
    ws["B3"] = year

    total_hours = sum(days_hours.values())
    required_hours = sum(8 for d in range(1, days_in_month + 1) if calendar.weekday(year, month, d) < 6)
    diff_hours = total_hours - required_hours

    ws["A4"] = "📌 Sollstunden"
    ws["B4"] = required_hours
    ws["A5"] = "⏱ Gearbeitete Stunden"
    ws["B5"] = total_hours
    ws["A6"] = "⚖️ Differenz"
    ws["B6"] = diff_hours

    # === 🧩 تنسيق الصفوف الأولى ===
    for row in range(1, 7):
        ws[f"A{row}"].font = Font(bold=True)
        ws[f"A{row}"].alignment = Alignment(horizontal="right")

    # === 🧮 كتابة الأيام والأرقام بجانب بعض ===
    start_row = 8
    ws.cell(row=start_row, column=1, value="Tag")  # الأيام
    for day in range(1, days_in_month + 1):
        ws.cell(row=start_row, column=day + 1, value=day)

    # صف القيم (الساعات)
    ws.cell(row=start_row + 1, column=1, value="Stunden")
    for day in range(1, days_in_month + 1):
        ws.cell(row=start_row + 1, column=day + 1, value=days_hours.get(day, 0))

    # === 🎨 تلوين يوم الأحد بالأحمر ===
    red_fill = PatternFill(start_color="FF9999", end_color="FF9999", fill_type="solid")
    for day in range(1, days_in_month + 1):
        if calendar.weekday(year, month, day) == 6:  # الأحد
            ws.cell(row=start_row, column=day + 1).fill = red_fill
            ws.cell(row=start_row + 1, column=day + 1).fill = red_fill

    # === 📏 تنسيق العرض ===
    for col in ws.columns:
        max_length = 0
        column = col[0].column_letter
        for cell in col:
            try:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            except:
                pass
        adjusted_width = max_length + 2
        ws.column_dimensions[column].width = adjusted_width

    ws.row_dimensions[start_row].height = 25
    ws.row_dimensions[start_row + 1].height = 20

    # === 💾 حفظ الملف ===
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"{employee}_{month}_{year}_Arbeitszeit.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    
@app.route("/save_excel_year", methods=["POST"])
def save_excel_year():
    import calendar
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from io import BytesIO
    from flask import request, send_file

    employee = request.form["employee"]
    year = int(request.form["year"])

    # إعداد القواميس لتخزين البيانات لكل شهر
    year_required_hours = {}
    year_total_hours = {}
    year_diff_hours = {}

    conn = get_db_conn()
    cur = conn.cursor()

    for month in range(1, 13):
        days_in_month = calendar.monthrange(year, month)[1]

        # جلب الساعات من DB
        cur.execute("""
            SELECT strftime('%d', w.work_date) AS day, w.hours_worked
            FROM workers w
            JOIN users u ON w.user_id = u.id
            WHERE u.username=? AND strftime('%m', w.work_date)=? AND strftime('%Y', w.work_date)=?
        """, (employee, f"{month:02d}", str(year)))
        rows = cur.fetchall()
        days_hours = {int(r[0]): r[1] for r in rows}

        # احسب مجموع الساعات
        total_hours = sum(days_hours.values())
        # احسب الساعات المفروضة (8 ساعات لكل يوم عمل عدا الأحد)
        mandatory_hours = sum(8 for d in range(1, days_in_month+1) if calendar.weekday(year, month, d) < 6)
        diff_hours = total_hours - mandatory_hours

        year_required_hours[month] = mandatory_hours
        year_total_hours[month] = total_hours
        year_diff_hours[month] = diff_hours

    conn.close()

    # === إنشاء ملف Excel ===
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Jahresübersicht"

    # الصفوف: الشهر + الساعات المفروضة + ساعات العامل + الفرق
    months_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

    ws.append(["Monat"] + months_names)
    ws.append(["📌 Sollstunden"] + [year_required_hours[m] for m in range(1,13)])
    ws.append(["⏱ Gearbeitete Stunden"] + [year_total_hours[m] for m in range(1,13)])
    ws.append(["⚖️ Differenz"] + [year_diff_hours[m] for m in range(1,13)])

    # إضافة صف المجموع السنوي
    ws.append(["🧮 Gesamt"] + [
        sum(year_required_hours.values()),
        sum(year_total_hours.values()),
        sum(year_diff_hours.values())
    ] + [""]*9)  # لتعبئة باقي الأعمدة

    # تنسيق
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(horizontal="center")
            cell.font = Font(bold=True)

    # حفظ في ذاكرة
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"{employee}_{year}_Arbeitszeit_Jahr.xlsx"
    return send_file(
        output,
        as_attachment=True,
        download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
 # بيانات وهمية للموظفين
users = [
    {"id": 101, "username": "Max Mustermann", "position": "Bauarbeiter"},
    {"id": 102, "username": "Erika Musterfrau", "position": "Vorarbeiterin"},
]

@app.route("/lohnabrechnung", methods=["GET", "POST"])
def lohnabrechnung():
    if "user_id" not in session:
        # تسجيل دخول وهمي للتجربة
        session["user_id"] = 1

    selected_name = request.args.get("employee_name")
    selected_month = request.args.get("month", type=int)
    selected_year = request.args.get("year", type=int)

    employee_id = None
    position = "Mitarbeiter"
    salary_items = []
    total = 0

    if selected_name and selected_month and selected_year:
        emp = next((u for u in users if u["username"] == selected_name), None)
        if emp:
            employee_id = emp["id"]
            position = emp.get("position", "Mitarbeiter")

        # توليد بيانات راتب عشوائية لكل بند
        salary_items = [
            {"lohnart": "Grundgehalt", "anzahl": 1, "ansatz": random.randint(3000, 4000), "subtotal": 0},
            {"lohnart": "Überstunden", "anzahl": random.randint(0, 10), "ansatz": 25, "subtotal": 0},
            {"lohnart": "Bonus", "anzahl": 1, "ansatz": random.choice([0,100,200]), "subtotal": 0},
            {"lohnart": "Zulagen", "anzahl": 1, "ansatz": random.choice([0,50,100]), "subtotal": 0},
        ]
        # حساب الـ Subtotal لكل بند
        for item in salary_items:
            item["subtotal"] = item["anzahl"] * item["ansatz"]

        total = sum(item["subtotal"] for item in salary_items)

    return render_template(
        "lohnabrechnung.html",
        users=users,
        selected_name=selected_name,
        employee_id=employee_id,
        position=position,
        selected_month=selected_month,
        selected_year=selected_year,
        salary_items=salary_items,
        total=total
    )
# ====== نهاية المسارات الإضافية ======


if __name__ == "__main__":
    # for dev only: create some demo data if empty
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as cnt FROM users")
    if cur.fetchone()['cnt'] == 0:
        cur.execute("INSERT INTO users (username) VALUES (?)", ('Sara',))
        conn.commit()
        uid = cur.lastrowid
        cur.execute("INSERT INTO workers (user_id, project_name, work_date) VALUES (?,?,?)", (uid, 'Project A', '2025-09-01'))
        wid = cur.lastrowid
        cur.execute("INSERT INTO salaries (worker_id, month, year, total_hours, hourly_rate, salary, tax, notes) VALUES (?,?,?,?,?,?,?,?)",
                    (wid, 9, 2025, 160, 10, 1600, 0, ''))
        conn.commit()
    conn.close()
    app.run(debug=True)
