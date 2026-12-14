import os
import requests
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from flask import Flask, render_template, request, redirect, url_for, session
from config import Config
from models import db, User, Portfolio

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

COINS = ["BTCUSDT", "ETHUSDT", "GRAMUSDT"]
def get_bybit_data():
    prices = {}
    try:
        response = requests.get(
            app.config["BYBIT_TICKERS_API"],
            params={"category": "spot"},
            timeout=app.config["REQUEST_TIMEOUT_SECONDS"]
        )
        all_tickers = response.json()["result"]["list"]
        print(all_tickers)
        for ticker in all_tickers:
            if ticker["symbol"] in COINS:
                prices[ticker["symbol"]] = float(ticker["lastPrice"])
    except Exception:
        print("Ошибка при получении данных с Bybit API")
        for coin in COINS:
            prices[coin] = 1

    return prices       

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)