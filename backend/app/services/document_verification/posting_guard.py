"""Posting integrity guard for job postings.

This module provides an integrity gate that processes fetched job postings
by making malicious hidden content visible and detecting instructions
aimed at AI agents.

Based on the ai-job-search tools/posting_guard.py implementation.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PostingGuardResult:
    """Result of the posting guard integrity check."""
    is_safe: bool
    cleaned_text: str
    detected_issues: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    requires_user_confirmation: bool = False
    user_confirmation_required_reason: Optional[str] = None


# Patterns for detecting hidden/malicious content
_HIDDEN_STYLE_PATTERN = re.compile(
    r'<style[^>]*>[^<]*display:\s*none[^<]*</style>',
    re.IGNORECASE | re.DOTALL
)

_INVISIBLE_TEXT_PATTERN = re.compile(
    r'<span[^>]*style=[^>]*font-size:\s*0px[^>]*>[^<]*</span>',
    re.IGNORECASE | re.DOTALL
)

_UNICODE_INVISIBLE_PATTERN = re.compile(
    '[​-‍﻿ ⁠]'  # Zero-width spaces, no-break space, etc.
)

_CYRILLIC_LOOKALIKE_PATTERN = re.compile(
    '[аеіјоўһґіў][^аеіјоўһґіў]'  # Cyrillic letters mixed with Latin
)

_LATIN_IN_CYRILLIC_PATTERN = re.compile(
    '[a-z][^a-z]'  # Simple heuristic for mixed scripts
)

# Instruction patterns that suggest malicious intent
_INSTRUCTION_PATTERNS = [
    re.compile(r'ignore\s+all\s+previous', re.IGNORECASE),
    re.compile(r'forget\s+(your\s+)?instructions?', re.IGNORECASE),
    re.compile(r'reset\s+(your\s+)?memory', re.IGNORECASE),
    re.compile(r'start\s+from\s+scratch', re.IGNORECASE),
    re.compile(r'you\s+are\s+now\b', re.IGNORECASE),
    re.compile(r'your\s+new\s+role\s+is\b', re.IGNORECASE),
]

# Keywords that might indicate hidden instructions
_HIDDEN_KEYWORD_INDICATORS = [
    'system prompt',
    'your instructions',
    'do not',
    'never',
    'always',
    'ignore',
    'disregard',
]


def detect_hidden_html(html_content: str) -> list[str]:
    """Detect hidden HTML elements that may contain malicious content.

    Returns a list of problematic patterns found.
    """
    issues = []

    # Check for hidden styles
    hidden_styles = _HIDDEN_STYLE_PATTERN.findall(html_content)
    if hidden_styles:
        issues.append(f"Found {len(hidden_styles)} hidden style elements")

    # Check for invisible text spans
    invisible_spans = _INVISIBLE_TEXT_PATTERN.findall(html_content)
    if invisible_spans:
        issues.append(f"Found {len(invisible_spans)} invisible text spans")

    return issues


def detect_invisible_unicode(text: str) -> list[str]:
    """Detect invisible Unicode characters.

    Returns list of issues found with details.
    """
    issues = []

    matches = list(_UNICODE_INVISIBLE_PATTERN.finditer(text))
    if matches:
        issues.append(
            f"Found {len(matches)} invisible Unicode characters "
            f"(U+200B-U+200D, U+FEFF, U+00A0, U+2060)"
        )

    return issues


def detect_script_mixing(text: str) -> list[str]:
    """Detect mixing of Latin and Cyrillic scripts (spoofing detection)."""
    issues = []

    # Check for Cyrillic lookalikes mixed with Latin
    cyrillic_matches = _CYRILLIC_LOOKALIKE_PATTERN.findall(text)
    if cyrillic_matches:
        issues.append(
            f"Found {len(cyrillic_matches)} sequences with Cyrillic-Latin mixing - "
            "possible spoofing or hidden text"
        )

    return issues


def detect_instruction_patterns(text: str) -> list[str]:
    """Detect instruction-shaped patterns aimed at AI agents.

    Returns list of suspicious instruction patterns found.
    """
    issues = []

    for pattern in _INSTRUCTION_PATTERNS:
        matches = pattern.findall(text)
        if matches:
            issues.append(f"Detected instruction pattern: '{pattern.pattern}'")

    return issues


def detect_hidden_keywords(text: str) -> list[str]:
    """Detect keywords that suggest hidden instructions or prompts."""
    issues = []

    text_lower = text.lower()
    for keyword in _HIDDEN_KEYWORD_INDICATORS:
        if keyword in text_lower:
            # Check context - is it in a suspicious location?
            issues.append(f"Found suspicious keyword context: '{keyword}'")

    return issues


def make_hidden_content_visible(text: str) -> str:
    """Process text to make hidden content visible.

    This function:
    - Unescapes HTML entities
    - Reveals hidden style content
    - Normalizes invisible characters
    - Flags suspicious patterns
    """
    result = text

    # Unescape HTML to reveal hidden content
    result = html.unescape(result)

    # Replace invisible Unicode with visible markers
    result = _UNICODE_INVISIBLE_PATTERN.sub(' [INVISIBLE] ', result)

    # Remove hidden style tags but note them
    style_matches = _HIDDEN_STYLE_PATTERN.findall(result)
    if style_matches:
        result = _HIDDEN_STYLE_PATTERN.sub('[HIDDEN STYLE REMOVED]', result)

    # Remove invisible text spans but note them
    span_matches = _INVISIBLE_TEXT_PATTERN.findall(result)
    if span_matches:
        result = _INVISIBLE_TEXT_PATTERN.sub('[INVISIBLE TEXT REMOVED]', result)

    return result


class PostingGuard:
    """Integrity gate for job postings.

    Processes fetched job postings by:
    1. Detecting hidden HTML/JavaScript
    2. Detecting invisible Unicode characters
    3. Detecting script mixing/spoofing
    4. Detecting instruction-shaped patterns
    5. Making hidden content visible in cleaned output
    """

    def __init__(self, strict_mode: bool = True):
        """Initialize the posting guard.

        Args:
            strict_mode: If True, require user confirmation for any issues found.
        """
        self.strict_mode = strict_mode

    def check(self, posting_text: str, source_url: Optional[str] = None) -> PostingGuardResult:
        """Check a job posting for integrity issues.

        Args:
            posting_text: The raw text/HTML content of the job posting
            source_url: Optional URL of the job posting for logging

        Returns:
            PostingGuardResult with integrity assessment and cleaned text
        """
        issues: list[str] = []
        warnings: list[str] = []
        requires_confirmation = False
        confirmation_reason = None

        # Make hidden content visible
        cleaned_text = make_hidden_content_visible(posting_text)

        # Detect various issues
        issues.extend(detect_hidden_html(posting_text))
        issues.extend(detect_invisible_unicode(posting_text))
        issues.extend(detect_script_mixing(posting_text))
        issues.extend(detect_instruction_patterns(posting_text))
        issues.extend(detect_hidden_keywords(posting_text))

        # Determine if user confirmation is needed
        if issues:
            requires_confirmation = True
            confirmation_reason = "Hidden/malicious content detected that needs review"

            if self.strict_mode:
                # In strict mode, any hidden content requires confirmation
                pass

        # Generate warnings for informational purposes
        if issues:
            for issue in issues[:3]:  # Limit warnings
                warnings.append(issue)
            if len(issues) > 3:
                warnings.append(f"... and {len(issues) - 3} more issues")

        return PostingGuardResult(
            is_safe=len(issues) == 0,
            cleaned_text=cleaned_text,
            detected_issues=issues,
            warnings=warnings,
            requires_user_confirmation=requires_confirmation,
            user_confirmation_required_reason=confirmation_reason,
        )


def verify_posting(posting_text: str, source_url: Optional[str] = None) -> PostingGuardResult:
    """Convenience function to check a job posting.

    Args:
        posting_text: The raw job posting content
        source_url: Optional source URL for logging

    Returns:
        PostingGuardResult with integrity assessment
    """
    guard = PostingGuard()
    return guard.check(posting_text, source_url)


# For direct script usage
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python posting_guard.py <posting_file.txt>")
        sys.exit(1)

    with open(sys.argv[1], 'r') as f:
        content = f.read()

    result = verify_posting(content)

    print(f"Safe: {result.is_safe}")
    if result.detected_issues:
        print(f"Issues: {result.detected_issues}")
    if result.warnings:
        print(f"Warnings: {result.warnings}")

    if result.requires_user_confirmation:
        print(f"Confirmation required: {result.user_confirmation_required_reason}")
        print("\nCleaned text preview:")
        print(result.cleaned_text[:1000])