from datetime import datetime
from app import app, db
from model import Asset, Inspection, Alert, AlertAcknowledgement

import pytest
from app import app, db

@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client
            db.session.remove()
            db.drop_all()
def test_acknowledge_alert(client):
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

    inspection = Inspection(
        asset_id=asset.asset_id,
        timestamp=datetime.now(),
        max_temp_C=90,
        mean_temp_C=80,
        image_ref="test-image.jpg",
        idempotency_key="test-ack-101"
    )

    db.session.add(inspection)
    db.session.commit()

    alert = Alert(
        inspection_id=inspection.id,
        severity="critical",
        status="open"
    )

    db.session.add(alert)
    db.session.commit()

    response = client.patch(
        f"/alerts/{alert.id}/acknowledge",
        json={
            "acknowledged_by": "Engineer1"
        }
    )

    assert response.status_code == 200

    updated_alert = db.session.get(Alert, alert.id)

    assert updated_alert.status == "acknowledged"

    history = AlertAcknowledgement.query.filter_by(
        alert_id=alert.id
    ).first()

    assert history is not None
    assert history.previous_status == "open"
    assert history.new_status == "acknowledged"
    assert history.acknowledged_by == "Engineer1"
    assert history.acknowledged_at is not None