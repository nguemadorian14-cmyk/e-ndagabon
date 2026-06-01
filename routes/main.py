from flask import Blueprint, render_template
from models.models import Maison

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def home():
    maisons = Maison.query.order_by(Maison.id.desc()).limit(6).all()
    return render_template("index.html", maisons=maisons)