# Checks email formatting and length using deterministic rules.

import re

from agent.schemas import OutreachEmail


def validate_email_format(outreach: OutreachEmail) -> list[str]:
    issues = []

    subject = outreach.subject.strip()
    body = outreach.body.strip()

    subject_words = len(subject.split())
    body_words = len(body.split())

    if not subject:
        issues.append("Subject is empty.")
    elif not 3 <= subject_words <= 7:
        issues.append("Subject must contain 3-7 words.")

    if not body:
        issues.append("Email body is empty.")
    elif not 60 <= body_words <= 120:
        issues.append("Email body must contain 60-120 words.")

    if re.search(r"\[[^\]]+\]|\{\{.*?\}\}", subject + "\n" + body):
        issues.append("Email contains possible placeholders.")

    if "\u2014" in subject or "\u2014" in body:
        issues.append("Email contains em dashes.")

    if re.search(r"https?://", subject + "\n" + body):
        issues.append("Email contains unwanted source URLs.")

    return issues