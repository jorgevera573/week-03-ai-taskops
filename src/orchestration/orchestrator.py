"""Task Orchestrator (local, no MCP)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Union

from src.domain import ReviewResult, TaskAnalysis, TaskCanonical, ValidatedDecision
from src.validation import post_validate

from .run_state import FinalStatus, OrchestratorConfig, RunState


class TaskOrchestrator:
    """Orchestrate the handoff chain: Analyst → Reviewer → Post-Validator."""

    def __init__(
        self,
        analyst: Callable[[list[TaskCanonical]], TaskAnalysis],
        reviewer: Callable[[list[TaskCanonical], TaskAnalysis], ReviewResult],
        config: OrchestratorConfig = None,
    ):
        """
        Initialize orchestrator with delegates (adapters for testing).

        Args:
            analyst: Callable that produces TaskAnalysis
            reviewer: Callable that produces ReviewResult
            config: OrchestratorConfig with limits
        """
        self.analyst = analyst
        self.reviewer = reviewer
        self.config = config or OrchestratorConfig()

    def run(
        self,
        canonical_tasks: list[TaskCanonical],
    ) -> tuple[Union[ValidatedDecision, RunState], RunState]:
        """
        Run the orchestration chain.

        Returns:
            (result, run_state) where result is ValidatedDecision if draft_allowed=true,
            else RunState with terminal status and errors.
        """
        state = RunState(canonical_count=len(canonical_tasks))

        try:
            # Analyst
            state.analyst_status = "PENDING"
            try:
                analysis = self.analyst(canonical_tasks)
                state.analysis_id = analysis.analysis_id
                state.analyst_status = "SUCCESS"
                state.handoff_count += 1
            except (ValueError, TypeError, AttributeError, KeyError) as e:
                state.analyst_status = "FAILURE"
                state.add_error(f"Analyst failed: {e!s}")
                state.final_status = FinalStatus.STOP_ANALYST_FAILURE.value
                return state, state

            # Reviewer
            state.reviewer_status = "PENDING"
            try:
                review = self.reviewer(canonical_tasks, analysis)
                state.review_id = review.review_id
                state.reviewer_status = "SUCCESS"
                state.handoff_count += 1
            except (ValueError, TypeError, AttributeError, KeyError) as e:
                state.reviewer_status = "FAILURE"
                state.add_error(f"Reviewer failed: {e!s}")
                state.final_status = FinalStatus.STOP_REVIEW_FAILURE.value
                return state, state

            # Post-Validator
            state.post_validation_status = "PENDING"
            try:
                decision = post_validate(
                    canonical_tasks,
                    analysis,
                    review,
                    datetime.now(timezone.utc),
                )
                state.draft_allowed = decision.draft_allowed
                state.post_validation_status = "SUCCESS"

                if decision.draft_allowed:
                    state.final_status = FinalStatus.READY_FOR_DRAFT.value
                    return decision, state
                else:
                    state.final_status = FinalStatus.STOP_POST_VALIDATION.value
                    state.add_error(f"Post-validator blocked: {decision.rejection_reasons}")
                    return state, state

            except (ValueError, TypeError, AttributeError, KeyError) as e:
                state.post_validation_status = "FAILURE"
                state.add_error(f"Post-validator failed: {e!s}")
                state.final_status = FinalStatus.STOP_POST_VALIDATION.value
                return state, state

        finally:
            # Final checks
            if state.handoff_count > self.config.max_handoffs:
                state.final_status = FinalStatus.STOP_HANDOFF_LIMIT.value
                state.add_error(f"Exceeded max_handoffs: {state.handoff_count}")

            if state.iteration_count >= self.config.max_iterations:
                state.final_status = FinalStatus.STOP_ITERATION_LIMIT.value
                state.add_error(f"Exceeded max_iterations: {state.iteration_count}")
