# Architecture Diagrams

## 1. High-Level System Architecture

```mermaid
flowchart TD
    A[👤 Operator / User] -->|Browser / HTTPS| B[🖥️ Streamlit Command Center\napp.py\nDark UI · Live Metrics · HITL Warnings]

    B -->|Query| C[🧠 Master Orchestrator\nClaude 3.5 Haiku\nBedrock Converse API]

    C -->|ALERT| D[⚡ Action Agent\nsrc/agents/action_agent.py\nbedrock-agentcore client]
    C -->|KNOWLEDGE| E[📚 RAG Service\nsrc/services/rag_service.py\nBedrock KB · confidence ≥ 0.6]

    D -->|invoke_agent_runtime| F[🤖 AgentCore Runtime\nsrc/agentcore_entrypoint.py\nARM64 Container · STM Memory]

    F -->|Strands @tool calls| G[🔧 25 SRE Tools\nEC2 · Lambda · S3 · RDS · ASG\nEBS · ALB · WAF · DMS · IAM\nSageMaker · Bedrock · OpenSearch]

    D -->|escalated| E
    E -->|escalated| H[🎫 DynamoDB Ticket\nCloudOpsTickets table]

    G -->|boto3| I[☁️ Real AWS APIs]

    style A fill:#1a1a2e,color:#fff
    style B fill:#16213e,color:#39ff14
    style C fill:#0f3460,color:#fff
    style D fill:#533483,color:#fff
    style E fill:#533483,color:#fff
    style F fill:#e94560,color:#fff
    style G fill:#0f3460,color:#fff
    style H fill:#16213e,color:#fff
    style I fill:#1a1a2e,color:#58a6ff
```

---

## 2. HITL Conversation Flow

```mermaid
sequenceDiagram
    participant O as Operator
    participant UI as Streamlit UI
    participant Orch as Orchestrator
    participant AC as AgentCore Runtime
    participant AWS as AWS APIs

    O->>UI: "SSH down on i-0abc123"
    UI->>Orch: route_query(ALERT)
    Orch->>AC: invoke_agent_runtime(sessionId)
    AC->>AWS: ec2.describe_instances()
    AWS-->>AC: sg-abc123, port 5000 only
    AC-->>UI: "Port 22 missing. Open it?" [HITL PAUSE]
    UI->>O: 🟠 Pulsing warning box
    O->>UI: "Yes"
    UI->>AC: invoke_agent_runtime(same sessionId)
    Note over AC: STM recalls context
    AC->>AWS: ec2.authorize_security_group_ingress(port=22)
    AWS-->>AC: Success
    AC-->>UI: "Port 22 opened on sg-abc123"
    UI->>O: ✅ Streaming response
```

---

## 3. AgentCore Deployment Pipeline

```mermaid
flowchart LR
    A[Developer Machine] -->|agentcore configure| B[.bedrock_agentcore.yaml\n+ Dockerfile generated]
    B -->|agentcore deploy| C[Source zipped\nuploaded to S3]
    C -->|CodeBuild| D[ARM64 Container\nbuilt in cloud]
    D -->|Push| E[Amazon ECR\nContainer Registry]
    E -->|Deploy| F[AgentCore Runtime\nARM64 · STM Memory\nCloudWatch Logs]
    F -->|invoke_agent_runtime| G[Strands Agent\n25 @tool functions]

    style A fill:#1a1a2e,color:#fff
    style F fill:#e94560,color:#fff
    style G fill:#0f3460,color:#fff
```

---

## 4. Continuous Learning Loop

```mermaid
flowchart TD
    A[Closed Ticket\nDynamoDB\nvectorized=False] -->|get_unvectorized_closed_tickets| B[Format Document\nIssue + Resolution text]
    B -->|s3.put_object| C[S3 Bucket\nresolutions/ticket_id.txt]
    C -->|mark_ticket_vectorized| D[DynamoDB\nvectorized=True]
    D -->|start_ingestion_job| E[Bedrock Ingestion Job]
    E -->|re-index| F[OpenSearch Serverless\nVector Index]
    F -->|future queries| G[RAG Service\nBetter answers\nover time]

    style A fill:#16213e,color:#fff
    style C fill:#0f3460,color:#fff
    style F fill:#533483,color:#fff
    style G fill:#e94560,color:#fff
```

---

## 5. Security Incident Response Flow

```mermaid
flowchart TD
    A[🚨 Security Breach Reported\nCompromised Instance] -->|RULE 13| B[AgentCore Agent\nProposes Forensic Isolation]
    B -->|HITL Confirmation| C{Operator Confirms?}
    C -->|Yes| D[Step 1: quarantine_instance\nReplace SGs with Quarantine-SG\nZero inbound + outbound]
    D --> E[Step 2: snapshot_for_forensics\nCreate EBS snapshot\nForensic evidence preserved]
    E --> F[Step 3: revoke_iam_sessions\nDeny-All inline policy\nAll STS tokens invalidated]
    F --> G[✅ Instance Dark\nEvidence Preserved\nAccess Revoked]
    C -->|No| H[Escalate to Human SRE]

    style A fill:#e94560,color:#fff
    style D fill:#533483,color:#fff
    style E fill:#533483,color:#fff
    style F fill:#533483,color:#fff
    style G fill:#0f3460,color:#fff
```

---

## 6. Full AWS Infrastructure Map

```mermaid
graph TB
    subgraph UI["Presentation Layer"]
        ST[Streamlit\nApp Runner / localhost:8501]
    end

    subgraph Orchestration["Orchestration Layer"]
        HAIKU[Claude 3.5 Haiku\nBedrock Converse API]
    end

    subgraph AgentLayer["AgentCore Runtime"]
        AC[BedrockAgentCoreApp\nStrands Agent\n25 SRE Tools]
        MEM[STM Memory\n30-day retention]
        AC --- MEM
    end

    subgraph Knowledge["Knowledge Layer"]
        KB[Bedrock Knowledge Base\nZ821BIZJ9U]
        OSS[OpenSearch Serverless\nVector Index]
        S3[S3 Bucket\nresolutions/*.txt]
        KB --- OSS
        S3 -->|ingestion| KB
    end

    subgraph Data["Data Layer"]
        DDB[DynamoDB\nCloudOpsTickets]
    end

    subgraph AWSServices["AWS Service APIs"]
        EC2[EC2]
        LAM[Lambda]
        S3S[S3]
        RDS[RDS]
        ASG[Auto Scaling]
        EBS[EBS]
        ALB[ALB/ELBv2]
        WAF[WAFv2]
        DMS[DMS]
        IAM[IAM]
        SSM[SSM]
        SM[SageMaker]
        BA[Bedrock Agent]
        OSSS[OpenSearch\nServerless]
    end

    subgraph Build["Build & Deploy"]
        CB[CodeBuild ARM64]
        ECR[Amazon ECR]
        CB --> ECR --> AC
    end

    ST --> HAIKU
    HAIKU --> AC
    HAIKU --> KB
    AC --> EC2 & LAM & S3S & RDS & ASG
    AC --> EBS & ALB & WAF & DMS & IAM
    AC --> SSM & SM & BA & OSSS
    AC --> DDB
    KB --> S3

    style AC fill:#e94560,color:#fff
    style HAIKU fill:#0f3460,color:#fff
    style KB fill:#533483,color:#fff
    style ST fill:#16213e,color:#39ff14
```
