import secrets

from flask import Flask, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text

app = Flask(__name__)
app.config["SECRET_KEY"] = "blog-secret-key-2027"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///blog.db"

db = SQLAlchemy(app)


class Users(db.Model):
    """Модель пользователя: логин, email, пароль и токен доступа."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    login = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    token = db.Column(db.String(100), unique=True, nullable=True)


class Notes(db.Model):
    """Модель записи дневника."""

    __tablename__ = "notes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.Text, nullable=False)
    text = db.Column(db.Text, nullable=False)


def migrate_db():
    """Инициализация и миграция БД.

    db.create_all() создаёт недостающие таблицы. Если таблица users
    уже существовала без колонки token — добавляем её через ALTER TABLE.
    """
    with app.app_context():
        db.create_all()
        try:
            db.session.execute(text("ALTER TABLE users ADD COLUMN token VARCHAR(100)"))
            db.session.commit()
            print("Миграция: колонка token добавлена в таблицу users")
        except Exception:
            db.session.rollback()
            print("Миграция: колонка token уже есть, изменения не нужны")


@app.cli.command("init-db")
def init_db_command():
    """Initialization: init и миграция БД."""
    migrate_db()
    print("База данных инициализирована")


def current_user():
    """Проверка токена: находим пользователя по токену из сессии."""
    token = session.get("token")
    if not token:
        return None
    return Users.query.filter_by(token=token).first()


@app.route("/")
@app.route("/home")
def home():
    user = current_user()
    if user is None:
        # токена нет или он не найден в БД — отправляем на страницу логина
        return redirect(url_for("login"))
    notes = Notes.query.order_by(Notes.id.desc()).all()
    return render_template("home.html", user=user, notes=notes)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        login_ = request.form.get("login", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        error = None
        if not login_ or not email or not password:
            error = "Заполните все поля."
        elif Users.query.filter_by(login=login_).first():
            error = "Такой логин уже занят."
        elif Users.query.filter_by(email=email).first():
            error = "Такой email уже зарегистрирован."

        if error:
            return render_template("register.html", error=error)

        # Генерация токена для каждого нового пользователя
        token = secrets.token_hex(16)
        user = Users(login=login_, email=email, password=password, token=token)
        db.session.add(user)
        db.session.commit()

        session["token"] = token
        return redirect(url_for("home"))

    return render_template("register.html", error=None)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_ = request.form.get("login", "").strip()
        password = request.form.get("password", "")
        user = Users.query.filter_by(login=login_, password=password).first()
        if user is None:
            return render_template("login.html", error="Неверный логин или пароль.")
        session["token"] = user.token
        return redirect(url_for("home"))
    return render_template("login.html", error=None)


@app.route("/logout")
def logout():
    session.pop("token", None)
    return redirect(url_for("login"))


@app.route("/add_note", methods=["GET", "POST"])
def add_note():
    user = current_user()
    if user is None:
        return redirect(url_for("login"))
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        text_ = request.form.get("text", "").strip()
        if title and text_:
            db.session.add(Notes(title=title, text=text_))
            db.session.commit()
            return redirect(url_for("home"))
    return render_template("add_note.html", user=user)


if __name__ == "__main__":
    migrate_db()
    app.run(debug=True)
