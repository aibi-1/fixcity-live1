from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import json
import os
from datetime import datetime
import hashlib

app = Flask(__name__)
app.secret_key = 'fixcity-secret-key-2025'


COMPLAINTS_FILE = 'complaints.json'
USERS_FILE = 'users.json'

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    return hash_password(password) == hashed

def load_complaints():
    if os.path.exists(COMPLAINTS_FILE):
        with open(COMPLAINTS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_complaints(complaints):
    with open(COMPLAINTS_FILE, 'w', encoding='utf-8') as f:
        json.dump(complaints, f, ensure_ascii=False, indent=2)


def load_users():
    if os.path.exists(USERS_FILE):
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    default_users = [
        {
            'id': '1',
            'name': 'Демо Пользователь',
            'email': 'demo@fixcity.com',
            'password': hash_password('demo123'),
            'createdAt': datetime.now().isoformat()
        }
    ]
    save_users(default_users)
    return default_users

def save_users(users):
    with open(USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def get_current_user():
    if 'user_id' in session:
        users = load_users()
        return next((u for u in users if u['id'] == session['user_id']), None)
    return None

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/", methods=["GET", "POST"])
def index():
    user = get_current_user()
    result = None
    if request.method == "POST":
        user_input = request.form.get("text")
        result = f"Ты ввел: {user_input}"
    return render_template("index.html", result=result, user=user)

@app.route('/map')
def map_page():
    user = get_current_user()
    return render_template("map.html", user=user)

# ВАЖНО: ЖАЛОБЫ - ЭТО complaints.html
@app.route('/complaints')
def complaints_page():
    user = get_current_user()
    return render_template("complaints.html", user=user)

# НОВОСТИ - ЭТО news.html
@app.route('/news')
def news_page():
    user = get_current_user()
    return render_template("news.html", user=user)

# МАРШРУТ - ЭТО route.html
@app.route('/route')
def route_page():
    user = get_current_user()
    return render_template("route.html", user=user)

@app.route('/login')
def login_page():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return render_template("login.html")

@app.route('/register')
def register_page():
    if 'user_id' in session:
        return redirect(url_for('index'))
    return render_template("register.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/profile')
@login_required
def profile_page():
    user = get_current_user()
    return render_template("profile.html", user=user)

# ========== API ДЛЯ ЖАЛОБ ==========

@app.route('/api/complaints', methods=['GET'])
def get_complaints():
    complaints = load_complaints()
    return jsonify(complaints)

@app.route('/api/complaints', methods=['POST'])
def add_complaint():
    data = request.json
    complaints = load_complaints()
    
    new_complaint = {
        'id': len(complaints) + 1,
        'type': data.get('type'),
        'address': data.get('address'),
        'lat': data.get('lat'),
        'lng': data.get('lng'),
        'photo_thumbnail': data.get('photo_thumbnail'),
        'ai_confidence': data.get('ai_confidence', 0.85),
        'timestamp': datetime.now().isoformat(),
        'user_id': session.get('user_id'),
        'user_name': session.get('user_name')
    }
    
    complaints.insert(0, new_complaint)
    if len(complaints) > 200:
        complaints = complaints[:200]
    
    save_complaints(complaints)
    return jsonify({'success': True, 'complaint': new_complaint})

# ========== API ДЛЯ АВТОРИЗАЦИИ ==========

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    users = load_users()
    
    if not data.get('name') or not data.get('email') or not data.get('password'):
        return jsonify({'success': False, 'message': 'Заполните все поля'})
    
    if any(u['email'] == data['email'] for u in users):
        return jsonify({'success': False, 'message': 'Email уже зарегистрирован'})
    
    if len(data['password']) < 6:
        return jsonify({'success': False, 'message': 'Пароль должен быть минимум 6 символов'})
    
    new_user = {
        'id': str(int(datetime.now().timestamp())),
        'name': data['name'],
        'email': data['email'],
        'password': hash_password(data['password']),
        'createdAt': datetime.now().isoformat()
    }
    users.append(new_user)
    save_users(users)
    
    session['user_id'] = new_user['id']
    session['user_name'] = new_user['name']
    
    safe_user = {k: v for k, v in new_user.items() if k != 'password'}
    return jsonify({'success': True, 'message': 'Регистрация успешна!', 'user': safe_user})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    users = load_users()
    
    user = next((u for u in users if u['email'] == data['email']), None)
    
    if user and verify_password(data['password'], user['password']):
        session['user_id'] = user['id']
        session['user_name'] = user['name']
        safe_user = {k: v for k, v in user.items() if k != 'password'}
        return jsonify({'success': True, 'message': f'Добро пожаловать, {user["name"]}!', 'user': safe_user})
    
    return jsonify({'success': False, 'message': 'Неверный email или пароль'})

@app.route('/api/check-auth', methods=['GET'])
def check_auth():
    if 'user_id' in session:
        user = get_current_user()
        if user:
            return jsonify({
                'authenticated': True,
                'user': {'id': user['id'], 'name': user['name'], 'email': user['email']}
            })
    return jsonify({'authenticated': False})

@app.route('/api/logout', methods=['POST'])
def api_logout():
    session.clear()
    return jsonify({'success': True, 'message': 'Вы вышли из системы'})

# ========== ЗАПУСК ==========
if __name__ == "__main__":
    app.run(debug=True, port=5000)