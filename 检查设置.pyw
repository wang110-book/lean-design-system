"""Double-click to edit the shared browser preference without a console."""
import runpy
from pathlib import Path

if __name__ == "__main__":
    try:
        runpy.run_path(str(Path(__file__).resolve().parent / "scripts/browser_settings.py"))["launch"]()
    except Exception as exc:
        from tkinter import messagebox
        messagebox.showerror("Lean Design System", f"无法打开检查设置。\n{exc}")
