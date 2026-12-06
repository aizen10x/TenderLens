from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Any

from backend.app.ai_assistant import chat


router = APIRouter(
    prefix="/api",
    tags=["AI Assistant"]
)


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=10000
    )
    analysis_context: dict[str, Any] | None = None


@router.post("/chat")
async def ai_chat(request: ChatRequest):
    try:
        result = await chat(
            request.message.strip(),
            request.analysis_context
        )

        if result.get("status") == "ERROR":
            raise HTTPException(
                status_code=502,
                detail=result.get("answer", "AI assistant failed.")
            )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"AI assistant error: {str(error)}"
        )
