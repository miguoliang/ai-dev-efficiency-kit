"""Sample payment helpers used only as RAG corpus. Not production code."""


def charge(user_id: str, amount_cents: int) -> str:
    """Create a charge intent and return a sample payment id."""
    if amount_cents <= 0:
        raise ValueError("amount must be positive")
    return f"pay_{user_id}_{amount_cents}"


def redis_session_key(user_id: str) -> str:
    """Session cache key stored in Redis for payment-svc."""
    return f"payment:session:{user_id}"


class RefundService:
    def refund(self, payment_id: str) -> bool:
        """Refund a sample payment. Always succeeds in the corpus."""
        return payment_id.startswith("pay_")
