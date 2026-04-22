# TECHNICAL MANUAL
## Autonomous CloudOps Command Center — Deep-Trace Architecture Reference

> Audience: Cloud Architects and Senior Engineers
> Scope: Business logic, orchestration mechanics, data transformation, AWS interactions, and failure handling.
> Exclusions: MCP transport layer, Streamlit rendering boilerplate, standard library internals.

---

## Table of Contents

1. [System Topology](#1-system-topology)
2. [Request Lifecycle — Full Deep Trace](#2-request-lifecycle--full-deep-trace)
3. [Internal Working Mechanics — Component by Component](#3-internal-working-mechanics--component-by-component)
4. [Data Transformation Flow](#4-data-transformation-flow)
5. [AWS Service Interaction Catalog](#5-aws-service-interaction-catalog)
6. [Error Handling & Self-Healing Logic](#6-error-handling--self-healing-logic)
7. [The Continuous Learning Loop](#7-the-continuous-learning-loop)
8. [State Management Model](#8-state-management-model)

---

## 1. System Topology

```
┌─────────────────────────────────────────────────────────────────┐
│                     OPERATOR PLANE                              │
│  app.py (Streamlit :8501)                                       │
│  └─ MasterOrchestrator                                          │
│       ├─ Bedrock Converse API (Claude 3.5 Haiku) — classifier   │
│       ├─ ActionAgent ──► AgentCore Runtime (ARM64 container)    │
│       │                       └─ 25 SRE tools (boto3)           │
│       └─ RAGService ──► Bedrock Knowledge Base (OpenSearch)     │
└─────────────────────────────────────────────────────────────────┘
                              │ escalate=True
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       SRE PLANE                                 │
│  sre_portal.py (Streamlit :8502)                                │
│  └─ DynamoDBService ──► CloudOpsTickets table                   │
│       └─ Admin: sync_closed_tickets()                           │
│               ├─ S3 put_object (resolution docs)                │
│               └─ bedrock-agent start_ingestion_job              │
└─────────────────────────────────────────────────────────────────┘
```

**Source of truth hierarchy:**
- Live infrastructure state → AWS service APIs (EC2, RDS, Lambda, etc.)
- Ticket state → DynamoDB `CloudOpsTickets`
- Historical resolution knowledge → Bedrock Knowledge Base (backed by OpenSearch Serverless)

---

## 2. Request Lifecycle — Full Deep Trace

This section traces a single ALERT-type request end-to-end:
**Input:** `"i-0abc123 SSH is down"`

### 2.1 Entry Point — `app.py`

```python
user_input = st.chat_input(...)
query = Query(text=user_input, customer_id="demo-operator-00000000000000000000")
result = orchestrator.route_query(query, history=formatted_history or None)
```

**Step 1 — Input capture:**
Streamlit's `st.chat_input` blocks until submission. On submit, the raw string is wrapped in a `Query` Pydantic model. Validation enforces `1 ≤ len(text) ≤ 2000`. The `customer_id` is hardcoded in the demo; in production this would be a per-operator identity token of 33+ characters (AgentCore session key constraint).

**Step 2 — Conversation history assembly:**
The last 4 prior messages are extracted from `st.session_state.messages` and formatted as:
```
User: <text>
Assistant: <text>
```
This formatted list is passed as `history` to the orchestrator, enabling multi-turn HITL context.

**Step 3 — Escalation side-effect:**
After `route_query` returns, if `result.escalate == True`, `app.py` independently calls `DynamoDBService.create_ticket()` with `status="escalated"`. This is a fire-and-forget write — it does not block the response stream.

---

### 2.2 Intent Classification — `MasterOrchestrator.route_query()`

```python
response = self.bedrock.converse(
    modelId="us.anthropic.claude-3-5-haiku-20241022-v1:0",
    system=[{"text": ROUTING_SYSTEM_PROMPT}],
    messages=[{"role": "user", "content": [{"text": query.text}]}]
)
```

**Classification logic:**
The system prompt constrains the model to emit exactly one token: `ALERT` or `KNOWLEDGE`. The orchestrator extracts the first `text` block from `response["output"]["message"]["content"]`, strips whitespace, and uppercases it. A substring check (`"ALERT" in classification`) is used rather than equality — this tolerates minor model verbosity.

**Routing decision table:**

| Classification | Primary Handler | Fallback |
|---|---|---|
| `ALERT` | `ActionAgent.resolve()` | `RAGService.resolve()` → escalate |
| `KNOWLEDGE` | `RAGService.resolve()` | escalate (confidence < 0.6) |

The fallback from ActionAgent to RAG only fires when `action_result.resolution_type == "escalated"`. If RAG returns `resolution_type == "rag"`, that result is returned directly, bypassing the action result entirely.

---

### 2.3 Action Path — `ActionAgent.resolve()`

```python
response = self.client.invoke_agent_runtime(
    agentRuntimeArn=self.agent_arn,
    runtimeSessionId=query.customer_id,
    payload=json.dumps({"prompt": prompt, "session_id": query.customer_id}).encode('utf-8'),
    contentType="application/json",
    accept="application/json"
)
```

**Prompt construction:**
If `history` is provided, the prompt is prefixed with the formatted conversation turns:
```
Previous Conversation:
User: <turn_1>
Assistant: <turn_2>

Current Request: i-0abc123 SSH is down
```
This gives the AgentCore agent full HITL context without relying on server-side session reconstruction.

**Response parsing:**
The response body is a `StreamingBody` under `response["response"]`. It is `.read()` in full, decoded from UTF-8, and parsed as JSON. The agent's reply is extracted from `result["response"]`.

**ESCALATE detection:**
A substring check `"ESCALATE" in response_text.upper()` converts an agent-signaled no-tool condition into a `Resolution(resolution_type="escalated", escalate=True)`.

**HITL detection:**
`"[HITL]" in response_text` sets `is_hitl=True` in `app.py`, which triggers the pulsing warning UI. The agent response is returned as-is — the HITL gate is enforced by the agent's system prompt rules, not by application code.

---

### 2.4 AgentCore Execution — `src/agentcore_entrypoint.py`

```python
@app.entrypoint
def invoke(payload: dict) -> dict:
    agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)
    response = agent(prompt)
    return {"response": str(response), "session_id": session_id}
```

**Agent instantiation:**
A new `strands.Agent` is constructed per invocation with the full `SYSTEM_PROMPT` and `ALL_TOOLS` list. The Strands SDK handles the internal tool-calling loop (LLM → tool call → result → LLM) until the agent produces a final text response.

**Tool selection logic (governed by system prompt rules):**
The 14-rule system prompt encodes a decision tree:

| Alert Pattern | Analyze Tool (first) | Execute Tool (after HITL) |
|---|---|---|
| SSH/port unreachable | `analyze_ec2_sg` | `fix_ec2_sg` |
| Lambda throttling | `analyze_lambda_concurrency` | `fix_lambda_concurrency` |
| S3 public access | `check_s3_public_access` | `secure_s3_bucket` |
| High traffic / scaling | `check_asg_capacity` | `scale_asg_capacity` |
| DB connection error | `check_rds_status` | `reboot_rds_instance` |
| Cost / unused storage | `check_unused_ebs_volumes` | `delete_ebs_volume` |
| 502 / site down | `diagnose_alb_health` | `execute_ssm_script` |
| DDoS / high traffic | `check_waf_top_ips` | (WAF rule suggestion) |
| Migration stalled | `check_migration_health` | `reload_migration_table` |
| Security breach | `quarantine_instance` → `snapshot_for_forensics` → `revoke_iam_sessions` | (3-step sequence) |
| SageMaker deletion | `check_sagemaker_dependencies` | `delete_sagemaker_domain_safely` |
| No matching tool | — | emit `ESCALATE` |

**HITL enforcement:**
Rules 2–3 in the system prompt explicitly prohibit calling any `fix_*` or `scale_*` or `delete_*` tool until the user replies with `"Yes"` or `"Proceed"`. This is a prompt-level constraint, not a code-level gate. The multi-turn session memory (AgentCore STM, keyed by `runtimeSessionId`) preserves the diagnosis result across the confirmation turn.

---

### 2.5 RAG Path — `RAGService.resolve()`

```python
response = self.client.retrieve(
    knowledgeBaseId="GGOGUNFQSH",
    retrievalQuery={'text': query.text}
)
```

**Retrieval and scoring:**
Bedrock KB performs semantic search over the OpenSearch Serverless vector index. Results are returned with a `score` field (cosine similarity, 0–1). The service takes only `results[0]` (top result).

**Confidence gate:**
```python
if score < 0.6:
    return Resolution(..., resolution_type="escalated", escalate=True)
```
A score below 0.6 is treated as semantically insufficient — the system does not surface low-confidence historical resolutions to operators.

---

### 2.6 Final Response — Back in `app.py`

```python
tag = result.resolution_type.upper()  # "ACTION", "RAG", or "ESCALATED"
response_text = f"[{tag}]\n\n{result.text}"
```

The resolution type is prepended as a bracketed tag so operators can immediately identify whether the response came from autonomous tool execution, historical knowledge, or human escalation. The response is streamed character-by-character at 8ms/char via `st.write_stream`.

---

## 3. Internal Working Mechanics — Component by Component

### 3.1 `MasterOrchestrator`

**State:** Stateless per request. `RAGService` and `ActionAgent` are instantiated once at app startup via `@st.cache_resource` and reused across all requests.

**Decision logic:**
```
route_query(query, history)
  │
  ├─ bedrock.converse() → "ALERT" or "KNOWLEDGE"
  │
  ├─ ALERT branch:
  │    action_result = action_agent.resolve(query, history)
  │    if action_result.resolution_type == "escalated":
  │        rag_result = rag_service.resolve(query)
  │        if rag_result.resolution_type == "rag":
  │            return rag_result          ← RAG wins over escalation
  │    return action_result               ← tool success OR true escalation
  │
  └─ KNOWLEDGE branch:
       return rag_service.resolve(query)  ← direct RAG, no action agent
```

The fallback chain is asymmetric: ALERT queries attempt action first, then RAG. KNOWLEDGE queries never touch the action agent.

### 3.2 `ActionAgent`

**State:** Session state is fully delegated to AgentCore STM. The `ActionAgent` class itself holds only the `agent_arn` and boto3 client — both immutable after `__init__`.

**Session continuity:** `runtimeSessionId=query.customer_id` ensures that a follow-up "Yes, proceed" message from the same operator resumes the same AgentCore session, giving the agent access to its prior diagnosis without re-running analyze tools.

**Communication Protocol — Orchestrator ↔ Action Agent:**

The Orchestrator and Action Agent communicate through a synchronous request-response pattern over AWS Bedrock AgentCore Runtime API:

```
MasterOrchestrator
  │
  ├─ Constructs Query object (text, customer_id, timestamp)
  │
  ├─ Classifies intent via Bedrock Converse API → "ALERT" or "KNOWLEDGE"
  │
  └─ If ALERT:
      │
      ▼ ActionAgent.resolve(query, history)
          │
          ├─ Prepends conversation history to prompt (if present)
          │
          ├─ Calls bedrock-agentcore.invoke_agent_runtime()
          │     ├─ agentRuntimeArn: deployed AgentCore agent endpoint
          │     ├─ runtimeSessionId: query.customer_id (33+ chars)
          │     ├─ payload: {"prompt": str, "session_id": str} (JSON)
          │     └─ contentType: "application/json"
          │
          ├─ AgentCore Runtime executes:
          │     ├─ Loads agent from container (src/agentcore_entrypoint.py)
          │     ├─ Restores session memory via STM (keyed by runtimeSessionId)
          │     ├─ Strands Agent runs ReAct loop with 25 SRE tools
          │     └─ Returns {"response": str, "session_id": str}
          │
          ├─ ActionAgent parses response:
          │     ├─ Detects "ESCALATE" → returns escalated Resolution
          │     ├─ Detects "[HITL]" → marks for UI warning
          │     └─ Otherwise → returns action Resolution (confidence=1.0)
          │
          └─ Returns Resolution object to Orchestrator
              │
              ▼ Orchestrator evaluates:
                  ├─ If resolution_type == "escalated" → try RAG fallback
                  └─ Otherwise → return Resolution to app.py
```

**Key Communication Characteristics:**

1. **Synchronous blocking:** The Orchestrator waits for the full AgentCore response before proceeding. No async/streaming at the orchestrator level.

2. **Session continuity via runtimeSessionId:** Multi-turn HITL conversations work because both the Orchestrator and AgentCore use the same `customer_id` as the session key. AgentCore STM preserves tool results and conversation context across invocations.

3. **History injection:** The Orchestrator prepends the last 4 conversation turns to the prompt as a fallback, ensuring the agent has full context even if STM fails or is cleared.

4. **Escalation signaling:** The agent signals "no appropriate tool" by including the word `ESCALATE` in its response. The ActionAgent detects this via substring match and converts it to a structured `Resolution(escalate=True)`.

5. **HITL signaling:** The agent signals "need confirmation" by including `[HITL]` in its response. The ActionAgent detects this and passes it through to `app.py`, which renders a pulsing warning UI.

6. **Fallback chain:** If ActionAgent returns `escalated`, the Orchestrator immediately calls `RAGService.resolve()` as a second attempt. If RAG finds a high-confidence historical resolution, it overrides the escalation. Otherwise, the escalation propagates to `app.py` for DynamoDB ticket creation.

### 3.3 AgentCore Entrypoint (container-side)

**State:** Stateless per `invoke()` call at the Python level. The `Agent` object is re-instantiated on every invocation. Session memory persistence is handled by the AgentCore runtime infrastructure, not by application code.

**Tool execution model:** The Strands SDK implements a ReAct-style loop internally:
1. LLM generates a tool call (name + arguments)
2. SDK executes the corresponding `@tool` function
3. Tool result is appended to the conversation
4. LLM generates next action or final response
5. Loop terminates when LLM produces a text-only response

### 3.4 `RAGService`

**State:** Stateless. No caching of retrieval results. Every call hits the Bedrock KB API.

**Confidence threshold rationale:** The 0.6 floor prevents the system from surfacing tangentially related historical resolutions that could mislead operators. Below this threshold, human escalation is always preferred.

### 3.5 `DynamoDBService`

**State:** The DynamoDB table `CloudOpsTickets` is the sole persistent state store for the application layer. The `vectorized` boolean attribute is the state machine flag that drives the learning loop.

**Ticket state machine:**
```
open ──► in_progress ──► resolved ──► closed (vectorized=False)
                                           │
escalated ──────────────────────────────► closed (vectorized=False)
                                           │
                                    learning_loop runs
                                           │
                                    closed (vectorized=True)  ← terminal
```

---

## 4. Data Transformation Flow

### 4.1 Inbound — Raw String to `Query`

```
"i-0abc123 SSH is down"
        │
        ▼ Pydantic Query(text=..., customer_id=..., timestamp=now())
        │   Validation: 1 ≤ len ≤ 2000, customer_id non-empty
        ▼
MasterOrchestrator.route_query(query, history=[...])
```

### 4.2 Classification — `Query` to routing decision

```
Query.text
        │
        ▼ bedrock.converse() → raw API response dict
        │
        ▼ response["output"]["message"]["content"][0]["text"].strip().upper()
        │
        ▼ "ALERT" | "KNOWLEDGE"  (string, used as branch condition)
```

### 4.3 Action Path — `Query` to `Resolution`

```
Query
  │
  ▼ ActionAgent: build prompt string (prepend history if present)
  │
  ▼ invoke_agent_runtime() → StreamingBody
  │
  ▼ stream.read() → bytes → json.loads() → dict
  │
  ▼ dict["response"] → response_text (str)
  │
  ├─ "ESCALATE" in response_text.upper()
  │       └─► Resolution(resolution_type="escalated", escalate=True, confidence=0.0)
  │
  └─ normal response
          └─► Resolution(resolution_type="action", escalate=False, confidence=1.0)
```

### 4.4 RAG Path — `Query` to `Resolution`

```
Query.text
  │
  ▼ bedrock-agent-runtime.retrieve() → retrievalResults list
  │
  ▼ results[0] → {score: float, content: {text: str}}
  │
  ├─ score < 0.6 OR results empty
  │       └─► Resolution(resolution_type="escalated", escalate=True, confidence=0.0)
  │
  └─ score ≥ 0.6
          └─► Resolution(resolution_type="rag", escalate=False, confidence=score,
                         text=top_text)
```

### 4.5 Escalation Path — `Resolution` to DynamoDB ticket

```
Resolution(escalate=True)
  │
  ▼ app.py: uuid4()[:8] → ticket_id
  │
  ▼ DynamoDBService.create_ticket(
        ticket_id, query_text, category="Escalated",
        urgency="high", status="escalated",
        vectorized=False, created_at=utcnow().isoformat()
    )
  │
  ▼ DynamoDB PutItem → CloudOpsTickets table
```

### 4.6 Resolution Path — DynamoDB to Knowledge Base

```
SRE enters resolution text in sre_portal.py
  │
  ▼ DynamoDB UpdateItem:
      status="closed", resolution=<text>,
      vectorized=False, updated_at=utcnow()
  │
  ▼ learning_loop.sync_closed_tickets()
  │
  ▼ DynamoDB Scan: status=closed AND vectorized=False
  │
  ▼ For each ticket:
      content = f"Issue: {query_text}\nResolution: {resolution}"
      S3 PutObject: key=resolutions/{ticket_id}.txt, body=content
      DynamoDB UpdateItem: vectorized=True
  │
  ▼ bedrock-agent.start_ingestion_job(
        knowledgeBaseId="GGOGUNFQSH",
        dataSourceId="UMRQZBFETU"
    )
  │
  ▼ OpenSearch Serverless vector index updated
  │
  ▼ Future RAGService.retrieve() calls can now match this resolution
```

---

## 5. AWS Service Interaction Catalog

### 5.1 Bedrock Converse API

- **Client:** `boto3.client("bedrock-runtime", region_name="us-east-1")`
- **Call:** `bedrock.converse(modelId, system, messages)`
- **Model:** `us.anthropic.claude-3-5-haiku-20241022-v1:0`
- **Purpose:** Binary intent classification (ALERT/KNOWLEDGE)
- **Caller:** `MasterOrchestrator.route_query()`
- **Latency target:** < 500ms (Haiku is the smallest/fastest Claude model)

### 5.2 Bedrock AgentCore Runtime

- **Client:** `boto3.client("bedrock-agentcore", region_name="us-east-1")`
- **Call:** `client.invoke_agent_runtime(agentRuntimeArn, runtimeSessionId, payload, contentType, accept)`
- **Payload schema:** `{"prompt": str, "session_id": str}` (JSON, UTF-8 encoded)
- **Response:** StreamingBody → read → JSON decode → `{"response": str}`
- **Session key:** `customer_id` (must be ≥ 33 chars — enforced by AgentCore)
- **Caller:** `ActionAgent.resolve()`

### 5.3 Bedrock Knowledge Base (Retrieval)

- **Client:** `boto3.client("bedrock-agent-runtime", region_name="us-east-1")`
- **Call:** `client.retrieve(knowledgeBaseId, retrievalQuery)`
- **KB ID:** `GGOGUNFQSH`
- **Response:** `retrievalResults[].{score, content.text}`
- **Caller:** `RAGService.resolve()`

### 5.4 Bedrock Knowledge Base (Ingestion)

- **Client:** `boto3.client("bedrock-agent", region_name="us-east-1")`
- **Call:** `client.start_ingestion_job(knowledgeBaseId, dataSourceId)`
- **KB ID:** `GGOGUNFQSH` / Data Source: `UMRQZBFETU`
- **Caller:** `learning_loop.sync_closed_tickets()`
- **Effect:** Triggers async re-vectorization of all S3 documents in the data source

### 5.5 DynamoDB

- **Resource:** `boto3.resource("dynamodb", region_name="us-east-1")`
- **Table:** `CloudOpsTickets` (PK: `ticket_id`, string)

| Operation | Method | Caller | Condition |
|---|---|---|---|
| Create ticket | `put_item` | `DynamoDBService.create_ticket()` | On escalation |
| Scan open tickets | `scan` with FilterExpression | `get_open_tickets()` | SRE portal load |
| Scan unvectorized | `scan` with FilterExpression | `get_unvectorized_closed_tickets()` | Learning loop |
| Close ticket | `update_item` | `sre_portal.py` direct call | SRE closes ticket |
| Mark vectorized | `update_item` | `mark_ticket_vectorized()` | Post S3 upload |

### 5.6 Amazon S3

- **Client:** `boto3.client("s3", region_name="us-east-1")`
- **Bucket:** `bedrock-agents-knowledgebase-18982`
- **Call:** `s3.put_object(Bucket, Key=f"resolutions/{ticket_id}.txt", Body=content)`
- **Content format:** `"Issue: {query_text}\nResolution: {resolution}"`
- **Caller:** `learning_loop.sync_closed_tickets()`

### 5.7 SRE Tool — EC2 (representative example)

```python
# analyze_ec2_sg
ec2.describe_instances(InstanceIds=[instance_id])
  → instance["SecurityGroups"][0]["GroupId"] → sg_id
ec2.describe_security_groups(GroupIds=[sg_id])
  → IpPermissions list → formatted port strings

# fix_ec2_sg (post-HITL only)
ec2.authorize_security_group_ingress(
    GroupId=sg_id,
    IpPermissions=[{IpProtocol, FromPort, ToPort, IpRanges}]
)
```

### 5.8 SRE Tool — Security Incident Response (3-step sequence)

```python
# Step 1: quarantine_instance
ec2.describe_instances() → vpc_id
ec2.describe_security_groups(Filters=[name=Quarantine-SG, vpc-id=vpc_id])
  → if not found: ec2.create_security_group() + ec2.revoke_security_group_egress()
ec2.modify_instance_attribute(InstanceId, Groups=[quarantine_sg_id])

# Step 2: snapshot_for_forensics
ec2.describe_instances() → root device name → volume_id
ec2.create_snapshot(VolumeId, Description=f"Forensic Evidence for {instance_id}")

# Step 3: revoke_iam_sessions
iam.put_role_policy(RoleName, PolicyName="RevokeAllActiveSessions",
    PolicyDocument={Deny *, Condition: DateLessThan TokenIssueTime 2099})
```

---

## 6. Error Handling & Self-Healing Logic

### 6.1 Orchestrator-Level — Catch-All

```python
except Exception as e:
    return Resolution(
        text=f"Orchestrator routing error: {str(e)}",
        resolution_type="escalated",
        confidence=0.0,
        escalate=True
    )
```

Any exception in `route_query` — including Bedrock API failures, network timeouts, or malformed responses — is caught and converted to an escalated `Resolution`. This guarantees `app.py` always receives a valid `Resolution` object and the operator always gets a response. The escalation path then creates a DynamoDB ticket.

### 6.2 ActionAgent-Level — Structured Fallback

```python
except Exception as e:
    return Resolution(
        text=f"Action agent error: {str(e)}",
        resolution_type="escalated",
        confidence=0.0,
        escalate=True
    )
```

AgentCore invocation failures (network, ARN invalid, session errors) produce an escalated resolution. The orchestrator then attempts the RAG fallback before creating a human ticket.

### 6.3 RAGService-Level — Confidence Gate as Self-Healing

The confidence threshold (`score < 0.6`) is a form of self-healing: rather than surfacing a potentially wrong historical resolution, the system deliberately escalates to a human. This prevents the learning loop from amplifying incorrect resolutions.

### 6.4 DynamoDBService-Level — ClientError Isolation

All DynamoDB operations catch `botocore.exceptions.ClientError` and return error dicts rather than raising. This prevents a DynamoDB failure from crashing the Streamlit session. However, there is no retry logic — a failed ticket creation is silently dropped at the application layer.

### 6.5 AgentCore Tool-Level — Per-Tool Exception Handling

Every `@tool` function wraps its boto3 calls in a `try/except Exception` and returns `f"Error: {str(e)}"` as a string. This means tool failures are surfaced to the LLM as tool results, allowing the agent to reason about the failure and potentially suggest an alternative action or escalate.

### 6.6 HITL as a Safety Gate (not error handling)

The 14-rule system prompt enforces a mandatory human confirmation step before any destructive operation. This is not error recovery — it is a pre-emptive safety constraint. If the agent attempts to call a `fix_*` or `delete_*` tool without prior confirmation, the system prompt rules instruct it to instead emit a `[HITL]`-tagged confirmation request. The `[HITL]` tag is detected in `app.py` and rendered as a pulsing warning UI element.

### 6.7 Learning Loop — Idempotency via `vectorized` Flag

```python
dynamo.mark_ticket_vectorized(ticket['ticket_id'])  # called before ingestion job
```

Each ticket is marked `vectorized=True` immediately after its S3 upload, before the ingestion job is triggered. This means re-running `sync_closed_tickets()` will not re-upload already-processed tickets. However, if the process crashes between S3 upload and `mark_ticket_vectorized`, the ticket will be re-uploaded on the next run — S3 `put_object` is idempotent (same key overwrites), so this is safe.

---

## 7. The Continuous Learning Loop

The learning loop is the mechanism by which human SRE knowledge is converted into autonomous agent capability over time.

### 7.1 Trigger Conditions

| Trigger | Mechanism |
|---|---|
| Admin clicks "Trigger AI Knowledge Sync" in SRE portal | `sre_portal.py` calls `sync_closed_tickets()` directly |
| Manual CLI execution | `python learning_loop.py` |

There is no automated scheduler. The loop is entirely human-triggered.

### 7.2 Execution Sequence

```
1. DynamoDB Scan
   FilterExpression: status = "closed" AND vectorized = False
   → List[dict] of unprocessed tickets

2. For each ticket:
   a. Compose document:
      "Issue: {query_text}\nResolution: {resolution}"
   b. S3 PutObject:
      Bucket: bedrock-agents-knowledgebase-18982
      Key: resolutions/{ticket_id}.txt
   c. DynamoDB UpdateItem:
      vectorized = True

3. bedrock-agent.start_ingestion_job(
       knowledgeBaseId="GGOGUNFQSH",
       dataSourceId="UMRQZBFETU"
   )
   → Async job: Bedrock reads S3, chunks documents,
     generates embeddings, upserts into OpenSearch Serverless
```

### 7.3 Knowledge Propagation Latency

The ingestion job is asynchronous. After `start_ingestion_job` returns, there is a variable delay (typically seconds to minutes depending on document volume) before the new resolutions are queryable via `RAGService.retrieve()`. There is no polling or callback in the current implementation — the Admin is expected to wait or re-query manually.

---

## 8. State Management Model

### 8.1 Application-Layer State

| State Type | Location | Scope | Persistence |
|---|---|---|---|
| Chat history | `st.session_state.messages` | Per browser session | In-memory, lost on reload |
| Orchestrator instance | `@st.cache_resource` | Per Streamlit server process | Process lifetime |
| DynamoDB client | `@st.cache_resource` | Per Streamlit server process | Process lifetime |

### 8.2 Agent Session State

| State Type | Location | Scope | Persistence |
|---|---|---|---|
| HITL conversation context | AgentCore STM (server-side) | Per `runtimeSessionId` | AgentCore session TTL |
| Tool call history | Strands Agent (in-container) | Per `invoke()` call | Single invocation only |

The critical design point: the Strands `Agent` object is re-instantiated on every `invoke()` call inside the container. Multi-turn memory (e.g., remembering a prior diagnosis across a HITL confirmation) is preserved by AgentCore's STM infrastructure, not by the Python object. The `history` list prepended to the prompt in `ActionAgent.resolve()` is a client-side supplement to this, ensuring the orchestrator's conversation context is also available to the agent.

### 8.3 Knowledge State

| State Type | Location | Mutation Trigger |
|---|---|---|
| Historical resolutions (raw) | S3 `resolutions/*.txt` | `learning_loop.sync_closed_tickets()` |
| Vector embeddings | OpenSearch Serverless (via Bedrock KB) | `start_ingestion_job()` completion |
| Ticket lifecycle state | DynamoDB `CloudOpsTickets` | `app.py` (create), `sre_portal.py` (close), `learning_loop.py` (vectorize) |
