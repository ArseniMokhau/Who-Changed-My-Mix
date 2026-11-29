from typing import Any


def build_webhook_payload(metadata_id: str, analysis_result: dict[str, Any]) -> dict[str, Any]:
    """Payload for the API's AI result webhook. Failures are reported too, so no upload waits forever."""
    if analysis_result.get("status") == "success":
        return {
            "metadataId": metadata_id,
            "status": "completed",
            "score": analysis_result["manipulation_score"],
            "isManipulated": analysis_result["is_manipulated"],
            "label": analysis_result["label"],
            "segments": analysis_result["segments"],
            "modelVersion": analysis_result["model_version"],
        }
    return {
        "metadataId": metadata_id,
        "status": "failed",
        "error": analysis_result.get("message") or "Analysis failed without a message.",
    }
