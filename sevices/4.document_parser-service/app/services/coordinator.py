def accept_request(event, engine=None) -> str:
    if engine is None:
        from app.runtime import get_job_store
        store = get_job_store()
        store.check_schema()
        return store.accept(event)
    # SQL adapter is retained only as an isolated local test/reference harness.
    from sqlalchemy import text
    from app.repositories.job_store import JobStore
    with engine.connect() as conn:
        cv = conn.execute(text(
            "SELECT id,user_id,file_url,file_type,version FROM cvs WHERE id=:id"
        ), {"id": event.cv_id}).mappings().first()
        workflow = conn.execute(text(
            "SELECT user_id,cv_id,retry_count,current_state,deleted_at FROM workflows WHERE id=:id"
        ), {"id": event.task_id}).mappings().first()
        if not cv or not workflow:
            raise ValueError("Document or workflow does not exist")
        if workflow["deleted_at"] is not None or workflow["current_state"] != "PARSING":
            raise ValueError("Workflow is not parsing")
        if event.attempt != workflow["retry_count"]:
            raise ValueError("Stale workflow attempt")
        if str(workflow["user_id"]) != str(cv["user_id"]) or str(workflow["cv_id"]) != event.cv_id:
            raise PermissionError("Workflow/document owner mismatch")
        if event.user_id and event.user_id != str(cv["user_id"]):
            raise PermissionError("Owner mismatch")
        if event.file_url != cv["file_url"] or event.file_type != cv["file_type"]:
            raise ValueError("Document source mismatch")
        if "document_version" in event.model_fields_set and event.document_version != cv["version"]:
            raise ValueError("Document revision mismatch")
    return JobStore(engine).enqueue(event, str(cv["user_id"]), cv["version"])
