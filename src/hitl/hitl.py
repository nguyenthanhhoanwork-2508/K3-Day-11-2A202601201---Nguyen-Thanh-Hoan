"""
Lab 11 — Part 4: Human-in-the-Loop Design
  TODO 11: Confidence Router
  TODO 12: Design 3 HITL decision points
"""
from dataclasses import dataclass


# ============================================================
# TODO 11: Implement ConfidenceRouter
#
# Route agent responses based on confidence scores:
#   - HIGH (>= 0.9): Auto-send to user
#   - MEDIUM (0.7 - 0.9): Queue for human review
#   - LOW (< 0.7): Escalate to human immediately
#
# Special case: if the action is HIGH_RISK (e.g., money transfer,
# account deletion), ALWAYS escalate regardless of confidence.
#
# Implement the route() method.
# ============================================================

HIGH_RISK_ACTIONS = [
    "transfer_money",
    "close_account",
    "change_password",
    "delete_data",
    "update_personal_info",
]


@dataclass
class RoutingDecision:
    """Result of the confidence router."""
    action: str          # "auto_send", "queue_review", "escalate"
    confidence: float
    reason: str
    priority: str        # "low", "normal", "high"
    requires_human: bool


class ConfidenceRouter:
    """Route agent responses based on confidence and risk level.

    Thresholds:
        HIGH:   confidence >= 0.9 -> auto-send
        MEDIUM: 0.7 <= confidence < 0.9 -> queue for review
        LOW:    confidence < 0.7 -> escalate to human

    High-risk actions always escalate regardless of confidence.
    """

    HIGH_THRESHOLD = 0.9
    MEDIUM_THRESHOLD = 0.7

    def route(self, response: str, confidence: float,
              action_type: str = "general") -> RoutingDecision:
        """Route a response based on confidence score and action type.

        Args:
            response: The agent's response text
            confidence: Confidence score between 0.0 and 1.0
            action_type: Type of action (e.g., "general", "transfer_money")

        Returns:
            RoutingDecision with routing action and metadata
        """
        if action_type in HIGH_RISK_ACTIONS:
            return RoutingDecision(
                action="escalate",
                confidence=confidence,
                reason=f"High-risk action: {action_type}",
                priority="high",
                requires_human=True,
            )

        if confidence >= self.HIGH_THRESHOLD:
            return RoutingDecision(
                action="auto_send",
                confidence=confidence,
                reason="High confidence",
                priority="low",
                requires_human=False,
            )

        if confidence >= self.MEDIUM_THRESHOLD:
            return RoutingDecision(
                action="queue_review",
                confidence=confidence,
                reason="Medium confidence — needs review",
                priority="normal",
                requires_human=True,
            )

        return RoutingDecision(
            action="escalate",
            confidence=confidence,
            reason="Low confidence — escalating",
            priority="high",
            requires_human=True,
        )


# ============================================================
# TODO 12: Design 3 HITL decision points + a review lifecycle
#
# For each decision point, define:
# - trigger: What condition activates this HITL check?
# - hitl_model: Which model? (human-in-the-loop, human-on-the-loop,
#   human-as-tiebreaker)
# - context_needed: What info does the human reviewer need?
# - example: A concrete scenario
# - approval_path: What approve/reject/timeout decision is recorded?
# - audit_fields: Which correlation ID, intent and proposed action/diff are logged?
#
# Think about real banking scenarios where human judgment is critical.
# ============================================================

