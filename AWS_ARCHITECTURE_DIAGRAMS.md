# AWS Architecture Diagrams (Icon-Oriented)

This document provides:
1. **One complete architecture diagram** of the whole platform.
2. **Separate flow diagrams** for each major runtime flow.

> Note: In Markdown, native AWS SVG icons are not directly embeddable inside Mermaid nodes in a portable way. The diagrams below use AWS service names with icon-style labels (e.g., `🟧 Amazon Bedrock`, `🟦 DynamoDB`) so you can map 1:1 to official AWS icons in draw.io/Lucidchart.

---

## 1) Complete End-to-End AWS Architecture

```mermaid
flowchart LR
    U[👤 Operator] --> CC[🖥️ Streamlit Command Center\napp.py]
    SRE[👩‍💻 Human SRE] --> SP[🖥️ SRE Portal\nsre_portal.py]

    CC --> ORCH[🟧 Amazon Bedrock\nClaude 3.5 Haiku Orchestrator]

    ORCH -->|ALERT| AA[🟧 Bedrock AgentCore Runtime\nAction Agent]
    ORCH -->|KNOWLEDGE| RAG[🟧 Bedrock Knowledge Base\nRAG Service]

    AA --> TOOLS[🧰 25 CloudOps Tools\nEC2/Lambda/S3/RDS/ASG/EBS/ALB/WAF/DMS/IAM/SageMaker]
    TOOLS --> AWS[☁️ AWS Workloads]

    AA --> MEM[🟧 Bedrock AgentCore Memory (STM)]

    RAG --> OSS[🟪 Amazon OpenSearch Serverless\nVector Index]

    ORCH -->|Escalate| DDB[(🟦 Amazon DynamoDB\nCloudOpsTickets)]
    SP --> DDB

    SP -->|Resolve Ticket| LL[🔁 Learning Loop\nlearning_loop.py]
    LL --> S3[(🟩 Amazon S3\nresolutions/*.txt)]
    LL -->|Start ingestion| KB[🟧 Bedrock Knowledge Base]
    KB --> OSS

    CB[🟨 AWS CodeBuild] --> ECR[🟨 Amazon ECR]
    ECR --> ACR[🟧 Bedrock AgentCore Deployable]
    ACR --> AA

    AR[🟨 AWS App Runner (Optional)] --> CC
```

---

## 2) Flow A — Alert Detection and Autonomous Remediation

```mermaid
flowchart TD
    U[👤 Operator Alert Query] --> CC[🖥️ Command Center]
    CC --> ORCH[🟧 Bedrock Claude Haiku\nIntent = ALERT]
    ORCH --> AA[🟧 AgentCore Runtime Action Agent]
    AA --> MEM[🟧 AgentCore Memory (STM)]
    AA --> DIAG[🧰 Diagnose with CloudOps Tools]
    DIAG --> HITL{✅ Human Confirmation?}
    HITL -->|Yes/Proceed| ACT[⚙️ Execute Remediation Tool]
    HITL -->|No| STOP[⏸️ Stop + Explain]
    ACT --> AWS[☁️ AWS Resource Updated]
    DIAG -->|No matching tool| ESC[🚨 ESCALATE]
```

---

## 3) Flow B — Knowledge Retrieval (RAG) Path

```mermaid
flowchart TD
    U[👤 Operator Knowledge Query] --> CC[🖥️ Command Center]
    CC --> ORCH[🟧 Bedrock Claude Haiku\nIntent = KNOWLEDGE]
    ORCH --> RAG[🟧 RAG Service]
    RAG --> KB[🟧 Bedrock Knowledge Base Retrieve]
    KB --> OSS[🟪 OpenSearch Serverless Vector Store]
    OSS --> RES{Confidence >= 0.6?}
    RES -->|Yes| ANS[✅ Return Resolution Guidance]
    RES -->|No| ESC[🚨 Escalate to Human SRE]
```

---

## 4) Flow C — Escalation and Human-in-the-Loop Ticket Resolution

```mermaid
flowchart TD
    ORCH[🟧 Orchestrator] -->|Action Agent fail OR RAG low confidence| ESC[🚨 Escalation]
    ESC --> DDB[(🟦 DynamoDB CloudOpsTickets)]
    DDB --> SP[🖥️ SRE Portal]
    SRE[👩‍💻 Human SRE] --> SP
    SP --> UPD[📝 Add Resolution + Close Ticket]
    UPD --> DDB
```

---

## 5) Flow D — Learning Loop (Closed-Loop Knowledge Improvement)

```mermaid
flowchart TD
    SP[🖥️ SRE Portal\nAdmin triggers sync] --> LL[🔁 learning_loop.py]
    LL --> DDB[(🟦 Read closed tickets\nvectorized = false)]
    LL --> FMT[🧾 Format Issue/Resolution Text]
    FMT --> S3[(🟩 Write to S3\nresolutions/{ticket_id}.txt)]
    LL --> MARK[🟦 Update DynamoDB\nvectorized = true]
    LL --> ING[🟧 Start Bedrock KB ingestion job]
    ING --> KB[🟧 Bedrock Knowledge Base]
    KB --> OSS[🟪 OpenSearch Vector Index refreshed]
```

---

## 6) Flow E — Build and Deployment Pipeline for Action Agent

```mermaid
flowchart LR
    SRC[💻 Source Code\nsrc/agentcore_entrypoint.py] --> CB[🟨 AWS CodeBuild]
    CB --> IMG[🐳 Container Image]
    IMG --> ECR[🟨 Amazon ECR]
    ECR --> DEP[🟧 agentcore deploy]
    DEP --> RT[🟧 Bedrock AgentCore Runtime]
    RT --> APP[🖥️ Command Center / Orchestrator Runtime Calls]
```

---

## AWS Icon Mapping (for draw.io / Lucidchart recreation)

- `🟧` Amazon Bedrock / Bedrock AgentCore / Knowledge Base  
- `🟦` Amazon DynamoDB  
- `🟩` Amazon S3  
- `🟪` Amazon OpenSearch Serverless  
- `🟨` CodeBuild / ECR / App Runner  
- `☁️` Target AWS resources operated by tools (EC2, Lambda, RDS, etc.)

If you want, I can also provide the **same diagrams as draw.io XML** so they render with actual AWS official icon assets.
