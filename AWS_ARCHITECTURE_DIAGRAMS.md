# Comprehensive AWS Architecture Diagrams
## Autonomous CloudOps Command Center

---

## 1. Global System Architecture (All Components)

```mermaid
graph TB
    subgraph Public["🌐 Public Zone"]
        USER[👤 Operator/User<br/>Browser HTTPS]
    end

    subgraph AppLayer["📱 Application Layer - AWS App Runner / EC2"]
        STREAMLIT[🖥️ Streamlit Command Center<br/>app.py<br/>Port 8501<br/>Dark Terminal UI]
        SRE_PORTAL[🔧 SRE Resolution Portal<br/>sre_portal.py<br/>Port 8502<br/>HITL Resolution]
    end

    subgraph OrchestrationLayer["🧠 Orchestration Layer"]
        ORCHESTRATOR[Master Orchestrator<br/>orchestrator.py]
        HAIKU[🤖 Claude 3.5 Haiku<br/>Bedrock Converse API<br/>us.anthropic.claude-3-5-haiku<br/>Intent Classification]
    end

    subgraph AgentLayer["⚡ Agent Execution Layer"]
        ACTION_AGENT[Action Agent<br/>action_agent.py<br/>boto3 client]
        RAG_SERVICE[📚 RAG Service<br/>rag_service.py<br/>Confidence ≥ 0.6]
    end

    subgraph BedrockAgentCore["🤖 AWS Bedrock AgentCore Runtime"]
        AGENTCORE[AgentCore Container<br/>ARM64 Linux<br/>src/agentcore_entrypoint.py]
        STM[STM Memory<br/>30-day retention<br/>Session: customer_id]
        STRANDS[Strands Agent<br/>25 @tool functions<br/>HITL System Prompt]
        
        AGENTCORE --- STM
        AGENTCORE --- STRANDS
    end

    subgraph KnowledgeLayer["📖 Knowledge & RAG Layer"]
        KB[🧠 Bedrock Knowledge Base<br/>ID: GGOGUNFQSH<br/>Hybrid Search]
        OSS[🔍 OpenSearch Serverless<br/>Vector Index<br/>Embedding: Titan]
        S3_KB[📦 S3 Bucket<br/>resolutions/*.txt<br/>Training Data]
        
        KB --- OSS
        S3_KB -->|Data Source| KB
    end

    subgraph DataLayer["💾 Data Persistence Layer"]
        DDB[🗄️ DynamoDB<br/>CloudOpsTickets<br/>PK: ticket_id<br/>On-Demand Billing]
    end

    subgraph BuildDeploy["🏗️ Build & Deploy Pipeline"]
        CB[⚙️ AWS CodeBuild<br/>ARM64 Builder<br/>buildspec.yml]
        ECR[📦 Amazon ECR<br/>Container Registry<br/>agentcore:latest]
        
        CB -->|Push Image| ECR
        ECR -->|Deploy| AGENTCORE
    end

    subgraph AWSServices["☁️ AWS Service APIs - Target Infrastructure"]
        EC2[🖥️ EC2<br/>Instances · SGs<br/>Network ACLs]
        LAMBDA[⚡ Lambda<br/>Concurrency<br/>Throttling]
        S3_TARGET[📦 S3<br/>Public Access<br/>Bucket Policies]
        RDS[🗄️ RDS<br/>DB Instances<br/>Reboot · Status]
        ASG[📈 Auto Scaling<br/>Desired Capacity<br/>Min/Max Limits]
        EBS[💿 EBS<br/>Volumes<br/>Snapshots]
        ALB[⚖️ ALB/ELBv2<br/>Target Health<br/>502 Errors]
        WAF[🛡️ WAFv2<br/>Web ACLs<br/>IP Blocking]
        DMS[🔄 DMS<br/>Replication Tasks<br/>Table Reload]
        IAM[🔐 IAM<br/>Roles · Policies<br/>Session Revocation]
        SSM[📋 SSM<br/>Run Command<br/>Shell Scripts]
        SM[🧪 SageMaker<br/>Domains · Apps<br/>User Profiles]
        BEDROCK_AGENT[🤖 Bedrock Agent<br/>Ingestion Jobs<br/>KB Management]
        OSS_API[🔍 OpenSearch<br/>Collections<br/>Deletion]
    end

    subgraph LearningLoop["🔄 Continuous Learning Loop"]
        LEARNING[learning_loop.py<br/>Sync Closed Tickets<br/>Admin Trigger]
    end

    %% User Flow
    USER -->|HTTPS Request| STREAMLIT
    USER -->|HTTPS Request| SRE_PORTAL
    
    %% Orchestration Flow
    STREAMLIT -->|Query + History| ORCHESTRATOR
    ORCHESTRATOR -->|Classify Intent| HAIKU
    
    %% Routing Decision
    HAIKU -->|ALERT| ACTION_AGENT
    HAIKU -->|KNOWLEDGE| RAG_SERVICE
    
    %% Action Agent Flow
    ACTION_AGENT -->|invoke_agent_runtime<br/>runtimeSessionId| AGENTCORE
    STRANDS -->|boto3 API Calls| EC2
    STRANDS -->|boto3 API Calls| LAMBDA
    STRANDS -->|boto3 API Calls| S3_TARGET
    STRANDS -->|boto3 API Calls| RDS
    STRANDS -->|boto3 API Calls| ASG
    STRANDS -->|boto3 API Calls| EBS
    STRANDS -->|boto3 API Calls| ALB
    STRANDS -->|boto3 API Calls| WAF
    STRANDS -->|boto3 API Calls| DMS
    STRANDS -->|boto3 API Calls| IAM
    STRANDS -->|boto3 API Calls| SSM
    STRANDS -->|boto3 API Calls| SM
    STRANDS -->|boto3 API Calls| BEDROCK_AGENT
    STRANDS -->|boto3 API Calls| OSS_API
    
    %% RAG Flow
    RAG_SERVICE -->|bedrock-agent-runtime.retrieve| KB
    
    %% Fallback Chain
    ACTION_AGENT -->|escalated| RAG_SERVICE
    RAG_SERVICE -->|escalated| DDB
    
    %% Ticket Management
    STREAMLIT -->|Create Ticket<br/>dynamodb.put_item| DDB
    SRE_PORTAL -->|Read/Update Tickets<br/>dynamodb.scan/update_item| DDB
    
    %% Learning Loop
    SRE_PORTAL -->|Trigger Sync| LEARNING
    LEARNING -->|Scan vectorized=False| DDB
    LEARNING -->|s3.put_object| S3_KB
    LEARNING -->|mark vectorized=True| DDB
    LEARNING -->|start_ingestion_job| BEDROCK_AGENT
    BEDROCK_AGENT -->|Re-index| KB

    %% Styling
    classDef publicZone fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef appLayer fill:#4ecdc4,stroke:#0a9396,color:#000
    classDef orchestration fill:#95e1d3,stroke:#38a3a5,color:#000
    classDef agentLayer fill:#f38181,stroke:#aa4465,color:#fff
    classDef agentcore fill:#e94560,stroke:#8b0000,color:#fff
    classDef knowledge fill:#a8dadc,stroke:#457b9d,color:#000
    classDef data fill:#457b9d,stroke:#1d3557,color:#fff
    classDef aws fill:#ff9f1c,stroke:#e07a5f,color:#000
    classDef build fill:#81b29a,stroke:#3d5a80,color:#fff
    classDef learning fill:#f4a261,stroke:#e76f51,color:#000

    class USER publicZone
    class STREAMLIT,SRE_PORTAL appLayer
    class ORCHESTRATOR,HAIKU orchestration
    class ACTION_AGENT,RAG_SERVICE agentLayer
    class AGENTCORE,STM,STRANDS agentcore
    class KB,OSS,S3_KB knowledge
    class DDB data
    class EC2,LAMBDA,S3_TARGET,RDS,ASG,EBS,ALB,WAF,DMS,IAM,SSM,SM,BEDROCK_AGENT,OSS_API aws
    class CB,ECR build
    class LEARNING learning
```

