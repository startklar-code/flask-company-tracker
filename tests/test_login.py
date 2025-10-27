# tests/test_login.py
import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import app


import pytest
from app import app  # تأكد أن app.py موجود في نفس مجلد المشروع

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_login_page_loads(client):
    """تأكد أن صفحة تسجيل الدخول تعمل"""
    response = client.get('/')
    page_text = response.data.decode('utf-8')  # 👈 حول البايتس إلى نص
    assert "تسجيل الدخول" in page_text or "Login" in page_text
