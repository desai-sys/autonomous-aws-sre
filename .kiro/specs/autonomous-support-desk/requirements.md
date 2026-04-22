# Requirements Document

## Introduction

The Autonomous Support Desk is an agentic AI-powered application designed to autonomously resolve customer support issues without human intervention for Tier-1 and standard Tier-2 queries. The system leverages local vector databases (ChromaDB) and LLM-powered agents to provide intelligent customer support automation, drastically reducing Mean Time to Resolution (MTTR) and operational costs. The system includes four core modules: a Retrieval-Augmented Generation (RAG) chatbot for instant query resolution, workflow-triggering action agents for executing business logic, automatic ticket triage for escalation, and a continuous learning loop that improves system performance over time.

## Glossary

- **Support_Desk**: The complete autonomous customer support system
- **RAG_Chatbot**: Retrieval-Augmented Generation chatbot that uses semantic search to answer queries
- **ChromaDB**: Local vector database storing embedded historical support data
- **Action_Agent**: Autonomous agent that executes business logic operations via MCP tools
- **MCP_Server**: Model Context Protocol server exposing Python functions as tools for agents
- **Ticket_Database**: Local SQLite database storing escalated support tickets
- **Triage_System**: Component that categorizes and routes support requests
- **Learning_Loop**: System that extracts knowledge from resolved tickets and updates the knowledge base
- **Embedding_Model**: Local Hugging Face model that converts text to vector embeddings
- **Dashboard**: Streamlit-based UI displaying system metrics and ticket status
- **Query**: Customer support request or question
- **Ticket**: Escalated support issue requiring human intervention
- **Resolution**: Complete answer or action that resolves a customer query
- **MTTR**: Mean Time to Resolution - average time to resolve support issues
- **Deflection_Rate**: Percentage of queries resolved without human intervention

## Requirements

### Requirement 1: RAG-Based Query Resolution

**User Story:** As a customer, I want instant answers to my support questions from historical knowledge, so that I can resolve my issues without waiting for human agents.

#### Acceptance Criteria

1. WHEN a Query is received, THE RAG_Chatbot SHALL retrieve semantically similar historical resolutions from ChromaDB
2. WHEN relevant historical resolutions are found, THE RAG_Chatbot SHALL generate a contextual response using the retrieved knowledge
3. THE RAG_Chatbot SHALL return responses within 3 seconds for 95% of queries
4. WHEN no relevant historical resolutions are found with confidence above 0.7, THE RAG_Chatbot SHALL escalate the Query to the Triage_System
5. THE RAG_Chatbot SHALL log all query-response pairs with confidence scores to the Ticket_Database

### Requirement 2: Local Vector Database Management

**User Story:** As a system administrator, I want all embeddings stored locally in ChromaDB, so that the system operates without external dependencies during testing and initial deployment.

#### Acceptance Criteria

1. THE Support_Desk SHALL initialize ChromaDB in the data/ directory on first startup
2. THE Support_Desk SHALL use a local Embedding_Model from Hugging Face Hub for generating vector embeddings
3. WHEN historical support data is provided, THE Support_Desk SHALL embed and store it in ChromaDB with metadata including resolution_id, timestamp, and category
4. THE ChromaDB SHALL support semantic search queries returning top-k results with similarity scores
5. THE Support_Desk SHALL persist all ChromaDB data locally without requiring network connectivity

### Requirement 3: Autonomous Action Execution

**User Story:** As a customer, I want the system to automatically execute common support actions like password resets or refund processing, so that my issues are resolved immediately without human intervention.

#### Acceptance Criteria

1. WHEN a Query requires an executable action, THE Action_Agent SHALL identify the appropriate MCP tool to invoke
2. THE Action_Agent SHALL execute business logic operations via the MCP_Server including password resets, refund processing, and account updates
3. WHEN an action is executed successfully, THE Action_Agent SHALL return a confirmation message to the customer
4. IF an action execution fails, THEN THE Action_Agent SHALL log the error and escalate to the Triage_System
5. THE Action_Agent SHALL validate all action parameters before execution to prevent invalid operations

### Requirement 4: MCP Tool Server Implementation

