import sys
import os
from pathlib import Path
from fastapi import FastAPI

# Add root folder to python path so we can import modules from backend
root_dir = Path(__file__).parent.parent
sys.path.append(str(root_dir))

# Declare app at the absolute top-level of the module so Vercel's static
# analyzer can easily find it during build time.
app = FastAPI(title="PointPenta API Gateway")

try:
    from backend.server import app as real_app
    app = real_app
except Exception as e:
    import traceback
    
    debug_app = FastAPI(title="Fallback Debug API")
    
    @debug_app.api_route("/{path_name:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"])
    async def fallback_route(path_name: str):
        return {
            "status": "error",
            "message": "Failed to import backend.server during startup.",
            "error_type": type(e).__name__,
            "error_message": str(e),
            "traceback": traceback.format_exc()
        }
    
    app = debug_app
