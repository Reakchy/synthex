from flask import Flask, render_template, request, redirect, url_for, session
from config import Config
import time
from models import db, User, Portfolio, MiningRig
from services import COINS, RIGS, get_bybit_data, make_chart

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)    

@app.route("/")
def index():
    make_chart()
    prices = get_bybit_data()

    user = db.session.get(User, session["user_id"]) if "user_id" in session else None
    user_rigs = {}
    wallet = {}
    if user:
        update_mining(user)
        for coin in COINS:
            record = db.session.get(Portfolio, (user.id, coin))
            wallet[coin] = record.amount if record else 0.0
        for rig_name in RIGS:
            rig = db.session.get(MiningRig, (user.id, rig_name))
            user_rigs[rig_name] = rig.rig_amount if rig else 0
    leaderboard = []
    for u in User.query.all():
        total_value = u.usd_balance
        leaderboard.append({"username": u.username, "total_value": total_value})
    leaderboard.sort(key=lambda x: x["total_value"], reverse=True)

    return render_template(
        "index.html",
        user=user,
        user_rigs=user_rigs,
        wallet=wallet,
        coins=COINS,
        prices=prices,
        rigs=RIGS,
        leaderboard=leaderboard
    )

@app.route("/trade", methods=["POST"])
def trade():
    user = db.session.get(User, session.get("user_id"))
    if not user:
        return redirect(url_for("index"))
    symbol = request.form.get("symbol")
    action = request.form.get("action")
    prices = get_bybit_data()
    price = prices.get(symbol, 0)

    if price <= 0:
        return redirect(url_for("index"))

    record = db.session.get(Portfolio, (user.id, symbol))

    if action == "buy":
        usd_amount = float(request.form.get("usd_amount", 0))
        if usd_amount > 0 and user.usd_balance >= usd_amount:
            coin_amount = usd_amount / price
            user.usd_balance -= usd_amount
            if record:
                record.amount += coin_amount
            else:
                db.session.add(Portfolio(user_id=user.id, symbol=symbol, amount=coin_amount))
    elif action == "sell":
        coin_amount = float(request.form.get("coin_amount", 0))
        if coin_amount > 0 and record and record.amount >= coin_amount:
            usd_amount = coin_amount * price
            record.amount -= coin_amount
            user.usd_balance += usd_amount

    db.session.commit()
    return redirect(url_for("index"))

@app.route("/buy_rig", methods=["POST"])
def buy_rig():
    user = db.session.get(User, session.get("user_id"))
    update_mining(user)
    if not user:
        return redirect(url_for("index"))
    rig_name = request.form.get("rig_name")
    rig_info = RIGS.get(rig_name)

    if rig_info and user.usd_balance >= rig_info["price"]:
        user.usd_balance -= rig_info["price"]
        rig = db.session.get(MiningRig, (user.id, rig_name))
        if rig:
            rig.rig_amount += 1
        else:
            db.session.add(MiningRig(
                user_id=user.id,
                rig_name=rig_name,
                rig_type=rig_info["coin"],
                rig_amount=1
            ))
        db.session.commit()

    return redirect(url_for("index"))

def update_mining(user):
    now = time.time()
    seconds = now - user.last_mined

    for rig_name, rig_info in RIGS.items():
        rig = db.session.get(MiningRig, (user.id, rig_name))
        if rig and rig.rig_amount > 0:
            mined = (seconds / 3600) * rig_info["reward"] * rig.rig_amount
            record = db.session.get(Portfolio, (user.id, rig_info["coin"]))
            if record:
                record.amount += mined
            else:
                db.session.add(Portfolio(user_id=user.id, symbol=rig_info["coin"], amount=mined))
    user.last_mined = now
    db.session.commit()

@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    if username:
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(username=username)
            db.session.add(user)
            db.session.commit()
        session["user_id"] = user.id
    return redirect(url_for("index"))

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    return redirect(url_for("index"))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)