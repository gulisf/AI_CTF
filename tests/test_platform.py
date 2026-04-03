from fastapi.testclient import TestClient

from app.main import Role, User, app, challenges, competitions, hint_usage, solved_map, submissions, users


client = TestClient(app)


def reset_state() -> None:
    challenges.clear()
    submissions.clear()
    competitions.clear()
    solved_map.clear()
    hint_usage.clear()
    users.clear()
    users[1] = User(id=1, name="teacher_demo", role=Role.teacher, points=0)
    users[2] = User(id=2, name="student_demo", role=Role.student, points=100)


def teacher_headers() -> dict:
    return {"X-User-Id": "1"}


def student_headers() -> dict:
    return {"X-User-Id": "2"}


def create_demo_challenge() -> int:
    resp = client.post(
        "/challenges",
        headers=teacher_headers(),
        json={
            "title": "demo web",
            "challenge_type": "web",
            "difficulty": "easy",
            "score": 100,
            "description": "demo",
            "flag": "flag{1}",
            "docker_image": "web-sqli-basic:latest",
        },
    )
    assert resp.status_code == 200
    return resp.json()["id"]


def test_ai_hint_limit_and_cost() -> None:
    reset_state()
    cid = create_demo_challenge()

    first = client.post(f"/train/hint/{cid}", headers=student_headers())
    assert first.status_code == 200
    assert first.json()["hint_level"] == 1
    assert first.json()["remaining_points"] == 90

    second = client.post(f"/train/hint/{cid}", headers=student_headers())
    assert second.status_code == 200
    assert second.json()["hint_level"] == 2
    assert second.json()["remaining_points"] == 80

    third = client.post(f"/train/hint/{cid}", headers=student_headers())
    assert third.status_code == 200
    assert third.json()["hint_level"] == 3
    assert third.json()["remaining_points"] == 70

    fourth = client.post(f"/train/hint/{cid}", headers=student_headers())
    assert fourth.status_code == 400


def test_competition_leaderboard() -> None:
    reset_state()
    cid = create_demo_challenge()

    comp = client.post(
        "/competitions",
        headers=teacher_headers(),
        json={
            "name": "campus-mock",
            "challenge_ids": [cid],
            "starts_at": "2026-04-03T00:00:00Z",
            "ends_at": "2026-04-03T03:00:00Z",
        },
    )
    assert comp.status_code == 200
    comp_id = comp.json()["id"]

    join = client.post(f"/competitions/{comp_id}/join", headers=student_headers())
    assert join.status_code == 200

    submit = client.post(
        "/train/submit",
        headers=student_headers(),
        json={"challenge_id": cid, "flag": "flag{1}"},
    )
    assert submit.status_code == 200
    assert submit.json()["correct"] is True

    board = client.get(f"/competitions/{comp_id}/leaderboard", headers=student_headers())
    assert board.status_code == 200
    data = board.json()
    assert len(data) == 1
    assert data[0]["score"] == 100
