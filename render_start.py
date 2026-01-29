#!/usr/bin/env python3
"""
Wrapper script to run Telegram bot on Render without changing main code
"""
import os
import sys
import subprocess
import time
import threading
from flask import Flask

# Create a simple Flask web server to keep Render from sleeping
app = Flask(__name__)

@app.route('/')
def home():
    return "🤖 Telegram Auto Rename Bot is running!"

@app.route('/health')
def health():
    return "✅ Bot is healthy and running!"

@app.route('/ping')
def ping():
    return "pong"

def run_flask():
    """Run Flask web server in a separate thread"""
    print("🌐 Starting Flask web server on port 8080...")
    # Use Render's PORT environment variable or default to 8080
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port)

def run_telegram_bot():
    """Run the Telegram bot from your main file"""
    print("🤖 Starting Telegram bot...")
    # Run your original bot script
    os.system("python3 main.py")

def keep_alive():
    """Create an HTTP server to keep the bot alive on free tier"""
    import http.server
    import socketserver
    
    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(b"Bot is running!")
    
    port = int(os.environ.get('PORT', 8080))
    with socketserver.TCPServer(("", port), Handler) as httpd:
        print(f"🌐 Serving on port {port}")
        httpd.serve_forever()

if __name__ == "__main__":
    print("="*60)
    print("🚀 Starting Telegram Bot on Render (Free Tier)")
    print("="*60)
    
    # Start Flask in a thread
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    
    # Start the Telegram bot
    run_telegram_bot()