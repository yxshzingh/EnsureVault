"""A test-mode card gateway. It never contacts a bank and refuses real card numbers.

To take real payments, replace `charge` with a call to a provider such as Stripe or
Razorpay, using their hosted form so card numbers never reach this server.
"""

from dataclasses import dataclass

TEST_CARDS = {
    "4242424242424242": None,
    "4000000000000002": "The card was declined.",
    "4000000000009995": "The card has insufficient funds.",
}


class NotATestCard(ValueError):
    pass


@dataclass(frozen=True)
class ChargeResult:
    last4: str
    failure_reason: str | None

    @property
    def succeeded(self) -> bool:
        return self.failure_reason is None


def charge(card_number: str) -> ChargeResult:
    digits = card_number.replace(" ", "")
    if digits not in TEST_CARDS:
        raise NotATestCard
    return ChargeResult(digits[-4:], TEST_CARDS[digits])
