# Implementation Guide — From Zero to Running

This guide walks you through every step needed to get the Autonomous CloudOps Command Center running from scratch, assuming you have the code but nothing else set up.

---

## Prerequisites

- Python 3.10+
- AWS CLI installed and configured (`aws configure`)
- AWS account with access to `us-east-1`
- Bedrock model access enabled for:
  - `anthropic.claude-3-5-haiku-20241022-v1:0`
  - `amazon.nova-pro-v1:0` (or any Strands-compatible model)

---

## Part 1: Local Environment Setup

### Step 1: Create and activate virtual environment

```bash
# Windows
python -m venv venv
./venv/Scripts/activate

# Mac/Linux
python -m venv venv
source venv/bin/activate
```

### Step 2: Install dependencies

```bash
pip install -r requirements.txt
pip install bedrock-agentcore-starter-toolkit bedrock-agentcore strands-agents boto3
```

---

## Part 2: AWS Infrastructure Setup

### Step 3: Create DynamoDB Table

Go to **AWS Console → DynamoDB → Create Table**:
- Table name: `CloudOpsTickets`
- Partition key: `ticket_id` (String)
- Billing mode: On-demand

### Step 4: Create S3 Bucket for Resolutions

```bash
aws s3 mb s3://YOUR-BUCKET-NAME --region us-east-1
```

Update `learning_loop.py`:
```python
S3_BUCKET_NAME = "YOUR-BUCKET-NAME"
```

### Step 5: Create Bedrock Knowledge Base

1. Go to **Amazon Bedrock → Knowledge Bases → Create**
2. Name it `cloudops-resolutions`
3. Data source: S3 bucket from Step 4, prefix `resolutions/`
4. Embeddings model: Amazon Titan Embeddings
5. Vector store: OpenSearch Serverless (auto-created)
6. Note the **Knowledge Base ID** and **Data Source ID**

Update `src/services/rag_service.py`:
```python
self.knowledge_base_id = "YOUR_KB_ID"
```

Update `learning_loop.py`:
```python
KNOWLEDGE_BASE_ID = "YOUR_KB_ID"
DATA_SOURCE_ID = "YOUR_DS_ID"
S3_BUCKET_NAME = "YOUR-BUCKET-NAME"
```

---

## Part 3: Deploy the AgentCore Agent

### Step 6: Install AgentCore toolkit

```bash
pip install bedrock-agentcore-starter-toolkit
```

### Step 7: Configure the agent

```bash
agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
```

This generates `.bedrock_agentcore.yaml` and a Dockerfile under `.bedrock_agentcore/`.

### Step 8: Deploy to AgentCore Runtime

```bash
agentcore deploy
```

This will:
- Build an ARM64 container via AWS CodeBuild (no local Docker needed)
- Push to ECR
- Deploy to AgentCore Runtime
- Create STM memory for conversation continuity

Takes ~2–3 minutes. Note the **Agent ARN** from the output:
```
arn:aws:bedrock-agentcore:us-east-1:<ACCOUNT>:runtime/src_agentcore_entrypoint-XXXXX
```

### Step 9: Update the Agent ARN

Update `src/agents/action_agent.py`:
```python
self.agent_arn = os.environ.get(
    "AGENTCORE_AGENT_ARN",
    "arn:aws:bedrock-agentcore:us-east-1:<ACCOUNT>:runtime/src_agentcore_entrypoint-XXXXX"
)
```

Or set as an environment variable:
```bash
# Windows PowerShell
$env:AGENTCORE_AGENT_ARN = "arn:aws:bedrock-agentcore:us-east-1:<ACCOUNT>:runtime/..."

# Mac/Linux
export AGENTCORE_AGENT_ARN="arn:aws:bedrock-agentcore:us-east-1:<ACCOUNT>:runtime/..."
```

### Step 10: Grant IAM permissions to the AgentCore execution role

The role name is printed during deploy (e.g., `AmazonBedrockAgentCoreSDKRuntime-us-east-1-XXXXX`).

```bash
# Minimum for testing
aws iam attach-role-policy \
  --role-name AmazonBedrockAgentCoreSDKRuntime-us-east-1-XXXXX \
  --policy-arn arn:aws:iam::aws:policy/PowerUserAccess
```

For production, create a scoped policy with only the permissions listed in `ARCHITECTURE.md`.

