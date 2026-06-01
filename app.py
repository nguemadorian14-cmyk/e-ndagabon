from flask import Flask, render_template, request, redirect, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'endagabon'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max

db = SQLAlchemy(app)
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ================= MODELS =================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(200))
    role = db.Column(db.String(20), default='visiteur')  # admin / agence / visiteur

class Maison(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titre = db.Column(db.String(100))
    ville = db.Column(db.String(100))
    quartier = db.Column(db.String(100))
    prix = db.Column(db.Integer)
    type_bien = db.Column(db.String(50))   # villa, appartement, terrain, bureau
    type_offre = db.Column(db.String(20))  # vente / location
    chambres = db.Column(db.Integer, default=0)
    description = db.Column(db.Text)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    agence = db.Column(db.String(100))     # username de l'agence
    photos = db.relationship('Photo', backref='maison', lazy=True)
    avis = db.relationship('Avis', backref='maison', lazy=True)

class Photo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    maison_id = db.Column(db.Integer, db.ForeignKey('maison.id'))
    url = db.Column(db.String(500))

class Favori(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(100))
    maison_id = db.Column(db.Integer)
    __table_args__ = (db.UniqueConstraint('user', 'maison_id'),)  # pas de doublon

class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(100))
    maison_id = db.Column(db.Integer)
    message = db.Column(db.Text)
    telephone = db.Column(db.String(20))
    statut = db.Column(db.String(20), default='en attente')  # en attente / confirmé / refusé
    date = db.Column(db.String(50))

class Avis(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user = db.Column(db.String(100))
    maison_id = db.Column(db.Integer, db.ForeignKey('maison.id'))
    note = db.Column(db.Integer)   # 1 à 5
    commentaire = db.Column(db.Text)

# ================= HELPERS =================

def get_user():
    return session.get("user")

def get_role():
    return session.get("role")

# ================= HOME =================

@app.route("/")
def home():
    maisons = Maison.query.order_by(Maison.id.desc()).limit(6).all()
    return render_template("index.html", maisons=maisons)

# ================= RECHERCHE =================

@app.route("/maisons")
def maisons():
    ville = request.args.get("ville", "")
    type_bien = request.args.get("type_bien", "")
    type_offre = request.args.get("type_offre", "")
    prix_max = request.args.get("prix_max", "")

    query = Maison.query
    if ville:
        query = query.filter(Maison.ville.ilike(f"%{ville}%"))
    if type_bien:
        query = query.filter_by(type_bien=type_bien)
    if type_offre:
        query = query.filter_by(type_offre=type_offre)
    if prix_max:
        query = query.filter(Maison.prix <= int(prix_max))

    resultats = query.all()
    return render_template("maisons.html", maisons=resultats,
                           ville=ville, type_bien=type_bien,
                           type_offre=type_offre, prix_max=prix_max)

# ================= DETAIL MAISON =================

@app.route("/maison/<int:id>")
def detail(id):
    maison = Maison.query.get_or_404(id)
    deja_favori = False
    if get_user():
        deja_favori = Favori.query.filter_by(user=get_user(), maison_id=id).first() is not None
    return render_template("detail.html", maison=maison, deja_favori=deja_favori)

# ================= ADD MAISON (agence / admin) =================

@app.route("/add", methods=["GET", "POST"])
def add():
    if get_role() not in ["agence", "admin"]:
        return redirect("/login")

    if request.method == "POST":
        maison = Maison(
            titre=request.form["titre"],
            ville=request.form["ville"],
            quartier=request.form.get("quartier", ""),
            prix=int(request.form["prix"]),
            type_bien=request.form["type_bien"],
            type_offre=request.form["type_offre"],
            chambres=int(request.form.get("chambres", 0)),
            description=request.form.get("description", ""),
            latitude=float(request.form.get("latitude") or 0),
            longitude=float(request.form.get("longitude") or 0),
            agence=get_user()
        )
        db.session.add(maison)
        db.session.flush()  # pour avoir maison.id

        # Photos multiples
        photos = request.files.getlist("photos")
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        for photo in photos:
            if photo and allowed_file(photo.filename):
                filename = secure_filename(photo.filename)
                path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                photo.save(path)
                db.session.add(Photo(maison_id=maison.id, url=f"uploads/{filename}"))

        db.session.commit()
        return redirect("/maisons")

    return render_template("add.html")

# ================= FAVORIS =================

@app.route("/favori/<int:id>")
def favori(id):
    if not get_user():
        return redirect("/login")
    try:
        fav = Favori(user=get_user(), maison_id=id)
        db.session.add(fav)
        db.session.commit()
    except:
        pass  # déjà en favori
    return redirect(request.referrer or "/maisons")

@app.route("/mes-favoris")
def mes_favoris():
    if not get_user():
        return redirect("/login")
    favs = Favori.query.filter_by(user=get_user()).all()
    ids = [f.maison_id for f in favs]
    maisons = Maison.query.filter(Maison.id.in_(ids)).all()
    return render_template("favoris.html", maisons=maisons)

# ================= RESERVATION =================

@app.route("/reserver/<int:id>", methods=["GET", "POST"])
def reserver(id):
    if not get_user():
        return redirect("/login")
    maison = Maison.query.get_or_404(id)
    if request.method == "POST":
        from datetime import date
        resa = Reservation(
            user=get_user(),
            maison_id=id,
            message=request.form["message"],
            telephone=request.form["telephone"],
            date=str(date.today())
        )
        db.session.add(resa)
        db.session.commit()
        return redirect(f"/maison/{id}")
    return render_template("reserver.html", maison=maison)

@app.route("/mes-reservations")
def mes_reservations():
    if not get_user():
        return redirect("/login")
    resas = Reservation.query.filter_by(user=get_user()).all()
    maisons = {m.id: m for m in Maison.query.all()}
    return render_template("reservations.html", resas=resas, maisons=maisons)

# ================= AVIS =================

@app.route("/avis/<int:id>", methods=["POST"])
def ajouter_avis(id):
    if not get_user():
        return redirect("/login")
    avis = Avis(
        user=get_user(),
        maison_id=id,
        note=int(request.form["note"]),
        commentaire=request.form["commentaire"]
    )
    db.session.add(avis)
    db.session.commit()
    return redirect(f"/maison/{id}")

# ================= REGISTER =================

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        hashed = generate_password_hash(request.form["password"])
        user = User(
            username=request.form["username"],
            password=hashed,
            role=request.form.get("role", "visiteur")
        )
        db.session.add(user)
        db.session.commit()
        return redirect("/login")
    return render_template("register.html")

# ================= LOGIN =================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form["username"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user"] = user.username
            session["role"] = user.role
            return redirect("/")
    return render_template("login.html")

# ================= LOGOUT =================

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= ADMIN =================

@app.route("/admin")
def admin():
    if get_role() != "admin":
        return redirect("/")
    users = User.query.all()
    maisons = Maison.query.all()
    resas = Reservation.query.all()
    return render_template("admin.html", users=users, maisons=maisons, resas=resas)

@app.route("/admin/statut/<int:id>/<statut>")
def changer_statut(id, statut):
    if get_role() != "admin":
        return redirect("/")
    resa = Reservation.query.get_or_404(id)
    resa.statut = statut
    db.session.commit()
    return redirect("/admin")

# ================= INIT DB =================

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        os.makedirs('static/uploads', exist_ok=True)
    app.run(debug=True)
