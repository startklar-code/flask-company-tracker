import os
import sys
import pytest
from werkzeug.security import generate_password_hash

# إضافة مسار المشروع حتى نقدر نستورد app
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import app, get_db_connection

# ------------------------------
# Fixture لإعداد Flask client
# ------------------------------
@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        with app.app_context():
            # تفريغ قاعدة البيانات قبل كل اختبار
            conn = get_db_connection()
            conn.execute("DELETE FROM users")
            # إضافة مستخدم admin للاختبارات
            conn.execute(
                "INSERT INTO users (username, password, role, created_at) VALUES (?, ?, ?, datetime('now'))",
                ("adminuser", generate_password_hash("adminpass"), "admin")
            )
            conn.commit()
            conn.close()
        yield client

# ------------------------------
# 1️⃣ اختبار الوصول كـ admin
# ------------------------------
def test_manage_users_page_admin(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'adminuser'
        sess['role'] = 'admin'

    resp = client.get('/manage_users')
    text = resp.data.decode('utf-8')  # تحويل bytes إلى str
    assert resp.status_code == 200
    assert "adminuser" in text

# ------------------------------
# 2️⃣ اختبار رفض الوصول للمستخدم العادي
# ------------------------------
def test_manage_users_page_non_admin(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 2
        sess['username'] = 'workeruser'
        sess['role'] = 'worker'

    resp = client.get('/manage_users', follow_redirects=True)
    text = resp.data.decode('utf-8')  # تحويل bytes إلى str
    assert resp.status_code == 200
    assert "ليس لديك صلاحية الدخول" in text

# ------------------------------
# 3️⃣ اختبار إضافة مستخدم جديد
# ------------------------------
def test_add_new_user(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
        sess['username'] = 'adminuser'
        sess['role'] = 'admin'

    resp = client.post('/manage_users', data={
        'username': 'newuser',
        'password': 'newpass',
        'role': 'worker'
    }, follow_redirects=True)

    text = resp.data.decode('utf-8')  # تحويل bytes إلى str
    assert resp.status_code == 200
    assert "تم إضافة worker بنجاح" in text

    # التحقق من وجود المستخدم في قاعدة البيانات
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE username = ?", ('newuser',)).fetchone()
    conn.close()
    assert user is not None