---

## 2. Sequential Flow A: Query Resolution Path (Happy Path)

```mermaid
sequenceDiagram
    autonumber
    participant Operator as 👤 Operator
    participant UI as 🖥️ Streamlit UI<br/>(app.py)
    participant Orch as 🧠 Orchestrator<br/>(orchestrator.py)
    participant Haiku as 🤖 Claude Haiku<br/>(Bedrock Converse)
    participant ActionAgent as ⚡ Action Agent<br/>(action_agent.py)
    participant AgentCore as 🤖 AgentCore Runtime<br/>(Container)
    participant STM as 💾 STM Memory
    participant Tools as 🔧 Strands Tools<br/>(25 @tool functions)
    participant EC2 as 🖥️ EC2 API

    Operator->>UI: "SSH down on i-0abc123"
    UI->>Orch: route_query(Query, history)
    Orch->>Haiku: bedrock.converse()<br/>system: ROUTING_SYSTEM_PROMPT<br/>message: query.text
    Haiku-->>Orch: Classification: "ALERT"
    
    Note over Orch: Intent = ALERT<br/>Route to Action Agent
    
    Orch->>ActionAgent: resolve(query, history)
    ActionAgent->>AgentCore: invoke_agent_runtime()<br/>agentRuntimeArn<br/>runtimeSessionId: customer_id<br/>payload: {"prompt": "...", "session_id": "..."}
    
    Note over AgentCore: Load session context<br/>from STM Memory
    
    AgentCore->>STM: Retrieve session state<br/>(customer_id)
    STM-->>AgentCore: Previous context (if any)
    
    AgentCore->>Tools: Agent selects analyze_ec2_sg<br/>(RULE 1: Diagnose first)
    Tools->>EC2: ec2.describe_instances(i-0abc123)
    EC2-->>Tools: Instance details + SG: sg-abc123
    Tools->>EC2: ec2.describe_security_groups(sg-abc123)
    EC2-->>Tools: Inbound rules: [port 5000 only]
    
    Tools-->>AgentCore: "Port 22 missing from sg-abc123"
    
    Note over AgentCore: RULE 2: Ask for confirmation<br/>before making changes
    
    AgentCore->>STM: Save diagnosis context<br/>(awaiting confirmation)
    AgentCore-->>ActionAgent: Response: "Port 22 missing. Should I open it?" [HITL]
    ActionAgent-->>Orch: Resolution(text="...", resolution_type="action")
    Orch-->>UI: Resolution object
    
    UI->>UI: Detect [HITL] marker<br/>Render pulsing orange warning
    UI-->>Operator: 🟠 "Port 22 missing. Should I open it?"
    
    Operator->>UI: "Yes"
    UI->>Orch: route_query(Query("Yes"), history)
    Orch->>Haiku: bedrock.converse()
    Haiku-->>Orch: "ALERT"
    Orch->>ActionAgent: resolve(query, history)
    ActionAgent->>AgentCore: invoke_agent_runtime()<br/>(SAME runtimeSessionId)
    
    AgentCore->>STM: Retrieve session state
    STM-->>AgentCore: Context: awaiting confirmation<br/>for fix_ec2_sg(i-0abc123, port=22)
    
    Note over AgentCore: RULE 3: User confirmed<br/>Execute fix tool
    
    AgentCore->>Tools: Agent calls fix_ec2_sg(i-0abc123, 22)
    Tools->>EC2: ec2.authorize_security_group_ingress()<br/>GroupId: sg-abc123<br/>IpProtocol: tcp<br/>FromPort: 22, ToPort: 22<br/>CidrIp: 0.0.0.0/0
    EC2-->>Tools: Success
    
    Tools-->>AgentCore: "Opened port 22 on sg-abc123"
    AgentCore->>STM: Update session state<br/>(action completed)
    AgentCore-->>ActionAgent: Response: "[ACTION] Port 22 opened on sg-abc123"
    ActionAgent-->>Orch: Resolution(text="...", resolution_type="action")
    Orch-->>UI: Resolution object
    UI->>UI: st.write_stream()<br/>Character-by-character typing
    UI-->>Operator: ✅ "[ACTION] Port 22 opened on sg-abc123"
```