---

## Part 4: Run the Streamlit Apps

### Step 11: Start the Command Center

```bash
streamlit run app.py
```

Opens at `http://localhost:8501` — dark terminal UI with live metrics, streaming chat, and HITL confirmation boxes.

### Step 12: Start the SRE Resolution Portal (separate terminal)

```bash
streamlit run sre_portal.py --server.port 8502
```

Opens at `http://localhost:8502` — SRE dashboard for resolving escalated tickets and triggering the learning loop.

---

## Part 5: Test the System

### Step 13: Test via CLI

```bash
# Basic hello
agentcore invoke '{"prompt":"Hello"}'

# SSH issue (no spaces in prompt value for PowerShell)
agentcore invoke '{"prompt":"SSHdownoni-0abc123def456"}'

# With session continuity for HITL (session ID must be 33+ chars)
agentcore invoke --session-id "a1b2c3d4-e5f6-7890-abcd-ef1234567890" '{"prompt":"SSHdownoni-0abc123def456"}'
agentcore invoke --session-id "a1b2c3d4-e5f6-7890-abcd-ef1234567890" '{"prompt":"Yes"}'
```

### Step 14: Test the full escalation + learning loop

1. Submit a query the agent can't handle (e.g., `"My billing service is broken"`)
2. The UI creates a DynamoDB ticket automatically
3. Open the SRE Portal at `http://localhost:8502`
4. Find the ticket, enter a resolution, and close it
5. Log in as **Admin** and click **Trigger AI Knowledge Sync**
6. The learning loop uploads the resolution to S3 and re-indexes the Bedrock KB
7. Submit the same query again — RAG now returns the human resolution

### Step 15: Run the learning loop manually

```bash
python learning_loop.py
```

---

## Part 6: Deploy UI to AWS App Runner (Optional)

### Step 16: Build and push Docker image

```bash
# Authenticate with ECR
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin <ACCOUNT>.dkr.ecr.us-east-1.amazonaws.com

# Create ECR repo
aws ecr create-repository --repository-name cloudops-ui --region us-east-1

# Build and push
docker build -t cloudops-ui .
docker tag cloudops-ui:latest <ACCOUNT>.dkr.ecr.us-east-1.amazonaws.com/cloudops-ui:latest
docker push <ACCOUNT>.dkr.ecr.us-east-1.amazonaws.com/cloudops-ui:latest
```

### Step 17: Deploy to App Runner

1. Go to **AWS App Runner → Create Service**
2. Source: Amazon ECR → your image URI
3. Port: `8501`
4. Environment variable: `AGENTCORE_AGENT_ARN=arn:aws:bedrock-agentcore:...`
5. Instance role: IAM role with `bedrock-agentcore:InvokeAgentRuntime` permission
6. Deploy → get public HTTPS URL

---

## Configuration Reference

| File | Variable | What to set |
|---|---|---|
| `src/agents/action_agent.py` | `agent_arn` | AgentCore Runtime ARN from `agentcore deploy` |
| `src/services/rag_service.py` | `knowledge_base_id` | Bedrock KB ID |
| `learning_loop.py` | `S3_BUCKET_NAME` | Your S3 bucket name |
| `learning_loop.py` | `KNOWLEDGE_BASE_ID` | Bedrock KB ID |
| `learning_loop.py` | `DATA_SOURCE_ID` | Bedrock KB data source ID |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `Unknown service: bedrock-agentcore-runtime` | Use `bedrock-agentcore` as the service name (no `-runtime` suffix) |
| `Invalid length for runtimeSessionId` | Session ID must be 33+ characters |
| `No response received from AgentCore` | Check response key is `response`, not `body` |
| `RuntimeClientError: error when starting runtime` | Check CloudWatch logs for SyntaxError in entrypoint |
| `No module named botocore` in container | Add `boto3` to Dockerfile explicitly |
| Streamlit blank screen on App Runner | Add `--server.headless=true` to CMD in Dockerfile |
| PowerShell splits JSON on spaces | Use no spaces in prompt value, or wrap in a variable |
| Tickets not appearing in SRE Portal | Confirm DynamoDB table name is `CloudOpsTickets` and region is `us-east-1` |
| Learning loop finds no tickets | Tickets must have `status=closed` and `vectorized=False` |
