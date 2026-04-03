from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="AI_CTF Training Platform", version="0.1.0")


class Role(str, Enum):
    teacher = "teacher"
    student = "student"


class ChallengeType(str, Enum):
    web = "web"
    misc = "misc"
    crypto = "crypto"
    re = "re"
    pwn = "pwn"


@dataclass
class User:
    id: int
    name: str
    role: Role
    points: int = 0


@dataclass
class Challenge:
    id: int
    title: str
    challenge_type: ChallengeType
    difficulty: str
    score: int
    description: str
    flag: str
    docker_image: Optional[str] = None


@dataclass
class Submission:
    user_id: int
    challenge_id: int
    is_correct: bool
    submitted_flag: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class Competition:
    id: int
    name: str
    challenge_ids: List[int]
    starts_at: datetime
    ends_at: datetime
    participant_ids: List[int] = field(default_factory=list)


class UserCreate(BaseModel):
    name: str
    role: Role
    initial_points: int = 100


class ChallengeCreate(BaseModel):
    title: str
    challenge_type: ChallengeType
    difficulty: str
    score: int = Field(gt=0)
    description: str
    flag: str
    docker_image: Optional[str] = None


class SubmissionPayload(BaseModel):
    challenge_id: int
    flag: str


class CompetitionCreate(BaseModel):
    name: str
    challenge_ids: List[int]
    starts_at: datetime
    ends_at: datetime


users: Dict[int, User] = {}
challenges: Dict[int, Challenge] = {}
submissions: List[Submission] = []
competitions: Dict[int, Competition] = {}
solved_map: Dict[Tuple[int, int], datetime] = {}
hint_usage: Dict[Tuple[int, int], int] = defaultdict(int)

hint_bank = {
    1: "先观察题目描述与输入输出行为，明确攻击面。",
    2: "尝试定位可控输入点，并结合该题型常见利用链。",
    3: "围绕关键函数/协议流程构造最小可用 exploit 思路。",
}


@app.on_event("startup")
def seed_data() -> None:
    if users:
        return
    users[1] = User(id=1, name="teacher_demo", role=Role.teacher, points=0)
    users[2] = User(id=2, name="student_demo", role=Role.student, points=100)



