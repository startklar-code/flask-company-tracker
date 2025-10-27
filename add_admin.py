import sqlite3
from werkzeug.security import generate_password_hash

conn = sqlite3.connect('users.db')
c = conn.cursor()

username = 'admin'
password = generate_password_hash('admin123')  # تشفير كلمة المرور
role = 'admin'

try:
    c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", (username, password, role))
    conn.commit()
    print("✅ تم إضافة المدير بنجاح.")
except sqlite3.IntegrityError:
    print("⚠️ اسم المستخدم موجود مسبقًا.")
finally:
    conn.close()
