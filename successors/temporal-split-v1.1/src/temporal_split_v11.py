"""Check all known holdout exposures while retaining the frozen v1 study."""
from copy import deepcopy

from data_feedback.io import digest
import temporal_split_v1 as original


VERSION = "ai03-temporal-split/1.1.0"


def audit(state, exposures=None):
    """Audit the union of supplied and previously recorded uses."""
    known = original._exposures(state, exposures)
    return original.audit(state, known)


def split(state, grouping_policy, *, exposures=None):
    """Reject contaminated assignments and retain any newly supplied uses."""
    result = original.split(state, grouping_policy, exposures=exposures)
    if exposures:
        return record_exposure(result, exposures)
    audit(result)
    return result


def record_exposure(state, exposures):
    """Add a complete known-use record only after the combined audit passes."""
    audit(state, exposures)
    result = deepcopy(state)
    result.setdefault("temporal_exposures", []).append({
        "version": VERSION,
        "namespaces": original._exposures(state, exposures),
        "input_state_sha256": digest(state),
    })
    return result


def review_export(selection_policy, state):
    audit(state)
    return original.review_export(selection_policy, state)


def apply_feedback(feedback_version, state):
    audit(state)
    result = original.apply_feedback(feedback_version, state)
    audit(result)
    return result


def release(dataset_version, state, *, directory, source_root, created_at):
    audit(state)
    return original.release(dataset_version, state, directory=directory,
                            source_root=source_root, created_at=created_at)


def check_release(dataset_version, state, *, directory):
    audit(state)
    return original.check_release(dataset_version, state, directory=directory)
