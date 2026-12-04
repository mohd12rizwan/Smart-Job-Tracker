import os
import secrets
from functools import wraps

from flask import Flask, flash, render_template, request, redirect, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///jobs.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY') or secrets.token_hex(32)

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(100))
    job_role = db.Column(db.String(100))
    apply_date = db.Column(db.String(50))
    status = db.Column(db.String(50))
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get('user_id') is None:
            return redirect('/login')
        return view(*args, **kwargs)

    return wrapped_view

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not username or not email or not password:
            flash('Please complete all fields.')
            return render_template('register.html')

        if User.query.filter(
            (User.username == username) | (User.email == email)
        ).first():
            flash('That username or email is already registered.')
            return render_template('register.html')

        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password)
        )

        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('That username or email is already registered.')
            return render_template('register.html')

        flash('Registration successful. Please log in.')
        return redirect('/login')

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter(
            (User.username == identifier) | (User.email == identifier.lower())
        ).first()

        if user is None or not check_password_hash(user.password_hash, password):
            flash('Invalid username/email or password.')
            return render_template('login.html')

        session.clear()
        session['user_id'] = user.id
        return redirect('/')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/')
@login_required
def home():
    user_id = session['user_id']
    print("TOTAL JOBS =", Job.query.filter_by(user_id=user_id).count())

    search = request.args.get('search', '')
    user_jobs = Job.query.filter_by(user_id=user_id)

    if search:
        jobs = user_jobs.filter(
            Job.company_name.ilike(f"%{search}%")
        ).all()
    else:
        jobs = user_jobs.all()

    total_jobs = user_jobs.count()
    applied = user_jobs.filter_by(status="Applied").count()
    interview = user_jobs.filter_by(status="Interview Scheduled").count()
    offers = user_jobs.filter_by(status="Offer Received").count()

    return render_template(
        'index.html',
        jobs=jobs,
        total_jobs=total_jobs,
        applied=applied,
        interview=interview,
        offers=offers
    )

@app.route('/add-job', methods=['GET', 'POST'])
@login_required
def add_job():
    if request.method == 'POST':
        job = Job(
            company_name=request.form['company'],
            job_role=request.form['role'],
            apply_date=request.form['apply_date'],
            status=request.form['status'],
            user_id=session['user_id']
        )

        db.session.add(job)
        db.session.commit()

        return redirect('/')

    return render_template('add_job.html')

@app.route('/delete/<int:id>')
@login_required
def delete_job(id):
    job = Job.query.filter_by(id=id, user_id=session['user_id']).first_or_404()

    db.session.delete(job)
    db.session.commit()

    return redirect('/')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_job(id):
    job = Job.query.filter_by(id=id, user_id=session['user_id']).first_or_404()

    if request.method == 'POST':
        job.company_name = request.form['company']
        job.job_role = request.form['role']
        job.apply_date = request.form['apply_date']
        job.status = request.form['status']

        db.session.commit()

        return redirect('/')

    return render_template('edit_job.html', job=job)

def initialize_database():
    with app.app_context():
        db.create_all()
        columns = {column['name'] for column in inspect(db.engine).get_columns('job')}
        if 'user_id' not in columns:
            with db.engine.begin() as connection:
                connection.execute(
                    text('ALTER TABLE job ADD COLUMN user_id INTEGER REFERENCES user (id)')
                )

if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)