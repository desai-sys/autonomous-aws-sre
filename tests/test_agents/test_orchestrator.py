"""
Tests for MasterOrchestrator routing logic.
Mocks Bedrock Converse API, ActionAgent, and RAGService to test
all branches of the 3-tier fallback chain.
"""
import pytest
from unittest.mock import MagicMock, patch
from src.agents.orchestrator import MasterOrchestrator
from src.models.query import Query, Resolution


def make_query(text="SSH is down on i-0abc123"):
    return Query(text=text, customer_id="demo-operator-00000000000000000000")


def make_resolution(resolution_type="action", confidence=1.0, escalate=False, text="Fixed"):
    return Resolution(
        text=text,
        resolution_type=resolution_type,
        confidence=confidence,
        escalate=escalate
    )


def make_bedrock_response(classification: str):
    return {
        "output": {
            "message": {
                "content": [{"text": classification}]
            }
        }
    }


@pytest.fixture
def orchestrator():
    with patch("boto3.Session") as mock_session_cls, \
         patch("src.agents.orchestrator.RAGService") as mock_rag_cls, \
         patch("src.agents.orchestrator.ActionAgent") as mock_action_cls:

        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session
        mock_bedrock = MagicMock()
        mock_session.client.return_value = mock_bedrock

        mock_rag = MagicMock()
        mock_rag_cls.return_value = mock_rag

        mock_action = MagicMock()
        mock_action_cls.return_value = mock_action

        orch = MasterOrchestrator()
        orch.bedrock = mock_bedrock
        orch.rag_service = mock_rag
        orch.action_agent = mock_action

        return orch, mock_bedrock, mock_rag, mock_action


class TestOrchestratorRouting:

    # --- KNOWLEDGE path ---

    def test_knowledge_query_goes_to_rag(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("KNOWLEDGE")
        rag.resolve.return_value = make_resolution("rag", 0.85, False, "Known fix")

        result = orch.route_query(make_query("How do I configure an S3 bucket?"))

        rag.resolve.assert_called_once()
        action.resolve.assert_not_called()
        assert result.resolution_type == "rag"

    def test_knowledge_query_returns_rag_result(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("KNOWLEDGE")
        rag.resolve.return_value = make_resolution("rag", 0.9, False, "Use bucket policies")

        result = orch.route_query(make_query())
        assert result.text == "Use bucket policies"
        assert result.confidence == 0.9

    # --- ALERT path — action agent succeeds ---

    def test_alert_query_goes_to_action_agent(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("action", 1.0, False, "Port 22 opened")

        result = orch.route_query(make_query("SSH is down"))

        action.resolve.assert_called_once()
        assert result.resolution_type == "action"

    def test_alert_action_success_does_not_call_rag(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("action", 1.0, False, "Fixed")

        orch.route_query(make_query())
        rag.resolve.assert_not_called()

    # --- ALERT path — action escalates, RAG succeeds ---

    def test_alert_escalated_falls_back_to_rag(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("escalated", 0.0, True, "ESCALATE")
        rag.resolve.return_value = make_resolution("rag", 0.8, False, "Historical fix found")

        result = orch.route_query(make_query())

        action.resolve.assert_called_once()
        rag.resolve.assert_called_once()
        assert result.resolution_type == "rag"
        assert result.text == "Historical fix found"

    # --- ALERT path — action escalates, RAG also escalates ---

    def test_alert_both_escalate_returns_action_escalation(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("escalated", 0.0, True, "No tool found")
        rag.resolve.return_value = make_resolution("escalated", 0.0, True, "No KB match")

        result = orch.route_query(make_query())

        assert result.resolution_type == "escalated"
        assert result.escalate is True

    # --- Classification edge cases ---

    def test_classification_with_extra_whitespace(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("  ALERT  ")
        action.resolve.return_value = make_resolution("action", 1.0, False, "Fixed")

        result = orch.route_query(make_query())
        action.resolve.assert_called_once()

    def test_non_alert_classification_goes_to_rag(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("KNOWLEDGE")
        rag.resolve.return_value = make_resolution("rag", 0.7, False, "Answer")

        result = orch.route_query(make_query("What is EC2?"))
        rag.resolve.assert_called_once()
        action.resolve.assert_not_called()

    def test_alert_in_classification_string_triggers_action(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("action", 1.0, False, "Fixed")

        orch.route_query(make_query())
        action.resolve.assert_called_once()

    # --- History passed through ---

    def test_history_passed_to_action_agent(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("ALERT")
        action.resolve.return_value = make_resolution("action", 1.0, False, "Fixed")

        history = ["User: SSH down", "Assistant: Port 22 missing. Open it?"]
        orch.route_query(make_query("Yes"), history=history)

        call_args = action.resolve.call_args
        assert call_args[1]["history"] == history or call_args[0][1] == history

    # --- Bedrock API error handling ---

    def test_bedrock_exception_returns_escalated(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.side_effect = Exception("Bedrock unavailable")

        result = orch.route_query(make_query())

        assert result.resolution_type == "escalated"
        assert result.escalate is True
        assert "Orchestrator routing error" in result.text
        assert "Bedrock unavailable" in result.text

    def test_bedrock_exception_confidence_is_zero(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.side_effect = Exception("Timeout")

        result = orch.route_query(make_query())
        assert result.confidence == 0.0

    # --- Query passed correctly to Bedrock ---

    def test_query_text_sent_to_bedrock(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("KNOWLEDGE")
        rag.resolve.return_value = make_resolution("rag", 0.8, False, "Answer")

        orch.route_query(make_query("My Lambda is throttling"))

        call_kwargs = bedrock.converse.call_args[1]
        messages = call_kwargs["messages"]
        assert messages[0]["content"][0]["text"] == "My Lambda is throttling"

    def test_routing_system_prompt_used(self, orchestrator):
        orch, bedrock, rag, action = orchestrator
        bedrock.converse.return_value = make_bedrock_response("KNOWLEDGE")
        rag.resolve.return_value = make_resolution("rag", 0.8, False, "Answer")

        orch.route_query(make_query())

        call_kwargs = bedrock.converse.call_args[1]
        system = call_kwargs["system"]
        assert any("KNOWLEDGE" in s["text"] or "ALERT" in s["text"] for s in system)
