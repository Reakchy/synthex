from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy
import time

db = SQLAlchemy()

class User(db.Model):
    #создание аккаунта
    id = db.Column(
        db.Integer, 
        primary_key=True
    )

    username = db.Column(
        db.String(80), 
        unique=True, 
        nullable=False
    )

    usd_balance = db.Column(
        db.Float, 
        default=10000.0, 
        nullable=False
    ) 

    created_at = db.Column(
        db.DateTime, 
        default=lambda: datetime.now(timezone.utc), 
        nullable=False
    )

    portfolios = db.relationship(
        "Portfolio", 
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    rigs = db.relationship(
        "MiningRig",
        backref="user",
        lazy=True,
        cascade="all, delete-orphan"
    )

    last_mined = db.Column(
        db.Float,
        default=time.time,
        nullable=False
    )

    last_bonus = db.Column(
        db.Float,
        default=0.0,
        nullable=False
    )


class Portfolio(db.Model):
    #список монет пользователя
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        primary_key=True
    )
    
    symbol = db.Column(
        db.String(25),
        nullable=False,
        primary_key=True
    )

    amount = db.Column(
        db.Float,
        nullable=False
    )

class MiningRig(db.Model):
    #майнинг риги
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        primary_key=True
    )

    rig_name = db.Column(
        db.String(80),
        nullable=False,
        primary_key=True
    )

    rig_type = db.Column(
        db.String(80),
        nullable=False
    )

    rig_amount = db.Column(
        db.Integer,
        nullable=False
    )

class BalanceHistory(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )
    user_id = db.Column(
        db.Integer, 
        db.ForeignKey('user.id'), 
        nullable=False
    )
    total_usd = db.Column(
        db.Float, 
        nullable=False
    )
    times = db.Column(
        db.Float, 
        default=time.time
    )

class Transaction(db.Model):
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    symbol = db.Column(
        db.String(25),
        nullable=False
    )

    action = db.Column(
        db.String(10),
        nullable=False
    )

    coin_amount = db.Column(
        db.Float,
        nullable=False
    )

    usd_amount = db.Column(
        db.Float,
        nullable=False
    )

    price = db.Column(
        db.Float,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
