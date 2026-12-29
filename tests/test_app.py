from datetime import datetime, timezone
import pytest

from app import app, db
from model import Asset, Inspection, Alert, AlertAcknowledgement


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"

    with app.app_context():
        db.create_all()

        with app.test_client() as client:
            yield client

        db.session.remove()
        db.drop_all()

def create_asset():
    asset = Asset(
        asset_id="TEST-01",
        name="Test Motor",
        type="Motor",
        location="Chennai",
        warning_limit_C=70,
        critical_limit_C=85
    )
    db.session.add(asset)
    db.session.commit()
    return asset


def create_inspection(asset_id="TEST-01", max_temp=60,
                      mean_temp=50, key="test-key-1"):
    inspection = Inspection(
        asset_id=asset_id,
        timestamp=datetime.now(timezone.utc),
        max_temp_C=max_temp,
        mean_temp_C=mean_temp,
        idempotency_key=key
    )
    db.session.add(inspection)
    db.session.commit()
    return inspection


def create_alert(status="open", severity="critical"):
    asset = create_asset()
    inspection = create_inspection(asset_id=asset.asset_id)

    alert = Alert(
        inspection_id=inspection.id,
        severity=severity,
        status=status
    )
    db.session.add(alert)
    db.session.commit()
    return alert


def test_create_asset_success(client):
    response = client.post("/assets", json={
        "asset_id": "MOTOR-01",
        "name": "Motor",
        "type": "Industrial Motor",
        "location": "Chennai",
        "warning_limit_C": 70,
        "critical_limit_C": 85
    })
    assert response.status_code == 201


def test_create_asset_message(client):
    response = client.post("/assets", json={
        "asset_id": "MOTOR-02",
        "name": "Pump",
        "type": "Pump",
        "location": "Bangalore",
        "warning_limit_C": 65,
        "critical_limit_C": 90
    })
    assert response.json["message"] == "Asset created successfully"


def test_create_asset_saved_in_database(client):
    client.post("/assets", json={
        "asset_id": "MOTOR-03",
        "name": "Generator",
        "type": "Generator",
        "location": "Mumbai",
        "warning_limit_C": 70,
        "critical_limit_C": 85
    })
    assert db.session.get(Asset, "MOTOR-03") is not None


def test_create_asset_correct_name(client):
    client.post("/assets", json={
        "asset_id": "MOTOR-04",
        "name": "Cooling Motor",
        "type": "Motor",
        "location": "Delhi",
        "warning_limit_C": 70,
        "critical_limit_C": 85
    })
    asset = db.session.get(Asset, "MOTOR-04")
    assert asset.name == "Cooling Motor"


def test_create_asset_correct_location(client):
    client.post("/assets", json={
        "asset_id": "MOTOR-05",
        "name": "Motor",
        "type": "Motor",
        "location": "Hyderabad",
        "warning_limit_C": 70,
        "critical_limit_C": 85
    })
    asset = db.session.get(Asset, "MOTOR-05")
    assert asset.location == "Hyderabad"


def test_create_asset_temperature_limits(client):
    client.post("/assets", json={
        "asset_id": "MOTOR-06",
        "name": "Motor",
        "type": "Motor",
        "location": "Chennai",
        "warning_limit_C": 75,
        "critical_limit_C": 95
    })
    asset = db.session.get(Asset, "MOTOR-06")
    assert asset.warning_limit_C == 75
    assert asset.critical_limit_C == 95


def test_create_asset_timestamp(client):
    client.post("/assets", json={
        "asset_id": "MOTOR-07",
        "name": "Motor",
        "type": "Motor",
        "location": "Chennai",
        "warning_limit_C": 70,
        "critical_limit_C": 85
    })
    asset = db.session.get(Asset, "MOTOR-07")
    assert asset.created_at is not None


def test_get_assets_empty(client):
    response = client.get("/assets")
    assert response.status_code == 200
    assert response.json == []


def test_get_assets_single_asset(client):
    create_asset()
    response = client.get("/assets")
    assert response.status_code == 200
    assert len(response.json) == 1


def test_get_assets_multiple_assets(client):
    create_asset()

    db.session.add(Asset(
        asset_id="TEST-02",
        name="Pump",
        type="Pump",
        location="Mumbai",
        warning_limit_C=60,
        critical_limit_C=80
    ))
    db.session.commit()

    response = client.get("/assets")
    assert len(response.json) == 2


def test_get_assets_response_fields(client):
    create_asset()
    response = client.get("/assets")

    asset = response.json[0]

    assert set(asset.keys()) == {
        "asset_id", "name", "type", "location",
        "warning_limit_C", "critical_limit_C"
    }


