"""
區域網選擇題測驗系統 - 主應用程序
"""
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf import FlaskForm, CSRFProtect
from flask_wtf.csrf import CSRFProtect
from wtforms import StringField, PasswordField, SelectField, IntegerField, TextAreaField, BooleanField, SubmitField
from wtforms.validators import DataRequired, Length, EqualTo, ValidationError
import random
import json
from datetime import datetime
from functools import wraps

from models import db, User, Class, Question, ExamPaper, Quiz, Answer
from models import student_class_association, exam_paper_question_association, quiz_student_association

app = Flask(__name__)
app.config['SECRET_KEY'] = 'quiz-system-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///quiz_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_ECHO'] = False

db.init_app(app)
csrf = CSRFProtect(app)

# 添加自定義 Jinja2 過濾器用於隨機排列選項
@app.template_filter('shuffle')
def shuffle_filter(value):
    """隨機打亂列表順序"""
    if isinstance(value, list):
        shuffled = value.copy()
        random.shuffle(shuffled)
        return shuffled
    return value

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = '請先登錄以訪問此頁面'


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ========== 表單定義 ==========

class LoginForm(FlaskForm):
    username = StringField('用戶名', validators=[DataRequired(), Length(min=3, max=64)])
    password = PasswordField('密碼', validators=[DataRequired()])
    submit = SubmitField('登錄')


