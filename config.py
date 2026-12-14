import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "your_secret_key_here")
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'app.db')}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    BYBIT_TICKERS_API = "https://api.bybit.com/v5/market/tickers"
    BYBIT_KLINE_API = "https://api.bybit.com/v5/market/kline"
    REQUEST_TIMEOUT_SECONDS = 10
