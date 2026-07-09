import sys
from pathlib import Path

# Add root folder to python path so we can import modules from backend
root_dir = Path(__file__).parent.parent
sys.path.append(str(root_dir))

try:
    from backend.server import app
except Exception as e:
    import traceback
    from fastapi import FastAPI
    
    app = FastAPI(title="Fallback Debug API")
    
    @app.api_route("/{path_name:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"])
    async def fallback_route(path_name: str):
        return {
            "status": "error",
            "message": "Failed to import backend.server during startup.",
            "error_type": type(e).__name__,
            "error_message": str(e),
            "traceback": traceback.format_exc()
        }
