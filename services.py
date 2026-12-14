import os
import requests
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import Config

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

