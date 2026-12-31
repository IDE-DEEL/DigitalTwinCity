"""Strict versioned exchange documents for learner-defined stakeholder roles."""

import json

from backend.score.stakeholder.catalogue import CRITERION_CATALOGUE
from backend.score.stakeholder.definitions import StakeholderRole
from backend.score.stakeholder.role_cards import ROLE_CARDS
from backend.score.stakeholder.stakeholder_calculator import StakeholderCalculator


MAX_DEFINITION_BYTES = 64 * 1024
DEFINITION_FIELDS = frozenset({
    "schemaVersion", "catalogueVersion", "stakeholder", "description",
    "author", "cohort", "criteria", "aggregation",
})


class DefinitionImportError(ValueError):
    """Invalid or unsupported exchange document."""


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise DefinitionImportError("Duplicate JSON field.")
        result[key] = value
    return result


def _invalid_constant(_):
    raise DefinitionImportError("JSON numbers must be finite.")


def read_definition_document(content: bytes) -> dict:
    """Parse raw UTF-8 bytes and validate the exchange contract without storing it."""
    if len(content) > MAX_DEFINITION_BYTES:
        raise DefinitionImportError("Definition file exceeds 64 KiB.")
    try:
        payload = json.loads(
            content.decode("utf-8-sig"),
            object_pairs_hook=_unique_object,
            parse_constant=_invalid_constant,
        )
    except DefinitionImportError:
        raise
    except (ValueError, RecursionError):
        raise DefinitionImportError("Invalid UTF-8 JSON definition file.") from None

    # Exchange files must be explicit, even though the domain accepts older
    # minimal definitions. Author and cohort are strings and may be empty.
    if not isinstance(payload, dict) or set(payload) != DEFINITION_FIELDS:
        raise DefinitionImportError("Missing or unexpected definition fields.")
    if not isinstance(payload["criteria"], list) or len(payload["criteria"]) > len(CRITERION_CATALOGUE):
        raise DefinitionImportError("Invalid number of criteria.")
    role = StakeholderRole.from_dict(payload)
    if not any(role.name == card.definition.name for card in ROLE_CARDS.values()):
        raise DefinitionImportError("Unknown stakeholder role.")
    StakeholderCalculator().validate_role(role)
    document = role.to_dict()
    try:
        # A JSON escape can represent an unpaired surrogate even after valid
        # UTF-8 decoding. Do not return an unencodable document.
        json.dumps(document, ensure_ascii=False, allow_nan=False).encode("utf-8")
    except (ValueError, UnicodeError):
        raise DefinitionImportError("Invalid Unicode or numeric value in definition.") from None
    return document
