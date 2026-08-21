"""MARVIS System API"""
import platform
import psutil
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.auth.security import verify_session
from backend.core.config import settings
from backend.database.database import get_db
from packages.ai-core.providers import model_router


router = APIRouter()


def get_current_user(request: Request, db: Session = Depends(get_db)):
    """Get current authenticated user"""
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
    session = verify_session(db, token)
    if not session:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return session.owner_id


def get_tool_version(command: str) -> dict:
    """Get tool version"""
    executable = shutil.which(command)
    if not executable:
        return {"name": command, "available": False, "version": None}
    
    try:
        import subprocess
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=5
        )
        output = (result.stdout or result.stderr).strip().splitlines()
        return {
            "name": command,
            "available": result.returncode == 0,
            "version": output[0] if output else "available"
        }
    except Exception as e:
        return {"name": command, "available": False, "version": str(e)}


@router.get("/health")
async def system_health():
    """System health check"""
    return {
        "status": "ok",
        "version": "1.0.0",
        "mode": "local-only" if settings.LOCAL_ONLY_MODE else "hybrid"
    }


@router.get("/diagnostics")
async def system_diagnostics(
    current_user: int = Depends(get_current_user)
):
    """Comprehensive system diagnostics"""
    
    # Check development tools
    tools = ["python", "java", "node", "git", "docker", "mvn", "gradle", "go", "rustc", "ollama"]
    tool_status = [get_tool_version(tool) for tool in tools]
    
    # AI providers
    try:
        providers = []
        for name, provider in model_router.providers.items():
            providers.append({
                "name": name,
                "available": provider.health(),
                "models": len(provider.list_models())
            })
    except Exception:
        providers = []
    
    # System resources
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(str(settings.BASE_DIR))
        
        system_resources = {
            "cpu_percent": cpu_percent,
            "memory": {
                "total": memory.total,
                "available": memory.available,
                "percent": memory.percent
            },
            "disk": {
                "total": disk.total,
                "used": disk.used,
                "free": disk.free,
                "percent": disk.percent
            }
        }
    except Exception:
        system_resources = {}
    
    return {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor()
        },
        "tools": tool_status,
        "ai_providers": providers,
        "resources": system_resources,
        "local_only_mode": settings.LOCAL_ONLY_MODE,
        "cloud_ai_enabled": settings.CLOUD_AI_ENABLED
    }


@router.get("/models")
async def list_models(
    current_user: int = Depends(get_current_user)
):
    """List available AI models"""
    try:
        models = model_router.list_all_models()
        return {
            "models": [
                {
                    "name": model.name,
                    "provider": model.provider,
                    "capabilities": model.capabilities,
                    "context_length": model.context_length,
                    "size": model.size
                }
                for model in models
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/storage")
async def storage_info(
    current_user: int = Depends(get_current_user)
):
    """Get storage information"""
    storage_path = settings.STORAGE_PATH
    vector_db_path = settings.VECTOR_DB_PATH
    projects_path = settings.PROJECTS_PATH
    
    def get_dir_size(path: Path) -> int:
        """Get directory size"""
        if not path.exists():
            return 0
        total = 0
        for item in path.rglob("*"):
            if item.is_file():
                total += item.stat().st_size
        return total
    
    return {
        "storage": {
            "path": str(storage_path),
            "size": get_dir_size(storage_path)
        },
        "vector_db": {
            "path": str(vector_db_path),
            "size": get_dir_size(vector_db_path)
        },
        "projects": {
            "path": str(projects_path),
            "size": get_dir_size(projects_path)
        }
    }
