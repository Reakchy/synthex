import os
import requests
import pandas as pd
import matplotlib

from models import db, Portfolio, User, MiningRig
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import Config
import time

RIGS = {
    "GRAM Mini Rig": {"coin": "GRAMUSDT", "price": 200.0, "reward": 1500.0},
    "ETH GPU Farm":  {"coin": "ETHUSDT",  "price": 600.0, "reward": 0.04},
    "BTC ASIC S19":  {"coin": "BTCUSDT",  "price": 1500.0, "reward": 0.004},
}

COINS = ["BTCUSDT",
         "ETHUSDT",
         "GRAMUSDT"]

def get_bybit_data():
    prices = {}
    try:
        response = requests.get(
            Config.BYBIT_TICKERS_API,
            params={"category": "spot"},
            timeout=Config.REQUEST_TIMEOUT_SECONDS
        )
        all_tickers = response.json()["result"]["list"]
        for ticker in all_tickers:
            if ticker["symbol"] in COINS:
                prices[ticker["symbol"]] = float(ticker["lastPrice"])
    except Exception:
        print("Ошибка при получении данных с Bybit API")
        for coin in COINS:
            prices[coin] = 1
    return prices

def make_chart():
    os.makedirs("static", exist_ok=True)
    try:
        response = requests.get(
            Config.BYBIT_KLINE_API,
            params={"category": "spot", "symbol": "BTCUSDT", "interval": "60", "limit": 168},
            timeout=5
        )
        data = response.json()["result"]["list"][::-1]
        prices = [float(item[4]) for item in data]
        df = pd.DataFrame({"price": prices})

        plt.figure(figsize=(7, 3))
        plt.plot(df["price"], color="orange")
        plt.title("Курс BTC за 7 дней (USD)")
        plt.grid(True)
        plt.savefig("static/chart.png")
        plt.close()
    except Exception:
        print("Ошибка при получении данных с Bybit Kline API")


def get_leaderboard(prices):
    leaderboard = []
    for user in User.query.all():
        total_value = user.usd_balance
        for coin in COINS:
            record = db.session.get(Portfolio, (user.id, coin))
            if record:
                total_value += record.amount * prices.get(coin, 0)
        leaderboard.append({
            "username": user.username, 
            "total_value": total_value}
            )
    leaderboard.sort(key=lambda x: x["total_value"], reverse=True)
    return leaderboard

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

def execute_trade(user, symbol, action, raw_amount):
    prices = get_bybit_data()
    price = prices.get(symbol, 0)
    if price <= 0:
        return

    try:
        amount = float(raw_amount)
    except (ValueError, TypeError):
        return

    if amount <= 0:
        return

    record = db.session.get(Portfolio, (user.id, symbol))

    if action == "buy" and user.usd_balance >= amount:
        coin_amount = amount / price
        user.usd_balance -= amount
        if record:
            record.amount += coin_amount
        else:
            db.session.add(Portfolio(user_id=user.id, symbol=symbol, amount=coin_amount))

    elif action == "sell" and record and record.amount >= amount:
        usd_amount = amount * price
        record.amount -= amount
        user.usd_balance += usd_amount

    db.session.commit()

def buy_mining_rig(user, rig_name):
    update_mining(user)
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
def get_coin_history(symbol="BTCUSDT"):
    url = f"https://api.bybit.com/v5/market/kline?category=spot&symbol={symbol}&interval=D&limit=14"
    try:
        res = requests.get(url, timeout=5).json()
        candles = res["result"]["list"][::-1]
        return [
            {
                "time": int(c[0]) // 1000,
                "open": float(c[1]),
                "high": float(c[2]),
                "low": float(c[3]),
                "close": float(c[4]),
            }
            for c in candles
        ]
    except Exception:
        return []