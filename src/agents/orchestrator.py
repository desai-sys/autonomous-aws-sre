"""
Master Orchestrator for routing queries to the appropriate agent.

Uses Agent-to-Agent (A2A) communication via Bedrock AgentCore to delegate
to either the RAG service or the CloudOps Action Agent.
Includes an enterprise-grade fallback chain for unresolved alerts.
"""

import boto3
import os
from src.services.rag_service import RAGService
from src.models.query import Query, Resolution


ORCHESTRATOR_SYSTEM_PROMPT = (
    "You are a routing supervisor for a CloudOps Command Center. "
    "Your job is to classify incoming queries and delegate to the appropriate handler. "
    "\n\n"
    "CLASSIFICATION RULES:\n"
    "- If the query is a general question, 'how-to', documentation request, or knowledge lookup, "
    "respond with exactly: KNOWLEDGE\n"
    "- If the query is a system failure, 'CRITICAL' alert, infrastructure issue, or requires "
    "active remediation (fixing, scaling, rebooting, etc.), respond with exactly: ALERT\n"
    "\n"
    "DELEGATION RULES:\n"
    "- For ALERT queries, you will delegate to the CloudOps Action Agent using agent-to-agent communication.\n"
    "- For KNOWLEDGE queries, you will use the RAG service to retrieve historical resolutions.\n"
    "\n"
    "OUTPUT FORMAT:\n"
    "First line: ALERT or KNOWLEDGE\n"
    "If ALERT, second line: DELEGATE_TO_ACTION_AGENT\n"
    "Say nothing else."
)


class MasterOrchestrator:
    """
    Routes incoming queries to the correct handler using Agent-to-Agent (A2A)
    communication for seamless delegation to the CloudOps Action Agent.
    """

    def __init__(self):
        """Initialize sub-agents and Bedrock A2A client."""
        self.rag_service = RAGService()
        
        # Action Agent ARN for A2A communication
        self.action_agent_arn = os.environ.get(
            "AGENTCORE_AGENT_ARN",
            "arn:aws:bedrock-agentcore:us-east-1:741448928336:runtime/src_agentcore_entrypoint-eWsFZM3S6Y"
        )
        
        session = boto3.Session()
        self.bedrock_runtime = session.client("bedrock-runtime", region_name="us-east-1")
        self.agentcore_client = session.client("bedrock-agentcore", region_name="us-east-1")
        self.model_id = "us.anthropic.claude-3-5-haiku-20241022-v1:0"

    def route_query(self, query: Query, history: list = None) -> Resolution:
        """
        Classify the query intent and delegate to the appropriate agent,
        with fallback to human knowledge (RAG) if tools are missing.

        Args:
            query: Incoming customer/operator query

        Returns:
            Resolution from either the Action Agent, RAG service, or Escalation
        """
        try:
            response = self.bedrock.converse(
                modelId=self.model_id,
                system=[{"text": ROUTING_SYSTEM_PROMPT}],
                messages=[
                    {
                        "role": "user",
                        "content": [{"text": query.text}]
                    }
                ]
            )

            output = response.get("output", {})
            message = output.get("message", {})
            content_blocks = message.get("content", [])

            classification = ""
            for block in content_blocks:
                if "text" in block:
                    classification = block["text"].strip().upper()
                    break

            if "ALERT" in classification:
                # 1. Try to fix it autonomously via Action Agent
                action_result = self.action_agent.resolve(query, history=history)
               
                # 2. If Action Agent lacks the tool, Fall Back to RAG (Learning Loop)
                if action_result.resolution_type == "escalated":
                    rag_result = self.rag_service.resolve(query)
                   
                    # If RAG found a human's historical fix, return it!
                    if rag_result.resolution_type == "rag":
                        return rag_result
                       
                # 3. Otherwise, return the action result (tool success or true escalation)
                return action_result
            else:
                # Standard knowledge queries go straight to RAG
                return self.rag_service.resolve(query)

        except Exception as e:
            return Resolution(
                text=f"Orchestrator routing error: {str(e)}",
                resolution_type="escalated",
                confidence=0.0,
                escalate=True
            )

