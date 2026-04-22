# Autonomous CloudOps Command Center — Architecture & System Design

---

## 1. High-Level System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        OPERATOR / USER                              │
└─────────────────────────────┬───────────────────────────────────────┘
                              │  Browser / HTTPS
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│              STREAMLIT COMMAND CENTER  (app.py)                     │
│  Dark terminal UI · Live metrics · Streaming chat · HITL warnings  │
└─────────────────────────────┬───────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   MASTER ORCHESTRATOR                               │
│              Claude 3.5 Haiku (Bedrock Converse API)               │
│              Classifies query:  ALERT  or  KNOWLEDGE               │
└──────────────────┬──────────────────────────┬───────────────────────┘
                   │ ALERT                    │ KNOWLEDGE
                   ▼                          ▼
┌──────────────────────────┐    ┌─────────────────────────────────────┐
│     ACTION AGENT         │    │          RAG SERVICE                │
│  invoke_agent_runtime()  │    │  Bedrock KB retrieve()              │
│  bedrock-agentcore       │    │  confidence threshold: 0.6          │
│  boto3 client            │    └─────────────────────────────────────┘
└──────────┬───────────────┘
           │ If escalated → fallback to RAG → escalate to human
           ▼
┌──────────────────────────────────────────────────────────────────┐
│              AWS BEDROCK AGENTCORE RUNTIME                       │
│         src/agentcore_entrypoint.py (ARM64 container)           │
│                                                                  │
│  BedrockAgentCoreApp + Strands Agent                            │
│  25 @tool functions · STM memory · HITL system prompt           │
└──────────────────────────┬───────────────────────────────────────┘
                           │ boto3 calls
                           ▼
┌──────────────────────────────────────────────────────────────────┐
│                    REAL AWS APIs                                  │
│  EC2 · Lambda · S3 · RDS · ASG · EBS · ALB · WAF · DMS         │
│  IAM · SSM · SageMaker · Bedrock · OpenSearch Serverless        │
└──────────────────────────────────────────────────────────────────┘
```

---

## 2. Component Architecture

### 2.1 Presentation Layer — Streamlit Command Center (`app.py`)

- Dark `#0e1117` background, Fira Code monospace font, neon green inputs
- 3-column live metrics header (API Latency, Active Nodes, Security Status)
- `st.write_stream()` for character-by-character typing effect
- HITL detection: renders pulsing orange CSS warning box when `[HITL]` appears in response
- Passes last 4 messages as formatted history strings to orchestrator
- Auto-creates a DynamoDB ticket when `result.escalate == True`

### 2.2 SRE Resolution Portal (`sre_portal.py`)

- Separate Streamlit app for human SREs to resolve escalated tickets
- Mock authentication via sidebar profile selector (SRE-OnCall-1, SRE-OnCall-2, Admin)
- Displays open/escalated tickets from DynamoDB sorted by urgency (critical → high → medium → low)
- SREs provide resolution text before closing a ticket — this text is what trains the AI
- Admin role exposes a "Trigger AI Knowledge Sync" button that calls `sync_closed_tickets()`

### 2.3 Orchestration Layer — Master Orchestrator (`src/agents/orchestrator.py`)

3-tier fallback chain:
```
Tier 1: ActionAgent (AgentCore Runtime)
    ↓ if resolution_type == "escalated"
Tier 2: RAGService (Bedrock Knowledge Base, score ≥ 0.6)
    ↓ if no result or low confidence
Tier 3: Human escalation (DynamoDB ticket created in app.py)
```

Intent classification uses Claude 3.5 Haiku with a binary prompt — responds only `ALERT` or `KNOWLEDGE`. Latency < 500ms.

### 2.4 Action Agent Layer (`src/agents/action_agent.py`)

```python
self.client = boto3.client("bedrock-agentcore", region_name="us-east-1")

response = self.client.invoke_agent_runtime(
    agentRuntimeArn=self.agent_arn,
    runtimeSessionId=query.customer_id,   # native STM memory per session
    payload=json.dumps({"prompt": prompt}).encode('utf-8'),
    contentType="application/json",
    accept="application/json"
)

# Response is StreamingBody under response['response']
stream = response.get("response")
raw = stream.read()
result = json.loads(raw.decode('utf-8'))
```

Session memory is fully managed by AgentCore STM — no local state needed.

If the agent returns `ESCALATE`, the action agent returns `resolution_type="escalated"` to trigger the fallback chain.

### 2.5 AgentCore Entrypoint (`src/agentcore_entrypoint.py`)

```python
app = BedrockAgentCoreApp()

@app.entrypoint
def invoke(payload: dict) -> dict:
    agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
    response = agent(payload.get("prompt", ""))
    return {"response": str(response)}
```

