from flask import Blueprint, render_template, session, redirect
from models.models import User, Maison

admin_bp = Blueprint("admin", __name__)

@admin_bp.route("/admin")
def admin():
    if session.get("role") != "admin":
        return redirect("/")

    return render_template(
        "admin.html",
        users=User.query.all(),
        maisons=Maison.query.all()
    )