**User Story:** As a developer, I want standardized tool interfaces via MCP, so that agents can reliably execute business logic operations.

#### Acceptance Criteria

1. THE MCP_Server SHALL expose ticketing operations as callable tools in src/mcp/mcp_ticketing_server.py
2. THE MCP_Server SHALL provide tools for creating tickets, updating ticket status, and retrieving ticket information
3. WHEN a tool is invoked, THE MCP_Server SHALL validate input parameters using Pydantic models
4. THE MCP_Server SHALL return structured responses with success status and result data
5. THE MCP_Server SHALL log all tool invocations with timestamps and parameters to the Ticket_Database

### Requirement 5: Automatic Ticket Triage and Escalation

**User Story:** As a support manager, I want complex issues automatically categorized and escalated to human agents, so that critical problems receive appropriate attention.

#### Acceptance Criteria

1. WHEN a Query cannot be resolved by the RAG_Chatbot or Action_Agent, THE Triage_System SHALL create a Ticket in the Ticket_Database
2. THE Triage_System SHALL categorize each Ticket by urgency level (low, medium, high, critical) based on query content and customer context
3. THE Triage_System SHALL assign each Ticket a unique identifier and timestamp
4. THE Triage_System SHALL store Ticket metadata including customer_id, query_text, category, urgency, and status
5. WHEN a Ticket is created, THE Triage_System SHALL notify the Dashboard for human agent review

### Requirement 6: SQLite Ticket Database

**User Story:** As a system administrator, I want all escalated tickets stored in a local SQLite database, so that the system maintains a complete audit trail without external database dependencies.

#### Acceptance Criteria

1. THE Ticket_Database SHALL be implemented using SQLite3 and stored in the data/ directory
2. THE Ticket_Database SHALL maintain tables for tickets, resolutions, and query logs
3. THE Ticket_Database SHALL support CRUD operations for ticket management
4. THE Ticket_Database SHALL enforce schema constraints including non-null ticket_id and timestamps
5. THE Ticket_Database SHALL support concurrent read operations for the Dashboard and Learning_Loop

### Requirement 7: Continuous Learning Loop

**User Story:** As a business owner, I want the system to automatically learn from resolved tickets, so that resolution quality improves over time and operational costs decrease.

#### Acceptance Criteria

1. WHEN a Ticket status changes to "resolved", THE Learning_Loop SHALL extract the resolution steps and outcome
2. THE Learning_Loop SHALL generate embeddings for the resolved Ticket using the Embedding_Model
3. THE Learning_Loop SHALL store the embedded resolution in ChromaDB with metadata linking to the original Ticket
4. THE Learning_Loop SHALL execute automatically every 24 hours to process all newly resolved tickets
5. THE Learning_Loop SHALL log the number of resolutions added to ChromaDB in each execution cycle

### Requirement 8: Agent Routing and Orchestration

**User Story:** As a system architect, I want intelligent routing logic that determines whether to use RAG, execute actions, or escalate tickets, so that queries are handled by the most appropriate component.

#### Acceptance Criteria

1. WHEN a Query is received, THE Support_Desk SHALL analyze the query intent and route to the appropriate handler
2. THE Support_Desk SHALL attempt RAG_Chatbot resolution first for informational queries
3. WHEN a Query contains action keywords (reset, refund, cancel), THE Support_Desk SHALL route to the Action_Agent
4. THE Support_Desk SHALL escalate to the Triage_System only after RAG and action resolution attempts fail
5. THE Support_Desk SHALL maintain routing decision logs for performance analysis

### Requirement 9: Streamlit Dashboard and Metrics

**User Story:** As a support manager, I want a real-time dashboard showing system performance metrics, so that I can monitor MTTR, deflection rates, and ticket volumes.

#### Acceptance Criteria

1. THE Dashboard SHALL display current MTTR calculated from resolved ticket timestamps
2. THE Dashboard SHALL display Deflection_Rate as the percentage of queries resolved without human intervention
3. THE Dashboard SHALL show active ticket counts by urgency level
4. THE Dashboard SHALL provide a ticket detail view for human agents to review and resolve escalated issues
5. THE Dashboard SHALL refresh metrics automatically every 30 seconds

