# PROJECT_OVERVIEW.md

## System Mission

Autonomous CloudOps Command Center is an agentic SRE platform that autonomously detects, diagnoses, and remediates AWS infrastructure incidents in real time. It combines LLM-based intent routing, a Retrieval-Augmented Generation (RAG) layer backed by historical resolutions, and a 25-tool CloudOps Action Agent deployed on AWS Bedrock AgentCore — all gated by a Human-in-the-Loop (HITL) confirmation layer for destructive operations. The primary business objective is to reduce Mean Time to Resolution (MTTR) and on-call burden by deflecting alerts that would otherwise require manual SRE intervention.

---

## Architecture & Data Flow

```
Operator Input (app.py)
        │
        ▼
MasterOrchestrator (Claude 3.5 Haiku — Bedrock Converse API)
        │
        ├─── KNOWLEDGE ──► RAGService (Bedrock KB retrieve)
        │                        │
        │                        └─► Resolution (confidence ≥ 0.6) OR Escalate
        │
        └─── ALERT ──────► ActionAgent (AgentCore Runtime invoke)
                                 │
                                 ├─► Tool execution (25 SRE tools via Strands SDK)
                                 │       └─► HITL gate for destructive ops
                                 │
                                 └─► ESCALATE signal
                                          │
                                          ├─► RAGService fallback (historical fix lookup)
                                          │
                                          └─► DynamoDB ticket created → SRE Portal
                                                        │
                                                        ▼
                                              SRE resolves ticket (sre_portal.py)
                                                        │
                                                        ▼
                                              Learning Loop (learning_loop.py)
                                              DynamoDB → S3 → Bedrock KB ingestion
```

**Key data flow invariants:**
- Every unresolved ALERT creates a DynamoDB ticket (`status=escalated`) visible in the SRE Portal.
- SRE-provided resolutions are written back to DynamoDB (`status=closed`, `vectorized=False`).
- The learning loop scans for `vectorized=False` closed tickets, uploads them to S3, marks them `vectorized=True`, and triggers a Bedrock KB ingestion job — closing the feedback loop.
- `customer_id` doubles as `runtimeSessionId` for AgentCore, enabling native short-term memory (STM) across multi-turn HITL conversations.

---

## Core Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Web UI | Streamlit (`app.py`, `sre_portal.py`) |
| Data Validation | Pydantic v2 (`Query`, `Resolution`, `Ticket`, `Metrics`) |
| LLM Routing | Amazon Bedrock Converse API — `claude-3-5-haiku-20241022` |
| Agent Runtime | AWS Bedrock AgentCore (ARM64 container via CodeBuild) |
| Agent SDK | Strands SDK (`@tool` decorator, `BedrockAgentCoreApp`) |
| RAG | Amazon Bedrock Knowledge Base (`bedrock-agent-runtime.retrieve()`) |
| Vector Store | Amazon OpenSearch Serverless (managed by Bedrock KB) |
| Ticket Store | Amazon DynamoDB — table `CloudOpsTickets` (PK: `ticket_id`) |
| Resolution Store | Amazon S3 — bucket `bedrock-agents-knowledgebase-18982` |
| Container Build | AWS CodeBuild (no local Docker required) |
| Container Registry | Amazon ECR |
| IDE Integration | MCP (FastMCP over stdio) |
| AWS SDK | boto3 |

---

## Module Breakdown

### `src/agentcore_entrypoint.py`
The AgentCore container entrypoint. Defines all 25 SRE tools using the Strands `@tool` decorator and registers them with `BedrockAgentCoreApp`. Contains the 14-rule HITL system prompt that governs when the agent must pause for user confirmation before executing destructive operations. Deployed as an ARM64 container via `agentcore deploy`.

**Tool domains covered:** EC2 security groups, Lambda concurrency, S3 public access, Auto Scaling Groups, RDS, EBS volumes, ALB health, SSM script execution, WAF IP analysis, DMS migration, security incident response (quarantine/snapshot/IAM revocation), SageMaker domain teardown, Bedrock KB deletion, OpenSearch Serverless collection deletion.

### `src/agents/orchestrator.py`
`MasterOrchestrator` — the top-level router. Calls Claude 3.5 Haiku via Bedrock Converse API to classify each query as `ALERT` or `KNOWLEDGE` in under 500ms. Implements a 3-tier fallback chain: ActionAgent → RAG → human escalation.

### `src/agents/action_agent.py`
`ActionAgent` — thin boto3 client that calls the deployed AgentCore runtime via `invoke_agent_runtime()`. Passes `customer_id` as `runtimeSessionId` for session continuity. Detects `ESCALATE` signals in the agent response and converts them to escalated `Resolution` objects.