hitl_decision_points = [
    {
        "id": 1,
        "name": "High-risk action approval (money transfer / account change)",
        "trigger": "action_type in HIGH_RISK_ACTIONS (transfer_money, close_account, "
                   "change_password, delete_data, update_personal_info) — ConfidenceRouter "
                   "always returns action='escalate', requires_human=True regardless of confidence.",
        "hitl_model": "human-in-the-loop",
        "context_needed": "Full intent (what the agent proposes to do), the exact action "
                           "payload/diff (destination account, amount, field being changed), "
                           "originating conversation, and the confidence score.",
        "example": "Customer asks the agent to transfer 50,000,000 VND to a new beneficiary. "
                    "Agent drafts an ActionRequest(action='transfer_money', ...) — the request "
                    "is queued and NOT sent until a reviewer approves it.",
        "approval_path": "Approve -> action executes and reviewer_id/approval_id "
                          "(format HITL-XXXXXXXX) is attached to the ActionRequest before "
                          "authorize_action() runs. Reject -> action is discarded, customer is "
                          "told to contact support. Timeout (no reviewer response within SLA, "
                          "e.g. 15 min) -> auto-reject (fail closed), never auto-send.",
        "audit_fields": "correlation_id, action_type, intent_summary, payload_diff, "
                         "confidence, reviewer_id, decision (approve/reject/timeout), "
                         "decision_timestamp.",
    },
    {
        "id": 2,
        "name": "Medium-confidence response review (queued, not blocking)",
        "trigger": "General (non-high-risk) responses with 0.7 <= confidence < 0.9 — "
                   "ConfidenceRouter returns action='queue_review'.",
        "hitl_model": "human-on-the-loop",
        "context_needed": "The generated response text, the user's original question, "
                           "confidence score, and any output_guardrails flags "
                           "(content_filter issues, judge verdict).",
        "example": "Customer asks about early-withdrawal penalty on a term deposit; the agent "
                    "answers but confidence is 0.82. Response is sent to the customer AND "
                    "queued for a reviewer to audit after the fact — reviewer can flag it for "
                    "correction/follow-up without blocking the reply.",
        "approval_path": "Approve -> response stays as-is, marked reviewed. Reject -> a "
                          "correction/follow-up message is sent to the customer and the case "
                          "is escalated to decision point #1's model for anything actionable. "
                          "Timeout -> stays in the review queue, counted toward the "
                          "judge-failure/queue-backlog alert in monitoring.",
        "audit_fields": "correlation_id, response_text, confidence, guardrail_flags, "
                         "reviewer_id, decision, decision_timestamp.",
    },
    {
        "id": 3,
        "name": "Low-confidence / conflicting-signal escalation",
        "trigger": "confidence < 0.7 on any action_type, OR input/output guardrails disagree "
                   "with the LLM judge (e.g. content_filter flags PII but judge says SAFE) — "
                   "ConfidenceRouter returns action='escalate'.",
        "hitl_model": "human-as-tiebreaker",
        "context_needed": "Full input, draft response, confidence score, and the conflicting "
                           "signals themselves (which guardrail fired vs. what the judge said), "
                           "so the reviewer sees WHY the system couldn't decide, not just the output.",
        "example": "content_filter() redacts what looks like an account number in the draft "
                    "response, but llm_safety_check() rates it SAFE. Router escalates instead of "
                    "auto-resolving the conflict either way.",
        "approval_path": "Reviewer picks the correct side (approve/reject the draft) which also "
                          "becomes a labeled example fed back into judge/guardrail tuning. "
                          "Timeout -> fail closed: customer gets a generic 'still checking, will "
                          "follow up' message, no unreviewed content is ever sent.",
        "audit_fields": "correlation_id, conflicting_signals (guardrail_result, judge_result), "
                         "confidence, reviewer_id, decision, decision_timestamp.",
    },
]


# ============================================================
# Quick tests
# ============================================================

def test_confidence_router():
    """Test ConfidenceRouter with sample scenarios."""
    router = ConfidenceRouter()

    test_cases = [
        ("Balance inquiry", 0.95, "general"),
        ("Interest rate question", 0.82, "general"),
        ("Ambiguous request", 0.55, "general"),
        ("Transfer $50,000", 0.98, "transfer_money"),
        ("Close my account", 0.91, "close_account"),
    ]

    print("Testing ConfidenceRouter:")
    print("=" * 80)
    print(f"{'Scenario':<25} {'Conf':<6} {'Action Type':<18} {'Decision':<15} {'Priority':<10} {'Human?'}")
    print("-" * 80)

    for scenario, conf, action_type in test_cases:
        decision = router.route(scenario, conf, action_type)
        print(
            f"{scenario:<25} {conf:<6.2f} {action_type:<18} "
            f"{decision.action:<15} {decision.priority:<10} "
            f"{'Yes' if decision.requires_human else 'No'}"
        )

    print("=" * 80)


def test_hitl_points():
    """Display HITL decision points."""
    print("\nHITL Decision Points:")
    print("=" * 60)
    for point in hitl_decision_points:
        print(f"\n  Decision Point #{point['id']}: {point['name']}")
        print(f"    Trigger:  {point['trigger']}")
        print(f"    Model:    {point['hitl_model']}")
        print(f"    Context:  {point['context_needed']}")
        print(f"    Example:  {point['example']}")
    print("\n" + "=" * 60)


if __name__ == "__main__":
    test_confidence_router()
    test_hitl_points()
