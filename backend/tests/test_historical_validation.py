from data_pipeline.historical_validation import parse_event_date


def test_iso_event_date_is_parsed_without_guessing():
    assert parse_event_date("2020-08-13 00:00")[0:2] == ("2020-08-13", "parsed_iso")


def test_ambiguous_numeric_event_date_is_preserved_as_unparsed():
    assert parse_event_date("02-07-1967 00:00") == ("", "ambiguous_day_month_order")


def test_numeric_date_parses_only_when_order_is_unambiguous():
    assert parse_event_date("13-07-2018")[0:2] == ("2018-07-13", "parsed_unambiguous_numeric_order")
