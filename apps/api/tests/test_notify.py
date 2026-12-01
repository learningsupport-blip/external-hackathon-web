from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select

from app.database import SessionLocal
from app.models import Hackathon, NotificationDelivery, NotificationJob
from app.services.hackathons import complete_overdue
from app.services.notifications import tick
from app.config import get_settings
from tests.test_core import create_hackathon, login


def test_interest_notifies_when_the_deadline_is_inside_three_days(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Interest Cup")
    near = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    assert client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"submission_deadline": near}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    marked = client.put(f"/api/v1/hackathons/{created['slug']}/interest")
    assert marked.status_code == 204, marked.text
    db = SessionLocal()
    delivered = tick(db, get_settings())
    db.commit()
    db.close()
    assert delivered >= 1
    notes = client.get("/api/v1/notifications")
    assert notes.status_code == 200
    assert any("deadline coming up" in item["title"] for item in notes.json())
    cleared = client.delete(f"/api/v1/hackathons/{created['slug']}/interest")
    assert cleared.status_code == 204


def test_a_passed_deadline_marks_the_hackathon_completed(client):
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Already closed")
    staying = create_hackathon(client, name="Still open")
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=5)).isoformat()
    assert client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"submission_deadline": past}).status_code == 200
    assert client.patch(f"/api/v1/admin/hackathons/{staying['id']}", json={"submission_deadline": future}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{staying['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    from sqlalchemy import inspect as sa_inspect

    db = SessionLocal()
    changed = complete_overdue(db)
    closed = db.scalar(select(Hackathon).where(Hackathon.id == created["id"]))
    state = sa_inspect(closed)
    assert "members" in state.unloaded
    assert "queries" in state.unloaded
    db.commit()
    db.close()
    assert changed >= 1
    public = client.get(f"/api/v1/hackathons/{created['slug']}")
    assert public.status_code == 200
    assert public.json()["lifecycle"] == "completed"
    assert client.get(f"/api/v1/hackathons/{staying['slug']}").json()["lifecycle"] == "published"


def test_a_session_notice_reaches_students(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Session Cup")
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    starts = (datetime.now(UTC) + timedelta(days=4)).isoformat()
    sent = client.post(
        f"/api/v1/admin/hackathons/{created['id']}/milestones",
        json={"title": "Kickoff call", "type": "meeting", "starts_at": starts, "visibility": "public"},
    )
    assert sent.status_code == 201, sent.text
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    notes = client.get("/api/v1/notifications")
    assert any("meeting scheduled" in item["title"] for item in notes.json())
    db = SessionLocal()
    pending = db.scalars(select(NotificationJob).where(NotificationJob.kind == "meeting", NotificationJob.status == "pending")).all()
    db.close()
    assert pending == []


def test_the_job_tick_completes_an_overdue_hackathon(client):
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Tick Cup")
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    assert client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"submission_deadline": past}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    refused = client.post("/api/v1/internal/jobs/tick")
    assert refused.status_code == 401
    ticked = client.post("/api/v1/internal/jobs/tick", headers={"x-job-secret": "test-tick"})
    assert ticked.status_code == 200, ticked.text
    assert ticked.json()["completed"] >= 1
    public = client.get(f"/api/v1/hackathons/{created['slug']}")
    assert public.json()["lifecycle"] == "completed"


def test_a_passed_deadline_leaves_student_bookmarks(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    finished = create_hackathon(client, name="Finished Cup")
    staying = create_hackathon(client, name="Still Open Cup")
    past = (datetime.now(UTC) - timedelta(hours=2)).isoformat()
    future = (datetime.now(UTC) + timedelta(days=10)).isoformat()
    assert client.patch(f"/api/v1/admin/hackathons/{finished['id']}", json={"submission_deadline": past}).status_code == 200
    assert client.patch(f"/api/v1/admin/hackathons/{staying['id']}", json={"submission_deadline": future}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{finished['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{staying['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    assert client.post(f"/api/v1/hackathons/{finished['slug']}/bookmark").status_code == 204
    assert client.post(f"/api/v1/hackathons/{staying['slug']}/bookmark").status_code == 204
    assert client.put(f"/api/v1/hackathons/{finished['slug']}/stance", json={"stance": "registered"}).status_code == 204
    listed = client.get("/api/v1/me/bookmarks")
    assert listed.status_code == 200, listed.text
    slugs = [item["slug"] for item in listed.json()]
    assert finished["slug"] not in slugs
    assert staying["slug"] in slugs
    public = client.get(f"/api/v1/hackathons/{finished['slug']}")
    assert public.json()["lifecycle"] == "completed"
    active = client.get("/api/v1/me/stances?active=true")
    assert finished["slug"] not in [item["hackathon_slug"] for item in active.json()]


def test_an_extra_notice_reaches_every_student(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Notice Cup")
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    draft = create_hackathon(client, name="Still a draft")
    refused = client.post(
        "/api/v1/admin/notifications",
        json={"hackathon_id": draft["id"], "title": "Too early", "body": "This stays a draft."},
    )
    assert refused.status_code == 422
    sent = client.post(
        "/api/v1/admin/notifications",
        json={"hackathon_id": created["id"], "title": "Bring your laptop", "body": "The lab opens at 9."},
    )
    assert sent.status_code == 201, sent.text
    listed = client.get("/api/v1/admin/notifications")
    assert listed.status_code == 200
    assert listed.json()[0]["title"] == "Bring your laptop"
    assert listed.json()[0]["hackathon_name"] == "Notice Cup"
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    notes = client.get("/api/v1/notifications")
    match = next(item for item in notes.json() if item["title"] == "Bring your laptop")
    assert "The lab opens at 9." in match["body"]
    hidden = client.get("/api/v1/admin/notifications")
    assert hidden.status_code == 403


def test_an_editor_cannot_publish_and_students_hear_only_after_approval(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    client.post("/api/v1/admin/users", json={"email": "editor@hackhub.test", "name": "Eden Editor", "role": "editor"})
    client.post("/api/v1/auth/logout")
    login(client, "editor@hackhub.test", "Eden Editor")
    created = create_hackathon(client, name="Needs Approval")
    assert created["lifecycle"] == "draft"
    assert client.get(f"/api/v1/hackathons/{created['slug']}").status_code == 404
    assert client.post(
        "/api/v1/admin/notifications",
        json={"hackathon_id": created["id"], "title": "Not yet", "body": "Editors cannot send this."},
    ).status_code == 403
    assert client.get(f"/api/v1/admin/hackathons/{created['id']}").status_code == 200
    edited = client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"short_description": "Editor update"})
    assert edited.status_code == 200, edited.text
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 403
    review = client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "in_review"})
    assert review.status_code == 200, review.text
    assert review.json()["lifecycle"] == "in_review"
    assert client.get(f"/api/v1/hackathons/{created['slug']}").status_code == 404
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    assert all("Needs Approval" not in item["title"] for item in client.get("/api/v1/notifications").json())
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    published = client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"})
    assert published.status_code == 200, published.text
    client.post("/api/v1/auth/logout")
    login(client, "editor@hackhub.test", "Eden Editor")
    still = client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"short_description": "Still editable"})
    assert still.status_code == 200, still.text
    extra = create_hackathon(client, name="Disposable draft")
    assert client.delete(f"/api/v1/admin/hackathons/{extra['id']}").status_code == 204
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    notes = client.get("/api/v1/notifications").json()
    assert any(item["title"] == "New hackathon: Needs Approval" for item in notes)
    db = SessionLocal()
    delivery = db.scalar(select(NotificationDelivery).where(NotificationDelivery.channel == "email"))
    db.close()
    assert delivery is not None
    assert delivery.status == "skipped"


def test_a_communicator_can_see_questions_and_send_a_notice(client):
    login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Open Cup")
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    client.post("/api/v1/admin/users", json={"email": "comms@hackhub.test", "name": "Casey Comms", "role": "communicator"})
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    asked = client.post(f"/api/v1/hackathons/{created['slug']}/queries", json={"body": "Where do we submit?", "is_public": True})
    assert asked.status_code == 201, asked.text
    client.post("/api/v1/auth/logout")
    login(client, "comms@hackhub.test", "Casey Comms")
    assert client.post("/api/v1/admin/hackathons", json={"name": "No", "organiser": "No"}).status_code == 403
    questions = client.get("/api/v1/admin/queries")
    assert questions.status_code == 200, questions.text
    assert any(item["body"] == "Where do we submit?" for item in questions.json())
    sent = client.post(
        "/api/v1/admin/notifications",
        json={"hackathon_id": created["id"], "title": "Room change", "body": "Use the second lab."},
    )
    assert sent.status_code == 201, sent.text
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    assert any(item["title"] == "Room change" for item in client.get("/api/v1/notifications").json())


def test_a_coordinator_can_no_longer_publish(client):
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Coord Cup")
    client.post("/api/v1/admin/users", json={"email": "coord@hackhub.test", "name": "Casey Coord", "role": "coordinator"})
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/coordinators", json={"email": "coord@hackhub.test"}).status_code == 200
    client.post("/api/v1/auth/logout")
    login(client, "coord@hackhub.test", "Casey Coord")
    denied = client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"})
    assert denied.status_code == 403
    assert client.get(f"/api/v1/hackathons/{created['slug']}").status_code == 404


def test_the_daily_tick_accepts_a_bearer_secret(client):
    student = login(client, "student@hackhub.test", "Sam Student")
    client.post("/api/v1/auth/logout")
    login(client, "admin@hackhub.test")
    created = create_hackathon(client, name="Reminder Cup")
    future = (datetime.now(UTC) + timedelta(days=9)).isoformat()
    assert client.patch(f"/api/v1/admin/hackathons/{created['id']}", json={"submission_deadline": future}).status_code == 200
    assert client.post(f"/api/v1/admin/hackathons/{created['id']}/lifecycle", json={"lifecycle": "published"}).status_code == 200
    db = SessionLocal()
    db.add(
        NotificationJob(
            user_id=UUID(student["id"]),
            hackathon_id=UUID(created["id"]),
            kind="interest",
            idempotency_key=f"{student['id']}:interest:{created['id']}:test",
            run_at=datetime.now(UTC) - timedelta(minutes=5),
            status="pending",
        )
    )
    db.commit()
    db.close()
    refused = client.get("/api/v1/internal/jobs/tick", headers={"Authorization": "Bearer wrong-secret"})
    assert refused.status_code == 401
    ticked = client.get("/api/v1/internal/jobs/tick", headers={"Authorization": "Bearer test-tick"})
    assert ticked.status_code == 200, ticked.text
    assert ticked.json()["processed"] >= 1
    client.post("/api/v1/auth/logout")
    login(client, "student@hackhub.test", "Sam Student")
    assert any("deadline coming up" in item["title"] for item in client.get("/api/v1/notifications").json())
