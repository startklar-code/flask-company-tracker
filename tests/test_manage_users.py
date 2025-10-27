# tests/test_manage_users.py

import pytest
from app import app, get_db_connection
from werkzeug.security import generate_password_hash

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        yield client

# -----------------------------
# مساعدة لتسجيل الدخول
# -----------------------------
def login_as(client, username, password):
    return client.post('/', data={
        "form_type": "login",
        "username": username,
        "password": password
    }, follow_redirects=True)

# -----------------------------
# اختبار الوصول بدون صلاحية
# -----------------------------
def test_manage_users_no_permission(client):
    resp = client.get("/manage_users")
    text = resp.data.decode("utf-8")
    assert "ليس لديك صلاحية الدخول" in text

# -----------------------------
# اختبار الوصول بصلاحية admin
# -----------------------------
def test_manage_users_admin_access(client):
    # إنشاء مستخدم admin مؤقت
    conn = get_db_connection()
    conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                 ("admin_test", generate_password_hash("adminpass"), "admin"))
    conn.commit()
    conn.close()

    # تسجيل الدخول كـ admin
    login_as(client, "admin_test", "adminpass")
    resp = client.get("/manage_users")
    text = resp.data.decode("utf-8")
    assert "إدارة المستخدمين" in text or "Manage Users" in text

# -----------------------------
# اختبار إضافة مستخدم جديد
# -----------------------------
def test_add_user(client):
    login_as(client, "admin_test", "adminpass")
    resp = client.post("/manage_users", data={
        "username": "newuser_test",
        "password": "123456",
        "role": "worker"
    }, follow_redirects=True)
    text = resp.data.decode("utf-8")
    assert "تم إضافة worker بنجاح" in text or "success" in text

# -----------------------------
# اختبار حذف مستخدم
# -----------------------------
def test_delete_user(client):
    login_as(client, "admin_test", "adminpass")
    conn = get_db_connection()
    # إنشاء مستخدم للاختبار
    conn.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                 ("delete_me", generate_password_hash("123"), "worker"))
    conn.commit()
    user = conn.execute("SELECT * FROM users WHERE username=?", ("delete_me",)).fetchone()
    conn.close()

    resp = client.post(f"/delete_user/{user['id']}", follow_redirects=True)
    text = resp.data.decode("utf-8")
    assert "تم حذف المستخدم بنجاح" in text or "success" in text
