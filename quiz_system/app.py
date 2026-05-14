import os
import secrets
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
from werkzeug.utils import secure_filename

# 配置
app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'uploads'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- 數據庫模型 ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'teacher' or 'student'
    group_name = db.Column(db.String(50)) # 班級或組別名稱

class Question(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(200), nullable=False)
    option_b = db.Column(db.String(200), nullable=False)
    option_c = db.Column(db.String(200), nullable=False)
    option_d = db.Column(db.String(200), nullable=False)
    answer = db.Column(db.String(1), nullable=False) # 'A', 'B', 'C', or 'D'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class QuizResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    total_questions = db.Column(db.Integer, nullable=False)
    submitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    student = db.relationship('User', backref='results')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- 輔助函數 ---

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'teacher':
            flash('只有教師可以訪問此頁面。', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- 路由 ---

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('用戶名或密碼錯誤', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

# --- 用戶管理 (批量增加) ---

@app.route('/users', methods=['GET', 'POST'])
@admin_required
def manage_users():
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('沒有上傳文件', 'danger')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('沒有選擇文件', 'danger')
            return redirect(request.url)

        if file:
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            try:
                # 支持 .xlsx 或 .csv
                if filename.endswith('.csv'):
                    df = pd.read_csv(filepath)
                else:
                    df = pd.read_excel(filepath)
                
                # 預期列: username, password, role, group_name
                count = 0
                for _, row in df.iterrows():
                    if User.query.filter_by(username=str(row['username'])).first():
                        continue # 跳過已存在的用戶
                    
                    hashed_pw = generate_password_hash(str(row['password']))
                    new_user = User(
                        username=str(row['username']),
                        password_hash=hashed_pw,
                        role=str(row['role']),
                        group_name=str(row.get('group_name', 'Default'))
                    )
                    db.session.add(new_user)
                    count += 1
                
                db.session.commit()
                flash(f'成功導入 {count} 名用戶', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'導入失敗：{str(e)}', 'danger')
            
            os.remove(filepath) # 清理臨時文件
            return redirect(url_for('manage_users'))

    users = User.query.all()
    return render_template('manage_users.html', users=users)

# --- 題目管理 (批量增加 & 修改) ---

@app.route('/questions', methods=['GET', 'POST'])
@admin_required
def manage_questions():
    if request.method == 'POST':
        # 處理批量導入
        if 'file' in request.files and request.files['file'].filename != '':
            file = request.files['file']
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            
            try:
                if filename.endswith('.csv'):
                    df = pd.read_csv(filepath)
                else:
                    df = pd.read_excel(filepath)
                
                # 預期列: content, option_a, option_b, option_c, option_d, answer
                count = 0
                for _, row in df.iterrows():
                    new_q = Question(
                        content=str(row['content']),
                        option_a=str(row['option_a']),
                        option_b=str(row['option_b']),
                        option_c=str(row['option_c']),
                        option_d=str(row['option_d']),
                        answer=str(row['answer']).upper()
                    )
                    db.session.add(new_q)
                    count += 1
                db.session.commit()
                flash(f'成功導入 {count} 道題目', 'success')
            except Exception as e:
                db.session.rollback()
                flash(f'導入失敗：{str(e)}', 'danger')
            finally:
                os.remove(filepath)
            return redirect(url_for('manage_questions'))
        
        # 處理單題修改/添加
        q_id = request.form.get('question_id')
        if q_id:
            # 修改現有題目
            q = Question.query.get_or_404(q_id)
            q.content = request.form.get('content')
            q.option_a = request.form.get('option_a')
            q.option_b = request.form.get('option_b')
            q.option_c = request.form.get('option_c')
            q.option_d = request.form.get('option_d')
            q.answer = request.form.get('answer').upper()
            flash('題目已更新', 'success')
        else:
            # 添加單題
            new_q = Question(
                content=request.form.get('content'),
                option_a=request.form.get('option_a'),
                option_b=request.form.get('option_b'),
                option_c=request.form.get('option_c'),
                option_d=request.form.get('option_d'),
                answer=request.form.get('answer').upper()
            )
            db.session.add(new_q)
            flash('新題目已添加', 'success')
        
        db.session.commit()
        return redirect(url_for('manage_questions'))

    questions = Question.query.order_by(Question.id.desc()).all()
    return render_template('manage_questions.html', questions=questions)

@app.route('/questions/delete/<int:id>')
@admin_required
def delete_question(id):
    q = Question.query.get_or_404(id)
    db.session.delete(q)
    db.session.commit()
    flash('題目已刪除', 'success')
    return redirect(url_for('manage_questions'))

# --- 考試模塊 ---

@app.route('/quiz', methods=['GET', 'POST'])
@login_required
def take_quiz():
    if current_user.role != 'student':
        flash('只有學生可以參加考試', 'warning')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        score = 0
        total = 0
        questions = Question.query.all()
        
        for q in questions:
            total += 1
            user_answer = request.form.get(f'q_{q.id}')
            if user_answer == q.answer:
                score += 1
        
        result = QuizResult(
            student_id=current_user.id,
            score=score,
            total_questions=total
        )
        db.session.add(result)
        db.session.commit()
        
        flash(f'考試完成！你的得分是：{score} / {total}', 'success')
        return redirect(url_for('dashboard'))

    questions = Question.query.all()
    if not questions:
        flash('當前沒有可用的題目', 'info')
        return redirect(url_for('dashboard'))
        
    return render_template('take_quiz.html', questions=questions)

# --- 成績查看 (教師查看指定批學生) ---

@app.route('/results', methods=['GET', 'POST'])
@admin_required
def view_results():
    groups = db.session.query(User.group_name).filter(User.group_name.isnot(None)).distinct().all()
    group_list = [g[0] for g in groups if g[0]]
    
    selected_group = request.args.get('group') or request.form.get('group')
    results = []
    
    query = QuizResult.query.join(User).order_by(QuizResult.submitted_at.desc())
    
    if selected_group:
        query = query.filter(User.group_name == selected_group)
    
    results = query.all()
    
    return render_template('view_results.html', results=results, groups=group_list, selected_group=selected_group)

# --- 初始化數據庫 ---
def init_db():
    with app.app_context():
        db.create_all()
        # 創建默認教師賬號
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                password_hash=generate_password_hash('admin123'),
                role='teacher',
                group_name='Admins'
            )
            db.session.add(admin)
            db.session.commit()
            print("默認教師賬號已創建：admin / admin123")

if __name__ == '__main__':
    init_db()
    # host='0.0.0.0' 允許區域網訪問
    app.run(host='0.0.0.0', port=5000, debug=True)
