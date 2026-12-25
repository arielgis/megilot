import pytest
from h02 import parse_location, extract_frames


@pytest.mark.parametrize(
    "message, timestamp, latitude, longitude",
    [
        (
            b"*HQ,1234567890,V8,112806,A,3832.7803,N,9.9068,W,64.14,67,310826,FFFFF9FF,214,3,18106,9261854,20,21,126,0#",
            "2026-08-31T11:28:06+00:00",
            38.54634,
            -0.16511
        ),
        (
            b"*HQ,9001000002,V8,213945,A,3542.2043,N,38.6508,W,0.00,170,221025,FBFFF9FF,0,0,0,0,22,31,126,0#",
            "2025-10-22T21:39:45+00:00",
            35.70340,
            -0.64418
        )
    ]
)
def test_parse_location(message, timestamp, latitude, longitude):
    result = parse_location(message)

    assert result["gps_valid"] is True
    assert result["latitude"] == pytest.approx(latitude, abs=1e-5)
    assert result["longitude"] == pytest.approx(longitude, abs=1e-5)
    assert result["timestamp"].isoformat() == timestamp


def test_extract_frames():
    buffer = b"*HQ,123,V8,abc#*HQ,456,V8,def#*HQ,789"

    frames, remaining = extract_frames(buffer)

    assert frames == [
        b"*HQ,123,V8,abc#",
        b"*HQ,456,V8,def#"
    ]

    assert remaining == b"*HQ,789"



def test_real_sinotrack():
    message = (
        b"*HQ,7026318726,V8,111951,A,"
        b"3149.3649,N,03520.4476,E,"
        b"0.00,164,251226,fbfffbff,"
        b"425,03,7331,997899,11,15,36,48#"
    )

    result = parse_location(message)

    assert result["gps_valid"] is True
    assert result["latitude"] == pytest.approx(
        31.82274833, abs=1e-6
    )
    assert result["longitude"] == pytest.approx(
        35.34079333, abs=1e-6
    )
    assert result["speed"] == 0
    assert result["direction"] == 164
    assert result["timestamp"].isoformat() == (
        "2026-12-25T11:19:51+00:00"
    )