---

## 3. Sequential Flow B: Agent Orchestration & Fallback Chain

```mermaid
sequenceDiagram
    autonumber
    participant Operator as 👤 Operator
    participant UI as 🖥️ Streamlit UI
    participant Orch as 🧠 Orchestrator
    participant Haiku as 🤖 Claude Haiku
    participant ActionAgent as ⚡ Action Agent
    participant AgentCore as 🤖 AgentCore Runtime
    participant RAG as 📚 RAG Service
    participant KB as 🧠 Bedrock KB
    participant DDB as 🗄️ DynamoDB

    Operator->>UI: "My billing service is broken"
    UI->>Orch: route_query(Query)
    Orch->>Haiku: bedrock.converse()<br/>Classify intent
    Haiku-->>Orch: "ALERT"
    
    Note over Orch: Tier 1: Try Action Agent
    
    Orch->>ActionAgent: resolve(query)
    ActionAgent->>AgentCore: invoke_agent_runtime()
    
    Note over AgentCore: No matching tool<br/>for "billing service"
    
    AgentCore-->>ActionAgent: Response: "ESCALATE"
    ActionAgent-->>Orch: Resolution(resolution_type="escalated")
    
    Note over Orch: Tier 2: Fallback to RAG<br/>(Historical Knowledge)
    
    Orch->>RAG: resolve(query)
    RAG->>KB: bedrock-agent-runtime.retrieve()<br/>knowledgeBaseId: GGOGUNFQSH<br/>retrievalQuery: {"text": "billing service broken"}
    KB-->>RAG: Results with confidence scores
    
    Note over RAG: Filter results<br/>confidence >= 0.6
    
    alt No high-confidence results
        RAG-->>Orch: Resolution(resolution_type="escalated",<br/>escalate=True)
        
        Note over Orch: Tier 3: Human Escalation
        
        Orch-->>UI: Resolution(escalate=True)
        UI->>DDB: dynamodb.put_item()<br/>ticket_id: uuid<br/>query_text: "billing service broken"<br/>status: "escalated"<br/>urgency: "high"<br/>vectorized: False
        DDB-->>UI: Success
        UI-->>Operator: "Ticket abc12345 created.<br/>Visible in SRE Portal."
    else High-confidence result found
        RAG-->>Orch: Resolution(text="Historical fix...",<br/>resolution_type="rag",<br/>confidence=0.85)
        Orch-->>UI: Resolution object
        UI-->>Operator: "Based on past resolution:<br/>[RAG answer]"
    end
```

---

## 4. Sequential Flow C: Continuous Learning Loop

```mermaid
sequenceDiagram
    autonumber
    participant SRE as 👨‍💻 SRE Engineer
    participant Portal as 🔧 SRE Portal<br/>(sre_portal.py)
    participant DDB as 🗄️ DynamoDB<br/>(CloudOpsTickets)
    participant Learning as 🔄 learning_loop.py
    participant S3 as 📦 S3 Bucket<br/>(resolutions/)
    participant BedrockAgent as 🤖 Bedrock Agent API
    participant KB as 🧠 Knowledge Base
    participant OSS as 🔍 OpenSearch Serverless

    SRE->>Portal: Login as SRE-OnCall-1
    Portal->>DDB: dynamodb.scan()<br/>FilterExpression: status = "escalated"
    DDB-->>Portal: List of open tickets
    Portal-->>SRE: Display tickets sorted by urgency
    
    SRE->>Portal: Select ticket abc12345<br/>Provide resolution text:<br/>"Restart billing-api pod"
    Portal->>DDB: dynamodb.update_item()<br/>ticket_id: abc12345<br/>resolution: "Restart billing-api pod"<br/>status: "closed"<br/>vectorized: False<br/>updated_at: ISO8601
    DDB-->>Portal: Success
    Portal-->>SRE: "Ticket closed successfully"
    
    Note over SRE,Portal: Admin triggers learning sync
    
    SRE->>Portal: Click "Trigger AI Knowledge Sync"<br/>(Admin role only)
    Portal->>Learning: sync_closed_tickets()
    
    Learning->>DDB: dynamodb.scan()<br/>FilterExpression:<br/>status = "closed" AND<br/>vectorized = False
    DDB-->>Learning: List of unvectorized tickets
    
    loop For each ticket
        Learning->>Learning: Format document:<br/>"Issue: {query_text}\n<br/>Resolution: {resolution}"
        Learning->>S3: s3.put_object()<br/>Bucket: resolutions-bucket<br/>Key: resolutions/abc12345.txt<br/>Body: formatted_text
        S3-->>Learning: Success
        
        Learning->>DDB: dynamodb.update_item()<br/>ticket_id: abc12345<br/>vectorized: True
        DDB-->>Learning: Success
    end
    
    Learning->>BedrockAgent: bedrock-agent.start_ingestion_job()<br/>knowledgeBaseId: GGOGUNFQSH<br/>dataSourceId: XYZ123
    BedrockAgent->>S3: Read new resolution files
    S3-->>BedrockAgent: File contents
    BedrockAgent->>BedrockAgent: Generate embeddings<br/>(Titan Embeddings)
    BedrockAgent->>OSS: Index vectors<br/>Collection: kb-collection
    OSS-->>BedrockAgent: Indexing complete
    BedrockAgent-->>Learning: Ingestion job status: COMPLETE
    
    Learning-->>Portal: "Sync complete.<br/>X tickets vectorized."
    Portal-->>SRE: ✅ "AI Knowledge Base updated"
    
    Note over KB,OSS: New resolutions now<br/>searchable in future RAG queries
```

---

## 5. Sequential Flow D: Security Incident Response (Forensic Isolation)

