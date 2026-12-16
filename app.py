from flask import Flask, render_template, request, redirect, url_for, session
from config import Config
import time
from models import db, User, Portfolio, MiningRig
from services import COINS, RIGS, get_bybit_data, get_coin_history, make_chart, get_leaderboard, execute_trade, buy_mining_rig, update_mining

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)    

@app.route("/")
def index():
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

    leaderboard = get_leaderboard(prices)

    selected_coin = request.args.get("coin", "BTCUSDT")
    if selected_coin not in COINS:
        selected_coin = "BTCUSDT"
    chart_data = get_coin_history(selected_coin)

    return render_template(
        "index.html",
        user=user,
        user_rigs=user_rigs,
        wallet=wallet,
        coins=COINS,
        prices=prices,
        rigs=RIGS,
        leaderboard=leaderboard,
        selected_coin=selected_coin,
        chart_data=chart_data
    )

@app.route("/trade", methods=["POST"])
def trade():
    user = db.session.get(User, session.get("user_id"))
    if not user:
        return redirect(url_for("index"))

    symbol = request.form.get("symbol")
    action = request.form.get("action")
    raw_amount = request.form.get("usd_amount") if action == "buy" else request.form.get("coin_amount")

    execute_trade(user, symbol, action, raw_amount)
    return redirect(url_for("index"))

@app.route("/buy_rig", methods=["POST"])
def buy_rig():
    user = db.session.get(User, session.get("user_id"))
    if not user:
        return redirect(url_for("index"))

    rig_name = request.form.get("rig_name")
    buy_mining_rig(user, rig_name)
    return redirect(url_for("index"))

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