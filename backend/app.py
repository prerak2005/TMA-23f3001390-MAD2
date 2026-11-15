from flask import Flask
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///trekking.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Create db here first so models.py can do: from app import db
db = SQLAlchemy(app)

# Import models AFTER db exists (avoids circular import: app -> models -> app)
import models  # noqa: F401

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
