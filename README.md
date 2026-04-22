# Autonomous CloudOps Command Center

An agentic AI-powered platform that autonomously resolves AWS infrastructure alerts in real time. The system combines LLM-based intent routing, a Bedrock Knowledge Base for historical resolution lookup, a 25-tool CloudOps Action Agent deployed on AWS Bedrock AgentCore, and a Human-in-the-Loop (HITL) confirmation layer — all surfaced through a live Command Center UI.

---

## Architecture Overview

```
Operator
    │
    ▼
Streamlit Command Center (app.py)
    │
    ▼
Master Orchestrator (Claude 3.5 Haiku — intent classification)
    │
    ├── ALERT ──► ActionAgent ──► AgentCore Runtime
    │                                  │
    │                            25 SRE Tools (Strands)
    │                            EC2, Lambda, S3, RDS, ASG,
    │                            EBS, ALB, WAF, DMS, IAM,
    │                            SageMaker, Bedrock, OpenSearch
    │
    └── KNOWLEDGE ──► RAG Service ──► Bedrock Knowledge Base
                                      (historical resolutions)
                                      confidence ≥ 0.6
```

Fallback chain: Action Agent → RAG → Escalate to human SRE → DynamoDB ticket

---

## Core Modules

| Module | File | Description |
|---|---|---|
| Command Center UI | `app.py` | Streamlit dark terminal UI with HITL warning boxes |
| SRE Resolution Portal | `sre_portal.py` | Human dashboard for resolving escalated tickets |
| Master Orchestrator | `src/agents/orchestrator.py` | Claude Haiku classifies ALERT vs KNOWLEDGE |
| Action Agent | `src/agents/action_agent.py` | Calls AgentCore Runtime via `invoke_agent_runtime` |
| AgentCore Entrypoint | `src/agentcore_entrypoint.py` | 25 SRE tools wrapped with BedrockAgentCoreApp |
| RAG Service | `src/services/rag_service.py` | Bedrock KB retrieval with 0.6 confidence threshold |
| DynamoDB Service | `src/services/dynamo_service.py` | Ticket CRUD on `CloudOpsTickets` table |
| Learning Loop | `learning_loop.py` | Closed tickets → S3 → Bedrock ingestion job |

---

## Application Flow

### 1. Operator submits a query via `app.py`

The Streamlit Command Center accepts natural language input. The last 4 conversation turns are passed as history for context.

### 2. Master Orchestrator classifies intent

Claude 3.5 Haiku responds with exactly `ALERT` or `KNOWLEDGE` using a binary system prompt. Latency < 500ms.

### 3a. ALERT path — ActionAgent

The `ActionAgent` calls `invoke_agent_runtime()` on the deployed AgentCore container, passing the prompt and `customer_id` as the `runtimeSessionId` for native STM memory.

The AgentCore agent (Strands SDK) selects from 25 SRE tools, diagnoses the issue, and asks for HITL confirmation before executing any fix.

If the agent responds with `ESCALATE` (no matching tool), the orchestrator falls back to RAG.

### 3b. KNOWLEDGE path — RAG Service

The `RAGService` calls `bedrock-agent-runtime.retrieve()` against the Bedrock Knowledge Base. Results with confidence < 0.6 are treated as no-match and escalate to human.

### 4. Escalation

If both ActionAgent and RAG fail to resolve, the orchestrator sets `escalate=True`. The UI auto-creates a DynamoDB ticket and displays the ticket ID.

### 5. SRE Portal resolves the ticket

SREs log into `sre_portal.py`, view open tickets sorted by urgency, and provide a resolution. Closing a ticket saves the resolution text to DynamoDB.

### 6. Learning Loop

An Admin triggers `sync_closed_tickets()` from the SRE Portal sidebar. The learning loop:
1. Scans DynamoDB for closed tickets where `vectorized=False`
2. Formats each as `"Issue: ...\nResolution: ..."`
3. Uploads to S3 at `resolutions/{ticket_id}.txt`
4. Marks `vectorized=True` in DynamoDB
5. Calls `bedrock-agent.start_ingestion_job()` to re-index the Knowledge Base

Future RAG queries now return these human-resolved solutions.

---

## The 25 SRE Tools

