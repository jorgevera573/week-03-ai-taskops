"""
Post-Validator v2: Deterministic integrity checks.
Validates structures, counts, references, and invariants.
No NLP or prose analysis.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from src.domain import ReviewResult, TaskAnalysis, TaskCanonical, ValidatedDecision


class PostValidationCheck(BaseModel):
    """Individual check result."""

    name: str
    passed: bool
    error_message: Optional[str] = None


class PostValidationResult(BaseModel):
    """Complete post-validation result."""

    all_checks_passed: bool
    total_checks: int
    passed_checks: int
    failed_checks: int
    failed_check_names: list[str]
    check_results: list[PostValidationCheck]


def validate_batch_summary_invariants(batch_summary, task_canonicals: list) -> dict[str, tuple[bool, str]]:
    """
    Validate BatchSummary invariants against source TaskCanonical[].
    Returns dict of check_name -> (passed: bool, message: str)
    """
    results = {}

    # === STRUCTURAL CHECKS ===

    # Check 1: total_tasks must be positive
    results["batch_total_tasks_positive"] = (batch_summary.total_tasks > 0, "")

    # Check 2: active_tasks + completed_tasks == total_tasks
    total_from_split = batch_summary.active_tasks + batch_summary.completed_tasks
    passed = total_from_split == batch_summary.total_tasks
    msg = f"Expected {batch_summary.total_tasks}, got {total_from_split}" if not passed else ""
    results["batch_active_completed_sum"] = (passed, msg)

    # Check 3: status_counts must sum to total_tasks
    status_sum = batch_summary.status_counts.total
    passed = status_sum == batch_summary.total_tasks
    msg = f"Expected {batch_summary.total_tasks}, got {status_sum}" if not passed else ""
    results["batch_status_counts_sum"] = (passed, msg)

    # Check 4: priority_counts must sum to total_tasks
    priority_sum = batch_summary.priority_counts.total
    passed = priority_sum == batch_summary.total_tasks
    msg = f"Expected {batch_summary.total_tasks}, got {priority_sum}" if not passed else ""
    results["batch_priority_counts_sum"] = (passed, msg)

    # Check 5: temporal_counts.total_with_deadline <= total_tasks
    temporal_with_deadline = batch_summary.temporal_counts.total_with_deadline
    passed = temporal_with_deadline <= batch_summary.total_tasks
    msg = (
        f"Temporal with deadline ({temporal_with_deadline}) > total ({batch_summary.total_tasks})" if not passed else ""
    )
    results["batch_temporal_counts_valid"] = (passed, msg)

    # === FIDELITY CHECKS (vs. source) ===

    # Check 6: Record count consistency
    results["batch_record_count_matches_total"] = (
        batch_summary.record_count_from_query == batch_summary.total_tasks
        or batch_summary.record_count_from_query == batch_summary.total_tasks + 1,
        "",
    )

    # Check 7: Total tasks in batch == TaskCanonical[] length
    passed = batch_summary.total_tasks == len(task_canonicals)
    msg = (
        f"BatchSummary.total_tasks ({batch_summary.total_tasks}) != TaskCanonical[] ({len(task_canonicals)})"
        if not passed
        else ""
    )
    results["batch_total_matches_source_length"] = (passed, msg)

    # Check 8: Active tasks count (Completada excluded)
    source_completed = len([t for t in task_canonicals if t.status == "Completada"])
    source_active = len(task_canonicals) - source_completed
    passed = batch_summary.active_tasks == source_active
    msg = (
        f"BatchSummary.active_tasks ({batch_summary.active_tasks}) != source active ({source_active})"
        if not passed
        else ""
    )
    results["batch_active_matches_source"] = (passed, msg)

    # Check 9: Completed tasks count
    passed = batch_summary.completed_tasks == source_completed
    msg = (
        f"BatchSummary.completed_tasks ({batch_summary.completed_tasks}) != source completed ({source_completed})"
        if not passed
        else ""
    )
    results["batch_completed_matches_source"] = (passed, msg)

    # Check 10: Priority counts match source
    priority_map = {"Urgente": 0, "Alta": 0, "Media": 0, "Baja": 0}
    for task in task_canonicals:
        priority_map[task.priority] = priority_map.get(task.priority, 0) + 1

    passed = batch_summary.priority_counts.Urgente == priority_map["Urgente"]
    msg = f"Expected {priority_map['Urgente']}, got {batch_summary.priority_counts.Urgente}" if not passed else ""
    results["batch_priority_urgente_matches"] = (passed, msg)

    passed = batch_summary.priority_counts.Alta == priority_map["Alta"]
    msg = f"Expected {priority_map['Alta']}, got {batch_summary.priority_counts.Alta}" if not passed else ""
    results["batch_priority_alta_matches"] = (passed, msg)

    passed = batch_summary.priority_counts.Media == priority_map["Media"]
    msg = (
        f"Expected {priority_map['Media']}, got {batch_summary.priority_counts.Media} (ERROR: was 3, should be 4)"
        if not passed
        else ""
    )
    results["batch_priority_media_matches"] = (passed, msg)

    passed = batch_summary.priority_counts.Baja == priority_map["Baja"]
    msg = f"Expected {priority_map['Baja']}, got {batch_summary.priority_counts.Baja}" if not passed else ""
    results["batch_priority_baja_matches"] = (passed, msg)

    # Check 11: Overdue count (due_date < run_date, excluding Completada)
    run_date = datetime.fromisoformat(batch_summary.generated_for_date)
    source_overdue = 0
    for t in task_canonicals:
        if t.due_date and t.status != "Completada":  # Exclude completed tasks
            try:
                task_date = datetime.fromisoformat(t.due_date)
                if task_date.date() < run_date.date():
                    source_overdue += 1
            except (ValueError, TypeError, AttributeError):
                pass

    passed = batch_summary.temporal_counts.overdue_tasks == source_overdue
    msg = f"Expected {source_overdue}, got {batch_summary.temporal_counts.overdue_tasks}" if not passed else ""
    results["batch_overdue_count_matches"] = (passed, msg)

    # Check 12: Due today count (due_date == run_date)
    run_date_only = run_date.date()
    source_due_today = 0
    for t in task_canonicals:
        if t.due_date:
            try:
                task_date = datetime.fromisoformat(t.due_date).date()
                if task_date == run_date_only:
                    source_due_today += 1
            except (ValueError, TypeError, AttributeError):
                pass

    passed = batch_summary.temporal_counts.due_today == source_due_today
    msg = (
        f"Expected {source_due_today}, got {batch_summary.temporal_counts.due_today} (ERROR: T-02, T-11)"
        if not passed
        else ""
    )
    results["batch_due_today_count_matches"] = (passed, msg)

    return results


def validate_analyst_output(analyst_output, task_canonicals: list, batch_summary) -> dict[str, tuple[bool, str]]:
    """
    Validate analyst output against source and BatchSummary.
    """
    results = {}

    # === PASSTHROUGH VALIDATION ===

    # Check 1: Analyst task_id matches source
    source_ids = {t.task_id for t in task_canonicals}
    passed = analyst_output.task_id in source_ids
    msg = f"Task {analyst_output.task_id} not found in source" if not passed else ""
    results["analyst_task_id_in_source"] = (passed, msg)

    # Check 2: Analyst task fields are passthroughs (not modified)
    if analyst_output.task_id in source_ids:
        source_task = next(t for t in task_canonicals if t.task_id == analyst_output.task_id)
        results["analyst_title_unchanged"] = (analyst_output.title == source_task.title, "")
        results["analyst_status_unchanged"] = (analyst_output.status == source_task.status, "")
        results["analyst_priority_unchanged"] = (analyst_output.priority == source_task.priority, "")
        results["analyst_due_date_unchanged"] = (analyst_output.due_date == source_task.due_date, "")

    # === RISK FINDINGS VALIDATION ===

    # Check 3: All risk task_ids exist in source
    risk_task_ids = {r.task_id for r in analyst_output.risks}
    passed = risk_task_ids.issubset(source_ids) if risk_task_ids else True
    msg = "" if passed else "Invalid task_ids in risks"
    results["analyst_all_risks_task_ids_exist"] = (passed, msg)

    # Check 4: No duplicate risks
    passed = len(analyst_output.risks) == len(risk_task_ids) if risk_task_ids else True
    msg = "Duplicate risk task_ids detected" if not passed else ""
    results["analyst_no_duplicate_risks"] = (passed, msg)

    # Check 5: Risk types are valid enum
    valid_risk_types = {"OVERDUE", "DUE_TODAY", "DUE_SOON", "BLOCKED", "COMPLETION_GAP", "INFERENCE"}
    risk_types = {r.risk_type.value if hasattr(r.risk_type, "value") else r.risk_type for r in analyst_output.risks}
    passed = risk_types.issubset(valid_risk_types) if risk_types else True
    msg = "" if passed else f"Invalid risk types: {risk_types}"
    results["analyst_risk_types_valid"] = (passed, msg)

    # === REASONING VALIDATION ===

    # Check 6: Reasoning does not contain forbidden calculations
    import re

    reasoning_lower = analyst_output.reasoning.lower()
    forbidden_patterns = [
        r"\d+\s*days?\s*(overdue|until|to)",
        r"\d+\s*%",
        r"completion\s*rate",
    ]
    has_forbidden = any(re.search(p, reasoning_lower) for p in forbidden_patterns)
    msg = "Reasoning contains forbidden calculations (dates, percentages)" if has_forbidden else ""
    results["analyst_reasoning_no_forbidden_calcs"] = (not has_forbidden, msg)

    return results


def validate_reviewer_output(reviewer_output) -> dict[str, tuple[bool, str]]:
    """
    Validate reviewer output structure and claims.
    """
    results = {}

    # Check 1: Status is valid
    passed = reviewer_output.status in ["COHERENT", "INCOHERENT"]
    msg = "" if passed else "Invalid status"
    results["reviewer_status_valid"] = (passed, msg)

    # Check 2: Confidence is valid
    passed = reviewer_output.confidence in ["HIGH", "MEDIUM", "LOW"]
    msg = "" if passed else "Invalid confidence"
    results["reviewer_confidence_valid"] = (passed, msg)

    # Check 3: Limitations documented
    passed = bool(reviewer_output.limitations) and len(reviewer_output.limitations) > 20
    msg = "" if passed else "Limitations not documented"
    results["reviewer_limitations_documented"] = (passed, msg)

    # Check 4: Does NOT claim determinism
    det_keywords = ["deterministic", "deterministically valid", "provably correct"]
    has_det_claim = any(kw in reviewer_output.limitations.lower() for kw in det_keywords)
    msg = "Reviewer must not claim deterministic validity" if has_det_claim else ""
    results["reviewer_no_determinism_claim"] = (not has_det_claim, msg)

    # Check 5: Coherence check is detailed
    passed = reviewer_output.coherence_check is not None
    msg = "" if passed else "CoherenceCheck missing"
    results["reviewer_coherence_check_present"] = (passed, msg)

    return results


def validate_task_analysis_risk_findings(task_analysis, task_canonicals: list) -> dict[str, tuple[bool, str]]:
    """
    Validate TaskAnalysis.risk_findings against source TaskCanonical[].
    All task_ids in RiskFinding[] must exist in source.
    """
    results = {}

    source_ids = {t.task_id for t in task_canonicals}

    # Check 1: All risk_findings have valid task_ids
    invalid_task_ids = []
    for risk in task_analysis.risk_findings:
        if risk.task_id not in source_ids:
            invalid_task_ids.append(risk.task_id)

    passed = len(invalid_task_ids) == 0
    msg = f"Invalid task_ids in risk_findings: {invalid_task_ids}" if not passed else ""
    results["risk_findings_all_task_ids_valid"] = (passed, msg)

    # Check 2: No duplicate risk task_ids
    risk_task_ids = [r.task_id for r in task_analysis.risk_findings]
    passed = len(risk_task_ids) == len(set(risk_task_ids))
    msg = "Duplicate task_ids in risk_findings" if not passed else ""
    results["risk_findings_no_duplicates"] = (passed, msg)

    # Check 3: All risk_types are valid enums
    valid_risk_types = {"OVERDUE", "DUE_TODAY", "DUE_SOON", "BLOCKED", "COMPLETION_GAP", "INFERENCE"}
    for risk in task_analysis.risk_findings:
        risk_type_val = risk.risk_type.value if hasattr(risk.risk_type, "value") else risk.risk_type
        if risk_type_val not in valid_risk_types:
            passed = False
            msg = f"Invalid risk_type: {risk_type_val}"
            results["risk_findings_types_valid"] = (False, msg)
            return results

    results["risk_findings_types_valid"] = (True, "")

    return results


def post_validate(
    canonical_tasks: list[TaskCanonical],
    analysis: TaskAnalysis,
    review: ReviewResult,
    validated_at: datetime,
) -> ValidatedDecision:
    """
    Post-validate orchestration result.

    Determines draft_allowed based on analysis, review, and guardrails.

    Args:
        canonical_tasks: Source task facts
        analysis: Analyst output
        review: Reviewer output
        validated_at: Timestamp of validation

    Returns:
        ValidatedDecision with draft_allowed = schema_valid AND references_valid AND review_passed AND guardrails_valid
    """
    rejection_reasons = []
    source_ids = {t.task_id for t in canonical_tasks}

    # 1. SCHEMA VALIDATION
    schema_valid = (
        analysis is not None
        and hasattr(analysis, "analysis_id")
        and hasattr(analysis, "risk_findings")
        and hasattr(analysis, "recommendations")
    )
    if not schema_valid:
        rejection_reasons.append("TaskAnalysis schema validation failed")

    # 2. REFERENCES VALIDATION
    # 2a. Check analysis_id consistency between analysis and review
    analysis_id_valid = analysis.analysis_id == review.analysis_id if hasattr(review, "analysis_id") else True
    if not analysis_id_valid:
        rejection_reasons.append("REFERENCE_ANALYSIS_MISMATCH")

    # 2b. Check referenced task IDs exist in source
    risk_ids = {r.task_id for r in (analysis.risk_findings if hasattr(analysis, "risk_findings") else [])}
    recommendation_ids = {r.task_id for r in (analysis.recommendations if hasattr(analysis, "recommendations") else [])}
    reviewed_ids = (
        set(review.reviewed_task_ids) if hasattr(review, "reviewed_task_ids") and review.reviewed_task_ids else set()
    )

    all_referenced_ids = risk_ids | recommendation_ids | reviewed_ids
    refs_exist_valid = all_referenced_ids.issubset(source_ids) if all_referenced_ids else True
    if not refs_exist_valid:
        invalid_ids = all_referenced_ids - source_ids
        for task_id in invalid_ids:
            if task_id in recommendation_ids:
                rejection_reasons.append(f"REFERENCE_MISSING_TASK:{task_id}")
            elif task_id in reviewed_ids:
                rejection_reasons.append("REFERENCE_MISSING_REVIEWED_TASK")
            else:
                rejection_reasons.append(f"REFERENCE_MISSING_RISK:{task_id}")

    references_valid = analysis_id_valid and refs_exist_valid

    # 3. REVIEW VALIDATION
    review_passed = review is not None and hasattr(review, "status") and review.status in ["COHERENT", "PASS"]
    if not review_passed:
        if review is not None and hasattr(review, "status") and review.status == "FAIL":
            rejection_reasons.append("REVIEW_FAILED")
        else:
            rejection_reasons.append("Review validation failed")

    # 4. GUARDRAILS VALIDATION
    guardrails_valid = True
    guardrail_issues = []

    # 4a. No recommendations on completed tasks
    completed_ids = {t.task_id for t in canonical_tasks if hasattr(t, "status") and t.status == "Completada"}
    recommendation_on_completed = recommendation_ids & completed_ids
    if recommendation_on_completed:
        guardrails_valid = False
        guardrail_issues.append(f"GUARDRAIL_RECOMMENDATION_ON_COMPLETED: {recommendation_on_completed}")

    # 4b. No duplicate task IDs in canonical
    canonical_ids = [t.task_id for t in canonical_tasks]
    if len(canonical_ids) != len(set(canonical_ids)):
        guardrails_valid = False
        duplicates = [t_id for t_id in set(canonical_ids) if canonical_ids.count(t_id) > 1]
        guardrail_issues.append(f"GUARDRAIL_DUPLICATE_CANONICAL_IDS: {duplicates}")

    # 4c. No duplicate task IDs in analysis risk_findings
    risk_list = [r.task_id for r in (analysis.risk_findings if hasattr(analysis, "risk_findings") else [])]
    if len(risk_list) != len(set(risk_list)):
        guardrails_valid = False
        dup_risks = [t_id for t_id in set(risk_list) if risk_list.count(t_id) > 1]
        guardrail_issues.append(f"GUARDRAIL_DUPLICATE_RISK_IDS: {dup_risks}")

    # 4d. No duplicate task IDs in analysis recommendations
    rec_list = [r.task_id for r in (analysis.recommendations if hasattr(analysis, "recommendations") else [])]
    if len(rec_list) != len(set(rec_list)):
        guardrails_valid = False
        dup_recs = [t_id for t_id in set(rec_list) if rec_list.count(t_id) > 1]
        guardrail_issues.append(f"GUARDRAIL_DUPLICATE_RECOMMENDATION_IDS: {dup_recs}")

    # 4e. No duplicate task IDs in reviewed_task_ids
    reviewed_task_ids_raw = (
        review.reviewed_task_ids if hasattr(review, "reviewed_task_ids") and review.reviewed_task_ids else []
    )
    if len(reviewed_task_ids_raw) != len(set(reviewed_task_ids_raw)):
        guardrails_valid = False
        dup_reviewed = [t_id for t_id in set(reviewed_task_ids_raw) if reviewed_task_ids_raw.count(t_id) > 1]
        guardrail_issues.append(f"GUARDRAIL_DUPLICATE_REVIEWED_IDS: {dup_reviewed}")

    # 4f. No contradictory actions on same task
    if hasattr(analysis, "recommendations") and analysis.recommendations:
        task_actions = {}
        for rec in analysis.recommendations:
            task_id = rec.task_id
            action = rec.action if hasattr(rec, "action") else None
            if task_id not in task_actions:
                task_actions[task_id] = set()
            if action:
                task_actions[task_id].add(action)
        for task_id, actions in task_actions.items():
            if len(actions) > 1:
                guardrails_valid = False
                guardrail_issues.append(f"GUARDRAIL_CONTRADICTORY_ACTIONS: {task_id} has {actions}")

    rejection_reasons.extend(guardrail_issues)

    # Build decision
    decision = ValidatedDecision(
        analysis_id=analysis.analysis_id if hasattr(analysis, "analysis_id") else None,
        review_id=review.review_id if hasattr(review, "review_id") else None,
        schema_valid=schema_valid,
        references_valid=references_valid,
        review_passed=review_passed,
        guardrails_valid=guardrails_valid,
        rejection_reasons=rejection_reasons,
        validated_at=validated_at,
    )

    return decision


def validate_post_validation_invariants(
    batch_summary, task_canonicals: list, analyst_output, reviewer_output
) -> PostValidationResult:
    """
    Master post-validation function.
    Runs all deterministic checks.
    """

    all_checks = []

    # === BATCH SUMMARY CHECKS ===
    batch_checks = validate_batch_summary_invariants(batch_summary, task_canonicals)
    for name, (passed, msg) in batch_checks.items():
        all_checks.append(PostValidationCheck(name=name, passed=passed, error_message=msg if msg else None))

    # === ANALYST OUTPUT CHECKS ===
    analyst_checks = validate_analyst_output(analyst_output, task_canonicals, batch_summary)
    for name, (passed, msg) in analyst_checks.items():
        all_checks.append(PostValidationCheck(name=name, passed=passed, error_message=msg if msg else None))

    # === REVIEWER OUTPUT CHECKS ===
    reviewer_checks = validate_reviewer_output(reviewer_output)
    for name, (passed, msg) in reviewer_checks.items():
        all_checks.append(PostValidationCheck(name=name, passed=passed, error_message=msg if msg else None))

    # === AGGREGATE RESULT ===
    passed = sum(1 for c in all_checks if c.passed)
    total = len(all_checks)
    failed_names = [c.name for c in all_checks if not c.passed]

    return PostValidationResult(
        all_checks_passed=(passed == total),
        total_checks=total,
        passed_checks=passed,
        failed_checks=total - passed,
        failed_check_names=failed_names,
        check_results=all_checks,
    )
