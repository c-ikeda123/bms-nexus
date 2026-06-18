import tkinter as tk
from tkinter import filedialog, messagebox
import json
import os
import sys
import threading
import webbrowser
import time
import logging
from app import app  # Import Flask app

CONFIG_FILE = "config.json"
LOG_FILE = "server.log"

# Setup logging for WARNING and above
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.WARNING,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Redirect stdout/stderr to avoid crashes in windowed mode (PyInstaller)
class DummyStream:
    def write(self, text): pass
    def flush(self): pass

if sys.stdout is None or not hasattr(sys.stdout, 'fileno'):
    sys.stdout = DummyStream()
if sys.stderr is None or not hasattr(sys.stderr, 'fileno'):
    sys.stderr = DummyStream()

class LauncherGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("BMS Nexus Recommend - Launcher")
        self.root.geometry("500x250")
        self.root.resizable(False, False)
        
        # Ensure process completely terminates when window is closed
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Center window
        self.root.eval('tk::PlaceWindow . center')
        
        self.config = self.load_config()
        self.server_thread = None
        
        self.create_widgets()

    def on_closing(self):
        self.root.destroy()
        os._exit(0)  # Force kill the entire process and all threads immediately

    def load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logging.warning(f"Failed to load config: {e}")
        return {"score_db_path": ""}

    def save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=4)
        except Exception as e:
            logging.warning(f"Failed to save config: {e}")

    def create_widgets(self):
        # Title
        title_label = tk.Label(self.root, text="BMS Nexus Recommend", font=("Helvetica", 16, "bold"))
        title_label.pack(pady=15)
        
        # DB Selection Frame
        frame = tk.Frame(self.root)
        frame.pack(pady=5, fill=tk.X, padx=20)
        
        info_label = tk.Label(frame, text="beatoraja: beatoraja/player/<name>/score.db\nLR2: LR2files/Database/Score/<プレイヤーID>.db", font=("Helvetica", 9), fg="#555", justify=tk.LEFT)
        info_label.pack(side=tk.TOP, anchor="w", pady=(0, 5))
        
        path_frame = tk.Frame(frame)
        path_frame.pack(fill=tk.X)
        
        lbl = tk.Label(path_frame, text="Score DB Path:")
        lbl.pack(side=tk.LEFT)
        
        self.path_var = tk.StringVar(value=self.config.get("score_db_path", ""))
        entry = tk.Entry(path_frame, textvariable=self.path_var, width=40)
        entry.pack(side=tk.LEFT, padx=10)
        
        btn_browse = tk.Button(path_frame, text="Browse...", command=self.browse_db)
        btn_browse.pack(side=tk.LEFT)
        
        # Start Button
        self.btn_start = tk.Button(self.root, text="Start Server & Open Browser", 
                                  font=("Helvetica", 12), bg="#6366f1", fg="white", 
                                  command=self.start_app, width=25, height=2)
        self.btn_start.pack(pady=20)
        
        # Status Label
        self.lbl_status = tk.Label(self.root, text="Ready.", fg="gray")
        self.lbl_status.pack(side=tk.BOTTOM, pady=5)

    def browse_db(self):
        filename = filedialog.askopenfilename(
            title="Select score.db",
            filetypes=[("Database Files", "*.db"), ("All Files", "*.*")]
        )
        if filename:
            self.path_var.set(filename)

    def run_flask(self):
        # Route Flask/Werkzeug logs to the file
        log = logging.getLogger('werkzeug')
        log.setLevel(logging.WARNING)
        
        try:
            # Run app
            app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
        except Exception as e:
            logging.error(f"Flask Server Error: {e}")

    def start_app(self):
        db_path = self.path_var.get().strip()
        if not db_path or not os.path.exists(db_path):
            messagebox.showerror("Error", "Please select a valid score.db file!")
            return
            
        # Save config
        self.config["score_db_path"] = db_path
        self.save_config()
        
        self.lbl_status.config(text="Starting server...", fg="blue")
        self.btn_start.config(state=tk.DISABLED, text="Server Running")
        self.root.update()
        
        # Start server if not already running
        if self.server_thread is None or not self.server_thread.is_alive():
            self.server_thread = threading.Thread(target=self.run_flask, daemon=True)
            self.server_thread.start()
            
            # Wait a moment for server to start
            time.sleep(1.5)
            
        self.lbl_status.config(text="Opening browser...", fg="green")
        webbrowser.open("http://127.0.0.1:5000")
        
        self.lbl_status.config(text="Running at http://127.0.0.1:5000")

if __name__ == "__main__":
    root = tk.Tk()
    app_gui = LauncherGUI(root)
    root.mainloop()
