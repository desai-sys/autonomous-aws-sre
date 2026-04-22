# Implementation Plan: Autonomous Support Desk

## Overview

This implementation plan breaks down the Autonomous Support Desk into sequential, incremental coding tasks. The system will be built in six phases: Foundation (data layer), Knowledge Base (RAG), Agent Tooling, Orchestration & API, Continuous Learning, and Presentation. Each task builds on previous work, with checkpoints to validate functionality before proceeding.

The implementation uses Python 3.10+ with local execution (no Docker/Kubernetes), SQLite for ticket storage, ChromaDB for vector search, Hugging Face models for embeddings, FastAPI for the backend, and Streamlit for the dashboard.

## Tasks

### Phase 1: Foundation - Data Layer Setup

- [x] 1. Initialize project data directory and SQLite database schema
  - Create `data/` directory structure
  - Implement SQLite schema in `src/utils/db_init.py` with tables: tickets, query_logs, resolutions, customers
  - Add indexes for performance (status, urgency, created_at, embedded)
  - Create database initialization function that runs on first startup
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 14.2_

- [ ]* 1.1 Write unit tests for database initialization
  - Test schema creation and constraint enforcement
  - Test index creation
  - _Requirements: 6.4, 13.1, 13.4_

- [x] 2. Create Pydantic data models
  - [x] 2.1 Implement core models in `src/models/`
    - Create `query.py` with Query and Resolution models
    - Create `ticket.py` with Ticket and TicketUpdate models
    - Create `metrics.py` with Metrics model
    - Add validation rules (field constraints, regex patterns)
    - _Requirements: 12.1, 12.2, 12.5_
  
  - [ ]* 2.2 Write unit tests for Pydantic models
    - Test validation rules and edge cases
    - Test serialization/deserialization
    - _Requirements: 12.2, 12.3, 13.1_

- [x] 3. Implement MCP Ticketing Server
  - [x] 3.1 Create MCP server in `src/mcp/mcp_ticketing_server.py`
    - Use fastmcp library to create server instance
    - Implement `create_ticket` tool with parameter validation
    - Implement `update_ticket_status` tool
    - Implement `get_ticket` tool
    - Add database connection helper function
    - Add error handling for database operations
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_
  
  - [ ]* 3.2 Write unit tests for MCP tools
    - Test ticket creation with valid/invalid parameters
    - Test ticket updates and retrieval
    - Test error handling for missing tickets
    - _Requirements: 4.3, 4.4, 13.1, 13.4_

- [x] 4. Checkpoint - Validate data layer
  - Run database initialization
  - Test MCP tools manually or via pytest
  - Ensure all tests pass, ask the user if questions arise

### Phase 2: Knowledge Base - RAG Implementation

- [ ] 5. Set up ChromaDB and embedding service
  - [x] 5.1 Implement embedding service in `src/services/embedding_service.py`
    - Create EmbeddingService class with Hugging Face model loading
    - Implement `load_model()` method with sentence-transformers/all-MiniLM-L6-v2
    - Implement `embed()` method for single text embedding
    - Implement `embed_batch()` method for batch processing
    - Add ONNX Runtime optimization (optional fallback)
    - Add model caching to avoid repeated loading
    - _Requirements: 11.1, 11.2, 11.3, 11.4, 2.2_
  
  - [ ]* 5.2 Write unit tests for embedding service
    - Test model loading and caching
    - Test embedding generation (verify output dimensions)
    - Test batch embedding
    - _Requirements: 11.3, 13.1_

- [ ] 6. Initialize ChromaDB collection
  - [x] 6.1 Create ChromaDB initialization in `src/utils/chroma_init.py`
    - Initialize ChromaDB client with persist_directory=data/chromadb
    - Create or load "support_resolutions" collection
    - Add collection metadata (embedding model, dimension)
    - Create helper functions for adding/querying embeddings
    - _Requirements: 2.1, 2.3, 2.4, 2.5_
  
  - [ ]* 6.2 Write unit tests for ChromaDB initialization
    - Test collection creation and persistence
    - Test adding and querying documents
    - _Requirements: 2.4, 13.1, 13.4_

- [ ] 7. Implement RAG Service
  - [x] 7.1 Create RAG service in `src/services/rag_service.py`
    - Create RAGService class with ChromaDB and embedding service dependencies
    - Implement `resolve()` method with semantic search logic
    - Add confidence threshold check (0.7 from config)
    - Implement context formatting from retrieved results
    - Add response generation using LLM (placeholder for now)
    - Add query-response logging to SQLite
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_
  
  - [ ]* 7.2 Write property test for RAG retrieval
    - **Property 1: Retrieval consistency - identical queries return identical top results**
    - **Validates: Requirements 1.1, 1.2**
  
  - [ ]* 7.3 Write unit tests for RAG service
    - Test semantic search with mock ChromaDB
    - Test confidence threshold behavior
    - Test escalation when confidence < 0.7
    - _Requirements: 1.3, 1.4, 13.1_

