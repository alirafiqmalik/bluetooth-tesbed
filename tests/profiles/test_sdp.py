from bth.profiles.sdp import (
    ServiceRecord, a2dp_sink_record, a2dp_source_record,
    avrcp_target_record, hfp_hf_record, hfp_ag_record,
)


def test_a2dp_sink_record_uuid():
    rec = a2dp_sink_record()
    assert rec.service_class_uuids == ("0000110b-0000-1000-8000-00805f9b34fb",)
    assert rec.profile == "A2DP"
    assert rec.role == "sink"


def test_a2dp_source_record_uuid():
    rec = a2dp_source_record()
    assert rec.service_class_uuids == ("0000110a-0000-1000-8000-00805f9b34fb",)
    assert rec.role == "source"


def test_avrcp_target_record_uuid():
    rec = avrcp_target_record()
    assert "0000110c-0000-1000-8000-00805f9b34fb" in rec.service_class_uuids


def test_hfp_records_distinct():
    hf = hfp_hf_record()
    ag = hfp_ag_record()
    assert hf.service_class_uuids != ag.service_class_uuids
    assert hf.profile == "HFP" and hf.role == "hf"
    assert ag.role == "ag"


def test_service_record_is_immutable():
    import dataclasses
    rec = a2dp_sink_record()
    assert dataclasses.is_dataclass(rec)
    try:
        rec.profile = "X"  # type: ignore[misc]
    except dataclasses.FrozenInstanceError:
        return
    raise AssertionError("ServiceRecord should be frozen")
