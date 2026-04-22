flowchart LR
    %% Core Autonomous SRE Architecture

    OP(["👤 CloudOps Operator"])

    subgraph AWS [AWS Cloud]
      direction LR
      subgraph REGION [Region: us-east-1]
        direction LR

        R53["Amazon Route 53"]
        ACM["AWS Certificate Manager"]

        APP["🖥️ Streamlit Command Center<br>app.py"]

        BEDROCK_RT["⚙️ Amazon Bedrock Runtime<br>Claude 3.5 Haiku"]
        ORCH["🧠 Master Orchestrator<br>src/agents/orchestrator.py"]

        ACTION["🤖 ActionAgent Client<br>src/agents/action_agent.py"]
        AGENTCORE["⚙️ Bedrock AgentCore Runtime<br>25-tool SRE Agent"]
        TOOLS["🧰 AWS Remediation Tools<br>EC2 | Lambda | S3 | RDS | ASG | IAM | WAF"]

        RAG["🔎 RAG Service<br>src/services/rag_service.py"]
        KB["📚 Bedrock Knowledge Base"]
        OSS[("🧠 Amazon OpenSearch Serverless<br>Vector Index")]
      end
    end

    %% Entry path
    OP --> R53
    ACM -.TLS.-> R53
    R53 --> APP

    %% Routing
    APP --> ORCH
    ORCH <--> BEDROCK_RT

    %% ALERT path
    ORCH -->|ALERT| ACTION
    ACTION --> AGENTCORE
    AGENTCORE <--> TOOLS
    AGENTCORE -->|propose/execute fix| APP

    %% KNOWLEDGE path
    ORCH -->|KNOWLEDGE| RAG
    RAG <--> KB
    KB <--> OSS
    RAG -->|answer/docs| APP

    %% Styling
    classDef app fill:#eff6ff,stroke:#2563eb,stroke-width:1px;
    classDef ai fill:#f5f3ff,stroke:#7c3aed,stroke-width:1px;
    classDef ops fill:#fff7ed,stroke:#ea580c,stroke-width:1px;

    class APP app;
    class ORCH,BEDROCK_RT,ACTION,AGENTCORE,RAG,KB,OSS ai;
    class R53,ACM,TOOLS ops;