- [ ] 8. Checkpoint - Validate RAG functionality
  - Load sample historical data into ChromaDB
  - Test RAG service with sample queries
  - Verify sub-3-second response times
  - Ensure all tests pass, ask the user if questions arise

### Phase 3: Agent Tooling - Action and Triage Agents

- [ ] 9. Implement Action Agent
  - [x] 9.1 Create action agent in `src/agents/action_agent.py`
    - Create ActionAgent class with MCP client dependency
    - Implement action type extraction from query text
    - Implement parameter extraction using regex/NLP
    - Implement `execute()` method that calls MCP tools
    - Add action mapping dictionary (password_reset, refund, account_update)
    - Add parameter validation using Pydantic models
    - Add error handling and escalation on failure
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_
  
  - [ ]* 9.2 Write unit tests for action agent
    - Test action type extraction
    - Test parameter extraction
    - Test successful action execution
    - Test error handling and escalation
    - _Requirements: 3.3, 3.4, 3.5, 13.1_

- [ ] 10. Implement Triage Agent
  - [ ] 10.1 Create triage agent in `src/agents/triage_agent.py`
    - Create TriageAgent class with MCP client dependency
    - Implement urgency classification logic (critical, high, medium, low)
    - Implement category classification logic
    - Implement `escalate()` method that creates tickets via MCP
    - Add classification rules based on keywords and patterns
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_
  
  - [ ]* 10.2 Write unit tests for triage agent
    - Test urgency classification for different query types
    - Test category classification
    - Test ticket creation via MCP
    - _Requirements: 5.2, 5.3, 13.1_

- [ ] 11. Checkpoint - Validate agent functionality
  - Test action agent with sample action queries
  - Test triage agent with sample escalation scenarios
  - Verify tickets are created correctly in SQLite
  - Ensure all tests pass, ask the user if questions arise

### Phase 4: Orchestration & API - Query Router and FastAPI Backend

- [ ] 12. Implement Query Router
  - [ ] 12.1 Create query router in `src/agents/router.py`
    - Create QueryRouter class with RAG, action, and triage agent dependencies
    - Implement intent analysis logic (action keywords detection)
    - Implement `route_query()` method with routing logic
    - Add routing priority: action keywords → RAG → triage
    - Add confidence-based escalation (< 0.7 threshold)
    - Add routing decision logging
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_
  
  - [ ]* 12.2 Write unit tests for query router
    - Test intent analysis for different query types
    - Test routing decisions (action vs RAG vs triage)
    - Test confidence-based escalation
    - _Requirements: 8.2, 8.3, 8.4, 13.1_

- [ ] 13. Implement FastAPI backend
  - [ ] 13.1 Create API routes in `src/api/routes.py`
    - Implement POST /query endpoint with Query model validation
    - Implement GET /tickets endpoint with filtering (status, urgency)
    - Implement PUT /tickets/{ticket_id} endpoint with TicketUpdate model
    - Implement GET /metrics endpoint returning Metrics model
    - Add request validation and error handling
    - Add appropriate HTTP status codes (200, 422, 404, 500)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5_
  
  - [ ] 13.2 Create FastAPI application in `src/api/app.py`
    - Initialize FastAPI app with CORS middleware
    - Register routes from routes.py
    - Add startup event for database and model initialization
    - Add configuration loading from .env file
    - Add health check endpoint
    - _Requirements: 10.5, 15.1, 15.2, 15.3_
  
  - [ ]* 13.3 Write integration tests for API endpoints
    - Test POST /query with valid/invalid requests
    - Test GET /tickets with filters
    - Test PUT /tickets/{ticket_id}
    - Test GET /metrics
    - Test error responses (422, 404)
    - _Requirements: 10.5, 13.1, 13.4_

- [ ] 14. Checkpoint - Validate API functionality
  - Start FastAPI server locally
  - Test all endpoints using curl or Postman
  - Verify end-to-end query flow (query → router → RAG/action/triage → response)
  - Ensure all tests pass, ask the user if questions arise

### Phase 5: The Brain - Continuous Learning Loop

- [ ] 15. Implement Learning Loop
  - [x] 15.1 Create learning loop service in `src/services/learning_loop.py`
    - Create LearningLoop class with database, ChromaDB, and embedding service dependencies
    - Implement `run_cycle()` method that queries resolved tickets
    - Add logic to extract resolution text and metadata
    - Add embedding generation for resolved tickets
    - Add ChromaDB storage with metadata (ticket_id, category, timestamp)
    - Add SQLite update to mark tickets as embedded
    - Add statistics tracking (embedded_count, timestamp)
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5_
  
  - [ ]* 15.2 Write property test for learning loop round-trip
    - **Property 2: Round-trip consistency - resolved ticket → embedding → retrieval returns similar content**
    - **Validates: Requirements 7.2, 7.3**
  
  - [ ]* 15.3 Write unit tests for learning loop
    - Test resolved ticket extraction
    - Test embedding generation and storage
    - Test SQLite update for embedded flag
    - Test statistics tracking
    - _Requirements: 7.1, 7.5, 13.1, 13.2_

