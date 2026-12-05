from fastapi import APIRouter, HTTPException, Request, status

from app.schemas import MatchRequested


router = APIRouter(prefix="/internal", tags=["internal"])


@router.get("/recommendations/{user_id}")
async def get_recommendations(user_id: str, request: Request) -> dict:
    async with request.app.state.session_factory() as session:
        repository = request.app.state.recommendation_repository_factory(session)
        recommendations, gaps = await repository.get_latest_for_user(user_id)
    if not recommendations:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recommendations not found",
        )
    return {
        "recommendations": [item.model_dump(by_alias=True) for item in recommendations],
        "gaps": [item.model_dump(by_alias=True) for item in gaps],
    }


@router.post("/retry/{task_id}", status_code=status.HTTP_202_ACCEPTED)
async def retry_match(task_id: str, request: Request) -> dict[str, str]:
    async with request.app.state.session_factory() as session:
        repository = request.app.state.recommendation_repository_factory(session)
        user_id = await repository.get_user_id_for_task(task_id)
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Matching task not found",
        )
    await request.app.state.publisher.publish_requested(
        MatchRequested(taskId=task_id, userId=user_id).model_dump(by_alias=True)
    )
    return {"taskId": task_id, "status": "queued"}
