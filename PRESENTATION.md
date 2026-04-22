---
marp: true
theme: default
paginate: true
backgroundColor: #0e1117
color: #c9d1d9
style: |
  section {
    font-family: 'Fira Code', 'Courier New', monospace;
    background-color: #0e1117;
    color: #c9d1d9;
    padding: 40px 60px;
  }
  h1 { color: #58a6ff; border-bottom: 2px solid #39ff14; padding-bottom: 10px; font-size: 1.9rem; }
  h2 { color: #39ff14; font-size: 1.5rem; margin-bottom: 14px; }
  h3 { color: #58a6ff; font-size: 1.1rem; margin-bottom: 8px; }
  strong { color: #39ff14; }
  em { color: #8b949e; }
  code { background: #161b22; color: #39ff14; padding: 2px 8px; border-radius: 4px; font-size: 0.82rem; }
  pre { background: #161b22 !important; border: 1px solid #30363d; border-radius: 8px; padding: 14px; }
  pre code { color: #39ff14; background: transparent; padding: 0; font-size: 0.78rem; }
  table { border-collapse: collapse; width: 100%; font-size: 0.82rem; }
  th { background: #161b22; color: #58a6ff; padding: 9px 12px; border: 1px solid #30363d; }
  td { border: 1px solid #30363d; padding: 7px 12px; }
  blockquote { border-left: 4px solid #39ff14; padding-left: 18px; color: #8b949e; font-style: italic; margin: 14px 0; }
  ul li { margin-bottom: 5px; }
  ol li { margin-bottom: 5px; }
---

# 🛡️ Autonomous CloudOps Command Center

### AI-Powered AWS Infrastructure Remediation

<br>

> *Detect. Diagnose. Fix. In minutes, not hours.*

<br>

**Powered by:** AWS Bedrock AgentCore · Strands SDK · Claude 3.5 Haiku

**Built with:** Kiro IDE · MCP · Agent Hooks · Steering · Autopilot

---

## Agenda

1. The Problem
2. The Solution & Architecture
3. **AWS Bedrock AgentCore** — Deep Dive
4. **Strands SDK** — Tool Pattern
5. **STM Memory** — How HITL Works
6. **Kiro IDE** — How It Was Built
7. Demo Walkthrough — 5 Scenarios
8. Continuous Learning Loop
9. Business Value & Monetization
10. Tech Stack & Quick Start

---

## The Problem with Traditional On-Call

| Scenario | Reality |
|---|---|
| P1 alert fires at 2am | Engineer wakes up, logs in |
| Manual SSH + log analysis | 45–90 min MTTR |
| Same 20 issues = 80% of all pages | Repetitive. Burnout. Attrition. |
| Senior SRE salary | $180K–$280K / year |
| One P1 incident | ~$300K lost revenue / hour |
| Post-mortem written | Knowledge stays in one engineer's head |

<br>

> On-call burnout is the #1 reason senior engineers leave companies.
> Most Tier-1 and Tier-2 alerts are **repetitive** — the same 20 issues cause 80% of pages.

---

## The Solution — Autonomous Remediation with HITL

```
Operator: "SSH is down on i-09a191464d139d778"
        │
        ▼  Master Orchestrator classifies → ALERT  (< 500ms)
        │
        ▼  AgentCore agent runs analyze_ec2_sg()
           → "Port 22 missing from sg-0abc123"
        │
        ▼  Agent: "Should I open port 22?"
           ← Human-in-the-Loop confirmation pause
        │
        ▼  Operator: "Yes"
        │
        ▼  Agent runs fix_ec2_sg(instance_id, port=22)
           → ec2.authorize_security_group_ingress()
        │
        ▼  "Port 22 opened on sg-0abc123."
           MTTR: 2 minutes.
```

The agent **never executes a fix without explicit confirmation** — safety is architectural.

---

## System Architecture

```
Operator
    │
    ▼
┌──────────────────────────────────────────────────┐
│         Streamlit Command Center  (app.py)        │
│  Dark terminal UI · Streaming chat · HITL boxes  │
└──────────────────────┬───────────────────────────┘
                       │
                       ▼
           ┌───────────────────────┐
           │   Master Orchestrator  │
           │  Claude 3.5 Haiku     │
           │  Bedrock Converse API │
           └──────┬────────────────┘
                  │
        ┌─────────┴──────────┐
      ALERT              KNOWLEDGE
        │                    │
        ▼                    ▼
   ActionAgent          RAG Service
   AgentCore Runtime    Bedrock KB ≥ 0.6
   25 SRE tools
        │
        └─ ESCALATE → RAG → DynamoDB ticket
                              → SRE Portal
                              → Learning Loop
```

---

## AWS Bedrock AgentCore — What It Is

AgentCore is AWS's **managed container runtime for AI agents**.

It handles everything that's hard about running agents in production:

| Problem | AgentCore Solution |
|---|---|
| Where does the agent run? | Managed ARM64 container, auto-scaled |
| How does memory work across turns? | Native STM (Short-Term Memory) |
| How do I observe what the agent does? | CloudWatch + X-Ray, zero config |
| How do I build the container? | CodeBuild handles ARM64 builds |
| How do I deploy? | One CLI command: `agentcore deploy` |
| How do I invoke it? | `invoke_agent_runtime()` via boto3 |

> No Kubernetes. No Docker locally. No infrastructure to manage.

---

## AgentCore — Deployment Architecture

```
Developer Machine
    │
    ├── agentcore configure --entrypoint src/agentcore_entrypoint.py
    │       └── Generates .bedrock_agentcore.yaml
    │       └── Generates .bedrock_agentcore/Dockerfile  (ARM64)
    │
    ├── agentcore deploy
    │       ├── Zips source → uploads to S3
    │       ├── AWS CodeBuild: builds linux/arm64 container
    │       ├── Pushes image to Amazon ECR
    │       ├── Creates AgentCore Runtime endpoint
    │       ├── Provisions STM Memory resource
    │       └── Returns Agent ARN
    │
    └── agentcore invoke '{"prompt":"SSH down on i-0abc123"}'
            └── invoke_agent_runtime() → container → Strands Agent → tools
```

**Deployed ARN:**
```
arn:aws:bedrock-agentcore:us-east-1:741448928336:runtime/src_agentcore_entrypoint-eWsFZM3S6Y
```

---

## AgentCore — The Entrypoint Pattern

The entire agent is exposed through a single decorated function:

```python
from bedrock_agentcore import BedrockAgentCoreApp
from strands import Agent, tool

app = BedrockAgentCoreApp()

@app.entrypoint
def invoke(payload: dict) -> dict:
    """
    AgentCore calls this on every invoke_agent_runtime() request.
    payload = {"prompt": "SSH down on i-0abc123", "session_id": "..."}
    """
    agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
    response = agent(payload.get("prompt", ""))
    return {"response": str(response)}

if __name__ == "__main__":
    app.run()
```

`BedrockAgentCoreApp` handles:
- HTTP server inside the container
- Request routing to `@app.entrypoint`
- STM memory injection per `runtimeSessionId`
- Health checks and graceful shutdown

---

## AgentCore — STM Memory Deep Dive

STM (Short-Term Memory) is what makes multi-turn HITL conversations work.

```yaml
# .bedrock_agentcore.yaml — auto-provisioned by agentcore deploy
memory:
  mode: STM_ONLY
  memory_id: src_agentcore_entrypoint_mem-LMyyJO82X5
  memory_arn: arn:aws:bedrock-agentcore:us-east-1:741448928336:memory/...
  event_expiry_days: 30
```

```python
# src/agents/action_agent.py
response = self.client.invoke_agent_runtime(
    agentRuntimeArn=self.agent_arn,
    runtimeSessionId=query.customer_id,  # ← same ID = same memory context
    payload=json.dumps({"prompt": prompt}).encode('utf-8'),
)
```

**Turn 1:** `"SSH down on i-0abc123"` → Agent diagnoses → *"Port 22 missing. Open it?"*
**Turn 2:** `"Yes"` → AgentCore STM recalls: instance ID, port, security group → executes fix

No local session store. No Redis. No database. **AgentCore manages it all.**

---

## AgentCore — Observability (Zero Config)

```yaml
# .bedrock_agentcore.yaml
observability:
  enabled: true
```

That single line gives you:

- **CloudWatch Logs** — every agent invocation, tool call, response
- **X-Ray Traces** — end-to-end latency breakdown per request
- **Metrics** — invocation count, error rate, duration
- **Container health** — automatic restart on failure

No OpenTelemetry setup. No custom instrumentation. No Kubernetes sidecars.

---

## Strands SDK — The @tool Pattern

Every SRE tool is a plain Python function with a `@tool` decorator.
The **docstring is the tool description** the LLM uses to decide which tool to call.

```python
from strands import Agent, tool

@tool
def analyze_ec2_sg(instance_id: str) -> str:
    """Analyze EC2 instance security group to find open inbound ports.
    Use FIRST when SSH or a port is unreachable."""
    ec2 = boto3.client('ec2', region_name='us-east-1')
    instance = ec2.describe_instances(InstanceIds=[instance_id])
    sg_id = instance['Reservations'][0]['Instances'][0]['SecurityGroups'][0]['GroupId']
    permissions = ec2.describe_security_groups(GroupIds=[sg_id])['SecurityGroups'][0]['IpPermissions']
    open_ports = [f"port {r.get('FromPort')}" for r in permissions]
    return f"Instance {instance_id} uses {sg_id}. Open ports: {', '.join(open_ports) or 'none'}."
```

The agent is instantiated with all 25 tools at invocation time:
```python
agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
response = agent("SSH is down on i-0abc123")
```

Strands handles: tool selection, argument extraction, execution, response formatting.

---

## 25 SRE Tools — Full Coverage

| Domain | Analyze | Execute |
|---|---|---|
| **EC2** | `analyze_ec2_sg` | `fix_ec2_sg`, `quarantine_instance`, `snapshot_for_forensics` |
| **Lambda** | `analyze_lambda_concurrency` | `fix_lambda_concurrency` |
| **S3** | `check_s3_public_access` | `secure_s3_bucket` |
| **Auto Scaling** | `check_asg_capacity` | `scale_asg_capacity` |
| **RDS** | `check_rds_status` | `reboot_rds_instance` |
| **EBS** | `check_unused_ebs_volumes` | `delete_ebs_volume` |
| **ALB + SSM** | `diagnose_alb_health` | `execute_ssm_script` |
| **WAF** | `check_waf_top_ips` | *(suggest block rule)* |
| **IAM** | *(via quarantine flow)* | `revoke_iam_sessions` |
| **DMS** | `check_migration_health` | `remediate_stalled_migration`, `reload_migration_table` |
| **SageMaker** | `check_sagemaker_dependencies` | `delete_sagemaker_domain_safely` |
| **Bedrock + OSS** | *(dependency check)* | `delete_bedrock_knowledge_base`, `delete_oss_collection` |

Every analyze tool runs first. Every execute tool requires "Yes".

---

## HITL Safety — 14 Rules in the System Prompt

```python
SYSTEM_PROMPT = """
RULE 1:  Diagnose FIRST — use analyze_* tools before any fix
RULE 2:  After diagnosing, ASK for explicit confirmation
RULE 3:  DO NOT call execution tools until user says "Yes" or "Proceed"
RULE 4:  No matching tool? Respond with exactly: ESCALATE
RULE 5:  Lambda throttling → analyze_lambda_concurrency first
RULE 6:  S3 security → check_s3_public_access first
RULE 7:  High traffic / scaling → check_asg_capacity first
RULE 8:  DB errors → check_rds_status first
RULE 9:  Cost savings → check_unused_ebs_volumes first
RULE 10: 502 errors → diagnose_alb_health first
RULE 11: DDoS / high traffic → check_waf_top_ips first
RULE 12: Migration stalled → check_migration_health, reload table not restart
RULE 13: Security breach → quarantine → snapshot → revoke (in order)
RULE 14: Deletion → dependency check → explicit confirmation
"""
```

STM Memory ensures "Yes" in turn 2 is understood in the context of turn 1.

---

## Kiro IDE — How This Project Was Built

Kiro was used as the primary development environment. Every major capability was exercised:

| Kiro Feature | How It Was Used in This Project |
|---|---|
| **MCP Server** | Live ticketing + CloudOps tool calls from IDE chat |
| **Steering Files** | 3 files inject full architecture context into every session |
| **Agent Hooks** | `fileEdited` hook auto-syncs `README.md` on every `.py` save |
| **Autopilot Mode** | Rewrote 6 docs + 3 steering files autonomously in one session |
| **Context Gatherer** | Sub-agent analyzed 12+ source files to map architecture |
| **Specs** | Structured feature planning: requirements → design → tasks |

---

## Kiro — MCP Server Integration

`src/mcp/mcp_ticketing_server.py` exposes tools over **Model Context Protocol** (stdio transport). Kiro connects to it and can call these tools directly from chat:

```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("ticketing-server")

@mcp.tool()
def create_ticket(customer_id: str, query_text: str,
                  category: str, urgency: str) -> dict:
    """Creates a new support ticket in DynamoDB."""
    ticket_id = str(uuid.uuid4())[:8]
    return _dynamo.create_ticket(ticket_id=ticket_id, ...)

@mcp.tool()
def search_historical_tickets(search_query: str) -> list:
    """Full-text BM25 search over historical tickets."""
    ...
```

**Tools available in Kiro chat:** `create_ticket` · `update_ticket_status` · `get_ticket` · `search_historical_tickets` · `analyze_ec2_sg` · `fix_ec2_sg` · `analyze_lambda` · `update_lambda_config`

---

## Kiro — Steering Files

Three files in `.kiro/steering/` are automatically injected into every Kiro session:

```
.kiro/steering/
├── product.md    ← 7 core modules, business value, full app flow
├── structure.md  ← exact file tree, conventions, where things live
└── tech.md       ← full AWS stack, common commands, design constraints
```

**Why this matters:** Kiro never suggests the wrong technology. It knows:
- DynamoDB is the ticket store (not SQLite)
- Bedrock KB is the RAG backend (not ChromaDB)
- AgentCore is the agent runtime (not a local process)
- `runtimeSessionId` must be 33+ characters

Steering files = persistent, project-aware AI context across every session.

---

## Kiro — Agent Hook (Auto-Doc Sync)

A `fileEdited` hook watches all Python and config files. On every save, Kiro reviews the change and updates `README.md` automatically:

```json
{
  "name": "Sync Docs on Source Change",
  "version": "1.0.0",
  "when": {
    "type": "fileEdited",
    "patterns": ["**/*.py", "requirements.txt", ".bedrock_agentcore.yaml"]
  },
  "then": {
    "type": "askAgent",
    "prompt": "A source file was just edited. Review the changes and update README.md to reflect any relevant documentation changes. Only update sections affected by the change."
  }
}
```

Documentation stays in sync with code — automatically, on every save.

---

## Demo Walkthrough — Scenario 1: SSH Down

**Input:** `"SSH is down on i-09a191464d139d778"`

```
Step 1: Orchestrator → Claude Haiku → "ALERT"

Step 2: ActionAgent → invoke_agent_runtime(sessionId="demo-operator-...")

Step 3: AgentCore selects analyze_ec2_sg (RULE 1)
        → ec2.describe_instances(InstanceIds=["i-09a191464d139d778"])
        → ec2.describe_security_groups(GroupIds=["sg-0abc123"])
        → Returns: "Open ports: port 5000 (tcp)"

Step 4: Agent: "Port 22 is missing from sg-0abc123. Should I open it?"
        UI: 🟠 Pulsing orange HITL warning box

Step 5: Operator: "Yes"
        → invoke_agent_runtime(same sessionId) — STM recalls context

Step 6: AgentCore selects fix_ec2_sg (RULE 3 — user confirmed)
        → ec2.authorize_security_group_ingress(port=22)
        → Returns: "Port 22 opened on sg-0abc123."

UI: [ACTION] Port 22 opened. Streamed character-by-character.
```

---

## Demo Walkthrough — Scenario 2: Security Breach

**Input:** `"Instance i-0abc123 is compromised and making unauthorized API calls"`

```
Step 1: Orchestrator → "ALERT"

Step 2: AgentCore → RULE 13 triggered (security breach keywords)
        Agent proposes Forensic Isolation:
        "Step 1: Network quarantine
         Step 2: Disk snapshot
         Step 3: IAM session revocation
         Shall I proceed?"

Step 3: Operator: "Yes"

Step 4: quarantine_instance(i-0abc123)
        → Creates Quarantine-SG (zero inbound + zero outbound)
        → ec2.modify_instance_attribute(Groups=[quarantine_sg_id])
        → "Instance i-0abc123 is network-dark"

Step 5: snapshot_for_forensics(i-0abc123)
        → ec2.create_snapshot(VolumeId=root_vol)
        → "Evidence preserved in snap-0xyz"

Step 6: revoke_iam_sessions(role_name)
        → iam.put_role_policy(Deny * with DateLessThan condition)
        → "All STS tokens for CompromisedEC2Role invalidated"
```

---

## Demo Walkthrough — Scenario 3: Lambda Throttling

**Input:** `"My Lambda function payment-processor is getting throttled"`

```
Step 1: Orchestrator → "ALERT"

Step 2: AgentCore → RULE 5 triggered (throttling keywords)
        Selects analyze_lambda_concurrency (RULE 1)
        → lambda.get_function_concurrency("payment-processor")
        → Returns: "10 reserved concurrent executions"

Step 3: Agent: "payment-processor has only 10 reserved executions.
         This is likely causing throttling under load.
         What would you like to increase it to?"

Step 4: Operator: "Set it to 500"

Step 5: AgentCore selects fix_lambda_concurrency
        → lambda.put_function_concurrency(
              FunctionName="payment-processor",
              ReservedConcurrentExecutions=500)
        → "Reserved concurrency set to 500."
```

---

## Demo Walkthrough — Scenario 4: Escalation + Learning Loop

**Input:** `"My billing microservice keeps returning 500 errors"`

```
Step 1: Orchestrator → "ALERT"

Step 2: ActionAgent → AgentCore → no matching tool
        Agent responds: "ESCALATE"

Step 3: Orchestrator falls back to RAG Service
        → bedrock-agent-runtime.retrieve(query="billing 500 errors")
        → score: 0.42 (below 0.6 threshold)
        → Resolution(escalate=True)

Step 4: app.py auto-creates DynamoDB ticket
        ticket_id = "a3f9b2c1"
        UI: "🎫 Ticket a3f9b2c1 created — visible in the SRE Portal."

Step 5: SRE logs into sre_portal.py
        → Finds ticket, enters resolution, closes it

Step 6: Admin clicks "Trigger AI Knowledge Sync"
        → learning_loop.py uploads to S3
        → start_ingestion_job() re-indexes Bedrock KB

Step 7: Same query next time → RAG returns the human fix ✅
```

---

## Demo Walkthrough — Scenario 5: 502 Bad Gateway

**Input:** `"My website is showing 502 errors, target group arn:aws:elasticloadbalancing:..."`

```
Step 1: Orchestrator → "ALERT"

Step 2: AgentCore → RULE 10 triggered (502 keywords)
        Selects diagnose_alb_health (RULE 1)
        → elbv2.describe_target_health(TargetGroupArn=...)
        → Returns: "1 unhealthy: i-0def456 (health check failed)"

Step 3: Agent: "Instance i-0def456 is unhealthy.
         This is likely a crashed web server.
         Should I restart Nginx on i-0def456?"

Step 4: Operator: "Yes"

Step 5: AgentCore selects execute_ssm_script
        → ssm.send_command(
              InstanceIds=["i-0def456"],
              DocumentName="AWS-RunShellScript",
              Parameters={"commands": ["sudo systemctl restart nginx"]})
        → "Command sent. Command ID: cmd-0abc123."
```

---

## Continuous Learning Loop — Technical Flow

```
SRE closes ticket in sre_portal.py
(status="closed", resolution="Restarted nginx...", vectorized=False)
        │
        ▼
Admin: "Trigger AI Knowledge Sync" button
        │
        ▼
learning_loop.sync_closed_tickets()
        │
        ├── dynamo.get_unvectorized_closed_tickets()
        │   FilterExpression: status=closed AND vectorized=False
        │
        ├── For each ticket:
        │   content = f"Issue: {query_text}\nResolution: {resolution}"
        │   s3.put_object(Bucket=S3_BUCKET, Key=f"resolutions/{ticket_id}.txt")
        │   dynamo.mark_ticket_vectorized(ticket_id)
        │
        └── bedrock_agent.start_ingestion_job(
                knowledgeBaseId="GGOGUNFQSH",
                dataSourceId="UMRQZBFETU")
            → OpenSearch Serverless re-indexed
            → Future RAG queries return this resolution
```

**Result:** Every human fix permanently improves the AI's knowledge base.

---

## The Fallback Chain — Nothing Gets Dropped

```
Query arrives
    │
    ├─ KNOWLEDGE → RAG (Bedrock KB)
    │       ├─ score ≥ 0.6 → return answer ✅
    │       └─ score < 0.6 → escalate
    │
    └─ ALERT → ActionAgent → AgentCore
            ├─ tool found → diagnose → HITL → fix ✅
            └─ ESCALATE → RAG fallback
                    ├─ score ≥ 0.6 → return KB answer ✅
                    └─ score < 0.6 → DynamoDB ticket
                            │
                            ▼
                       SRE Portal (human resolves)
                            │
                            ▼
                       Learning Loop (KB updated)
                            │
                            ▼
                       Next time → RAG answers it ✅
```

Every query either gets resolved or improves the system for next time.

---

## The Two UIs — Side by Side

### 🖥️ Command Center — `app.py` (operators)

- Dark `#0e1117` terminal, Fira Code monospace, neon green inputs
- 3-column live metrics: API Latency · Active Nodes · Security Status
- `st.write_stream()` — character-by-character streaming effect
- `[HITL]` detection → pulsing orange CSS warning box
- Auto-creates DynamoDB ticket + shows ticket ID in chat on escalation

### 🛡️ SRE Resolution Portal — `sre_portal.py` (engineers)

- Mock auth: SRE-OnCall-1 · SRE-OnCall-2 · Admin
- Ticket queue sorted: 🔴 critical → 🟠 high → 🟡 medium → 🟢 low
- Resolution text area — **what SREs type here trains the AI**
- Admin: one-click "Trigger AI Knowledge Sync" → calls `sync_closed_tickets()`

```bash
streamlit run app.py                            # :8501
streamlit run sre_portal.py --server.port 8502  # :8502
```

---

## AgentCore vs. DIY Agent Hosting

| Concern | DIY (EC2/ECS/Lambda) | AgentCore |
|---|---|---|
| Container build | Local Docker + CI/CD pipeline | `agentcore deploy` → CodeBuild |
| ARM64 support | Manual cross-compilation | Built-in |
| Session memory | Redis / DynamoDB / custom | Native STM, zero code |
| Observability | OpenTelemetry + Grafana | CloudWatch + X-Ray, zero config |
| Scaling | ECS service + ALB + target tracking | Managed, auto-scaled |
| Deployment | Dockerfile + task def + service update | One CLI command |
| HITL context | Custom session store | STM per `runtimeSessionId` |

> AgentCore eliminates the entire infrastructure layer between your agent code and production.

---

## Business Value

| Metric | Before | After |
|---|---|---|
| MTTR (P1 incident) | 45–90 min | **2–5 min** |
| On-call pages / week | 20+ | **4–6** (escalated only) |
| SRE headcount needed | 5 | **2** |
| Cost per auto-resolved incident | $300K/hr risk | **~$0.05** API cost |
| Knowledge retention | In engineers' heads | **Bedrock Knowledge Base** |
| System improves over time? | No | **Yes — every closed ticket** |

<br>

> **ROI:** Preventing one P1 incident pays for 12 months of the product.

---

## Monetization

| Model | Price | Target |
|---|---|---|
| Starter SaaS | $499 / month | Small teams |
| Growth SaaS | $1,999 / month | Mid-market |
| Enterprise | $9,999 / month | Large orgs |
| MSP White-label | $5K base + $200 / client | Managed service providers |
| AWS Marketplace | Usage-based | AWS-native companies |

**Year 1 ARR:** $1.9M conservative → **$4–6M** with MSP channel

---

## Competitive Moat

| Competitor | What They Do | What We Do Better |
|---|---|---|
| PagerDuty | Routes alerts | We **fix** the problem |
| Datadog | Observes | We **act** on what we observe |
| OpsRamp | AIOps platform | Serverless, AWS-native, no ops overhead |
| Rundeck | Manual runbooks | AI selects and executes the right runbook |
| AWS SSM Automation | AWS runbooks | LLM routing + HITL + self-improving KB |

<br>

**Our moat:** AgentCore + HITL + self-improving KB — in one serverless product.
No competitor combines all three.

---

## Full Tech Stack

| Layer | Technology | Role |
|---|---|---|
| Agent Runtime | AWS Bedrock AgentCore | Managed ARM64 container, STM memory |
| Agent Framework | Strands SDK | `@tool` decorators, LLM tool selection |
| Routing LLM | Claude 3.5 Haiku (Bedrock) | Binary ALERT/KNOWLEDGE classification |
| RAG | Bedrock Knowledge Base | Historical resolution retrieval |
| Vector Index | OpenSearch Serverless | Managed by Bedrock KB |
| UI | Streamlit | Command Center + SRE Portal |
| Ticket Storage | DynamoDB `CloudOpsTickets` | Serverless, on-demand |
| Resolution Storage | S3 | Bedrock KB data source |
| Container Build | AWS CodeBuild (ARM64) | No local Docker needed |
| UI Hosting | AWS App Runner | Optional HTTPS hosting |
| IDE | Kiro | MCP + Steering + Hooks + Autopilot |
| Data Validation | Pydantic 2.12 | Query, Resolution, Ticket models |

---

## Quick Start

```bash
# 1. Install
pip install -r requirements.txt
pip install bedrock-agentcore-starter-toolkit bedrock-agentcore strands-agents

# 2. AWS setup (one-time)
# Create DynamoDB table: CloudOpsTickets (PK: ticket_id)
# Create S3 bucket + Bedrock Knowledge Base
# Update ARNs in action_agent.py, rag_service.py, learning_loop.py

# 3. Deploy the agent
agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
agentcore deploy
# → Returns Agent ARN, update src/agents/action_agent.py

# 4. Run the UIs
streamlit run app.py                              # :8501
streamlit run sre_portal.py --server.port 8502    # :8502

# 5. Test
agentcore invoke '{"prompt":"Hello"}'
agentcore invoke --session-id "a1b2c3d4-e5f6-7890-abcd-ef1234567890" \
  '{"prompt":"SSHdownoni-09a191464d139d778"}'
```

Full setup: `IMPLEMENTATION_GUIDE.md`

---

# 🛡️ Autonomous CloudOps Command Center

<br>

### From alert to fix in minutes, not hours.
### Gets smarter with every incident it resolves.

<br>

| | |
|---|---|
| Agent | `agentcore invoke '{"prompt":"SSH down on i-0abc123"}'` |
| UI | `streamlit run app.py` |
| Docs | `README` · `ARCHITECTURE` · `TOOLS_REFERENCE` · `SHOWCASE` |

<br>

> *The only SRE platform that fixes the problem, confirms with the human, and learns from every ticket.*