```mermaid
sequenceDiagram
    autonumber
    participant Operator as 👤 Operator
    participant UI as 🖥️ Streamlit UI
    participant Orch as 🧠 Orchestrator
    participant AgentCore as 🤖 AgentCore Runtime
    participant Tools as 🔧 Strands Tools
    participant EC2 as 🖥️ EC2 API
    participant IAM as 🔐 IAM API

    Operator->>UI: "Security breach on i-0xyz789"
    UI->>Orch: route_query(Query)
    Orch->>AgentCore: invoke_agent_runtime()
    
    Note over AgentCore: RULE 13: Security Breach<br/>Propose Forensic Isolation
    
    AgentCore-->>UI: "Detected security incident.<br/>Propose 3-step forensic isolation:<br/>1. Network Quarantine<br/>2. Disk Snapshot<br/>3. IAM Session Revocation<br/>Proceed?" [HITL]
    UI-->>Operator: 🟠 Pulsing warning
    
    Operator->>UI: "Yes"
    UI->>Orch: route_query(Query("Yes"))
    Orch->>AgentCore: invoke_agent_runtime()<br/>(same session)
    
    Note over AgentCore: Step 1: Network Quarantine
    
    AgentCore->>Tools: quarantine_instance(i-0xyz789)
    Tools->>EC2: ec2.describe_instances(i-0xyz789)
    EC2-->>Tools: VPC ID: vpc-abc123
    Tools->>EC2: ec2.describe_security_groups()<br/>Filters: group-name=Quarantine-SG,<br/>vpc-id=vpc-abc123
    
    alt Quarantine-SG exists
        EC2-->>Tools: GroupId: sg-quarantine
    else Create new Quarantine-SG
        Tools->>EC2: ec2.create_security_group()<br/>GroupName: Quarantine-SG<br/>Description: Zero-rule forensic quarantine<br/>VpcId: vpc-abc123
        EC2-->>Tools: GroupId: sg-quarantine
        Tools->>EC2: ec2.revoke_security_group_egress()<br/>GroupId: sg-quarantine<br/>IpProtocol: -1<br/>CidrIp: 0.0.0.0/0
        EC2-->>Tools: Success (all egress removed)
    end
    
    Tools->>EC2: ec2.modify_instance_attribute()<br/>InstanceId: i-0xyz789<br/>Groups: [sg-quarantine]
    EC2-->>Tools: Success
    Tools-->>AgentCore: "Network isolation complete"
    
    Note over AgentCore: Step 2: Disk Snapshot
    
    AgentCore->>Tools: snapshot_for_forensics(i-0xyz789)
    Tools->>EC2: ec2.describe_instances(i-0xyz789)
    EC2-->>Tools: RootDeviceName: /dev/xvda<br/>VolumeId: vol-abc123
    Tools->>EC2: ec2.create_snapshot()<br/>VolumeId: vol-abc123<br/>Description: Forensic Evidence for i-0xyz789
    EC2-->>Tools: SnapshotId: snap-forensic123
    Tools-->>AgentCore: "Evidence preserved: snap-forensic123"
    
    Note over AgentCore: Step 3: IAM Session Revocation
    
    AgentCore->>Tools: revoke_iam_sessions(EC2-Production-Role)
    Tools->>IAM: iam.put_role_policy()<br/>RoleName: EC2-Production-Role<br/>PolicyName: RevokeAllActiveSessions<br/>PolicyDocument: {<br/>  "Effect": "Deny",<br/>  "Action": "*",<br/>  "Resource": "*",<br/>  "Condition": {<br/>    "DateLessThan": {<br/>      "aws:TokenIssueTime": "2099-01-01T00:00:00Z"<br/>    }<br/>  }<br/>}
    IAM-->>Tools: Success
    Tools-->>AgentCore: "All sessions revoked"
    
    AgentCore-->>UI: "✅ Forensic isolation complete:<br/>• Instance i-0xyz789 is network-dark<br/>• Evidence snapshot: snap-forensic123<br/>• All IAM sessions invalidated"
    UI-->>Operator: Display success message
```



---

## 6. AWS Infrastructure Map with VPC Networking