def get_current_user(x_user_id: int = Header(..., alias="X-User-Id")) -> User:
    user = users.get(x_user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user



def require_teacher(user: User = Depends(get_current_user)) -> User:
    if user.role != Role.teacher:
        raise HTTPException(status_code=403, detail="Teacher permission required")
    return user


@app.get("/")
def health() -> dict:
    return {"status": "ok", "service": "ai_ctf"}


@app.post("/users")
def create_user(payload: UserCreate, teacher: User = Depends(require_teacher)) -> dict:
    _ = teacher
    user_id = max(users.keys(), default=0) + 1
    user = User(id=user_id, name=payload.name, role=payload.role, points=payload.initial_points)
    users[user_id] = user
    return {"id": user.id, "name": user.name, "role": user.role, "points": user.points}


@app.post("/challenges")
def create_challenge(payload: ChallengeCreate, teacher: User = Depends(require_teacher)) -> dict:
    _ = teacher
    challenge_id = max(challenges.keys(), default=0) + 1
    challenge = Challenge(id=challenge_id, **payload.model_dump())
    challenges[challenge_id] = challenge
    return {"id": challenge.id, "title": challenge.title, "type": challenge.challenge_type}


@app.get("/challenges")
def list_challenges() -> list:
    return [
        {
            "id": c.id,
            "title": c.title,
            "challenge_type": c.challenge_type,
            "difficulty": c.difficulty,
            "score": c.score,
            "docker_image": c.docker_image,
        }
        for c in challenges.values()
    ]


@app.post("/train/submit")
def train_submit(payload: SubmissionPayload, user: User = Depends(get_current_user)) -> dict:
    challenge = challenges.get(payload.challenge_id)
    if not challenge:
        raise HTTPException(status_code=404, detail="Challenge not found")

    solved_key = (user.id, challenge.id)
    is_correct = payload.flag == challenge.flag
    submissions.append(
        Submission(
            user_id=user.id,
            challenge_id=challenge.id,
            is_correct=is_correct,
            submitted_flag=payload.flag,
        )
    )

    if is_correct and solved_key not in solved_map:
        solved_map[solved_key] = datetime.now(timezone.utc)
        user.points += challenge.score

    return {
        "correct": is_correct,
        "current_points": user.points,
        "already_solved": solved_key in solved_map,
    }


@app.post("/train/hint/{challenge_id}")
def trigger_ai_hint(challenge_id: int, user: User = Depends(get_current_user)) -> dict:
    if user.role != Role.student:
        raise HTTPException(status_code=403, detail="Only students can trigger hints")
    if challenge_id not in challenges:
        raise HTTPException(status_code=404, detail="Challenge not found")

    usage_key = (user.id, challenge_id)
    current_times = hint_usage[usage_key]
    if current_times >= 3:
        raise HTTPException(status_code=400, detail="Hint usage limit reached")

    if user.points < 10:
        raise HTTPException(status_code=400, detail="Not enough points")

    next_level = current_times + 1
    hint_usage[usage_key] = next_level
    user.points -= 10

    return {
        "challenge_id": challenge_id,
        "hint_level": next_level,
        "deducted_points": 10,
        "remaining_points": user.points,
        "hint": hint_bank[next_level],
    }


@app.get("/train/results/{user_id}")
def training_result(user_id: int, current_user: User = Depends(get_current_user)) -> dict:
    if current_user.role == Role.student and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view other students' records")

    user = users.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    owned_submissions = [s for s in submissions if s.user_id == user_id]
    total = len(owned_submissions)
    correct = len([s for s in owned_submissions if s.is_correct])

    type_stats = defaultdict(lambda: {"attempts": 0, "correct": 0})
    for sub in owned_submissions:
        c = challenges.get(sub.challenge_id)
        if not c:
            continue
        row = type_stats[c.challenge_type]
        row["attempts"] += 1
        row["correct"] += int(sub.is_correct)

    return {
        "user_id": user_id,
        "points": user.points,
        "attempts": total,
        "correct": correct,
        "accuracy": round((correct / total) if total else 0, 4),
        "challenge_type_breakdown": type_stats,
    }


@app.post("/competitions")
def create_competition(payload: CompetitionCreate, teacher: User = Depends(require_teacher)) -> dict:
    _ = teacher
    for cid in payload.challenge_ids:
        if cid not in challenges:
            raise HTTPException(status_code=400, detail=f"Challenge {cid} not found")

    comp_id = max(competitions.keys(), default=0) + 1
    competitions[comp_id] = Competition(id=comp_id, **payload.model_dump())
    return {"id": comp_id, "name": payload.name}


@app.post("/competitions/{competition_id}/join")
def join_competition(competition_id: int, user: User = Depends(get_current_user)) -> dict:
    competition = competitions.get(competition_id)
    if not competition:
        raise HTTPException(status_code=404, detail="Competition not found")
    if user.role != Role.student:
        raise HTTPException(status_code=403, detail="Only students can join")
    if user.id not in competition.participant_ids:
        competition.participant_ids.append(user.id)

    return {"competition_id": competition_id, "joined": True}


@app.get("/competitions/{competition_id}/leaderboard")
def leaderboard(competition_id: int, _: User = Depends(get_current_user)) -> list:
    competition = competitions.get(competition_id)
    if not competition:
        raise HTTPException(status_code=404, detail="Competition not found")

    rows = []
    for uid in competition.participant_ids:
        user = users[uid]
        score = 0
        solved = 0
        for cid in competition.challenge_ids:
            if (uid, cid) in solved_map:
                solved += 1
                score += challenges[cid].score
        rows.append({"user_id": uid, "name": user.name, "score": score, "solved": solved})

    return sorted(rows, key=lambda r: (r["score"], r["solved"]), reverse=True)


@app.get("/reports/{user_id}")
def ai_report(user_id: int, current_user: User = Depends(get_current_user)) -> dict:
    if current_user.role == Role.student and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Cannot view other students' report")

    user = users.get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    owned_submissions = [s for s in submissions if s.user_id == user_id]
    solved_challenges = sorted({s.challenge_id for s in owned_submissions if s.is_correct})

    hint_log = [
        {
            "challenge_id": cid,
            "times": times,
            "point_cost": times * 10,
        }
        for (uid, cid), times in hint_usage.items()
        if uid == user_id
    ]

    type_summary = defaultdict(lambda: {"attempts": 0, "solved": 0})
    for s in owned_submissions:
        challenge = challenges.get(s.challenge_id)
        if not challenge:
            continue
        bucket = type_summary[challenge.challenge_type]
        bucket["attempts"] += 1
        bucket["solved"] += int(s.is_correct)

    weak_types = sorted(
        [
            {
                "type": t,
                "accuracy": round((v["solved"] / v["attempts"]) if v["attempts"] else 0, 2),
                "attempts": v["attempts"],
            }
            for t, v in type_summary.items()
        ],
        key=lambda x: x["accuracy"],
    )

    return {
        "basic_info": {
            "user": user.name,
            "role": user.role,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        },
        "score_analysis": {
            "points": user.points,
            "solved_count": len(solved_challenges),
            "solved_challenges": solved_challenges,
        },
        "behavior_analysis": {
            "submission_count": len(owned_submissions),
            "wrong_submission_count": len([s for s in owned_submissions if not s.is_correct]),
            "hint_usage": hint_log,
        },
        "capability_profile": {
            "challenge_type_accuracy": type_summary,
            "weak_types": weak_types[:3],
        },
        "suggestions": [
            "先强化薄弱题型的基础知识点，按周设定固定刷题计划。",
            "每次失败提交后先记录思路偏差，再申请下一次 AI 提示。",
            "竞赛前用模拟赛进行 90 分钟限时训练，提高时间分配能力。",
        ],
    }


@app.get("/analytics/overview")
def analytics(_: User = Depends(require_teacher)) -> dict:
    by_type = defaultdict(int)
    for challenge in challenges.values():
        by_type[challenge.challenge_type] += 1

    total_submissions = len(submissions)
    correct_submissions = len([s for s in submissions if s.is_correct])

    return {
        "user_count": len(users),
        "student_count": len([u for u in users.values() if u.role == Role.student]),
        "teacher_count": len([u for u in users.values() if u.role == Role.teacher]),
        "challenge_count": len(challenges),
        "challenge_distribution": by_type,
        "submission_total": total_submissions,
        "submission_accuracy": round(
            (correct_submissions / total_submissions) if total_submissions else 0,
            4,
        ),
    }
