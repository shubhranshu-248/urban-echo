from urban_echo.core import pii
from urban_echo.issues import scoring


def test_pii_screen_kinds():
    assert pii.screen("Call +91 98765 43210 now") == ["phone_number"]
    assert pii.screen("mail me a@b.co") == ["email"]
    assert pii.screen("my id 1234 5678 9012") == ["id_number"]
    assert pii.screen("car MH-31-AB-1234 parked") == ["vehicle_plate"]
    assert pii.screen("Pothole about 2 metres wide near lamp post 14") == []


def test_photo_plausibility_bounds():
    assert scoring.photo_is_plausible({"distance_m": 40, "age_days": 1})
    assert not scoring.photo_is_plausible({"distance_m": 400, "age_days": 1})
    assert not scoring.photo_is_plausible({"distance_m": 40, "age_days": 30})
    assert not scoring.photo_is_plausible({"has_gps": False})


def test_severity_caps_at_100():
    defs = [{"key": "a", "weight": 60}, {"key": "b", "weight": 60}]
    total, parts = scoring.severity(50, defs, ["a", "b"])
    assert total == 100 and len(parts) == 3


def test_confidence_grows_with_independent_evidence():
    low, _ = scoring.confidence(
        reporters=1, longest_description=5, photos=0, plausible_photos=0, moderator_confirmed=False
    )
    high, parts = scoring.confidence(
        reporters=3, longest_description=80, photos=2, plausible_photos=1, moderator_confirmed=True
    )
    assert low == 15 and high == 100
    assert [p.key for p in parts][-1] == "moderator_confirmed"