| Domain | Tools |
|---|---|
| EC2 | `analyze_ec2_sg`, `fix_ec2_sg`, `quarantine_instance`, `snapshot_for_forensics` |
| Lambda | `analyze_lambda_concurrency`, `fix_lambda_concurrency` |
| S3 | `check_s3_public_access`, `secure_s3_bucket` |
| Auto Scaling | `check_asg_capacity`, `scale_asg_capacity` |
| RDS | `check_rds_status`, `reboot_rds_instance` |
| EBS | `check_unused_ebs_volumes`, `delete_ebs_volume` |
| ALB + SSM | `diagnose_alb_health`, `execute_ssm_script` |
| WAF + IAM | `check_waf_top_ips`, `revoke_iam_sessions` |
| DMS | `check_migration_health`, `remediate_stalled_migration`, `reload_migration_table` |
| SageMaker | `check_sagemaker_dependencies`, `delete_sagemaker_domain_safely` |
| Bedrock + OSS | `delete_bedrock_knowledge_base`, `delete_oss_collection` |

---

## HITL Safety Rules (enforced via system prompt)

- RULE 1: Always diagnose before acting
- RULE 2: Ask for confirmation after diagnosis
- RULE 3: Never execute until user says "Yes" or "Proceed"
- RULE 4: ESCALATE if no matching tool exists
- RULES 5–14: Domain-specific workflows for each service category

---

## AWS Services Used

| Service | Purpose |
|---|---|
| Bedrock AgentCore Runtime | Hosts the 25-tool SRE agent |
| Bedrock AgentCore Memory (STM) | Native conversation memory across HITL turns |
| Claude 3.5 Haiku (Bedrock) | Intent classification in orchestrator |
| Bedrock Knowledge Base | RAG over historical resolutions |
| DynamoDB (`CloudOpsTickets`) | Ticket storage |
| S3 | Resolution documents for KB ingestion |
| OpenSearch Serverless | Vector index for KB |
| AWS CodeBuild | ARM64 container builds for AgentCore |
| Amazon ECR | Container registry |
| AWS App Runner | Hosts the Streamlit UI (optional) |

---

## Project Structure

```
.
├── app.py                          # Streamlit Command Center UI
├── sre_portal.py                   # SRE Human-in-the-Loop resolution portal
├── learning_loop.py                # DynamoDB → S3 → Bedrock KB sync
├── requirements.txt
├── .bedrock_agentcore.yaml         # AgentCore configuration
│
├── src/
│   ├── agentcore_entrypoint.py     # AgentCore agent (25 tools + BedrockAgentCoreApp)
│   ├── agents/
│   │   ├── orchestrator.py         # Master router (Claude Haiku classification)
│   │   └── action_agent.py         # AgentCore Runtime client
│   ├── models/
│   │   ├── query.py                # Query and Resolution Pydantic models
│   │   ├── ticket.py               # Ticket and TicketUpdate models
│   │   └── metrics.py              # Dashboard metrics model
│   └── services/
│       ├── dynamo_service.py       # DynamoDB CRUD for CloudOpsTickets
│       └── rag_service.py          # Bedrock Knowledge Base retrieval
│
└── deployment/
    └── deploy_agentcore.md         # AgentCore deployment guide
```

---

## Quick Start

See `IMPLEMENTATION_GUIDE.md` for the full from-scratch setup. Summary:

```bash
# 1. Install dependencies
pip install -r requirements.txt
pip install bedrock-agentcore-starter-toolkit bedrock-agentcore strands-agents

# 2. Deploy the agent
agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
agentcore deploy

# 3. Run the Command Center
streamlit run app.py

# 4. Run the SRE Portal (separate terminal)
streamlit run sre_portal.py --server.port 8502

# 5. Test via CLI
agentcore invoke '{"prompt":"Hello"}'
```

---

## Configuration

| Variable | Location | Description |
|---|---|---|
| `agent_arn` | `src/agents/action_agent.py` | AgentCore Runtime ARN |
| `knowledge_base_id` | `src/services/rag_service.py` | Bedrock KB ID |
| `S3_BUCKET_NAME` | `learning_loop.py` | S3 bucket for resolutions |
| `KNOWLEDGE_BASE_ID` | `learning_loop.py` | Bedrock KB ID for ingestion |
| `DATA_SOURCE_ID` | `learning_loop.py` | Bedrock KB data source ID |
| `CloudOpsTickets` | `src/services/dynamo_service.py` | DynamoDB table name |
