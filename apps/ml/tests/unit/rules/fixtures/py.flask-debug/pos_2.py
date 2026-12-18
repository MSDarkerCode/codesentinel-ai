from flask import Flask

flask_app = Flask(__name__)


def main():
    flask_app.run(host="0.0.0.0", port=8000, debug=True)
