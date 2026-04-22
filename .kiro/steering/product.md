# Product Overview

Autonomous CloudOps Command Center — An agentic AI-powered SRE platform that autonomously detects, diagnoses, and fixes AWS infrastructure alerts in real time, drastically reducing Mean Time to Resolution (MTTR) and on-call burden.

The system combines LLM-based intent routing, a Bedrock Knowledge Base for historical resolution lookup, a 25-tool CloudOps Action Agent deployed on AWS Bedrock AgentCore, and a Human-in-the-Loop (HITL) confirmation layer.

## Core Modules & Business Value

1. **Streamlit Command Center (`app.py`):** Dark terminal UI where operators submit alerts and queries. Streams agent responses character-by-character. Renders pulsing HITL warning boxes when confirmation is required. Auto-creates DynamoDB tickets on escalation.

2. **Master Orchestrator (`src/agents/orchestrator.py`):** Uses Claude 3.5 Haiku via Bedrock Converse API to classify every query as `ALERT` or `KNOWLEDGE` in < 500ms. Routes to the correct handler with a 3-tier fallback chain: ActionAgent → RAG → human escalation.

3. **CloudOps Action Agent (`src/agents/action_agent.py`):** Calls the deployed AgentCore Runtime via `invoke_agent_runtime()`. Uses `customer_id` as `runtimeSessionId` for native STM memory across HITL turns. Returns `ESCALATE` when no matching tool exists.

4. **AgentCore Entrypoint (`src/agentcore_entrypoint.py`):** 25 SRE tools wrapped with Strands SDK `@tool` decorators and exposed via `BedrockAgentCoreApp`. Deployed as an ARM64 container via AWS CodeBuild. Enforces 14 HITL safety rules via system prompt.

5. **RAG Service (`src/services/rag_service.py`):** Queries the Bedrock Knowledge Base (`bedrock-agent-runtime.retrieve()`). Only returns results with confidence ≥ 0.6. Falls back to human escalation on low-confidence or no results.

6. **SRE Resolution Portal (`sre_portal.py`):** Separate Streamlit app for human SREs to view and resolve escalated DynamoDB tickets. Resolution text entered here is what trains the AI. Admin role triggers the learning loop sync.

7. **Continuous Learning Loop (`learning_loop.py`):** Scans DynamoDB for closed tickets where `vectorized=False`, uploads resolutions to S3, marks them vectorized, then calls `bedrock-agent.start_ingestion_job()` to re-index the Bedrock Knowledge Base. The system gets smarter with every human-resolved ticket.
