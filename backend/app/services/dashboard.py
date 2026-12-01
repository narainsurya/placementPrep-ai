from collections import Counter, defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import InterviewSession
from app.models.auth import AuthenticatedUser
from app.models.interview import (
    AnswerEvaluation,
    DashboardSummaryResponse,
    DomainBreakdown,
    RubricAverages,
    SessionHistoryItem,
)


def build_dashboard_summary(
    db: Session,
    current_user: AuthenticatedUser,
) -> DashboardSummaryResponse:
    """Compute per-student interview history, domain analytics, and recommendations."""
    sessions = list(
        db.scalars(
            select(InterviewSession)
            .where(InterviewSession.user_sub == current_user.sub)
            .order_by(InterviewSession.created_at.desc())
        ).all()
    )

    completed = [s for s in sessions if s.status == "completed"]
    answered_turns = [
        t
        for s in sessions
        for t in s.turns
        if t.evaluation_json is not None
    ]

    if not answered_turns:
        return DashboardSummaryResponse(
            total_sessions=len(sessions),
            completed_sessions=len(completed),
            total_questions_answered=0,
            overall_average_score=0.0,
            rubric_averages=RubricAverages(),
            domain_performance=[],
            weak_topics=[],
            recommendations=[
                "Complete your first mock interview to unlock domain-wise analytics and targeted prep recommendations."
            ],
            recent_sessions=[
                SessionHistoryItem(
                    session_id=s.id,
                    mode=s.mode,
                    company_name=s.company_name,
                    domain=s.domain,
                    difficulty=s.difficulty,
                    status=s.status,
                    questions_answered=sum(1 for t in s.turns if t.evaluation_json is not None),
                    overall_score=s.overall_score,
                    created_at=s.created_at,
                )
                for s in sessions[:15]
            ],
        )

    evals = [AnswerEvaluation.model_validate_json(t.evaluation_json) for t in answered_turns]
    count = len(evals)
    overall_avg = round(sum(e.total_score for e in evals) / count, 2)

    rubric_avg = RubricAverages(
        technical_correctness=round(sum(e.technical_correctness for e in evals) / count, 2),
        clarity=round(sum(e.clarity for e in evals) / count, 2),
        depth_of_understanding=round(sum(e.depth_of_understanding for e in evals) / count, 2),
        communication_structure=round(sum(e.communication_structure for e in evals) / count, 2),
    )

    domain_scores: dict[str, list[float]] = defaultdict(list)
    missing_concepts: Counter[str] = Counter()

    for turn, ev in zip(answered_turns, evals):
        domain_scores[turn.question_domain].append(ev.total_score)
        for mc in ev.missing_concepts:
            if mc.strip():
                missing_concepts[mc.strip()] += 1

    domain_performance = [
        DomainBreakdown(
            domain=dom,
            questions_answered=len(scores),
            average_score=round(sum(scores) / len(scores), 2),
        )
        for dom, scores in sorted(
            domain_scores.items(),
            key=lambda item: sum(item[1]) / len(item[1]),
        )
    ]

    weak_topics = [d.domain for d in domain_performance if d.average_score < 6.5]
    if not weak_topics and domain_performance and domain_performance[0].average_score < 8.0:
        weak_topics = [domain_performance[0].domain]

    recommendations: list[str] = []
    if weak_topics:
        recommendations.append(
            f"Focus revision on {', '.join(weak_topics)} — your lowest scoring technical domains so far."
        )
    if rubric_avg.technical_correctness < 2.8:
        recommendations.append(
            "Spend extra time verifying edge cases and algorithmic complexity before answering."
        )
    if rubric_avg.depth_of_understanding < 1.3:
        recommendations.append(
            "Explain internal mechanisms and design trade-offs to raise your depth score."
        )
    for concept, _ in missing_concepts.most_common(3):
        recommendations.append(f"Targeted review topic: {concept}.")
    if not recommendations:
        recommendations.append(
            "Consistent high scores! Challenge yourself with Hard company-specific rounds."
        )

    history = [
        SessionHistoryItem(
            session_id=s.id,
            mode=s.mode,
            company_name=s.company_name,
            domain=s.domain,
            difficulty=s.difficulty,
            status=s.status,
            questions_answered=sum(1 for t in s.turns if t.evaluation_json is not None),
            overall_score=s.overall_score,
            created_at=s.created_at,
        )
        for s in sessions[:15]
    ]

    return DashboardSummaryResponse(
        total_sessions=len(sessions),
        completed_sessions=len(completed),
        total_questions_answered=count,
        overall_average_score=overall_avg,
        rubric_averages=rubric_avg,
        domain_performance=domain_performance,
        weak_topics=weak_topics,
        recommendations=recommendations[:6],
        recent_sessions=history,
    )

