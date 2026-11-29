from webhook import build_webhook_payload

SEGMENT = {
    "index": 0,
    "startSec": 0.0,
    "endSec": 3.0,
    "probs": {"original": 0.1, "time_stretch": 0.8, "pitch_shift": 0.1},
}


def test_success_reports_completed_with_score_segments_label_and_model() -> None:
    result = {
        "status": "success",
        "manipulation_score": 0.82,
        "is_manipulated": True,
        "label": "time_stretch",
        "segments": [SEGMENT],
        "model_version": "mixauditor.pt@2026-10-26T21:13:05+00:00",
    }

    assert build_webhook_payload("id-1", result) == {
        "metadataId": "id-1",
        "status": "completed",
        "score": 0.82,
        "isManipulated": True,
        "label": "time_stretch",
        "segments": [SEGMENT],
        "modelVersion": "mixauditor.pt@2026-10-26T21:13:05+00:00",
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
