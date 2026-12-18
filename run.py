import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Development server only. For Windows use Waitress in production.
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5000")),
        debug=False,
    )