```mermaid
graph TB
    subgraph Internet["🌐 Internet"]
        USERS[👥 Operators & SREs<br/>HTTPS Traffic]
    end

    subgraph Region["AWS Region: us-east-1"]
        subgraph VPC["VPC (Optional for App Runner)"]
            subgraph PublicSubnet["Public Subnet"]
                ALB_UI[⚖️ Application Load Balancer<br/>HTTPS:443 → 8501/8502]
            end
            
            subgraph PrivateSubnet["Private Subnet"]
                APP_RUNNER[📱 AWS App Runner<br/>Streamlit Apps<br/>Auto-scaling]
            end
        end

        subgraph Compute["Compute Services"]
            AGENTCORE_RUNTIME[🤖 Bedrock AgentCore Runtime<br/>Managed Container Service<br/>ARM64 Linux<br/>Auto-scaling · CloudWatch Logs]
        end

        subgraph AI_ML["AI/ML Services"]
            BEDROCK_CONVERSE[🤖 Amazon Bedrock<br/>Converse API<br/>Claude 3.5 Haiku<br/>Model ID: us.anthropic.claude-3-5-haiku]
            BEDROCK_KB[🧠 Bedrock Knowledge Base<br/>ID: GGOGUNFQSH<br/>Hybrid Search (Vector + Keyword)]
            BEDROCK_AGENT_API[🤖 Bedrock Agent API<br/>start_ingestion_job<br/>delete_knowledge_base]
        end

        subgraph Storage["Storage Services"]
            DDB_TABLE[🗄️ DynamoDB Table<br/>CloudOpsTickets<br/>Partition Key: ticket_id<br/>Billing: On-Demand<br/>Encryption: AWS-managed]
            S3_RESOLUTIONS[📦 S3 Bucket<br/>resolutions-bucket<br/>Path: resolutions/*.txt<br/>Versioning: Enabled<br/>Encryption: SSE-S3]
            ECR_REPO[📦 Amazon ECR<br/>Repository: agentcore<br/>Image Tag: latest<br/>Scan on Push: Enabled]
        end

        subgraph Search["Search & Indexing"]
            OSS_COLLECTION[🔍 OpenSearch Serverless<br/>Collection: kb-collection<br/>Engine: 2.x<br/>Capacity: Auto-scaled<br/>Encryption: At-rest + In-transit]
        end

        subgraph CICD["CI/CD Pipeline"]
            CODEBUILD[⚙️ AWS CodeBuild<br/>Build Spec: buildspec.yml<br/>Compute: ARM64<br/>Environment: Amazon Linux 2<br/>Build Timeout: 60 min]
        end

        subgraph Monitoring["Monitoring & Logging"]
            CW_LOGS[📊 CloudWatch Logs<br/>Log Groups:<br/>• /aws/apprunner/streamlit<br/>• /aws/bedrock/agentcore<br/>• /aws/codebuild/agentcore]
            CW_METRICS[📈 CloudWatch Metrics<br/>• AgentCore Invocations<br/>• DynamoDB Read/Write Units<br/>• S3 Request Metrics]
        end

        subgraph IAM_Security["IAM & Security"]
            IAM_AGENTCORE[🔐 IAM Role<br/>AmazonBedrockAgentCoreSDKRuntime<br/>Permissions: EC2, Lambda, S3,<br/>RDS, ASG, EBS, ALB, WAF, DMS,<br/>IAM, SSM, SageMaker, Bedrock, OSS]
            IAM_APPRUNNER[🔐 IAM Role<br/>AppRunnerExecutionRole<br/>Permissions: bedrock-agentcore:*,<br/>bedrock-agent-runtime:Retrieve,<br/>bedrock:InvokeModel,<br/>dynamodb:*, s3:PutObject]
            SECRETS[🔑 AWS Secrets Manager<br/>(Optional)<br/>API Keys · DB Credentials]
        end

        subgraph TargetInfra["Target AWS Infrastructure (Managed by Agent)"]
            TARGET_EC2[🖥️ EC2 Instances<br/>Security Groups<br/>Network Interfaces]
            TARGET_LAMBDA[⚡ Lambda Functions<br/>Concurrency Limits<br/>Throttling Config]
            TARGET_S3[📦 S3 Buckets<br/>Public Access Blocks<br/>Bucket Policies]
            TARGET_RDS[🗄️ RDS Instances<br/>DB Status<br/>Reboot Operations]
            TARGET_ASG[📈 Auto Scaling Groups<br/>Desired Capacity<br/>Min/Max Limits]
            TARGET_EBS[💿 EBS Volumes<br/>Snapshots<br/>Deletion]
            TARGET_ALB[⚖️ ALB/Target Groups<br/>Health Checks<br/>Target Registration]
            TARGET_WAF[🛡️ WAFv2 Web ACLs<br/>IP Sets<br/>Rate Limiting]
            TARGET_DMS[🔄 DMS Tasks<br/>Replication Status<br/>Table Reload]
            TARGET_IAM[🔐 IAM Roles<br/>Inline Policies<br/>Session Revocation]
            TARGET_SSM[📋 SSM Run Command<br/>Shell Script Execution<br/>Command History]
            TARGET_SM[🧪 SageMaker<br/>Domains · Apps<br/>User Profiles]
            TARGET_OSS[🔍 OpenSearch Collections<br/>Deletion Operations]
        end
    end

    %% User Connections
    USERS -->|HTTPS:443| ALB_UI
    ALB_UI -->|HTTP:8501/8502| APP_RUNNER

    %% Application Flow
    APP_RUNNER -->|bedrock.converse| BEDROCK_CONVERSE
    APP_RUNNER -->|invoke_agent_runtime| AGENTCORE_RUNTIME
    APP_RUNNER -->|bedrock-agent-runtime.retrieve| BEDROCK_KB
    APP_RUNNER -->|dynamodb.put_item/scan/update_item| DDB_TABLE
    APP_RUNNER -->|s3.put_object| S3_RESOLUTIONS
    APP_RUNNER -->|bedrock-agent.start_ingestion_job| BEDROCK_AGENT_API

    %% AgentCore Connections
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_EC2
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_LAMBDA
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_S3
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_RDS
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_ASG
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_EBS
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_ALB
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_WAF
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_DMS
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_IAM
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_SSM
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_SM
    AGENTCORE_RUNTIME -->|boto3 API Calls| TARGET_OSS

    %% Knowledge Base Flow
    BEDROCK_KB -->|Query Vector Index| OSS_COLLECTION
    S3_RESOLUTIONS -->|Data Source| BEDROCK_KB
    BEDROCK_AGENT_API -->|Trigger Re-index| OSS_COLLECTION

    %% CI/CD Flow
    CODEBUILD -->|Build ARM64 Image| ECR_REPO
    ECR_REPO -->|Pull Image| AGENTCORE_RUNTIME

    %% Monitoring
    APP_RUNNER -->|Stream Logs| CW_LOGS
    AGENTCORE_RUNTIME -->|Stream Logs| CW_LOGS
    CODEBUILD -->|Build Logs| CW_LOGS
    APP_RUNNER -->|Emit Metrics| CW_METRICS
    AGENTCORE_RUNTIME -->|Emit Metrics| CW_METRICS
    DDB_TABLE -->|Emit Metrics| CW_METRICS

    %% IAM Associations
    AGENTCORE_RUNTIME -.->|Assumes| IAM_AGENTCORE
    APP_RUNNER -.->|Assumes| IAM_APPRUNNER
    APP_RUNNER -.->|Read Secrets| SECRETS

    %% Styling
    classDef internet fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef compute fill:#4ecdc4,stroke:#0a9396,color:#000
    classDef ai fill:#a8dadc,stroke:#457b9d,color:#000
    classDef storage fill:#457b9d,stroke:#1d3557,color:#fff
    classDef search fill:#81b29a,stroke:#3d5a80,color:#fff
    classDef cicd fill:#f4a261,stroke:#e76f51,color:#000
    classDef monitoring fill:#e9c46a,stroke:#f77f00,color:#000
    classDef security fill:#e63946,stroke:#a4161a,color:#fff
    classDef target fill:#ff9f1c,stroke:#e07a5f,color:#000
    classDef network fill:#95e1d3,stroke:#38a3a5,color:#000

    class USERS internet
    class APP_RUNNER,AGENTCORE_RUNTIME compute
    class BEDROCK_CONVERSE,BEDROCK_KB,BEDROCK_AGENT_API ai
    class DDB_TABLE,S3_RESOLUTIONS,ECR_REPO storage
    class OSS_COLLECTION search
    class CODEBUILD cicd
    class CW_LOGS,CW_METRICS monitoring
    class IAM_AGENTCORE,IAM_APPRUNNER,SECRETS security
    class TARGET_EC2,TARGET_LAMBDA,TARGET_S3,TARGET_RDS,TARGET_ASG,TARGET_EBS,TARGET_ALB,TARGET_WAF,TARGET_DMS,TARGET_IAM,TARGET_SSM,TARGET_SM,TARGET_OSS target
    class ALB_UI,PublicSubnet,PrivateSubnet network
```

