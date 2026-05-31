import os
import random
import string
from flask import Flask, render_template, request, redirect, url_for, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash, check_password_hash
from flask import flash

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URI')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    telegram_id = db.Column(db.String(50), unique=True, nullable=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    is_done = db.Column(db.Boolean, default=False)
    day = db.Column(db.String(20), default="Понедельник")
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class LinkToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(10), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if User.query.filter_by(username=username).first():
            return "Пользователь уже существует"
        
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, password=hashed_password)
        
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        return "Неверный логин или пароль"
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    tasks = Task.query.filter_by(user_id=current_user.id).all()
    token = request.args.get('token')
    days_of_week = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    return render_template('index.html', user=current_user, tasks=tasks, token=token, days=days_of_week)

@app.route('/add_task', methods=['POST'])
@login_required
def add_task():
    title = request.form.get('title')
    day = request.form.get('day')
    if title and day:
        new_task = Task(title=title, day=day, user_id=current_user.id)
        db.session.add(new_task)
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/complete_task/<int:task_id>')
@login_required
def complete_task(task_id):
    task = Task.query.get(task_id)
    if task and task.user_id == current_user.id:
        task.is_done = not task.is_done
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/delete_task/<int:task_id>')
@login_required
def delete_task(task_id):
    task = Task.query.get(task_id)
    if task and task.user_id == current_user.id:
        db.session.delete(task)
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/generate_token', methods=['POST'])
@login_required
def generate_token():
    LinkToken.query.filter_by(user_id=current_user.id).delete()
    token = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
    new_token = LinkToken(token=token, user_id=current_user.id)
    db.session.add(new_token)
    db.session.commit()
    return redirect(url_for('index', token=token))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        new_username = request.form.get('username')
        new_password = request.form.get('password')
        
        if new_username and new_username != current_user.username:
            existing_user = User.query.filter_by(username=new_username).first()
            if existing_user:
                flash('Этот логин уже занят. Пожалуйста, выбери другой')
                return redirect(url_for('profile'))
            current_user.username = new_username
            
        if new_password:
            current_user.password = generate_password_hash(new_password)
            
        db.session.commit()
        return redirect(url_for('index'))
        
    return render_template('profile.html', user=current_user)

@app.route('/admin')
@login_required
def admin():
    if current_user.username != 'admin':
        return "Доступ запрещен. Эта страница только для администратора."
    users = User.query.all()
    return render_template('admin.html', users=users)

@app.route('/delete_user/<int:user_id>')
@login_required
def delete_user(user_id):
    if current_user.username == 'admin':
        user = User.query.get(user_id)
        if user and user.username != 'admin':
            db.session.delete(user)
            db.session.commit()
    return redirect(url_for('admin'))

@app.route('/api/link_telegram', methods=['POST'])
def api_link():
    data = request.json
    link = LinkToken.query.filter_by(token=data.get('token')).first()
    if link:
        user = User.query.get(link.user_id)
        user.telegram_id = data.get('telegram_id')
        db.session.delete(link)
        db.session.commit()
        return jsonify({'message': 'Аккаунт успешно привязан!'})
    return jsonify({'message': 'Ошибка: неверный токен.'})

@app.route('/api/tasks', methods=['GET'])
def api_tasks():
    tg_id = request.args.get('telegram_id')
    user = User.query.filter_by(telegram_id=tg_id).first()
    if user:
        tasks = Task.query.filter_by(user_id=user.id).all()
        task_list = [{'title': t.title, 'is_done': t.is_done} for t in tasks]
        return jsonify({'status': 'success', 'tasks': task_list})
    return jsonify({'status': 'error', 'message': 'Сначала привяжи аккаунт на сайте'})

@app.route('/api/unlink', methods=['POST'])
def api_unlink():
    data = request.json
    tg_id = data.get('telegram_id')
    user = User.query.filter_by(telegram_id=tg_id).first()
    if user:
        user.telegram_id = None
        db.session.commit()
        return jsonify({'status': 'success', 'message': 'Аккаунт успешно отвязан'})
    return jsonify({'status': 'error', 'message': 'Пользователь не найден'})

with app.app_context():
    db.create_all()


@app.errorhandler(404)
def page_not_found(e):
    return render_template('error.html', code=404, message="Страница не найдена"), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('error.html', code=500, message="Внутренняя ошибка сервера"), 500

@app.errorhandler(401)
def unauthorized(e):
    return render_template('error.html', code=401, message="Требуется авторизация"), 401

@app.errorhandler(403)
def forbidden(e):
    return render_template('error.html', code=403, message="Доступ запрещен"), 403


if __name__ == '__main__':
    app.run(debug=True)