def test_create_inspection_missing_idempotency_key(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 50,
        "mean_temp_C": 40
    })

    assert response.status_code == 400


def test_create_inspection_empty_idempotency_key(client):
    response = client.post("/inspections", json={
        "idempotency_key": "",
        "asset_id": "TEST-01"
    })

    assert response.status_code == 400


def test_create_inspection_asset_not_found(client):
    response = client.post("/inspections", json={
        "asset_id": "UNKNOWN",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 50,
        "mean_temp_C": 40,
        "idempotency_key": "key-1"
    })

    assert response.status_code == 404


def test_create_inspection_success(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 50,
        "mean_temp_C": 40,
        "idempotency_key": "key-2"
    })

    assert response.status_code == 201


def test_inspection_below_warning_threshold(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 60,
        "mean_temp_C": 50,
        "idempotency_key": "key-3"
    })

    assert response.json["alert"] is None


def test_inspection_at_warning_threshold(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 70,
        "mean_temp_C": 60,
        "idempotency_key": "key-4"
    })

    assert response.json["alert"]["severity"] == "warning"


def test_inspection_between_warning_and_critical(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 80,
        "mean_temp_C": 60,
        "idempotency_key": "key-5"
    })

    assert response.json["alert"]["severity"] == "warning"


def test_inspection_at_critical_threshold(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 85,
        "mean_temp_C": 70,
        "idempotency_key": "key-6"
    })

    assert response.json["alert"]["severity"] == "critical"


def test_inspection_above_critical_threshold(client):
    create_asset()

    response = client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 100,
        "mean_temp_C": 80,
        "idempotency_key": "key-7"
    })

    assert response.json["alert"]["severity"] == "critical"


