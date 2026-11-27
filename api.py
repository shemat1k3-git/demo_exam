"""Универсальный GET /api/products для учебного варианта."""
from flask import Flask, jsonify
import psycopg2
from decimal import Decimal
from settings import DB

app = Flask(__name__)


@app.get("/api/products")
def products():
    try:
        with psycopg2.connect(**DB) as conn, conn.cursor() as cur:
            cur.execute("SELECT code, name, price FROM public.products ORDER BY code")
            rows = cur.fetchall()
        data = []
        for code, name, price in rows:
            if isinstance(price, Decimal):
                price = float(price)
            data.append({
                "code": code,
                "display_name": f"{code} — {name}",  # длинное тире
                "price": price,
            })
        return jsonify(data), 200
    except Exception:
        # Без текста исключения и без пароля
        return jsonify({"error": "База данных недоступна"}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
