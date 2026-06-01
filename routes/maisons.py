from flask import Blueprint, render_template, request
from models.models import Maison

maison_bp = Blueprint("maison", __name__)

@maison_bp.route("/maisons")
def maisons():
    ville = request.args.get("ville")

    query = Maison.query

    if ville:
        query = query.filter(Maison.ville.ilike(f"%{ville}%"))

    return render_template("maisons.html", maisons=query.all())


@maison_bp.route("/maison/<int:id>")
def detail(id):
    maison = Maison.query.get_or_404(id)
    return render_template("detail.html", maison=maison)