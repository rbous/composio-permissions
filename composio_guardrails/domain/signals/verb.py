from __future__ import annotations

from typing import Optional

from ..models import RiskTier, Tool

SignalResult = Optional[tuple[RiskTier, float]]


class VerbSignal:
    NAME = "VerbSignal"

    TOKEN_TIERS = {
        RiskTier.READ: {"GET", "LIST", "SEARCH", "FETCH", "EXPORT"},
        RiskTier.WRITE_REVERSIBLE: {
            "CREATE",
            "UPDATE",
            "ADD",
            "MODIFY",
            "MOVE",
            "LABEL",
            "PATCH",
            "DRAFT",
        },
        RiskTier.EXTERNAL_COMMS: {
            "SEND",
            "POST",
            "REPLY",
            "FORWARD",
            "SHARE",
            "INVITE",
            "PUBLISH",
            "MESSAGE",
            "MESSAGES",
            "NOTIFY",
            "COMMENT",
            "TWEET",
            "EMAIL",
            "EMAILS",
            "DM",
            "BROADCAST",
            "ANNOUNCE",
            "MENTION",
            "SUBMIT",
        },
        RiskTier.DESTRUCTIVE: {
            "DELETE",
            "REMOVE",
            "PURGE",
            "TRASH",
            "REVOKE",
            "DESTROY",
        },
        RiskTier.FINANCIAL_PRIVILEGED: {
            "PAY",
            "CHARGE",
            "REFUND",
            "TRANSFER",
            "PURCHASE",
            "SUBSCRIBE",
            "GRANT",
            "PROMOTE",
            "AUTHORIZE",
            "PERMISSIONS",
        },
    }
    READ_TOKENS = TOKEN_TIERS[RiskTier.READ]
    COMMUNICATION_NOUN_TOKENS = {"EMAIL", "EMAILS", "MESSAGE", "MESSAGES", "COMMENT"}

    def evaluate(self, tool: Tool) -> SignalResult:
        tokens = [token.upper() for token in tool.verb.split("_") if token]
        leading_read = bool(tokens and tokens[0] in self.READ_TOKENS)
        for tier in reversed(list(RiskTier)):
            tier_tokens = self.TOKEN_TIERS.get(tier, set())
            if tier == RiskTier.EXTERNAL_COMMS and leading_read:
                tier_tokens = tier_tokens - self.COMMUNICATION_NOUN_TOKENS
            if any(token in tier_tokens for token in tokens):
                return tier, 0.9
        return None
