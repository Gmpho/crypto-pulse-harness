"""Skill memory and context endpoints."""

import logging
from fastapi import APIRouter
from crypto_pulse.context.skill_memory import SkillMemoryManager

logger = logging.getLogger(__name__)
router = APIRouter(tags=["memory"])


@router.get("/memory")
async def get_memory():
    mem = SkillMemoryManager()
    try:
        content = mem.load()
        return {"memory": content, "path": str(mem.file_path)}
    except Exception as e:
        logger.error(f"Memory load failed: {e}")
        return {"memory": None, "path": "", "error": str(e)}


@router.get("/memory/heuristics")
async def get_heuristics():
    mem = SkillMemoryManager()
    try:
        content = mem.load()
        heuristics = content.get("heuristics", []) if isinstance(content, dict) else []
        return {"heuristics": heuristics, "count": len(heuristics)}
    except Exception as e:
        logger.error(f"Heuristics load failed: {e}")
        return {"heuristics": [], "count": 0, "error": str(e)}
