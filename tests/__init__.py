import sys
from pathlib import Path

# модули бота импортируются как соседи, как при запуске python bot/main.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bot"))
