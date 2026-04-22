# Project Structure

## Root Directory
```
.
├── .kiro/                          # Kiro IDE configuration
│   └── steering/                   # AI assistant steering rules
├── .bedrock_agentcore/             # Auto-generated AgentCore config
│   └── src_agentcore_entrypoint/
│       └── Dockerfile              # ARM64 container definition
├── .bedrock_agentcore.yaml         # AgentCore deployment config
├── venv/                           # Python virtual environment (do not modify)
├── data/                           # Local data (ChromaDB directory)
├── src/                            # Application source code
│   ├── agentcore_entrypoint.py     # 25 SRE tools + BedrockAgentCoreApp
│   ├── agents/
│   │   ├── orchestrator.py         # Master router (Claude Haiku classification)
│   │   └── action_agent.py         # AgentCore Runtime boto3 client
│   ├── mcp/
│   │   └── mcp_ticketing_server.py # MCP tool server (FastMCP, stdio)
│   ├── models/
│   │   ├── query.py                # Query and Resolution Pydantic models
│   │   ├── ticket.py               # Ticket and TicketUpdate models
│   │   └── metrics.py              # Dashboard metrics model
│   └── services/
│       ├── dynamo_service.py       # DynamoDB CRUD for CloudOpsTickets
│       └── rag_service.py          # Bedrock Knowledge Base retrieval
├── deployment/
│   └── deploy_agentcore.md         # AgentCore deployment guide
├── app.py                          # Streamlit Command Center UI
├── sre_portal.py                   # SRE Human-in-the-Loop resolution portal
├── learning_loop.py                # DynamoDB → S3 → Bedrock KB sync
├── requirements.txt
└── README.md
```

## Conventions

### Virtual Environment
- Location: `venv/` in project root
- Python version: 3.10+
- Never commit `venv/` to version control
- Activate before running: `./venv/Scripts/activate` (Windows)

### Configuration
- AWS credentials via `aws configure` or environment variables
- No `.env` file needed — all config is hardcoded constants or env vars:
  - `AGENTCORE_AGENT_ARN` in `src/agents/action_agent.py`
  - `knowledge_base_id` in `src/services/rag_service.py`
  - `S3_BUCKET_NAME`, `KNOWLEDGE_BASE_ID`, `DATA_SOURCE_ID` in `learning_loop.py`

### Data and Persistence
- DynamoDB table `CloudOpsTickets` is the primary ticket store (AWS-managed)
- S3 bucket stores resolution documents for Bedrock KB ingestion
- `data/chromadb/` directory exists but is not used in the current app flow

### Agent Actions
- All 25 SRE tools live in `src/agentcore_entrypoint.py` and run inside the AgentCore container
- The MCP server in `src/mcp/` exposes ticketing tools over stdio for IDE integration (Kiro)

### Testing
- Place tests in `tests/` directory mirroring `src/` structure
- Use pytest for testing framework

### Documentation
- Keep `README.md` at project root
- `ARCHITECTURE.md` — full system design and data flow diagrams
- `TOOLS_REFERENCE.md` — all 25 tools with sample invocations
- `IMPLEMENTATION_GUIDE.md` — from-scratch setup guide
- `BUSINESS_CASE.md` — monetization and competitive analysis
- `PRESENTATION.md` — Marp slide deck
