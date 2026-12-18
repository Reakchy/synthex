import os
import requests
import pandas as pd
import matplotlib

from models import BalanceHistory, db, Portfolio, User, MiningRig, Transaction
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

DAILY_BONUS_AMOUNT = 500.0
DAILY_BONUS_COOLDOWN = 86400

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
    if symbol not in COINS:
        return False, "Неизвестная торговая пара"

    prices = get_bybit_data()
    price = prices.get(symbol, 0)
    if price <= 0:
        return False, "Не удалось получить актуальную цену"

    try:
        amount = float(raw_amount)
    except (ValueError, TypeError):
        return False, "Введите корректное число"

    if amount <= 0:
        return False, "Сумма должна быть больше нуля"

    record = db.session.get(Portfolio, (user.id, symbol))

    if action == "buy":
        if user.usd_balance < amount:
            return False, "Недостаточно средств на USD-балансе"
        coin_amount = amount / price
        usd_amount = amount
        user.usd_balance -= usd_amount
        if record:
            record.amount += coin_amount
        else:
            db.session.add(Portfolio(user_id=user.id, symbol=symbol, amount=coin_amount))

    elif action == "sell":
        if not record or record.amount < amount:
            return False, "Недостаточно монет для продажи"
        coin_amount = amount
        usd_amount = amount * price
        record.amount -= coin_amount
        user.usd_balance += usd_amount
    else:
        return False, "Неверное действие"

    tx = Transaction(
        user_id=user.id,
        symbol=symbol,
        action=action,
        coin_amount=coin_amount,
        usd_amount=usd_amount,
        price=price
    )
    db.session.add(tx)
    db.session.commit()
    return True, "Сделка успешно выполнена"

def buy_mining_rig(user, rig_name):
    update_mining(user)
    rig_info = RIGS.get(rig_name)
    if not rig_info:
        return False, "Выбранный риг не найден"

    if user.usd_balance < rig_info["price"]:
        return False, "Недостаточно USD для покупки оборудования"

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
    return True, f"Куплен {rig_name}"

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

def record_balance_snapshot(user, prices):
    portfolio = Portfolio.query.filter_by(user_id=user.id).all()
    crypto_usd = sum(p.amount * prices.get(p.symbol, 0.0) for p in portfolio)
    total_usd = user.usd_balance + crypto_usd

    snapshot = BalanceHistory(user_id=user.id, total_usd=total_usd, times=time.time())
    db.session.add(snapshot)
    db.session.commit()

def generate_portfolio_chart(user_id):
    records = BalanceHistory.query.filter_by(user_id=user_id).order_by(BalanceHistory.times).all()
    if not records:
        return None

    os.makedirs("static", exist_ok=True)
    
    df = pd.DataFrame([{"time": pd.to_datetime(r.times, unit="s"), "usd": r.total_usd} for r in records])
    
    plt.style.use('dark_background')
    ax = df.plot(x="time", y="usd", color='#ffc107', legend=False, figsize=(9, 4))
    
    chart_path = f"static/portfolio_{user_id}.png"
    ax.figure.savefig(chart_path, bbox_inches='tight')
    plt.close(ax.figure)
    
    return chart_path

def get_user_transactions(user_id, limit=20):
    return (
        Transaction.query
        .filter_by(user_id=user_id)
        .order_by(Transaction.created_at.desc())
        .limit(limit)
        .all()
    )


def calculate_portfolio_pnl(user_id, prices):
    pnl_report = {}
    for coin in COINS:
        txs = (
            Transaction.query
            .filter_by(user_id=user_id, symbol=coin)
            .order_by(Transaction.created_at.asc())
            .all()
        )
        total_bought_coins = 0.0
        total_bought_usd = 0.0
        realized_pnl = 0.0

        for tx in txs:
            if tx.action == "buy":
                total_bought_coins += tx.coin_amount
                total_bought_usd += tx.usd_amount
            elif tx.action == "sell" and total_bought_coins > 0:
                avg_buy_price = total_bought_usd / total_bought_coins
                cost_basis = avg_buy_price * tx.coin_amount
                realized_pnl += tx.usd_amount - cost_basis
                total_bought_coins = max(0.0, total_bought_coins - tx.coin_amount)
                total_bought_usd = max(0.0, total_bought_usd - cost_basis)

        record = db.session.get(Portfolio, (user_id, coin))
        current_amount = record.amount if record else 0.0
        current_price = prices.get(coin, 0.0)
        avg_price = (total_bought_usd / total_bought_coins) if total_bought_coins > 0 else 0.0
        unrealized_pnl = (current_price - avg_price) * current_amount if avg_price > 0 else 0.0

        pnl_report[coin] = {
            "avg_buy_price": round(avg_price, 4),
            "realized_pnl": round(realized_pnl, 2),
            "unrealized_pnl": round(unrealized_pnl, 2),
            "total_pnl": round(realized_pnl + unrealized_pnl, 2)
        }
    return pnl_report

def get_bonus_status(user):
    elapsed = time.time() - user.last_bonus
    if elapsed >= DAILY_BONUS_COOLDOWN:
        return {"available": True, "hours": 0, "minutes": 0}

    remaining = int(DAILY_BONUS_COOLDOWN - elapsed)
    hours = remaining // 3600
    minutes = (remaining % 3600) // 60
    return {"available": False, "hours": hours, "minutes": minutes}

def claim_daily_bonus(user):
    status = get_bonus_status(user)
    if not status["available"]:
        return False, f"Бонус будет доступен через {status['hours']} ч. {status['minutes']} мин."

    user.usd_balance += DAILY_BONUS_AMOUNT
    user.last_bonus = time.time()
    db.session.commit()
    return True, f"Вы получили ежедневный бонус: +${DAILY_BONUS_AMOUNT:.0f}!"