class RegisterTeacherForm(FlaskForm):
    username = StringField('用戶名', validators=[DataRequired(), Length(min=3, max=64)])
    password = PasswordField('密碼', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('確認密碼', validators=[DataRequired(), EqualTo('password')])
    real_name = StringField('真實姓名', validators=[DataRequired()])
    submit = SubmitField('註冊教師')
    
    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError('該用戶名已被使用')


class QuestionForm(FlaskForm):
    subject = StringField('科目', validators=[DataRequired()])
    chapter = StringField('章節', validators=[DataRequired()])
    sequence_number = IntegerField('序號', validators=[DataRequired()])
    question_text = TextAreaField('題目內容', validators=[DataRequired()])
    option_a = StringField('選項 A', validators=[DataRequired()])
    option_b = StringField('選項 B', validators=[DataRequired()])
    option_c = StringField('選項 C')
    option_d = StringField('選項 D')
    correct_answer = SelectField('正確答案', choices=[('A', 'A'), ('B', 'B'), ('C', 'C'), ('D', 'D')], validators=[DataRequired()])
    explanation = TextAreaField('答案解析')
    submit = SubmitField('保存題目')


class BulkQuestionUploadForm(FlaskForm):
    upload_data = TextAreaField('批量題目數據 (JSON格式)', validators=[DataRequired()])
    submit = SubmitField('批量導入')


class ExamPaperForm(FlaskForm):
    name = StringField('試卷名稱', validators=[DataRequired()])
    description = TextAreaField('試卷描述')
    submit = SubmitField('保存試卷')


class AddQuestionsToPaperForm(FlaskForm):
    subject = StringField('科目')
    chapter_start = StringField('章節起始')
    chapter_end = StringField('章節結束')
    sequence_start = IntegerField('序號起始')
    sequence_end = IntegerField('序號結束')
    section_name = StringField('分區名稱', validators=[DataRequired()])
    submit = SubmitField('添加題目到試卷')


class QuizForm(FlaskForm):
    name = StringField('測驗名稱', validators=[DataRequired()])
    exam_paper_id = SelectField('選擇試卷', coerce=int, validators=[DataRequired()])
    mode = SelectField('答題模式', choices=[('test', '測驗模式（只能回答一次，不能看答案）'), 
                                           ('practice', '練習模式（可多次回答，可查看正确答案）')], validators=[DataRequired()])
    start_time = StringField('開始時間 (YYYY-MM-DD HH:MM)')
    end_time = StringField('結束時間 (YYYY-MM-DD HH:MM)')
    submit = SubmitField('創建測驗')


class AssignStudentsForm(FlaskForm):
    class_ids = StringField('班級ID列表 (用逗號分隔)', validators=[DataRequired()])
    submit = SubmitField('分配學生')


# ========== 輔助函數 ==========

def teacher_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'teacher':
            flash('只有教師可以訪問此頁面', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def shuffle_options(question):
    """隨機排列選項並返回新的選項列表和對應關係"""
    options = []
    if question.option_a:
        options.append(('A', question.option_a))
    if question.option_b:
        options.append(('B', question.option_b))
    if question.option_c:
        options.append(('C', question.option_c))
    if question.option_d:
        options.append(('D', question.option_d))
    
    random.shuffle(options)
    return options


# ========== 路由定義 ==========

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'teacher':
            return redirect(url_for('teacher_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data) and user.is_active:
            login_user(user)
            next_page = request.args.get('next')
            flash('登錄成功！', 'success')
            return redirect(next_page if next_page else url_for('index'))
        flash('用戶名或密碼錯誤', 'error')
    
    return render_template('login.html', form=form)


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('已退出登錄', 'info')
    return redirect(url_for('login'))


@app.route('/register_teacher', methods=['GET', 'POST'])
def register_teacher():
    """註冊教師帳號"""
    if current_user.is_authenticated and current_user.role == 'teacher':
        form = RegisterTeacherForm()
        if form.validate_on_submit():
            teacher = User(
                username=form.username.data,
                real_name=form.real_name.data,
                role='teacher'
            )
            teacher.set_password(form.password.data)
            db.session.add(teacher)
            db.session.commit()
            flash('教師帳號註冊成功！', 'success')
            return redirect(url_for('teacher_list'))
        return render_template('register_teacher.html', form=form)
    else:
        flash('未授權訪問', 'error')
        return redirect(url_for('login'))


@app.route('/teacher/dashboard')
@login_required
@teacher_required
def teacher_dashboard():
    """教師儀表板"""
    quizzes = Quiz.query.filter_by(created_by=current_user.id).order_by(Quiz.created_at.desc()).limit(10).all()
    exam_papers = ExamPaper.query.filter_by(created_by=current_user.id).order_by(ExamPaper.created_at.desc()).limit(10).all()
    questions_count = Question.query.filter_by(created_by=current_user.id).count()
    return render_template('teacher_dashboard.html', quizzes=quizzes, exam_papers=exam_papers, questions_count=questions_count)


@app.route('/teacher/list')
@login_required
@teacher_required
def teacher_list():
    """教師列表"""
    teachers = User.query.filter_by(role='teacher').order_by(User.created_at.desc()).all()
    return render_template('teacher_list.html', teachers=teachers)


@app.route('/teacher/<int:teacher_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_teacher(teacher_id):
    """編輯教師帳號"""
    teacher = User.query.get_or_404(teacher_id)
    if request.method == 'POST':
        username = request.form.get('username')
        real_name = request.form.get('real_name')
        password = request.form.get('password')
        
        # 檢查用戶名是否重複
        existing = User.query.filter_by(username=username).first()
        if existing and existing.id != teacher_id:
            flash('該用戶名已被使用', 'error')
            return redirect(url_for('edit_teacher', teacher_id=teacher_id))
        
        teacher.username = username
        teacher.real_name = real_name
        if password:
            teacher.set_password(password)
        
        db.session.commit()
        flash('教師信息更新成功！', 'success')
        return redirect(url_for('teacher_list'))
    
    return render_template('edit_teacher.html', teacher=teacher)


@app.route('/teacher/<int:teacher_id>/toggle', methods=['POST'])
@login_required
@teacher_required
def toggle_teacher(teacher_id):
    """啟用/禁用教師帳號"""
    teacher = User.query.get_or_404(teacher_id)
    teacher.is_active = not teacher.is_active
    db.session.commit()
    status = '啟用' if teacher.is_active else '禁用'
    flash(f'教師帳號已{status}', 'success')
    return redirect(url_for('teacher_list'))


# ========== 班級管理 ==========

@app.route('/class')
@login_required
@teacher_required
def class_list():
    """班級列表"""
    classes = Class.query.order_by(Class.name).all()
    return render_template('class_list.html', classes=classes)


@app.route('/class/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_class():
    """創建班級"""
    if request.method == 'POST':
        name = request.form.get('name')
        grade = request.form.get('grade')
        
        class_obj = Class(name=name, grade=grade)
        db.session.add(class_obj)
        db.session.commit()
        
        flash('班級創建成功！', 'success')
        return redirect(url_for('class_list'))
    
    return render_template('create_class.html')


@app.route('/class/<int:class_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_class(class_id):
    """編輯班級"""
    class_obj = Class.query.get_or_404(class_id)
    
    if request.method == 'POST':
        class_obj.name = request.form.get('name')
        class_obj.grade = request.form.get('grade')
        db.session.commit()
        flash('班級信息更新成功！', 'success')
        return redirect(url_for('class_list'))
    
    return render_template('edit_class.html', class_obj=class_obj)


@app.route('/class/<int:class_id>/students', methods=['GET', 'POST'])
@login_required
@teacher_required
def manage_class_students(class_id):
    """管理班級學生"""
    class_obj = Class.query.get_or_404(class_id)
    all_students = User.query.filter_by(role='student').all()
    
    if request.method == 'POST':
        student_ids = request.form.getlist('student_ids')
        # 移除所有現有關聯
        class_obj.students = []
        # 添加新關聯
        for sid in student_ids:
            student = User.query.get(int(sid))
            if student:
                class_obj.students.append(student)
        db.session.commit()
        flash('班級學生更新成功！', 'success')
        return redirect(url_for('class_list'))
    
    return render_template('manage_class_students.html', class_obj=class_obj, all_students=all_students)


# ========== 題目管理 ==========

@app.route('/question')
@login_required
@teacher_required
def question_list():
    """題目列表"""
    subject = request.args.get('subject', '')
    chapter = request.args.get('chapter', '')
    
    query = Question.query.filter_by(created_by=current_user.id)
    if subject:
        query = query.filter_by(subject=subject)
    if chapter:
        query = query.filter_by(chapter=chapter)
    
    questions = query.order_by(Question.subject, Question.chapter, Question.sequence_number).all()
    return render_template('question_list.html', questions=questions)


@app.route('/question/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_question():
    """創建題目"""
    form = QuestionForm()
    if form.validate_on_submit():
        question = Question(
            subject=form.subject.data,
            chapter=form.chapter.data,
            sequence_number=form.sequence_number.data,
            question_text=form.question_text.data,
            option_a=form.option_a.data,
            option_b=form.option_b.data,
            option_c=form.option_c.data or None,
            option_d=form.option_d.data or None,
            correct_answer=form.correct_answer.data,
            explanation=form.explanation.data or None,
            created_by=current_user.id
        )
        db.session.add(question)
        db.session.commit()
        flash('題目創建成功！', 'success')
        return redirect(url_for('question_list'))
    
    return render_template('question_form.html', form=form, title='創建新題目')


@app.route('/question/<int:question_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_question(question_id):
    """編輯題目"""
    question = Question.query.get_or_404(question_id)
    
    form = QuestionForm(obj=question)
    if form.validate_on_submit():
        question.subject = form.subject.data
        question.chapter = form.chapter.data
        question.sequence_number = form.sequence_number.data
        question.question_text = form.question_text.data
        question.option_a = form.option_a.data
        question.option_b = form.option_b.data
        question.option_c = form.option_c.data or None
        question.option_d = form.option_d.data or None
        question.correct_answer = form.correct_answer.data
        question.explanation = form.explanation.data or None
        db.session.commit()
        flash('題目更新成功！', 'success')
        return redirect(url_for('question_list'))
    
    return render_template('question_form.html', form=form, title='編輯題目')


@app.route('/question/<int:question_id>/delete', methods=['POST'])
@login_required
@teacher_required
def delete_question(question_id):
    """刪除題目"""
    question = Question.query.get_or_404(question_id)
    db.session.delete(question)
    db.session.commit()
    flash('題目已刪除', 'success')
    return redirect(url_for('question_list'))


@app.route('/question/bulk', methods=['GET', 'POST'])
@login_required
@teacher_required
def bulk_upload_questions():
    """批量導入題目"""
    form = BulkQuestionUploadForm()
    if form.validate_on_submit():
        try:
            data = json.loads(form.upload_data.data)
            if not isinstance(data, list):
                data = [data]
            
            count = 0
            for item in data:
                question = Question(
                    subject=item.get('subject', ''),
                    chapter=item.get('chapter', ''),
                    sequence_number=item.get('sequence_number', 0),
                    question_text=item.get('question_text', ''),
                    option_a=item.get('option_a', ''),
                    option_b=item.get('option_b', ''),
                    option_c=item.get('option_c'),
                    option_d=item.get('option_d'),
                    correct_answer=item.get('correct_answer', 'A'),
                    explanation=item.get('explanation'),
                    created_by=current_user.id
                )
                db.session.add(question)
                count += 1
            
            db.session.commit()
            flash(f'成功導入 {count} 條題目！', 'success')
            return redirect(url_for('question_list'))
        except json.JSONDecodeError as e:
            flash(f'JSON 格式錯誤：{str(e)}', 'error')
        except Exception as e:
            flash(f'導入失敗：{str(e)}', 'error')
    
    return render_template('bulk_upload.html', form=form)


@app.route('/question/bulk_edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def bulk_edit_questions():
    """批量修改題目"""
    if request.method == 'POST':
        subject_filter = request.form.get('subject_filter')
        chapter_filter = request.form.get('chapter_filter')
        update_field = request.form.get('update_field')
        update_value = request.form.get('update_value')
        
        query = Question.query.filter_by(created_by=current_user.id)
        if subject_filter:
            query = query.filter_by(subject=subject_filter)
        if chapter_filter:
            query = query.filter_by(chapter=chapter_filter)
        
        questions = query.all()
        count = 0
        
        for question in questions:
            if update_field == 'subject':
                question.subject = update_value
            elif update_field == 'chapter':
                question.chapter = update_value
            elif update_field == 'explanation':
                question.explanation = update_value
            
            count += 1
        
        db.session.commit()
        flash(f'成功更新 {count} 條題目！', 'success')
        return redirect(url_for('question_list'))
    
    # 獲取所有科目和章節用於篩選
    subjects = db.session.query(Question.subject).filter_by(created_by=current_user.id).distinct().all()
    chapters = db.session.query(Question.chapter).filter_by(created_by=current_user.id).distinct().all()
    
    return render_template('bulk_edit.html', subjects=subjects, chapters=chapters)


# ========== 試卷管理 ==========

@app.route('/exam_paper')
@login_required
@teacher_required
def exam_paper_list():
    """試卷列表"""
    exam_papers = ExamPaper.query.filter_by(created_by=current_user.id).order_by(ExamPaper.created_at.desc()).all()
    return render_template('exam_paper_list.html', exam_papers=exam_papers)


@app.route('/exam_paper/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_exam_paper():
    """創建試卷"""
    form = ExamPaperForm()
    if form.validate_on_submit():
        exam_paper = ExamPaper(
            name=form.name.data,
            description=form.description.data or None,
            created_by=current_user.id
        )
        db.session.add(exam_paper)
        db.session.commit()
        flash('試卷創建成功！', 'success')
        return redirect(url_for('edit_exam_paper', exam_paper_id=exam_paper.id))
    
    return render_template('exam_paper_form.html', form=form, title='創建新試卷')


@app.route('/exam_paper/<int:exam_paper_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_exam_paper(exam_paper_id):
    """編輯試卷基本信息"""
    exam_paper = ExamPaper.query.get_or_404(exam_paper_id)
    
    form = ExamPaperForm(obj=exam_paper)
    if form.validate_on_submit():
        exam_paper.name = form.name.data
        exam_paper.description = form.description.data or None
        db.session.commit()
        flash('試卷信息更新成功！', 'success')
        return redirect(url_for('exam_paper_list'))
    
    return render_template('exam_paper_form.html', form=form, title='編輯試卷')


@app.route('/exam_paper/<int:exam_paper_id>/add_questions', methods=['GET', 'POST'])
@login_required
@teacher_required
def add_questions_to_paper(exam_paper_id):
    """添加題目到試卷"""
    exam_paper = ExamPaper.query.get_or_404(exam_paper_id)
    form = AddQuestionsToPaperForm()
    
    # 設置科目選項
    subjects = db.session.query(Question.subject).filter_by(created_by=current_user.id).distinct().all()
    form.subject.choices = [('', '全部')] + [(s[0], s[0]) for s in subjects if s[0]]
    
    if form.validate_on_submit():
        # 查詢符合條件的題目
        query = Question.query.filter_by(created_by=current_user.id)
        if form.subject.data:
            query = query.filter_by(subject=form.subject.data)
        if form.chapter_start.data:
            query = query.filter(Question.chapter >= form.chapter_start.data)
        if form.chapter_end.data:
            query = query.filter(Question.chapter <= form.chapter_end.data)
        if form.sequence_start.data is not None:
            query = query.filter(Question.sequence_number >= form.sequence_start.data)
        if form.sequence_end.data is not None:
            query = query.filter(Question.sequence_number <= form.sequence_end.data)
        
        questions = query.order_by(Question.subject, Question.chapter, Question.sequence_number).all()
        
        # 添加到試卷
        for idx, question in enumerate(questions):
            if question not in exam_paper.questions:
                stmt = exam_paper_question_association.insert().values(
                    exam_paper_id=exam_paper.id,
                    question_id=question.id,
                    section_name=form.section_name.data,
                    order_in_section=idx
                )
                db.session.execute(stmt)
        
        db.session.commit()
        flash(f'成功添加 {len(questions)} 條題目到試卷！', 'success')
        return redirect(url_for('view_exam_paper', exam_paper_id=exam_paper.id))
    
    return render_template('add_questions_to_paper.html', form=form, exam_paper=exam_paper)


@app.route('/exam_paper/<int:exam_paper_id>')
@login_required
@teacher_required
def view_exam_paper(exam_paper_id):
    """查看試卷詳情"""
    exam_paper = ExamPaper.query.get_or_404(exam_paper_id)
    
    # 獲取試卷中的題目及分區信息
    stmt = db.select(
        Question,
        exam_paper_question_association.c.section_name,
        exam_paper_question_association.c.order_in_section
    ).select_from(
        exam_paper_question_association.join(Question)
    ).where(
        exam_paper_question_association.c.exam_paper_id == exam_paper_id
    ).order_by(
        exam_paper_question_association.c.section_name,
        exam_paper_question_association.c.order_in_section
    )
    
    results = db.session.execute(stmt).all()
    
    # 按分區組織題目
    sections = {}
    for row in results:
        question = row[0]
        section_name = row[1]
        if section_name not in sections:
            sections[section_name] = []
        sections[section_name].append(question)
    
    return render_template('view_exam_paper.html', exam_paper=exam_paper, sections=sections)


@app.route('/exam_paper/<int:exam_paper_id>/remove_question/<int:question_id>', methods=['POST'])
@login_required
@teacher_required
def remove_question_from_paper(exam_paper_id, question_id):
    """從試卷移除題目"""
    exam_paper = ExamPaper.query.get_or_404(exam_paper_id)
    question = Question.query.get_or_404(question_id)
    
    stmt = exam_paper_question_association.delete().where(
        (exam_paper_question_association.c.exam_paper_id == exam_paper_id) &
        (exam_paper_question_association.c.question_id == question_id)
    )
    db.session.execute(stmt)
    db.session.commit()
    
    flash('題目已從試卷移除', 'success')
    return redirect(url_for('view_exam_paper', exam_paper_id=exam_paper.id))


@app.route('/exam_paper/<int:exam_paper_id>/delete', methods=['POST'])
@login_required
@teacher_required
def delete_exam_paper(exam_paper_id):
    """刪除試卷"""
    exam_paper = ExamPaper.query.get_or_404(exam_paper_id)
    db.session.delete(exam_paper)
    db.session.commit()
    flash('試卷已刪除', 'success')
    return redirect(url_for('exam_paper_list'))


# ========== 測驗管理 ==========

@app.route('/quiz')
@login_required
@teacher_required
def quiz_list():
    """測驗列表"""
    quizzes = Quiz.query.filter_by(created_by=current_user.id).order_by(Quiz.created_at.desc()).all()
    return render_template('quiz_list.html', quizzes=quizzes)


@app.route('/quiz/create', methods=['GET', 'POST'])
@login_required
@teacher_required
def create_quiz():
    """創建測驗"""
    form = QuizForm()
    
    # 設置試卷選項
    exam_papers = ExamPaper.query.filter_by(created_by=current_user.id).all()
    form.exam_paper_id.choices = [(ep.id, ep.name) for ep in exam_papers]
    
    if form.validate_on_submit():
        quiz = Quiz(
            name=form.name.data,
            exam_paper_id=form.exam_paper_id.data,
            mode=form.mode.data,
            created_by=current_user.id
        )
        
        if form.start_time.data:
            try:
                quiz.start_time = datetime.strptime(form.start_time.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('開始時間格式錯誤', 'error')
                return render_template('quiz_form.html', form=form, title='創建測驗')
        
        if form.end_time.data:
            try:
                quiz.end_time = datetime.strptime(form.end_time.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('結束時間格式錯誤', 'error')
                return render_template('quiz_form.html', form=form, title='創建測驗')
        
        db.session.add(quiz)
        db.session.commit()
        flash('測驗創建成功！', 'success')
        return redirect(url_for('assign_quiz_students', quiz_id=quiz.id))
    
    return render_template('quiz_form.html', form=form, title='創建測驗')


@app.route('/quiz/<int:quiz_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_quiz(quiz_id):
    """編輯測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    
    form = QuizForm(obj=quiz)
    exam_papers = ExamPaper.query.filter_by(created_by=current_user.id).all()
    form.exam_paper_id.choices = [(ep.id, ep.name) for ep in exam_papers]
    
    if form.validate_on_submit():
        quiz.name = form.name.data
        quiz.exam_paper_id = form.exam_paper_id.data
        quiz.mode = form.mode.data
        
        if form.start_time.data:
            try:
                quiz.start_time = datetime.strptime(form.start_time.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('開始時間格式錯誤', 'error')
                return render_template('quiz_form.html', form=form, title='編輯測驗')
        else:
            quiz.start_time = None
        
        if form.end_time.data:
            try:
                quiz.end_time = datetime.strptime(form.end_time.data, '%Y-%m-%d %H:%M')
            except ValueError:
                flash('結束時間格式錯誤', 'error')
                return render_template('quiz_form.html', form=form, title='編輯測驗')
        else:
            quiz.end_time = None
        
        db.session.commit()
        flash('測驗信息更新成功！', 'success')
        return redirect(url_for('quiz_list'))
    
    return render_template('quiz_form.html', form=form, title='編輯測驗')


@app.route('/quiz/<int:quiz_id>/assign_students', methods=['GET', 'POST'])
@login_required
@teacher_required
def assign_quiz_students(quiz_id):
    """分配學生參加測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    form = AssignStudentsForm()
    
    if request.method == 'POST':
        class_ids = [int(cid.strip()) for cid in form.class_ids.data.split(',') if cid.strip()]
        
        # 獲取指定班級的所有學生
        students = set()
        for class_id in class_ids:
            class_obj = Class.query.get(class_id)
            if class_obj:
                for student in class_obj.students:
                    students.add(student)
        
        # 更新測驗的學生列表
        quiz.students = list(students)
        db.session.commit()
        
        flash(f'成功分配 {len(students)} 名學生參加測驗', 'success')
        return redirect(url_for('quiz_list'))
    
    classes = Class.query.order_by(Class.name).all()
    return render_template('assign_quiz_students.html', form=form, quiz=quiz, classes=classes)


@app.route('/quiz/<int:quiz_id>/start', methods=['POST'])
@login_required
@teacher_required
def start_quiz(quiz_id):
    """開始測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    quiz.status = 'active'
    quiz.start_time = datetime.utcnow()
    db.session.commit()
    flash('測驗已開始', 'success')
    return redirect(url_for('quiz_list'))


@app.route('/quiz/<int:quiz_id>/end', methods=['POST'])
@login_required
@teacher_required
def end_quiz(quiz_id):
    """結束測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    quiz.status = 'ended'
    quiz.end_time = datetime.utcnow()
    db.session.commit()
    flash('測驗已結束', 'success')
    return redirect(url_for('quiz_list'))


@app.route('/quiz/<int:quiz_id>/delete', methods=['POST'])
@login_required
@teacher_required
def delete_quiz(quiz_id):
    """刪除測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    db.session.delete(quiz)
    db.session.commit()
    flash('測驗已刪除', 'success')
    return redirect(url_for('quiz_list'))


# ========== 成績查看 ==========

@app.route('/results')
@login_required
@teacher_required
def view_results():
    """查看成績列表"""
    exam_paper_name = request.args.get('exam_paper_name', '')
    quiz_name = request.args.get('quiz_name', '')
    class_name = request.args.get('class_name', '')
    
    # 構建查詢
    query = db.session.query(
        User.real_name.label('student_name'),
        User.username.label('username'),
        Class.name.label('class_name'),
        Quiz.name.label('quiz_name'),
        ExamPaper.name.label('exam_paper_name'),
        Quiz.mode.label('mode'),
        db.func.count(Answer.id).label('total_questions'),
        db.func.sum(db.case([(Answer.is_correct == True, 1)], else_=0)).label('correct_count')
    ).join(
        Quiz, Answer.quiz_id == Quiz.id
    ).join(
        ExamPaper, Quiz.exam_paper_id == ExamPaper.id
    ).join(
        Class, User.classes
    ).group_by(
        User.id, Class.id, Quiz.id, ExamPaper.id
    )
    
    # 應用篩選
    if exam_paper_name:
        query = query.filter(ExamPaper.name.like(f'%{exam_paper_name}%'))
    if quiz_name:
        query = query.filter(Quiz.name.like(f'%{quiz_name}%'))
    if class_name:
        query = query.filter(Class.name.like(f'%{class_name}%'))
    
    results = query.all()
    
    exam_papers = ExamPaper.query.filter_by(created_by=current_user.id).all()
    quizzes = Quiz.query.filter_by(created_by=current_user.id).all()
    classes = Class.query.all()
    
    return render_template('view_results.html', results=results, 
                         exam_papers=exam_papers, quizzes=quizzes, classes=classes)


# ========== 學生端 ==========

@app.route('/student/dashboard')
@login_required
def student_dashboard():
    """學生儀表板"""
    if current_user.role != 'student':
        flash('只有學生可以訪問此頁面', 'error')
        return redirect(url_for('login'))
    
    # 獲取學生可參與的測驗
    now = datetime.utcnow()
    available_quizzes = []
    
    for quiz in current_user.quizzes:
        can_take = False
        if quiz.status == 'active':
            if quiz.mode == 'test':
                # 測驗模式：檢查是否已答過
                has_answered = Answer.query.filter_by(
                    quiz_id=quiz.id, 
                    student_id=current_user.id
                ).first() is not None
                can_take = not has_answered
            else:
                # 練習模式：總是可答
                can_take = True
            
            # 檢查時間限制
            if quiz.start_time and quiz.start_time > now:
                can_take = False
            if quiz.end_time and quiz.end_time < now:
                can_take = False
        
        if can_take:
            available_quizzes.append(quiz)
    
    # 獲取已完成的測驗
    completed_quizzes = Quiz.query.join(Answer).filter(
        Answer.student_id == current_user.id,
        Quiz.status == 'ended'
    ).distinct().all()
    
    return render_template('student_dashboard.html', 
                         available_quizzes=available_quizzes,
                         completed_quizzes=completed_quizzes)


@app.route('/quiz/<int:quiz_id>/take')
@login_required
def take_quiz(quiz_id):
    """參加測驗"""
    quiz = Quiz.query.get_or_404(quiz_id)
    
    # 檢查權限
    if current_user not in quiz.students:
        flash('您沒有權限參加此測驗', 'error')
        return redirect(url_for('student_dashboard'))
    
    # 檢查測驗狀態
    now = datetime.utcnow()
    if quiz.status != 'active':
        flash('測驗尚未開始或已結束', 'error')
        return redirect(url_for('student_dashboard'))
    
    if quiz.start_time and quiz.start_time > now:
        flash('測驗尚未開始', 'error')
        return redirect(url_for('student_dashboard'))
    
    if quiz.end_time and quiz.end_time < now:
        flash('測驗已結束', 'error')
        return redirect(url_for('student_dashboard'))
    
    # 測驗模式檢查
    if quiz.mode == 'test':
        has_answered = Answer.query.filter_by(
            quiz_id=quiz.id, 
            student_id=current_user.id
        ).first()
        if has_answered:
            flash('測驗模式下您只能答題一次', 'error')
            return redirect(url_for('student_dashboard'))
    
    # 獲取試卷題目，按分區隨機排列
    stmt = db.select(
        Question,
        exam_paper_question_association.c.section_name,
        exam_paper_question_association.c.order_in_section
    ).select_from(
        exam_paper_question_association.join(Question)
    ).where(
        exam_paper_question_association.c.exam_paper_id == quiz.exam_paper_id
    ).order_by(
        exam_paper_question_association.c.section_name,
        exam_paper_question_association.c.order_in_section
    )
    
    results = db.session.execute(stmt).all()
    
    # 按分區組織題目並隨機排序
    sections = {}
    for row in results:
        question = row[0]
        section_name = row[1]
        if section_name not in sections:
            sections[section_name] = []
        sections[section_name].append(question)
    
    # 每個分區內隨機打亂題目順序
    for section_name in sections:
        random.shuffle(sections[section_name])
    
    return render_template('take_quiz.html', quiz=quiz, sections=sections)


@app.route('/quiz/<int:quiz_id>/submit', methods=['POST'])
@login_required
def submit_quiz(quiz_id):
    """提交答案"""
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if current_user not in quiz.students:
        flash('您沒有權限參加此測驗', 'error')
        return redirect(url_for('student_dashboard'))
    
    # 獲取本次答題的最大次數
    max_attempt = db.session.query(db.func.max(Answer.attempt_number)).filter_by(
        quiz_id=quiz.id,
        student_id=current_user.id
    ).scalar() or 0
    
    attempt_number = max_attempt + 1
    
    # 處理提交的答案
    for key, value in request.form.items():
        if key.startswith('question_'):
            question_id = int(key.split('_')[1])
            selected_answer = value
            
            question = Question.query.get(question_id)
            is_correct = (selected_answer.upper() == question.correct_answer)
            
            answer = Answer(
                quiz_id=quiz.id,
                student_id=current_user.id,
                question_id=question_id,
                selected_answer=selected_answer.upper(),
                is_correct=is_correct,
                attempt_number=attempt_number
            )
            db.session.add(answer)
    
    db.session.commit()
    
    if quiz.mode == 'practice':
        flash('答案已提交！您可以查看正確答案。', 'success')
        return redirect(url_for('view_quiz_result', quiz_id=quiz.id))
    else:
        flash('答案已提交！', 'success')
        return redirect(url_for('student_dashboard'))


@app.route('/quiz/<int:quiz_id>/result')
@login_required
def view_quiz_result(quiz_id):
    """查看測驗結果"""
    quiz = Quiz.query.get_or_404(quiz_id)
    
    if current_user not in quiz.students:
        flash('您沒有權限查看此測驗結果', 'error')
        return redirect(url_for('student_dashboard'))
    
    # 獲取學生的答案
    max_attempt = db.session.query(db.func.max(Answer.attempt_number)).filter_by(
        quiz_id=quiz.id,
        student_id=current_user.id
    ).scalar() or 1
    
    answers = Answer.query.filter_by(
        quiz_id=quiz.id,
        student_id=current_user.id,
        attempt_number=max_attempt
    ).all()
    
    answer_dict = {a.question_id: a for a in answers}
    
    # 獲取試卷題目
    stmt = db.select(
        Question,
        exam_paper_question_association.c.section_name
    ).select_from(
        exam_paper_question_association.join(Question)
    ).where(
        exam_paper_question_association.c.exam_paper_id == quiz.exam_paper_id
    )
    
    results = db.session.execute(stmt).all()
    
    sections = {}
    for row in results:
        question = row[0]
        section_name = row[1]
        if section_name not in sections:
            sections[section_name] = []
        sections[section_name].append(question)
    
    # 計算得分
    total = len(answers)
    correct = sum(1 for a in answers if a.is_correct)
    score = (correct / total * 100) if total > 0 else 0
    
    can_view_answers = (quiz.mode == 'practice')
    
    return render_template('view_quiz_result.html', quiz=quiz, sections=sections, 
                         answer_dict=answer_dict, score=score, 
                         can_view_answers=can_view_answers)


# ========== 初始化數據庫 ==========

def init_db():
    with app.app_context():
        db.create_all()
        
        # 創建默認教師帳號
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                real_name='系統管理員',
                role='teacher'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('默認教師帳號已創建：用戶名=admin, 密碼=admin123')


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
