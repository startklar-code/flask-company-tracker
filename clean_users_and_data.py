import sqlite3

conn = sqlite3.connect('users.db')
c = conn.cursor()

# عرض كل المستخدمين
users = c.execute("SELECT id, username, role FROM users").fetchall()
print("المستخدمين الحاليين:")
for user in users:
    print(user)

# حذف المستخدم admin
username_to_delete = 'admin'
c.execute("DELETE FROM users WHERE username = ?", (username_to_delete,))
conn.commit()
print(f"✅ تم حذف المستخدم {username_to_delete} (إن وجد).")

conn.close()
