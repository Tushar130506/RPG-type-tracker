"""Start Life RPG and open it in the browser: python run.py"""

import argparse
import threading
import webbrowser

import uvicorn

from app.main import create_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Life RPG")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args()

    url = f"http://localhost:{args.port}"
    if not args.no_browser:
        threading.Timer(1, webbrowser.open, [url]).start()
    print(f"Life RPG is running at {url}  (Ctrl+C to stop)")
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning")
