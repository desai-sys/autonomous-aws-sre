# Showcase — AgentCore & Kiro Capabilities Used

This document maps every AWS Bedrock AgentCore feature and Kiro IDE capability actively used in this project, with concrete evidence from the codebase.

---

## AWS Bedrock AgentCore

### 1. AgentCore Runtime — Managed Container Deployment

The entire SRE agent runs as a managed container on AgentCore Runtime. No servers, no Kubernetes, no local Docker required.

```yaml
# .bedrock_agentcore.yaml
agent_arn: arn:aws:bedrock-agentcore:us-east-1:741448928336:runtime/src_agentcore_entrypoint-eWsFZM3S6Y
platform: linux/arm64
deployment_type: container
```

Deployed with a single CLI command:
```bash
agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
agentcore deploy
```

CodeBuild handles the ARM64 container build and ECR push automatically — zero local infrastructure needed.

---

### 2. BedrockAgentCoreApp — Entrypoint Pattern

The agent is exposed using the `BedrockAgentCoreApp` class from the `bedrock-agentcore` SDK:

```python
# src/agentcore_entrypoint.py
from bedrock_agentcore import BedrockAgentCoreApp
app = BedrockAgentCoreApp()

@app.entrypoint
def invoke(payload: dict) -> dict:
    agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
    response = agent(payload.get("prompt", ""))
    return {"response": str(response)}
```

This is the canonical AgentCore entrypoint pattern — a single decorated function that receives the payload and returns a structured response.

---

### 3. STM Memory (Short-Term Memory) — Native Session Continuity

AgentCore STM is provisioned and used for multi-turn HITL conversations. The session ID is the operator's `customer_id`, so context persists across turns without any local state management.

```yaml
# .bedrock_agentcore.yaml
memory:
  mode: STM_ONLY
  memory_id: src_agentcore_entrypoint_mem-LMyyJO82X5
  memory_arn: arn:aws:bedrock-agentcore:us-east-1:741448928336:memory/src_agentcore_entrypoint_mem-LMyyJO82X5
  event_expiry_days: 30
```

```python
# src/agents/action_agent.py
response = self.client.invoke_agent_runtime(
    agentRuntimeArn=self.agent_arn,
    runtimeSessionId=query.customer_id,  # STM key — same ID = same memory
    payload=json.dumps({"prompt": prompt}).encode('utf-8'),
)
```

This is what makes HITL work: the agent says "Should I open port 22?" and when the operator replies "Yes" in the next turn, AgentCore STM recalls the full context automatically.

---

### 4. invoke_agent_runtime — Streaming Response Handling

The `bedrock-agentcore` boto3 client is used to call the deployed runtime. The response is a `StreamingBody` that must be read and decoded:

```python
# src/agents/action_agent.py
self.client = boto3.client("bedrock-agentcore", region_name="us-east-1")

response = self.client.invoke_agent_runtime(
    agentRuntimeArn=self.agent_arn,
    runtimeSessionId=query.customer_id,
    payload=json.dumps({"prompt": prompt, "session_id": query.customer_id}).encode('utf-8'),
    contentType="application/json",
    accept="application/json"
)

stream = response.get("response")
raw = stream.read()
result = json.loads(raw.decode('utf-8'))
```

---

### 5. Strands SDK — @tool Decorator Pattern

All 25 SRE tools are defined using the Strands `@tool` decorator. The docstring becomes the tool description the LLM uses for selection:

```python
from strands import Agent, tool

@tool
def analyze_ec2_sg(instance_id: str) -> str:
    """Analyze EC2 instance security group to find open inbound ports.
    Use FIRST when SSH or a port is unreachable."""
    ec2 = boto3.client('ec2', region_name='us-east-1')
    # ... real boto3 call
```

The agent is instantiated with all 25 tools at invocation time:
```python
agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
```

---

### 6. 25 Real AWS SRE Tools

Every tool makes real boto3 API calls. Grouped by domain:

| Domain | Tools | AWS APIs Called |
|---|---|---|
| EC2 | `analyze_ec2_sg`, `fix_ec2_sg`, `quarantine_instance`, `snapshot_for_forensics` | `describe_instances`, `authorize_security_group_ingress`, `modify_instance_attribute`, `create_snapshot` |
| Lambda | `analyze_lambda_concurrency`, `fix_lambda_concurrency` | `get_function_concurrency`, `put_function_concurrency` |
| S3 | `check_s3_public_access`, `secure_s3_bucket` | `get_public_access_block`, `put_public_access_block` |
| Auto Scaling | `check_asg_capacity`, `scale_asg_capacity` | `describe_auto_scaling_groups`, `set_desired_capacity` |
| RDS | `check_rds_status`, `reboot_rds_instance` | `describe_db_instances`, `reboot_db_instance` |
| EBS | `check_unused_ebs_volumes`, `delete_ebs_volume` | `describe_volumes`, `delete_volume` |
| ALB + SSM | `diagnose_alb_health`, `execute_ssm_script` | `describe_target_health`, `send_command` |
| WAF | `check_waf_top_ips` | `list_web_acls`, `get_sampled_requests` |
| IAM | `revoke_iam_sessions` | `put_role_policy` |
| DMS | `check_migration_health`, `remediate_stalled_migration`, `reload_migration_table` | `describe_replication_tasks`, `start_replication_task`, `reload_tables` |
| SageMaker | `check_sagemaker_dependencies`, `delete_sagemaker_domain_safely` | `list_user_profiles`, `list_apps`, `delete_app`, `delete_domain` |
| Bedrock | `delete_bedrock_knowledge_base` | `bedrock-agent.delete_knowledge_base` |
| OpenSearch | `delete_oss_collection` | `opensearchserverless.delete_collection` |

---

### 7. HITL Safety via System Prompt Engineering

14 rules are enforced in the system prompt to guarantee the agent always diagnoses before acting and always asks for confirmation before executing:

```python
SYSTEM_PROMPT = (
    "RULE 1: If an alert requires a fix, you MUST first use your analyze tools to diagnose."
    "RULE 2: After diagnosing, you MUST ask the user for explicit confirmation before making changes."
    "RULE 3: DO NOT use execution tools until the user explicitly replies 'Yes' or 'Proceed'."
    "RULE 4: If you do not have a tool for the service mentioned, respond with: ESCALATE."
    # ... rules 5-14 for domain-specific workflows
)
```

The UI detects `[HITL]` in the response and renders a pulsing orange warning box.

---

### 8. AgentCore Observability

Observability is enabled in the deployment config — CloudWatch logs and X-Ray traces are automatically collected:

```yaml
# .bedrock_agentcore.yaml
observability:
  enabled: true
```

No manual instrumentation needed.

---

### 9. CodeBuild Integration — ARM64 Container Builds

The toolkit auto-provisions a CodeBuild project for ARM64 builds:

```yaml
codebuild:
  project_name: bedrock-agentcore-src_agentcore_entrypoint-builder
  execution_role: arn:aws:iam::741448928336:role/AmazonBedrockAgentCoreSDKCodeBuild-us-east-1-7bd3d46147
  source_bucket: bedrock-agentcore-codebuild-sources-741448928336-us-east-1
```

The Dockerfile under `.bedrock_agentcore/src_agentcore_entrypoint/Dockerfile` is auto-generated by `agentcore configure`.

---

### 10. Bedrock Knowledge Base — RAG

The RAG service queries a Bedrock Knowledge Base backed by OpenSearch Serverless:

```python
# src/services/rag_service.py
self.client = boto3.client('bedrock-agent-runtime', region_name='us-east-1')
self.knowledge_base_id = "GGOGUNFQSH"

response = self.client.retrieve(
    knowledgeBaseId=self.knowledge_base_id,
    retrievalQuery={'text': query.text}
)
# Only surface results with score >= 0.6
```

The learning loop feeds new resolutions back into the KB:
```python
# learning_loop.py
bedrock_agent.start_ingestion_job(
    knowledgeBaseId=KNOWLEDGE_BASE_ID,
    dataSourceId=DATA_SOURCE_ID
)
```

---

### 11. Claude 3.5 Haiku — Intent Classification via Converse API

The orchestrator uses Claude 3.5 Haiku for sub-500ms binary classification:

