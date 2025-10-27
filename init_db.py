import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = 'users.db'

def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def add_column_if_not_exists(conn, table, column, col_type, default=None):
    c = conn.cursor()
    c.execute(f"PRAGMA table_info({table})")
    columns = [row['name'] for row in c.fetchall()]
    if column not in columns:
        sql = f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"
        if default is not None:
            if default.upper() == "CURRENT_TIMESTAMP":
                sql += " DEFAULT CURRENT_TIMESTAMP"
            else:
                sql += f" DEFAULT '{default}'"
        c.execute(sql)
        print(f"✅ تم إضافة العمود {column} في جدول {table}")

conn = get_conn()
c = conn.cursor()

# ===== جدول المستخدمين =====
c.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('admin','worker','supervisor'))
)
""")
add_column_if_not_exists(conn, 'users', 'created_at', 'TEXT', default="CURRENT_TIMESTAMP")

# ===== جدول العمال =====
c.execute("""
CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    project_name TEXT,
    project_code TEXT,
    work_date DATE,
    hours_worked REAL,
    work_type TEXT,
    car_number TEXT,
    notes TEXT,
    hourly_rate REAL DEFAULT 0,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
""")

# ===== جدول الرواتب =====
c.execute("""
CREATE TABLE IF NOT EXISTS salaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL,
    day INTEGER,
    month INTEGER,
    year INTEGER,
    total_hours REAL DEFAULT 0,
    hourly_rate REAL DEFAULT 0,
    salary REAL DEFAULT 0,
    tax REAL DEFAULT 0,
    total_worker_hours REAL DEFAULT 0,
    notes TEXT,
    FOREIGN KEY(worker_id) REFERENCES workers(id)
)
""")

# ===== جدول المشاريع =====
c.execute("""
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    original_price REAL,
    raw_material_cost REAL,
    start_date TEXT,
    end_date TEXT,
    hourly_rate REAL,
    total_worker_hours REAL
)
""")

# ===== المخازن وسجلاتها =====
c.execute("""
CREATE TABLE IF NOT EXISTS stores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit TEXT,
    price REAL,
    last_updated TEXT
)
""")
c.execute("""
CREATE TABLE IF NOT EXISTS store_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    operation_type TEXT CHECK(operation_type IN ('in','out')) NOT NULL,
    quantity INTEGER NOT NULL,
    unit TEXT NOT NULL,
    price REAL NOT NULL,
    timestamp TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

# ===== المواعيد =====
c.execute("""
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_type TEXT,
    client_name TEXT,
    location TEXT,
    datetime TEXT,
    reason TEXT
)
""")

c.execute("""
CREATE TABLE IF NOT EXISTS accidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_name TEXT NOT NULL,
    location TEXT NOT NULL,
    accident_date TEXT,
    description TEXT,
    severity TEXT,
    reported_by TEXT,
    hospital_name TEXT,
    insurance_code TEXT
)
""")

# الأعمدة القديمة لدعم الكود السابق
for col, typ in [
    ('worker_name','TEXT'),
    ('workplace','TEXT'),
    ('from_date','TEXT'),
    ('to_date','TEXT'),
    ('hospital','TEXT'),
    ('insurance_code','TEXT')
]:
    add_column_if_not_exists(conn, 'accidents', col, typ)

# ===== الإجازات =====
c.execute("""
CREATE TABLE IF NOT EXISTS leaves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    leave_type TEXT NOT NULL,
    date_from DATE NOT NULL,
    date_to DATE NOT NULL,
    days INTEGER,
    notes TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
""")

# ===== ساعات إضافية =====
c.execute("""
CREATE TABLE IF NOT EXISTS extra_hours (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    work_date DATE NOT NULL,
    hours REAL NOT NULL,
    notes TEXT,
    FOREIGN KEY(user_id) REFERENCES users(id)
)
""")

# ===== صفحة الإجازات =====
c.execute("""
CREATE TABLE IF NOT EXISTS page1_leave (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL,
    remaining_vacation INTEGER DEFAULT 0,
    FOREIGN KEY(worker_id) REFERENCES workers(id)
)
""")

# ===== الشاحنات، الوقود، الخدمة، المواد الخام =====
for table_sql in [
    """
    CREATE TABLE IF NOT EXISTS trucks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        plate_number TEXT NOT NULL,
        capacity REAL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS fuel (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        worker_name TEXT,
        truck_name TEXT,
        truck_number TEXT,
        plate_number TEXT,
        visa_number TEXT,
        date TEXT,
        fuel_qty REAL,
        amount REAL,
        km REAL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS service (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        truck_name TEXT,
        last_service TEXT,
        next_control TEXT,
        brakes TEXT,
        oil TEXT,
        tires TEXT,
        body TEXT,
        highway_card TEXT,
        notes TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS raw_materials (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        unit TEXT,
        quantity REAL DEFAULT 0,
        price REAL DEFAULT 0,
        store TEXT,
        date_added TEXT,
        paid INTEGER DEFAULT 0,
        payment_date TEXT
    )
    """
]:
    c.execute(table_sql)

# ===== إضافة مدير افتراضي =====
admin_username = "admin"
admin_password = generate_password_hash("admin123")
admin_role = "admin"
try:
    c.execute("INSERT INTO users (username, password, role) VALUES (?,?,?)",
              (admin_username, admin_password, admin_role))
    print("✅ تم إنشاء المدير الافتراضي (admin / admin123).")
except sqlite3.IntegrityError:
    print("⚠️ المدير موجود مسبقًا.")

conn.commit()
conn.close()
print("✅ تم تهيئة قاعدة البيانات والجداول بنجاح.")