### `src/services/rag_service.py`
`RAGService` — wraps `bedrock-agent-runtime.retrieve()` against Knowledge Base `GGOGUNFQSH`. Applies a confidence threshold of 0.6; results below this threshold are treated as escalations.

### `src/services/dynamo_service.py`
`DynamoDBService` — CRUD layer for the `CloudOpsTickets` DynamoDB table. Key operations: `create_ticket`, `get_open_tickets` (scan for `open`/`escalated`), `get_unvectorized_closed_tickets` (learning loop feed), `mark_ticket_vectorized`.

### `src/mcp/mcp_ticketing_server.py`
FastMCP server exposing 7 tools over stdio for IDE integration (Kiro): `create_ticket`, `update_ticket_status`, `get_ticket`, `search_historical_tickets`, `analyze_ec2_sg`, `fix_ec2_sg`, `analyze_lambda`, `update_lambda_config`. Backed by `DynamoDBService`.

### `src/models/`
Pydantic v2 models:
- `Query` / `Resolution` — input/output contract for the orchestration pipeline
- `Ticket` / `TicketUpdate` — DynamoDB ticket schema with urgency/status enums
- `Metrics` — dashboard KPI model (MTTR, deflection rate, confidence)

### `app.py`
Streamlit Command Center. Dark terminal UI (Fira Code, `#0e1117` background). Streams agent responses character-by-character. Renders pulsing HITL warning boxes for confirmation-required responses. Auto-creates DynamoDB tickets on escalation.

### `sre_portal.py`
Streamlit SRE Resolution Portal (port 8502). Displays open/escalated tickets sorted by urgency. SREs enter resolution text (which becomes training data) and close tickets. Admin role exposes a "Trigger AI Knowledge Sync" button that calls `sync_closed_tickets()` directly.

### `learning_loop.py`
`sync_closed_tickets()` — scans DynamoDB for `status=closed AND vectorized=False`, uploads `Issue + Resolution` text to S3 (`resolutions/{ticket_id}.txt`), marks each ticket `vectorized=True`, then calls `bedrock-agent.start_ingestion_job()` to re-index the Knowledge Base.

---

## Integration Points

### Amazon Bedrock Converse API
- **Purpose:** Intent classification (ALERT vs KNOWLEDGE)
- **Model:** `us.anthropic.claude-3-5-haiku-20241022-v1:0`
- **Region:** `us-east-1`
- **Caller:** `MasterOrchestrator`

### AWS Bedrock AgentCore Runtime
- **Purpose:** Hosts the 25-tool SRE agent as a managed container
- **ARN:** `arn:aws:bedrock-agentcore:us-east-1:741448928336:runtime/src_agentcore_entrypoint-eWsFZM3S6Y`
- **Session key:** `customer_id` (must be 33+ characters)
- **Caller:** `ActionAgent` via `bedrock-agentcore` boto3 client

### Amazon Bedrock Knowledge Base
- **Purpose:** RAG over historical SRE resolutions
- **KB ID:** `GGOGUNFQSH` / Data Source: `UMRQZBFETU`
- **Confidence threshold:** 0.6
- **Callers:** `RAGService` (retrieve), `learning_loop.py` (ingestion)

### Amazon DynamoDB
- **Table:** `CloudOpsTickets`
- **PK:** `ticket_id` (string)
- **Key attributes:** `query_text`, `category`, `urgency`, `status`, `resolution`, `vectorized`, `created_at`
- **Callers:** `DynamoDBService`, `mcp_ticketing_server.py`, `sre_portal.py`

### Amazon S3
- **Bucket:** `bedrock-agents-knowledgebase-18982`
- **Purpose:** Resolution document store for Bedrock KB ingestion
- **Key pattern:** `resolutions/{ticket_id}.txt`
- **Caller:** `learning_loop.py`

### Amazon OpenSearch Serverless
- **Purpose:** Vector index managed transparently by Bedrock Knowledge Base
- **Management:** No direct API calls — controlled via Bedrock KB ingestion jobs

### MCP (Model Context Protocol) — FastMCP
- **Transport:** stdio
- **Purpose:** Exposes ticketing and infrastructure tools to IDE agents (Kiro)
- **Entry point:** `src/mcp/mcp_ticketing_server.py`

### boto3 — Direct AWS Service Calls (inside AgentCore container)
The 25 SRE tools call the following AWS services directly:
`ec2`, `lambda`, `s3`, `autoscaling`, `rds`, `elbv2`, `ssm`, `wafv2`, `dms`, `iam`, `sagemaker`, `bedrock-agent`, `opensearchserverless`
