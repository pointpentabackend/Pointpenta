import sys
from pathlib import Path

# Add root folder to python path so we can import modules from backend
root_dir = Path(__file__).parent.parent
sys.path.append(str(root_dir))

from backend.server import app
