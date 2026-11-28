from data_pipeline.event_rainfall_linkage import analyze_event_rainfall


def test_linkage_is_withheld_without_verified_units_window_and_coordinates():
    result = analyze_event_rainfall([{"date": "2020-01-01"}], [{"rainfall_as_reported": "2"}])

    assert result["status"] == "withheld_unverified_inputs"
    assert result["calculation_performed"] is False
    assert "verified rainfall unit" in result["missing_evidence"]
    assert "verified station/dam coordinates for proximity" in result["missing_evidence"]