Deployed as an ARM64 container via CodeBuild. All 25 tools are `@tool`-decorated Strands functions that call real AWS APIs via boto3.

### 2.6 RAG Service (`src/services/rag_service.py`)

```python
response = self.client.retrieve(
    knowledgeBaseId=self.knowledge_base_id,
    retrievalQuery={'text': query.text}
)
# Only return results with score >= 0.6
```

Knowledge Base ID: `GGOGUNFQSH`. Results below 0.6 confidence escalate to human.

### 2.7 Data Layer — DynamoDB (`CloudOpsTickets`)

```
ticket_id     (String, PK)
query_text    (String)
category      (String)
urgency       (String: low | medium | high | critical)
status        (String: open | escalated | closed)
resolution    (String, nullable — filled by SRE)
vectorized    (Boolean)   ← learning loop state
created_at    (String, ISO8601)
updated_at    (String, ISO8601, nullable)
```

---

## 3. Data Flow Diagrams

### 3.1 Alert Resolution Flow (Happy Path)

```
Operator: "SSH down on i-0abc123"
    │
    ▼
Orchestrator → Claude Haiku → "ALERT"
    │
    ▼
ActionAgent.invoke_agent_runtime(runtimeSessionId="demo-operator-00000000000000000000")
    │
    ▼
AgentCore: Strands Agent selects analyze_ec2_sg (RULE 1 — diagnose first)
    │
    ▼
boto3 ec2.describe_instances() → ec2.describe_security_groups()
Returns: "Port 22 missing from sg-abc123"
    │
    ▼
Agent: "Should I open port 22?" [HITL PAUSE — STM stores context]
    │
    ▼
UI: Pulsing orange HITL warning box
    │
    ▼
Operator: "Yes" → invoke_agent_runtime(same runtimeSessionId)
    │
    ▼
AgentCore: STM recalls context → calls fix_ec2_sg(instance_id, port=22)
    │
    ▼
boto3 ec2.authorize_security_group_ingress()
Returns: "Port 22 opened on sg-abc123"
    │
    ▼
UI: Streams response with typing effect → [ACTION] Port 22 opened
```

### 3.2 Escalation Flow

```
Operator: "My billing service is broken"
    │
    ▼
Orchestrator → Claude Haiku → "ALERT"
    │
    ▼
ActionAgent → AgentCore → "ESCALATE" (no matching tool)
    │
    ▼
Orchestrator falls back to RAGService
    │
    ▼
Bedrock KB retrieve() → score < 0.6 (no known resolution)
    │
    ▼
Resolution(escalate=True) returned to app.py
    │
    ▼
app.py creates DynamoDB ticket (status="escalated")
UI shows: "Ticket abc12345 created — visible in the SRE Portal."
    │
    ▼
SRE logs into sre_portal.py → provides resolution → closes ticket
```

### 3.3 Continuous Learning Loop

```
SRE closes ticket in sre_portal.py (resolution text saved, vectorized=False)
    │
    ▼
Admin clicks "Trigger AI Knowledge Sync" in SRE Portal sidebar
    │
    ▼
sync_closed_tickets() in learning_loop.py
    │
    ▼
Format: "Issue: {query_text}\nResolution: {resolution}"
    │
    ▼
s3.put_object(Key="resolutions/{ticket_id}.txt")
    │
    ▼
DynamoDB: mark vectorized=True
    │
    ▼
bedrock_agent.start_ingestion_job()
    │
    ▼
Bedrock re-indexes S3 → OpenSearch Serverless
New resolution searchable in future RAG queries
```

---

## 4. AWS Infrastructure Map