- [ ] 16. Create learning loop scheduler
  - [ ] 16.1 Implement scheduler in `src/services/learning_scheduler.py`
    - Create background task scheduler using APScheduler or similar
    - Schedule learning loop to run every 24 hours
    - Add manual trigger endpoint for testing
    - Add logging for each cycle execution
    - _Requirements: 7.4, 15.2_
  
  - [ ]* 16.2 Write unit tests for scheduler
    - Test scheduled execution
    - Test manual trigger
    - _Requirements: 13.1_

- [ ] 17. Checkpoint - Validate learning loop
  - Create sample resolved tickets in SQLite
  - Run learning loop manually
  - Verify embeddings are added to ChromaDB
  - Verify tickets are marked as embedded
  - Test RAG retrieval of newly learned content
  - Ensure all tests pass, ask the user if questions arise

### Phase 6: Presentation - Streamlit Dashboard

- [ ] 18. Implement Streamlit Dashboard
  - [ ] 18.1 Create dashboard UI in `src/ui/app.py`
    - Create main dashboard layout with title and metrics section
    - Implement metrics display (MTTR, deflection rate, active tickets, resolved today)
    - Add ticket list view with status and urgency filters
    - Add ticket detail expandable sections
    - Add resolution form for human agents
    - Add ticket update functionality via API
    - Add auto-refresh every 30 seconds
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_
  
  - [ ] 18.2 Add metrics calculation utilities in `src/utils/metrics.py`
    - Implement MTTR calculation from SQLite query logs
    - Implement deflection rate calculation
    - Implement active ticket count by urgency
    - Implement resolved today count
    - _Requirements: 9.1, 9.2, 9.3_
  
  - [ ]* 18.3 Write unit tests for metrics calculations
    - Test MTTR calculation with sample data
    - Test deflection rate calculation
    - Test ticket count aggregations
    - _Requirements: 9.1, 9.2, 13.1_

- [ ] 19. Create configuration and environment management
  - [ ] 19.1 Create configuration module in `src/utils/config.py`
    - Load configuration from .env file using python-dotenv
    - Define default values for all optional parameters
    - Validate required parameters (embedding model, database paths)
    - Add configuration validation on startup
    - Add descriptive error messages for missing config
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5_
  
  - [ ] 19.2 Create .env.example file
    - Document all configuration parameters
    - Provide example values
    - Add comments explaining each parameter
    - _Requirements: 15.1, 15.2_

- [ ] 20. Create project documentation
  - [ ] 20.1 Update README.md
    - Add project overview and architecture diagram
    - Document installation steps (venv setup, pip install)
    - Document startup commands for FastAPI and Streamlit
    - Add usage examples for API endpoints
    - Document configuration parameters
    - Add troubleshooting section
    - _Requirements: 14.3, 14.5_
  
  - [ ] 20.2 Create requirements.txt
    - List all Python dependencies with versions
    - Include: fastapi, uvicorn, streamlit, chromadb, transformers, pydantic, pytest, python-dotenv, fastmcp, apscheduler
    - _Requirements: 14.1, 14.2_

- [ ] 21. Final integration and wiring
  - [ ] 21.1 Wire all components together
    - Update FastAPI app.py to initialize all services (embedding, RAG, agents, router)
    - Add dependency injection for service instances
    - Connect learning loop scheduler to FastAPI startup
    - Ensure proper error handling and logging throughout
    - _Requirements: 8.1, 10.1, 14.1_
  
  - [ ] 21.2 Create sample data loader
    - Create script in `src/utils/load_sample_data.py`
    - Load sample historical support data into ChromaDB
    - Create sample customers in SQLite
    - Add sample resolved tickets for learning loop testing
    - _Requirements: 2.3, 7.1_

- [ ] 22. Final checkpoint - End-to-end validation
  - Start FastAPI backend (uvicorn src.api.app:app)
  - Start Streamlit dashboard (streamlit run src/ui/app.py)
  - Submit test queries via API and verify responses
  - Verify dashboard displays metrics correctly
  - Run learning loop and verify new embeddings
  - Run full pytest suite and ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise

## Notes

- Tasks marked with `*` are optional testing tasks and can be skipped for faster MVP delivery
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation at each phase boundary
- Property tests validate universal correctness properties (retrieval consistency, round-trip consistency)
- Unit tests validate specific examples and edge cases
- The implementation follows the zero-infrastructure-bloat constraint (no Docker/Kubernetes)
- All components run locally for rapid development and testing
- Configuration is centralized in .env file for easy parameter adjustment
