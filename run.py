"""
FocusLearn AI - Main Application Runner
Starts the Flask server and serves the full client UI and REST APIs.
"""
import os
import sys
from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print(f"==================================================")
    print(f"FocusLearn AI - Application Running")
    print(f"Address: http://127.0.0.1:{port}")
    print(f"Press CTRL+C to quit")
    print(f"==================================================")
    app.run(host="127.0.0.1", port=port, debug=True)
