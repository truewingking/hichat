"""
區域網選擇題測驗系統 - 數據模型定義
"""
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

# 關聯表：學生與班級的多對多關係
student_class_association = db.Table('student_class_association',
    db.Column('student_id', db.Integer, db.ForeignKey('user.id'), primary_key=True),
    db.Column('class_id', db.Integer, db.ForeignKey('class.id'), primary_key=True)
)

# 關聯表：試卷與題目的多對多關係（包含章節分區信息）
exam_paper_question_association = db.Table('exam_paper_question_association',
    db.Column('exam_paper_id', db.Integer, db.ForeignKey('exam_paper.id'), primary_key=True),
    db.Column('question_id', db.Integer, db.ForeignKey('question.id'), primary_key=True),
    db.Column('section_name', db.String(100), nullable=False),  # 章節分區名稱
    db.Column('order_in_section', db.Integer, default=0)  # 在分區內的順序
)

# 關聯表：測驗與學生的多對多關係
quiz_student_association = db.Table('quiz_student_association',
    db.Column('quiz_id', db.Integer, db.ForeignKey('quiz.id'), primary_key=True),
    db.Column('student_id', db.Integer, db.ForeignKey('user.id'), primary_key=True)
)


class User(UserMixin, db.Model):
    """用戶模型：支持教師和學生"""
    __tablename__ = 'user'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    real_name = db.Column(db.String(64), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='student')  # 'teacher' 或 'student'
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # 學生特有的關係
    classes = db.relationship('Class', secondary=student_class_association, 
                             backref=db.backref('students', lazy='dynamic'))
    
    # 學生的答題記錄
    answers = db.relationship('Answer', backref='student', lazy='dynamic')
    
    # 學生參與的測驗（使用不同的 backref 名稱）
    participated_quizzes = db.relationship('Quiz', secondary=quiz_student_association,
                             backref=db.backref('enrolled_students', lazy='dynamic'))
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class Class(db.Model):
    """班級模型"""
    __tablename__ = 'class'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(64), unique=True, nullable=False)
    grade = db.Column(db.String(32))  # 年級
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Class {self.name}>'


class Question(db.Model):
    """題目模型"""
    __tablename__ = 'question'
    
    id = db.Column(db.Integer, primary_key=True)
    subject = db.Column(db.String(64), nullable=False, index=True)  # 科目
    chapter = db.Column(db.String(64), nullable=False, index=True)  # 章節
    sequence_number = db.Column(db.Integer, nullable=False, index=True)  # 序號
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(512), nullable=False)
    option_b = db.Column(db.String(512), nullable=False)
    option_c = db.Column(db.String(512))
    option_d = db.Column(db.String(512))
    correct_answer = db.Column(db.String(10), nullable=False)  # 'A', 'B', 'C', 'D'
    explanation = db.Column(db.Text)  # 答案解析
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    creator = db.relationship('User', backref=db.backref('questions', lazy='dynamic'))
    
    def __repr__(self):
        return f'<Question {self.subject}-{self.chapter}-{self.sequence_number}>'


class ExamPaper(db.Model):
    """試卷模型"""
    __tablename__ = 'exam_paper'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    creator = db.relationship('User', backref=db.backref('exam_papers', lazy='dynamic'))
    
    # 試卷包含的題目（通過關聯表）
    questions = db.relationship('Question', secondary=exam_paper_question_association,
                               backref=db.backref('exam_papers', lazy='dynamic'))
    
    def __repr__(self):
        return f'<ExamPaper {self.name}>'


class Quiz(db.Model):
    """測驗模型"""
    __tablename__ = 'quiz'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    exam_paper_id = db.Column(db.Integer, db.ForeignKey('exam_paper.id'), nullable=False)
    mode = db.Column(db.String(20), nullable=False, default='test')  # 'test' 測驗模式 或 'practice' 練習模式
    status = db.Column(db.String(20), default='draft')  # 'draft', 'active', 'ended'
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    creator = db.relationship('User', backref=db.backref('quizzes', lazy='dynamic'))
    exam_paper = db.relationship('ExamPaper', backref=db.backref('quizzes', lazy='dynamic'))
    
    # 學生的答題記錄
    answers = db.relationship('Answer', backref='quiz', lazy='dynamic')
    
    # 參與測驗的學生（使用不同的 backref 名稱）
    enrolled_students = db.relationship('User', secondary=quiz_student_association,
                               backref=db.backref('participated_quizzes', lazy='dynamic'))
    
    def __repr__(self):
        return f'<Quiz {self.name}>'


class Answer(db.Model):
    """答題記錄模型"""
    __tablename__ = 'answer'
    
    id = db.Column(db.Integer, primary_key=True)
    quiz_id = db.Column(db.Integer, db.ForeignKey('quiz.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    question_id = db.Column(db.Integer, db.ForeignKey('question.id'), nullable=False)
    selected_answer = db.Column(db.String(10))  # 學生選擇的答案
    is_correct = db.Column(db.Boolean)
    attempt_number = db.Column(db.Integer, default=1)  # 答題次數（練習模式可多次）
    answered_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    question = db.relationship('Question', backref=db.backref('answers', lazy='dynamic'))
    
    __table_args__ = (
        db.UniqueConstraint('quiz_id', 'student_id', 'question_id', 'attempt_number', 
                           name='unique_quiz_student_question_attempt'),
    )
    
    def __repr__(self):
        return f'<Answer Quiz:{self.quiz_id} Student:{self.student_id} Question:{self.question_id}>'