def test_duplicate_idempotency_key(client):
    create_asset()

    payload = {
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 50,
        "mean_temp_C": 40,
        "idempotency_key": "duplicate-key"
    }

    first = client.post("/inspections", json=payload)
    second = client.post("/inspections", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json["inspection_id"] == second.json["inspection_id"]


def test_duplicate_key_does_not_create_inspection(client):
    create_asset()

    payload = {
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 50,
        "mean_temp_C": 40,
        "idempotency_key": "unique-key"
    }

    client.post("/inspections", json=payload)
    client.post("/inspections", json=payload)

    assert Inspection.query.count() == 1


def test_inspection_saved_temperature_values(client):
    create_asset()

    client.post("/inspections", json={
        "asset_id": "TEST-01",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "max_temp_C": 75,
        "mean_temp_C": 65,
        "idempotency_key": "key-8"
    })

    inspection = Inspection.query.first()

    assert inspection.max_temp_C == 75
    assert inspection.mean_temp_C == 65


def test_get_inspections_not_found(client):
    response = client.get("/assets/UNKNOWN/inspections")
    assert response.status_code == 404


def test_get_inspections_single(client):
    create_asset()
    create_inspection()

    response = client.get("/assets/TEST-01/inspections")

    assert response.status_code == 200
    assert len(response.json) == 1


def test_get_inspections_response_fields(client):
    create_asset()
    create_inspection()

    response = client.get("/assets/TEST-01/inspections")

    assert set(response.json[0].keys()) == {
        "id", "asset_id", "max_temp_C",
        "mean_temp_C", "timestamp"
    }


def test_get_inspections_multiple(client):
    create_asset()
    create_inspection(key="key-a")
    create_inspection(key="key-b")

    response = client.get("/assets/TEST-01/inspections")

    assert len(response.json) == 2


def test_get_inspections_descending_timestamp(client):
    create_asset()

    older = Inspection(
        asset_id="TEST-01",
        timestamp=datetime(2026, 1, 1),
        max_temp_C=50,
        mean_temp_C=40,
        idempotency_key="older"
    )

    newer = Inspection(
        asset_id="TEST-01",
        timestamp=datetime(2026, 2, 1),
        max_temp_C=60,
        mean_temp_C=50,
        idempotency_key="newer"
    )

    db.session.add_all([older, newer])
    db.session.commit()

    response = client.get("/assets/TEST-01/inspections")

    assert response.json[0]["id"] == newer.id


def test_get_inspections_filters_by_asset(client):
    create_asset()

    db.session.add(Asset(
        asset_id="TEST-02",
        name="Pump",
        type="Pump",
        location="Mumbai",
        warning_limit_C=60,
        critical_limit_C=80
    ))
    db.session.commit()

    create_inspection(asset_id="TEST-01", key="key-a")
    create_inspection(asset_id="TEST-02", key="key-b")

    response = client.get("/assets/TEST-01/inspections")

    assert len(response.json) == 1
    assert response.json[0]["asset_id"] == "TEST-01"


def test_get_alerts_empty(client):
    response = client.get("/alerts")

    assert response.status_code == 200
    assert response.json == []


def test_get_alerts_single_open(client):
    create_alert()

    response = client.get("/alerts")

    assert len(response.json) == 1


def test_get_alerts_only_open(client):
    create_alert(status="open")

    response = client.get("/alerts")

    assert all(row["status"] == "open" for row in response.json)


def test_get_alerts_excludes_acknowledged(client):
    create_alert(status="acknowledged")

    response = client.get("/alerts")

    assert response.json == []


def test_get_alerts_response_fields(client):
    create_alert()

    response = client.get("/alerts")

    assert set(response.json[0].keys()) == {
        "id", "inspection_id", "severity", "status"
    }


def test_update_asset_not_found(client):
    response = client.patch("/assets/UNKNOWN", json={
        "name": "Updated Motor"
    })

    assert response.status_code == 404


def test_update_asset_name(client):
    create_asset()

    response = client.patch("/assets/TEST-01", json={
        "name": "Updated Motor"
    })

    assert response.status_code == 200
    assert db.session.get(Asset, "TEST-01").name == "Updated Motor"


def test_update_asset_location(client):
    create_asset()

    client.patch("/assets/TEST-01", json={
        "location": "Bangalore"
    })

    assert db.session.get(Asset, "TEST-01").location == "Bangalore"


def test_update_asset_warning_limit(client):
    create_asset()

    client.patch("/assets/TEST-01", json={
        "warning_limit_C": 75
    })

    assert db.session.get(Asset, "TEST-01").warning_limit_C == 75


def test_update_asset_critical_limit(client):
    create_asset()

    client.patch("/assets/TEST-01", json={
        "critical_limit_C": 95
    })

    assert db.session.get(Asset, "TEST-01").critical_limit_C == 95


def test_update_multiple_asset_fields(client):
    create_asset()

    client.patch("/assets/TEST-01", json={
        "name": "New Motor",
        "location": "Delhi",
        "warning_limit_C": 75,
        "critical_limit_C": 95
    })

    asset = db.session.get(Asset, "TEST-01")

    assert asset.name == "New Motor"
    assert asset.location == "Delhi"
    assert asset.warning_limit_C == 75
    assert asset.critical_limit_C == 95


def test_update_asset_preserves_unmodified_fields(client):
    create_asset()

    client.patch("/assets/TEST-01", json={
        "name": "Updated Motor"
    })

    asset = db.session.get(Asset, "TEST-01")

    assert asset.location == "Chennai"
    assert asset.warning_limit_C == 70
    assert asset.critical_limit_C == 85


def test_update_asset_response_message(client):
    create_asset()

    response = client.patch("/assets/TEST-01", json={
        "name": "Updated Motor"
    })

    assert response.json["message"] == "Asset updated successfully"


def test_acknowledge_alert_not_found(client):
    response = client.patch("/alerts/999/acknowledge", json={
        "acknowledged_by": "Engineer1"
    })

    assert response.status_code == 404


def test_acknowledge_already_acknowledged_alert(client):
    alert = create_alert(status="acknowledged")

    response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    assert response.status_code == 409


def test_acknowledge_alert_missing_user(client):
    alert = create_alert()

    response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={}
    )

    assert response.status_code == 400


def test_acknowledge_alert_empty_user(client):
    alert = create_alert()

    response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": ""}
    )

    assert response.status_code == 400


def test_acknowledge_alert_success(client):
    alert = create_alert()

    response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    assert response.status_code == 200


def test_acknowledge_alert_status_updated(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    assert db.session.get(Alert, alert.id).status == "acknowledged"


def test_acknowledge_alert_user_saved(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    assert db.session.get(Alert, alert.id).acknowledged_by == "Engineer1"


def test_acknowledge_alert_timestamp_saved(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    assert db.session.get(Alert, alert.id).acknowledged_at is not None


def test_acknowledge_creates_history(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    history = AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).first()

    assert history is not None


def test_acknowledge_history_previous_status(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    history = AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).first()

    assert history.previous_status == "open"


def test_acknowledge_history_new_status(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    history = AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).first()

    assert history.new_status == "acknowledged"


def test_acknowledge_history_user(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    history = AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).first()

    assert history.acknowledged_by == "Engineer1"


def test_repeated_acknowledgement_does_not_create_history(client):
    alert = create_alert()

    client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer1"}
    )

    second_response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={"acknowledged_by": "Engineer2"}
    )

    assert second_response.status_code == 409
    assert AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).count() == 1
