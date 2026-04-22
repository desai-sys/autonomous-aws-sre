# Technology Stack

## Python Environment
- Python 3.10+
- Virtual environment: `venv/`

## Core Frameworks
- Streamlit — Web UI framework for both `app.py` (Command Center) and `sre_portal.py` (SRE Portal)
- Pydantic 2.12.5 — Data validation for `Query`, `Resolution`, `Ticket` models

## AWS Services
- AWS Bedrock AgentCore — Managed container runtime hosting the 25-tool SRE agent
- Strands SDK (`strands-agents`) — `@tool` decorator pattern for AgentCore tools
- `bedrock-agentcore-starter-toolkit` — `agentcore configure` / `agentcore deploy` CLI
- Amazon Bedrock Converse API — Claude 3.5 Haiku for intent classification (ALERT/KNOWLEDGE)
- Bedrock Knowledge Base (`bedrock-agent-runtime.retrieve()`) — RAG over historical resolutions
- DynamoDB (`CloudOpsTickets`) — Ticket storage (PK: `ticket_id`)
- S3 — Resolution document storage for Bedrock KB ingestion
- OpenSearch Serverless — Vector index managed by Bedrock KB
- AWS CodeBuild — ARM64 container builds for AgentCore (no local Docker needed)
- Amazon ECR — Container registry for AgentCore image
- AWS App Runner — Optional hosting for Streamlit UI

## Agentic Tooling
- `boto3` — All AWS API calls (EC2, Lambda, S3, RDS, ASG, EBS, ALB, WAF, DMS, IAM, SSM, SageMaker, Bedrock, OpenSearch)
- MCP SDK (`mcp`, FastMCP) — Exposes ticketing tools over stdio for IDE integration

## Common Commands

### Environment Setup
```bash
# Activate virtual environment (Windows)
./venv/Scripts/activate

# Install dependencies
pip install -r requirements.txt
pip install bedrock-agentcore-starter-toolkit bedrock-agentcore strands-agents
```

### Run the Apps
```bash
# Command Center (operators)
streamlit run app.py

# SRE Resolution Portal (engineers) — separate terminal
streamlit run sre_portal.py --server.port 8502

# Learning loop (manual trigger)
python learning_loop.py
```

### AgentCore Deployment
```bash
agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
agentcore deploy
agentcore invoke '{"prompt":"Hello"}'
```

## Design Constraints
- No Kubernetes, no Docker locally, no OpenTelemetry
- AgentCore container is built by AWS CodeBuild — no local Docker required
- All AWS infrastructure is serverless (DynamoDB on-demand, S3, AgentCore, App Runner)
- Session memory is managed by AgentCore STM — no local state management needed
- `runtimeSessionId` must be 33+ characters; use `customer_id` as the session key