---

## 7. Data Flow: HITL Confirmation with STM Memory

```mermaid
flowchart TD
    A[👤 Operator: SSH down on i-0abc123] --> B[🖥️ Streamlit UI]
    B --> C{🧠 Orchestrator<br/>Classify Intent}
    C -->|ALERT| D[⚡ Action Agent]
    
    D --> E[🤖 AgentCore Runtime<br/>invoke_agent_runtime<br/>runtimeSessionId: demo-operator-00000000000000000000]
    
    E --> F[💾 STM Memory<br/>Load session context]
    F -->|No prior context| G[🔧 Strands Agent<br/>System Prompt + 25 Tools]
    
    G --> H{RULE 1: Diagnose First}
    H --> I[🔍 analyze_ec2_sg<br/>instance_id: i-0abc123]
    
    I --> J[☁️ EC2 API<br/>describe_instances<br/>describe_security_groups]
    J --> K[📊 Result: Port 22 missing<br/>from sg-abc123]
    
    K --> L{RULE 2: Ask Confirmation}
    L --> M[💾 STM Memory<br/>Save diagnosis context:<br/>- instance_id: i-0abc123<br/>- sg_id: sg-abc123<br/>- missing_port: 22<br/>- awaiting_confirmation: true]
    
    M --> N[📤 Response to UI:<br/>Port 22 missing. Should I open it? HITL]
    N --> O[🖥️ UI Detects HITL<br/>Renders pulsing orange warning]
    O --> P[👤 Operator: Yes]
    
    P --> Q[🖥️ Streamlit UI<br/>New query with history]
    Q --> R[⚡ Action Agent<br/>SAME runtimeSessionId]
    
    R --> S[🤖 AgentCore Runtime<br/>invoke_agent_runtime<br/>runtimeSessionId: demo-operator-00000000000000000000]
    
    S --> T[💾 STM Memory<br/>Retrieve session context]
    T -->|Context found:<br/>awaiting_confirmation: true<br/>missing_port: 22| U[🔧 Strands Agent<br/>Recalls diagnosis]
    
    U --> V{RULE 3: User Confirmed<br/>Execute Fix}
    V --> W[🔧 fix_ec2_sg<br/>instance_id: i-0abc123<br/>port: 22]
    
    W --> X[☁️ EC2 API<br/>authorize_security_group_ingress<br/>GroupId: sg-abc123<br/>IpProtocol: tcp<br/>FromPort: 22, ToPort: 22<br/>CidrIp: 0.0.0.0/0]
    
    X --> Y[✅ Success]
    Y --> Z[💾 STM Memory<br/>Update session:<br/>- action_completed: true<br/>- result: Port 22 opened]
    
    Z --> AA[📤 Response to UI:<br/>ACTION Port 22 opened on sg-abc123]
    AA --> AB[🖥️ UI: st.write_stream<br/>Character-by-character typing]
    AB --> AC[👤 Operator: ✅ Resolution Complete]
    
    style A fill:#ff6b6b,color:#fff
    style F fill:#457b9d,color:#fff
    style M fill:#457b9d,color:#fff
    style T fill:#457b9d,color:#fff
    style Z fill:#457b9d,color:#fff
    style O fill:#f4a261,color:#000
    style AC fill:#81b29a,color:#fff
```

---

## 8. AgentCore Deployment Pipeline (Detailed)