```
┌─────────────────────────────────────────────────────────────────┐
│                        AWS Account (us-east-1)                  │
│                                                                 │
│  ┌─────────────────┐    ┌──────────────────────────────────┐   │
│  │   App Runner    │    │      Amazon Bedrock              │   │
│  │  Streamlit UI   │    │  Claude 3.5 Haiku (routing)      │   │
│  │  Port 8501      │    │  Knowledge Base (RAG)            │   │
│  └────────┬────────┘    └──────────────────────────────────┘   │
│           │                                                     │
│           ▼                                                     │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │           Bedrock AgentCore Runtime                     │   │
│  │   src_agentcore_entrypoint (ARM64 container)            │   │
│  │   STM Memory · 25 Strands tools · HITL system prompt   │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────┐    ┌──────────────────────────────────┐   │
│  │    DynamoDB     │    │   Real AWS Service APIs          │   │
│  │ CloudOpsTickets │    │   EC2/Lambda/S3/RDS/ASG/EBS/     │   │
│  └─────────────────┘    │   ALB/WAF/DMS/IAM/SSM/SM/OSS    │   │
│                         └──────────────────────────────────┘   │
│  ┌─────────────────┐    ┌──────────────────────────────────┐   │
│  │       S3        │    │   OpenSearch Serverless          │   │
│  │  resolutions/   │───►│   (KB vector index)              │   │
│  └─────────────────┘    └──────────────────────────────────┘   │
│                                                                 │
│  ┌─────────────────┐    ┌──────────────────────────────────┐   │
│  │      ECR        │    │        CodeBuild                 │   │
│  │  agentcore img  │    │  ARM64 container builds          │   │
│  └─────────────────┘    └──────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5. IAM Role Architecture

### AgentCore Execution Role (`AmazonBedrockAgentCoreSDKRuntime-us-east-1-XXXXX`)

Required permissions for all 25 tools:
```
ec2:Describe*, ec2:Authorize*, ec2:Modify*, ec2:Create*, ec2:Delete*, ec2:Revoke*
lambda:GetFunctionConcurrency, lambda:PutFunctionConcurrency
s3:GetPublicAccessBlock, s3:PutPublicAccessBlock
autoscaling:Describe*, autoscaling:SetDesiredCapacity
rds:Describe*, rds:RebootDBInstance
elasticloadbalancing:DescribeTargetHealth
ssm:SendCommand
wafv2:ListWebACLs, wafv2:GetSampledRequests
dms:Describe*, dms:StartReplicationTask, dms:ReloadTables
iam:PutRolePolicy
sagemaker:List*, sagemaker:Delete*
bedrock-agent:DeleteKnowledgeBase
opensearchserverless:ListCollections, opensearchserverless:DeleteCollection
bedrock:InvokeModel (for Strands LLM calls)
```

### App Runner / Local Role

```
bedrock-agentcore:InvokeAgentRuntime
bedrock-agent-runtime:Retrieve
bedrock:InvokeModel
dynamodb:PutItem, GetItem, UpdateItem, Scan
s3:PutObject
bedrock-agent:StartIngestionJob
```

---

## 6. AgentCore Deployment Architecture

```
Developer machine
    │
    ├── agentcore configure --entrypoint src/agentcore_entrypoint.py
    │       └── Generates .bedrock_agentcore.yaml
    │       └── Generates .bedrock_agentcore/Dockerfile
    │
    ├── agentcore deploy
    │       ├── Zips source → uploads to S3
    │       ├── CodeBuild: builds ARM64 container
    │       ├── Pushes to ECR
    │       ├── Creates AgentCore Runtime
    │       ├── Creates STM Memory resource
    │       └── Returns Agent ARN
    │
    └── agentcore invoke '{"prompt":"Hello"}'
            └── invoke_agent_runtime() → container → Strands Agent → tools
```

---

## 7. HITL Safety Architecture

```
System Prompt Rules (enforced in AgentCore container):

RULE 1:  Diagnose before acting (use analyze_* tools first)
RULE 2:  Ask for confirmation after diagnosis
RULE 3:  Never execute until user says "Yes" or "Proceed"
RULE 4:  ESCALATE if no matching tool exists
RULE 5:  Lambda throttling → analyze_lambda_concurrency first
RULE 6:  S3 security → check_s3_public_access first
RULE 7:  Scaling → check_asg_capacity first
RULE 8:  DB issues → check_rds_status first
RULE 9:  Cost savings → check_unused_ebs_volumes first
RULE 10: 502 errors → diagnose_alb_health first
RULE 11: DDoS → check_waf_top_ips first
RULE 12: Migration → check_migration_health, reload table not restart
RULE 13: Security breach → quarantine → snapshot → revoke (in order)
RULE 14: Deletion → dependency check → explicit confirmation
```

STM Memory ensures HITL context persists across turns within the same `runtimeSessionId`.

---

## 8. Technology Stack

| Layer | Technology | Reason |
|---|---|---|
| UI | Streamlit | Rapid dev, native streaming, dark terminal theme |
| Agent Runtime | AWS Bedrock AgentCore | Managed container runtime, STM memory |
| Agent Framework | Strands SDK | `@tool` decorator pattern, Bedrock-native |
| Routing LLM | Claude 3.5 Haiku | Fastest Bedrock model, binary classification |
| RAG | Bedrock Knowledge Base | Managed vector search, no ops |
| Ticket Storage | DynamoDB | Serverless, single-digit ms latency |
| Resolution Storage | S3 | Durable, native Bedrock data source |
| Vector Index | OpenSearch Serverless | Managed by Bedrock KB |
| Container Build | AWS CodeBuild | ARM64 cross-platform builds, no local Docker |
| UI Hosting | AWS App Runner | Serverless, HTTPS, auto-scaling |
| Data Validation | Pydantic 2.12 | Type-safe Query/Resolution models |
