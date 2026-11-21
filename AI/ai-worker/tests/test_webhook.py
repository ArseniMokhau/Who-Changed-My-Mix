from webhook import build_webhook_payload


def test_success_reports_completed_with_score() -> None:
    result = {"status": "success", "manipulation_score": 0.82, "is_manipulated": True}

    assert build_webhook_payload("id-1", result) == {
        "metadataId": "id-1",
        "status": "completed",
        "score": 0.82,
        "isManipulated": True,
    }


def test_error_reports_failed_with_reason() -> None:
    result = {"status": "error", "message": "No trained weights at weights/mixauditor.pt."}

    assert build_webhook_payload("id-2", result) == {
        "metadataId": "id-2",
        "status": "failed",
        "error": "No trained weights at weights/mixauditor.pt.",
    }


def test_error_without_message_still_reports_failed() -> None:
    assert build_webhook_payload("id-3", {"status": "error"}) == {
        "metadataId": "id-3",
        "status": "failed",
        "error": "Analysis failed without a message.",
    }