```mermaid
flowchart LR
    subgraph DevMachine["💻 Developer Machine"]
        SRC[📁 Source Code<br/>src/agentcore_entrypoint.py<br/>25 @tool functions<br/>requirements.txt]
        CLI[⚙️ AgentCore CLI<br/>bedrock-agentcore-starter-toolkit]
    end

    subgraph ConfigPhase["1️⃣ Configuration Phase"]
        CMD_CONFIG[$ agentcore configure<br/>--entrypoint src/agentcore_entrypoint.py<br/>--non-interactive]
        GEN_YAML[📄 .bedrock_agentcore.yaml<br/>Generated Config]
        GEN_DOCKER[🐳 .bedrock_agentcore/<br/>src_agentcore_entrypoint/<br/>Dockerfile<br/>ARM64 base image]
    end

    subgraph DeployPhase["2️⃣ Deployment Phase"]
        CMD_DEPLOY[$ agentcore deploy]
        ZIP[📦 Zip Source Code<br/>Include: src/, requirements.txt<br/>Exclude: venv/, .git/]
        S3_UPLOAD[📤 Upload to S3<br/>Bucket: agentcore-builds-XXXXX<br/>Key: src_agentcore_entrypoint.zip]
    end

    subgraph BuildPhase["3️⃣ Build Phase (AWS CodeBuild)"]
        CB_START[⚙️ CodeBuild Project<br/>agentcore-build-XXXXX<br/>Compute: ARM64<br/>Environment: Amazon Linux 2]
        CB_DOWNLOAD[📥 Download from S3<br/>Extract source code]
        CB_BUILD[🔨 Docker Build<br/>docker build -t agentcore:latest<br/>--platform linux/arm64<br/>Install Python deps<br/>Copy @tool functions]
        CB_PUSH[📤 Push to ECR<br/>Repository: agentcore<br/>Tag: latest]
    end

    subgraph RuntimePhase["4️⃣ Runtime Creation"]
        CREATE_RUNTIME[🤖 Create AgentCore Runtime<br/>bedrock-agentcore.create_agent_runtime<br/>Image: ECR URI<br/>Compute: Managed ARM64<br/>Memory: 2048 MB<br/>Timeout: 300s]
        CREATE_STM[💾 Create STM Memory<br/>bedrock-agentcore.create_memory<br/>Type: Short-Term Memory<br/>Retention: 30 days<br/>Session Key: runtimeSessionId]
        LINK[🔗 Link Memory to Runtime<br/>Associate STM with Agent]
        ARN[📋 Agent ARN Returned<br/>arn:aws:bedrock-agentcore:us-east-1:ACCOUNT:runtime/src_agentcore_entrypoint-XXXXX]
    end

    subgraph InvokePhase["5️⃣ Invocation"]
        CMD_INVOKE[$ agentcore invoke<br/>'{"prompt":"Hello"}']
        INVOKE_API[📞 invoke_agent_runtime<br/>agentRuntimeArn: ARN<br/>runtimeSessionId: test-session<br/>payload: JSON]
        CONTAINER[🐳 Container Execution<br/>Load Strands Agent<br/>Execute @tool functions<br/>Return response]
        RESPONSE[📤 Response<br/>{"response": "..."}]
    end

    subgraph Monitoring["6️⃣ Monitoring"]
        CW[📊 CloudWatch Logs<br/>/aws/bedrock/agentcore/XXXXX<br/>Tool invocations<br/>Errors · Latency]
    end

    %% Flow
    SRC --> CLI
    CLI --> CMD_CONFIG
    CMD_CONFIG --> GEN_YAML
    CMD_CONFIG --> GEN_DOCKER
    
    GEN_YAML --> CMD_DEPLOY
    GEN_DOCKER --> CMD_DEPLOY
    CMD_DEPLOY --> ZIP
    ZIP --> S3_UPLOAD
    
    S3_UPLOAD --> CB_START
    CB_START --> CB_DOWNLOAD
    CB_DOWNLOAD --> CB_BUILD
    CB_BUILD --> CB_PUSH
    
    CB_PUSH --> CREATE_RUNTIME
    CREATE_RUNTIME --> CREATE_STM
    CREATE_STM --> LINK
    LINK --> ARN
    
    ARN --> CMD_INVOKE
    CMD_INVOKE --> INVOKE_API
    INVOKE_API --> CONTAINER
    CONTAINER --> RESPONSE
    
    CONTAINER --> CW

    %% Styling
    classDef dev fill:#4ecdc4,stroke:#0a9396,color:#000
    classDef config fill:#95e1d3,stroke:#38a3a5,color:#000
    classDef deploy fill:#f4a261,stroke:#e76f51,color:#000
    classDef build fill:#e9c46a,stroke:#f77f00,color:#000
    classDef runtime fill:#e94560,stroke:#8b0000,color:#fff
    classDef invoke fill:#81b29a,stroke:#3d5a80,color:#fff
    classDef monitor fill:#a8dadc,stroke:#457b9d,color:#000

    class SRC,CLI dev
    class CMD_CONFIG,GEN_YAML,GEN_DOCKER config
    class CMD_DEPLOY,ZIP,S3_UPLOAD deploy
    class CB_START,CB_DOWNLOAD,CB_BUILD,CB_PUSH build
    class CREATE_RUNTIME,CREATE_STM,LINK,ARN runtime
    class CMD_INVOKE,INVOKE_API,CONTAINER,RESPONSE invoke
    class CW monitor
```

---

## 9. Arrow Annotations: Specific Actions & Protocols

### Key Connection Types

| Arrow Label | Protocol/Action | Description |
|-------------|----------------|-------------|
| `bedrock.converse()` | HTTPS REST API | Bedrock Converse API for Claude Haiku intent classification |
| `invoke_agent_runtime()` | HTTPS REST API | AgentCore Runtime invocation with session management |
| `bedrock-agent-runtime.retrieve()` | HTTPS REST API | Knowledge Base retrieval for RAG queries |
| `dynamodb.put_item()` | HTTPS REST API | DynamoDB write operation for ticket creation |
| `dynamodb.scan()` | HTTPS REST API | DynamoDB scan for ticket listing |
| `dynamodb.update_item()` | HTTPS REST API | DynamoDB update for ticket status/resolution |
| `s3.put_object()` | HTTPS REST API | S3 upload for resolution documents |
| `bedrock-agent.start_ingestion_job()` | HTTPS REST API | Trigger Knowledge Base re-indexing |
| `ec2.describe_instances()` | HTTPS REST API | EC2 API call to fetch instance details |
| `ec2.authorize_security_group_ingress()` | HTTPS REST API | EC2 API call to open security group port |
| `lambda.get_function_concurrency()` | HTTPS REST API | Lambda API call to check concurrency limits |
| `lambda.put_function_concurrency()` | HTTPS REST API | Lambda API call to set concurrency limits |
| `rds.describe_db_instances()` | HTTPS REST API | RDS API call to check database status |
| `rds.reboot_db_instance()` | HTTPS REST API | RDS API call to reboot database |
| `autoscaling.describe_auto_scaling_groups()` | HTTPS REST API | ASG API call to check capacity |
| `autoscaling.set_desired_capacity()` | HTTPS REST API | ASG API call to scale capacity |
| `elbv2.describe_target_health()` | HTTPS REST API | ALB API call to check target health |
| `ssm.send_command()` | HTTPS REST API | SSM API call to execute shell scripts |
| `wafv2.get_sampled_requests()` | HTTPS REST API | WAF API call to analyze traffic patterns |
| `dms.describe_replication_tasks()` | HTTPS REST API | DMS API call to check migration status |
| `dms.reload_tables()` | HTTPS REST API | DMS API call to reload specific table |
| `iam.put_role_policy()` | HTTPS REST API | IAM API call to revoke sessions |
| `sagemaker.list_user_profiles()` | HTTPS REST API | SageMaker API call to check dependencies |
| `sagemaker.delete_domain()` | HTTPS REST API | SageMaker API call to delete domain |