### Requirement 10: FastAPI Backend Services

**User Story:** As a frontend developer, I want RESTful API endpoints for all support desk operations, so that the UI can interact with backend services consistently.

#### Acceptance Criteria

1. THE Support_Desk SHALL expose a POST /query endpoint that accepts customer queries and returns resolutions
2. THE Support_Desk SHALL expose a GET /tickets endpoint that returns all tickets with optional filtering by status and urgency
3. THE Support_Desk SHALL expose a PUT /tickets/{ticket_id} endpoint for updating ticket status and adding resolutions
4. THE Support_Desk SHALL expose a GET /metrics endpoint that returns current MTTR and Deflection_Rate
5. THE Support_Desk SHALL validate all API requests using Pydantic models and return appropriate HTTP status codes

### Requirement 11: Local Model Inference

**User Story:** As a system administrator, I want all AI model inference to run locally using Hugging Face models, so that the system operates without external API dependencies during testing.

#### Acceptance Criteria

1. THE Support_Desk SHALL load the Embedding_Model from Hugging Face Hub on startup
2. THE Support_Desk SHALL use ONNX Runtime for optimized local inference when available
3. THE Embedding_Model SHALL generate embeddings with dimensionality between 384 and 768
4. THE Support_Desk SHALL cache loaded models in memory to avoid repeated loading overhead
5. WHEN a model fails to load, THE Support_Desk SHALL log the error and fail startup with a descriptive message

### Requirement 12: Data Validation and Schema Management

**User Story:** As a developer, I want all data structures validated using Pydantic models, so that the system maintains data integrity and catches errors early.

#### Acceptance Criteria

1. THE Support_Desk SHALL define Pydantic models for Query, Ticket, Resolution, and Metric entities
2. THE Support_Desk SHALL validate all incoming API requests against the appropriate Pydantic model
3. WHEN validation fails, THE Support_Desk SHALL return a 422 status code with detailed error messages
4. THE Support_Desk SHALL use Pydantic models for serializing database records to API responses
5. THE Support_Desk SHALL maintain model definitions in src/models/ directory

### Requirement 13: Testing and Quality Assurance

**User Story:** As a developer, I want comprehensive pytest coverage for all components, so that the system is reliable and regressions are caught early.

#### Acceptance Criteria

1. THE Support_Desk SHALL include pytest test files in tests/ directory mirroring the src/ structure
2. THE Support_Desk SHALL achieve minimum 80% code coverage for core business logic
3. THE Support_Desk SHALL include unit tests for RAG_Chatbot, Action_Agent, Triage_System, and Learning_Loop
4. THE Support_Desk SHALL include integration tests for API endpoints and database operations
5. THE Support_Desk SHALL include property-based tests for the Learning_Loop round-trip (ticket → embedding → retrieval)

### Requirement 14: Zero Infrastructure Bloat

**User Story:** As a developer, I want the system to run entirely locally without Docker, Kubernetes, or OpenTelemetry, so that I can rapidly iterate during development.

#### Acceptance Criteria

1. THE Support_Desk SHALL execute all components using only Python 3.10+ and pip-installed dependencies
2. THE Support_Desk SHALL store all persistent data in the data/ directory without requiring external databases
3. THE Support_Desk SHALL start all services (FastAPI, Streamlit) using simple Python commands
4. THE Support_Desk SHALL not require container orchestration or service mesh technologies
5. THE Support_Desk SHALL document all startup commands in README.md for local execution

### Requirement 15: Configuration and Environment Management

**User Story:** As a system administrator, I want centralized configuration management, so that I can easily adjust system parameters without code changes.

#### Acceptance Criteria

1. THE Support_Desk SHALL load configuration from a .env file for API keys and model names
2. THE Support_Desk SHALL provide default configuration values for all optional parameters
3. THE Support_Desk SHALL validate required configuration parameters on startup
4. WHEN required configuration is missing, THE Support_Desk SHALL fail startup with a descriptive error message
5. THE Support_Desk SHALL support configuration overrides via environment variables
