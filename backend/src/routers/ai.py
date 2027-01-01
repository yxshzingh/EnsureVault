import logging
import re

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.models.common import APIResponse, ok
from src.security import CurrentUser, ai_requests
from src.services import ai

logger = logging.getLogger("ensurevault")
router = APIRouter(prefix="/chat", tags=["Help Assistant"])

# Used when Gemini isn't set up or can't be reached. First match wins.
HELP_ARTICLES = [
    (
        r"identity|kyc|verif",
        "Open your Profile page and upload a photo or PDF of your ID. Your agent checks it, and you can ask for a "
        "policy as soon as you're verified.",
    ),
    (
        r"claim|accident|incident",
        "Choose Make a claim, pick the policy, and add the date, the amount and at least one document. A claims "
        "manager checks it and decides. You can follow it on your Claims page.",
    ),
    (
        r"pay|premium|card|due",
        "You pay one premium a year for each policy, from your dashboard. Payments here are in test mode, so no real "
        "money is taken. The price depends on the plan and how many claims you've made.",
    ),
    (
        r"beneficiar|nominee|share",
        "Open Beneficiaries from your dashboard to add people to a policy. The shares on each policy can total up "
        "to 100%.",
    ),
    (
        r"policy|policies|cover|insur|plan",
        "You can ask for Health, Car or Home cover for 1 to 5 years. Your agent approves the request, and cover "
        "starts once you pay the first premium.",
    ),
]
DEFAULT_ARTICLE = "I can help with identity checks, policies, payments, claims and beneficiaries. What do you need?"


class ChatMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


def help_article(question: str) -> str:
    return next(
        (text for pattern, text in HELP_ARTICLES if re.search(pattern, question, re.I)),
        DEFAULT_ARTICLE,
    )


@router.post("", summary="Ask the help assistant")
def chat(body: ChatMessage, user: CurrentUser) -> APIResponse:
    if ai.configured():
        key = f"chat:{user.user_id}"
        ai_requests.check(key)
        ai_requests.hit(key)
        try:
            return ok({"reply": ai.answer_question(body.message), "source": "gemini"})
        except Exception as e:
            logger.warning("Gemini chat failed: %s", type(e).__name__)
    return ok({"reply": help_article(body.message), "source": "help"})