### Synchronous vs Asynchronous

| Communication Type | Pattern | Example |
|-------------------|---------|---------|
| **Synchronous** | Request → Wait → Response | `invoke_agent_runtime()` blocks until agent completes |
| **Synchronous** | Request → Wait → Response | `bedrock.converse()` blocks until classification complete |
| **Synchronous** | Request → Wait → Response | All boto3 EC2/Lambda/RDS API calls block until AWS responds |
| **Asynchronous** | Trigger → Return Immediately | `bedrock-agent.start_ingestion_job()` returns job ID, indexing happens in background |
| **Asynchronous** | Trigger → Return Immediately | `ssm.send_command()` returns command ID, execution happens asynchronously |
| **Streaming** | Request → Stream Chunks | `st.write_stream()` in Streamlit for character-by-character typing effect |

---

## 10. Public vs Private Zones

```mermaid
graph TB
    subgraph PublicZone["🌐 Public Zone (Internet-Facing)"]
        INTERNET[Internet Users<br/>Operators · SREs]
        ALB[Application Load Balancer<br/>HTTPS:443<br/>SSL/TLS Termination]
    end

    subgraph PrivateZone["🔒 Private Zone (AWS Internal)"]
        subgraph AppTier["Application Tier"]
            STREAMLIT[Streamlit Apps<br/>App Runner<br/>No Public IP]
        end

        subgraph AgentTier["Agent Tier"]
            AGENTCORE[AgentCore Runtime<br/>Managed Service<br/>Private Endpoints]
        end

        subgraph DataTier["Data Tier"]
            DDB[DynamoDB<br/>VPC Endpoints]
            S3[S3<br/>VPC Endpoints]
            KB[Bedrock KB<br/>Private API]
            OSS[OpenSearch Serverless<br/>Private Collections]
        end

        subgraph TargetTier["Target Infrastructure"]
            EC2[EC2 Instances<br/>Private Subnets]
            RDS[RDS Instances<br/>Private Subnets]
            LAMBDA[Lambda Functions<br/>VPC-attached]
        end
    end

    INTERNET -->|HTTPS:443| ALB
    ALB -->|HTTP:8501/8502<br/>Private Network| STREAMLIT
    STREAMLIT -->|AWS PrivateLink| AGENTCORE
    STREAMLIT -->|VPC Endpoint| DDB
    STREAMLIT -->|VPC Endpoint| S3
    STREAMLIT -->|AWS PrivateLink| KB
    AGENTCORE -->|AWS API Calls<br/>Private Network| EC2
    AGENTCORE -->|AWS API Calls<br/>Private Network| RDS
    AGENTCORE -->|AWS API Calls<br/>Private Network| LAMBDA
    KB -->|Private Connection| OSS

    classDef public fill:#ff6b6b,stroke:#c92a2a,color:#fff
    classDef private fill:#457b9d,stroke:#1d3557,color:#fff
    classDef data fill:#81b29a,stroke:#3d5a80,color:#fff
    classDef target fill:#f4a261,stroke:#e76f51,color:#000

    class INTERNET,ALB public
    class STREAMLIT,AGENTCORE private
    class DDB,S3,KB,OSS data
    class EC2,RDS,LAMBDA target
```

---

## 11. Standard AWS Naming Conventions Used

| Resource Type | Naming Convention | Example |
|--------------|-------------------|---------|
| **DynamoDB Table** | PascalCase | `CloudOpsTickets` |
| **S3 Bucket** | kebab-case | `resolutions-bucket-us-east-1-741448928336` |
| **ECR Repository** | kebab-case | `agentcore` |
| **IAM Role** | PascalCase with Service Prefix | `AmazonBedrockAgentCoreSDKRuntime-us-east-1-XXXXX` |
| **Lambda Function** | kebab-case | `learning-loop-sync` |
| **CloudWatch Log Group** | Path-style with service prefix | `/aws/bedrock/agentcore/src_agentcore_entrypoint` |
| **Security Group** | PascalCase with descriptive suffix | `Quarantine-SG` |
| **Knowledge Base** | Alphanumeric ID | `GGOGUNFQSH` |
| **OpenSearch Collection** | kebab-case | `kb-collection` |
| **CodeBuild Project** | kebab-case with suffix | `agentcore-build-eWsFZM3S6Y` |
| **AgentCore Runtime ARN** | AWS ARN format | `arn:aws:bedrock-agentcore:us-east-1:741448928336:runtime/src_agentcore_entrypoint-eWsFZM3S6Y` |

---

## Summary

These diagrams provide:

1. **Global Architecture**: Complete system overview with all AWS services, networking, and data flows
2. **Sequential Flows**: Detailed step-by-step interactions for:
   - Query resolution (happy path with HITL)
   - Agent orchestration and fallback chain
   - Continuous learning loop
   - Security incident response
3. **Infrastructure Map**: VPC networking, public/private zones, and service connectivity
4. **Data Flow**: HITL confirmation with STM memory persistence
5. **Deployment Pipeline**: Complete AgentCore deployment from source to runtime
6. **Arrow Annotations**: Every connection labeled with specific AWS API calls and protocols
7. **Synchronous vs Asynchronous**: Clear distinction between blocking calls and event-driven triggers
8. **AWS Naming Conventions**: Standard naming patterns for all resources

All diagrams use Mermaid.js syntax and can be rendered in any Mermaid-compatible viewer (GitHub, VS Code, Mermaid Live Editor, etc.).