```python
# src/agents/orchestrator.py
self.bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")
self.model_id = "us.anthropic.claude-3-5-haiku-20241022-v1:0"

response = self.bedrock.converse(
    modelId=self.model_id,
    system=[{"text": ROUTING_SYSTEM_PROMPT}],
    messages=[{"role": "user", "content": [{"text": query.text}]}]
)
# Returns exactly "ALERT" or "KNOWLEDGE"
```

---

## Kiro IDE Capabilities

### 1. MCP Server Integration — Live Tool Calling

The MCP ticketing server (`src/mcp/mcp_ticketing_server.py`) is connected to Kiro via the MCP protocol. This means Kiro can call the ticketing tools directly from the IDE chat:

```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("ticketing-server")

@mcp.tool()
def create_ticket(customer_id: str, query_text: str, category: str, urgency: str) -> dict:
    """Creates a new support ticket in DynamoDB."""
    ...

@mcp.tool()
def search_historical_tickets(search_query: str) -> list:
    """Full-text BM25 search over historical tickets."""
    ...
```

Tools exposed: `create_ticket`, `update_ticket_status`, `get_ticket`, `search_historical_tickets`, `analyze_ec2_sg`, `fix_ec2_sg`, `analyze_lambda`, `update_lambda_config`

---

### 2. Steering Files — Persistent AI Context

Three steering files in `.kiro/steering/` inject project context into every Kiro interaction automatically:

| File | Purpose |
|---|---|
| `product.md` | Full product overview, all 7 modules, business value |
| `structure.md` | Exact file tree, conventions, where things live |
| `tech.md` | Full tech stack, AWS services, common commands |

This means Kiro always knows the architecture without being told — it never suggests SQLite when the project uses DynamoDB, never suggests local embeddings when the project uses Bedrock KB.

---

### 3. Agent Hooks — Automated Documentation Sync

A `fileEdited` hook watches all Python source files and config files. When any source file is saved, Kiro automatically reviews the change and updates `README.md` to stay in sync:

```json
{
  "name": "Sync Docs on Source Change",
  "when": {
    "type": "fileEdited",
    "patterns": ["**/*.py", "requirements.txt", ".bedrock_agentcore.yaml"]
  },
  "then": {
    "type": "askAgent",
    "prompt": "A source file was just edited. Review the changes and update README.md to reflect any relevant documentation changes..."
  }
}
```

---

### 4. Specs — Structured Feature Development

Kiro Specs provide a structured way to plan and implement features with requirements → design → tasks → implementation. Used for iterating on complex features like the learning loop and HITL flow with full traceability.

---

### 5. Autopilot Mode — Autonomous File Editing

Kiro operated in Autopilot mode throughout this project — autonomously reading source files, understanding the full app flow, and rewriting all 6 documentation files (`README.md`, `ARCHITECTURE.md`, `TOOLS_REFERENCE.md`, `IMPLEMENTATION_GUIDE.md`, `BUSINESS_CASE.md`, `PRESENTATION.md`) and all 3 steering files in a single session without manual intervention.

---

### 6. Context Gatherer Sub-Agent

Kiro's `context-gatherer` sub-agent was used to analyze the entire repository structure — reading 12+ source files simultaneously, mapping component interactions, and producing a complete architectural summary before any documentation was written. This is what enabled accurate docs on the first pass.

---

## Summary

| Capability | Used For |
|---|---|
| AgentCore Runtime | Hosts the 25-tool SRE agent as a managed ARM64 container |
| BedrockAgentCoreApp | Entrypoint pattern for the agent container |
| AgentCore STM Memory | Multi-turn HITL conversation continuity |
| invoke_agent_runtime | Calling the deployed agent from the Streamlit UI |
| Strands @tool | Defining all 25 SRE tools with LLM-readable docstrings |
| AgentCore Observability | CloudWatch + X-Ray auto-instrumentation |
| CodeBuild Integration | ARM64 container builds without local Docker |
| Bedrock Knowledge Base | RAG over historical SRE resolutions |
| Bedrock Converse API | Claude 3.5 Haiku intent classification |
| Kiro MCP Integration | Live ticketing tool calls from IDE chat |
| Kiro Steering Files | Persistent project context across all sessions |
| Kiro Agent Hooks | Auto-sync docs on every source file save |
| Kiro Autopilot | Autonomous multi-file documentation rewrite |
| Kiro Context Gatherer | Repository-wide analysis before making changes |
