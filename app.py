from flask import Flask, render_template, request, redirect, url_for, session, flash
from models import db, User, Expense
from config import Config
from werkzeug.security import generate_password_hash, check_password_hash
import matplotlib.pyplot as plt
import io, base64
from datetime import datetime

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        db.create_all()

    # ---------- Authentication helpers ----------
    def login_user(user):
        session['user_id'] = user.id
        session['username'] = user.username

    def logout_user():
        session.pop('user_id', None)
        session.pop('username', None)

    def current_user():
        uid = session.get('user_id')
        if not uid:
            return None
        return User.query.get(uid)

    # ---------- Routes ----------
    @app.route('/')
    def index():
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        expenses = Expense.query.filter_by(user_id=user.id).order_by(Expense.date.desc()).all()
        total = sum(e.amount for e in expenses)
        return render_template('index.html', expenses=expenses, total=total, user=user)

    @app.route('/register', methods=['GET','POST'])
    def register():
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            if not username or not password:
                flash("Please provide username and password", "error")
                return redirect(url_for('register'))
            if User.query.filter_by(username=username).first():
                flash("Username already taken", "error")
                return redirect(url_for('register'))
            pw_hash = generate_password_hash(password)
            user = User(username=username, password_hash=pw_hash)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful. Please log in.", "success")
            return redirect(url_for('login'))
        return render_template('register.html')

    @app.route('/login', methods=['GET','POST'])
    def login():
        if request.method == 'POST':
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '')
            user = User.query.filter_by(username=username).first()
            if not user or not check_password_hash(user.password_hash, password):
                flash("Invalid username or password", "error")
                return redirect(url_for('login'))
            login_user(user)
            return redirect(url_for('index'))
        return render_template('login.html')

    @app.route('/logout')
    def logout():
        logout_user()
        return redirect(url_for('login'))

    @app.route('/add', methods=['GET','POST'])
    def add_expense():
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        if request.method == 'POST':
            category = request.form.get('category','Other')
            description = request.form.get('description','')
            amount = request.form.get('amount','0')
            date_str = request.form.get('date','')
            try:
                amount = float(amount)
            except ValueError:
                flash("Enter a valid amount", "error")
                return redirect(url_for('add_expense'))
            try:
                if date_str:
                    date = datetime.strptime(date_str, "%Y-%m-%d")
                else:
                    date = datetime.utcnow()
            except Exception:
                date = datetime.utcnow()
            e = Expense(user_id=user.id, category=category, description=description, amount=amount, date=date)
            db.session.add(e)
            db.session.commit()
            return redirect(url_for('index'))
        return render_template('add_expense.html')

    @app.route('/edit/<int:expense_id>', methods=['GET','POST'])
    def edit_expense(expense_id):
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        e = Expense.query.get_or_404(expense_id)
        if e.user_id != user.id:
            flash("Not allowed", "error")
            return redirect(url_for('index'))
        if request.method == 'POST':
            e.category = request.form.get('category', e.category)
            e.description = request.form.get('description', e.description)
            try:
                e.amount = float(request.form.get('amount', e.amount))
            except ValueError:
                flash("Invalid amount", "error")
                return redirect(url_for('edit_expense', expense_id=expense_id))
            date_str = request.form.get('date','')
            try:
                if date_str:
                    e.date = datetime.strptime(date_str, "%Y-%m-%d")
            except Exception:
                pass
            db.session.commit()
            return redirect(url_for('index'))
        return render_template('edit_expense.html', expense=e)

    @app.route('/delete/<int:expense_id>', methods=['POST'])
    def delete_expense(expense_id):
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        e = Expense.query.get_or_404(expense_id)
        if e.user_id != user.id:
            flash("Not allowed", "error")
            return redirect(url_for('index'))
        db.session.delete(e)
        db.session.commit()
        return redirect(url_for('index'))

    @app.route('/dashboard')
    def dashboard():
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        expenses = Expense.query.filter_by(user_id=user.id).all()
        categories = {}
        for ex in expenses:
            categories[ex.category] = categories.get(ex.category, 0) + ex.amount

        if not categories:
            chart_url = None
        else:
            plt.switch_backend('Agg')
            fig, ax = plt.subplots(figsize=(6,6))
            ax.pie(categories.values(), labels=categories.keys(), autopct='%1.1f%%')
            ax.set_title("Spending by Category")
            buf = io.BytesIO()
            plt.savefig(buf, format='png', bbox_inches='tight')
            buf.seek(0)
            chart_url = base64.b64encode(buf.getvalue()).decode()
            plt.close(fig)

        return render_template('dashboard.html', chart_url=chart_url)

    # simple flash message categories: 'success', 'error'
    @app.context_processor
    def inject_user():
        return dict(current_user=current_user())

    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True)
