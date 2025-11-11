from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.secret_key = "campus_cart_secret_key"

# ---- Database Configuration ----
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///campus_cart.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# ---------------- MODELS ----------------
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    listings = db.relationship("Item", backref="seller", lazy=True)

class Item(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Float, nullable=False)
    photo = db.Column(db.String(300))
    seller_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

class Cart(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    item_id = db.Column(db.Integer, db.ForeignKey("item.id"), nullable=False)
    item = db.relationship("Item")

# ---------------- ROUTES ----------------
@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("index.html")

# ---------- LOGIN ----------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not email.endswith("@sggs.ac.in"):
            email += "@sggs.ac.in"

        user = User.query.filter_by(email=email).first()
        if not user:
            return render_template("login.html", error="Email not registered")
        if not check_password_hash(user.password, password):
            return render_template("login.html", error="Incorrect password")

        session["user_id"] = user.id
        flash("Login successful!", "success")
        return redirect(url_for("home"))
    return render_template("login.html")

# ---------- LOGOUT ----------
@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

# ---------- REGISTER ----------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        phone = request.form["phone"]

        if not email.endswith("@sggs.ac.in"):
            email += "@sggs.ac.in"

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            return render_template("register.html", error="Email already registered")

        hashed_password = generate_password_hash(password)
        new_user = User(email=email, password=hashed_password, phone=phone)
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful! You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

# ---------- SELL ----------
@app.route("/sell", methods=["GET", "POST"])
def sell():
    if "user_id" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form["name"]
        price = float(request.form["price"])
        photo = request.files.get("photo")

        photo_path = ""
        if photo and photo.filename:
            photo_folder = os.path.join("static", "uploads")
            os.makedirs(photo_folder, exist_ok=True)
            photo_path = os.path.join("uploads", photo.filename)
            photo.save(os.path.join("static", photo_path))

        new_item = Item(name=name, price=price, photo=photo_path, seller_id=session["user_id"])
        db.session.add(new_item)
        db.session.commit()
        flash("Item listed successfully!", "success")
        return redirect(url_for("your_listings"))

    return render_template("sell.html")

# ---------- BUY ----------
@app.route("/buy")
def buy():
    if "user_id" not in session:
        return redirect(url_for("login"))
    items = Item.query.all()
    return render_template("buy.html", items=items)

# ---------- ADD TO CART ----------
@app.route("/add-to-cart/<int:item_id>", methods=["POST"])
def add_to_cart(item_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]
    existing = Cart.query.filter_by(user_id=user_id, item_id=item_id).first()
    if not existing:
        new_cart_item = Cart(user_id=user_id, item_id=item_id)
        db.session.add(new_cart_item)
        db.session.commit()

    # Redirect to checkout if "Buy now" clicked
    if request.form.get("redirect_checkout"):
        return redirect(url_for("checkout"))

    flash("Item added to cart!", "success")
    return redirect(url_for("buy"))

# ---------- CART ----------
@app.route("/cart")
def cart():
    if "user_id" not in session:
        return redirect(url_for("login"))
    cart_items = Cart.query.filter_by(user_id=session["user_id"]).all()
    return render_template("cart.html", cart_items=cart_items)

# ---------- REMOVE FROM CART ----------
@app.route("/remove-from-cart/<int:cart_id>")
def remove_from_cart(cart_id):
    item = Cart.query.get(cart_id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Item removed from cart.", "info")
    return redirect(url_for("cart"))

# ---------- CHECKOUT ----------
@app.route("/checkout")
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))
    cart_items = Cart.query.filter_by(user_id=session["user_id"]).all()
    if not cart_items:
        flash("Your cart is empty!", "warning")
        return redirect(url_for("buy"))
    total = sum(c.item.price for c in cart_items)
    return render_template("checkout.html", cart_items=cart_items, total=total)

# ---------- PLACE ORDER ----------
@app.route("/place-order", methods=["POST"])
def place_order():
    if "user_id" not in session:
        flash("Please log in first", "warning")
        return redirect(url_for("login"))

    cart_items = Cart.query.filter_by(user_id=session["user_id"]).all()
    if not cart_items:
        flash("Your cart is empty!", "warning")
        return redirect(url_for("buy"))

    order = {
        "payment_method": "cod",
        "items": [
            {
                "name": c.item.name,
                "price": c.item.price,
                "seller_email": c.item.seller.email,
                "seller_phone": c.item.seller.phone
            }
            for c in cart_items
        ],
        "total": sum(c.item.price for c in cart_items)
    }

    Cart.query.filter_by(user_id=session["user_id"]).delete()
    db.session.commit()

    return render_template("order_confirmation.html", order=order)

# ---------- YOUR LISTINGS ----------
@app.route("/your-listings")
def your_listings():
    if "user_id" not in session:
        return redirect(url_for("login"))
    listings = Item.query.filter_by(seller_id=session["user_id"]).all()
    return render_template("listings.html", listings=listings)

# ---------------- RUN APP ----------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    os.makedirs("static/uploads", exist_ok=True)
    app.run(debug=True)
