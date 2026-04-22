# Testing & Validation

## Results

```
============================= 103 passed in 2.90s ==============================
```

**103 tests. 0 failures. 0 errors. No real AWS credentials required.**

---

## Run the Tests

```bash
# Activate virtual environment (Windows)
./venv/Scripts/activate

# Run all tests
python -m pytest tests/ -v

# Run with coverage report
python -m pytest tests/ -v --tb=short --cov=src --cov=learning_loop --cov-report=term-missing

# Run a specific module
python -m pytest tests/test_agents/ -v
python -m pytest tests/test_services/ -v
python -m pytest tests/test_models/ -v
```

---

## Test Structure

```
tests/
├── conftest.py                          # Shared fixtures, global boto3 mock
├── test_learning_loop.py                # 9 tests — learning loop sync logic
├── test_agents/
│   ├── test_action_agent.py             # 13 tests — AgentCore client behaviour
│   └── test_orchestrator.py             # 16 tests — 3-tier routing fallback chain
├── test_models/
│   ├── test_query.py                    # 20 tests — Query + Resolution validation
│   ├── test_ticket.py                   # 14 tests — Ticket + TicketUpdate validation
│   └── test_metrics.py                  # 9 tests — Metrics model bounds
└── test_services/
    ├── test_dynamo_service.py           # 13 tests — DynamoDB CRUD + error handling
    └── test_rag_service.py              # 9 tests — RAG confidence thresholds
```

---

## Coverage by Module

### Models (43 tests)

**`src/models/query.py` — Query & Resolution**

| Test | What It Proves |
|---|---|
| `test_valid_minimal` | Query accepts minimum required fields |
| `test_text_too_short` | Empty string rejected — min_length=1 enforced |
| `test_text_too_long` | 2001-char string rejected — max_length=2000 enforced |
| `test_text_max_boundary` | Exactly 2000 chars accepted |
| `test_timestamp_auto_set` | Timestamp auto-generated within test window |
| `test_missing_customer_id` | Required field enforced |
| `test_invalid_resolution_type` | Only `rag`, `action`, `escalated` accepted |
| `test_confidence_below_zero` | Negative confidence rejected |
| `test_confidence_above_one` | Confidence > 1.0 rejected |
| `test_confidence_boundary_zero` | 0.0 is valid (escalated case) |
| `test_confidence_boundary_one` | 1.0 is valid (action case) |
| `test_all_valid_resolution_types` | All three enum values pass |

**`src/models/ticket.py` — Ticket & TicketUpdate**

| Test | What It Proves |
|---|---|
| `test_all_urgency_levels` | `low`, `medium`, `high`, `critical` all valid |
| `test_invalid_urgency` | `"urgent"` rejected — regex enforced |
| `test_all_status_values` | `open`, `in_progress`, `resolved`, `closed` all valid |
| `test_invalid_status` | `"pending"` rejected |
| `test_with_resolution` | Optional resolution field accepted |
| `test_embedded_flag` | Boolean flag defaults to False, can be set True |
| `test_missing_required_fields` | Pydantic raises on missing required fields |
| `test_invalid_status_update` | TicketUpdate rejects invalid status |

**`src/models/metrics.py` — Metrics**

| Test | What It Proves |
|---|---|
| `test_negative_mttr` | Negative MTTR rejected — ge=0 enforced |
| `test_deflection_rate_above_one` | Rate > 1.0 rejected |
| `test_deflection_rate_below_zero` | Negative rate rejected |
| `test_avg_confidence_boundaries` | 0.0 and 1.0 both valid |
| `test_negative_active_tickets` | Negative count rejected |
| `test_timestamp_auto_generated` | Auto-timestamp within test window |

---

### Services (22 tests)

**`src/services/dynamo_service.py` — DynamoDBService**

| Test | What It Proves |
|---|---|
| `test_success` | `create_ticket` returns `{ticket_id, result: "created"}` |
| `test_item_contains_correct_fields` | All 8 fields written to DynamoDB correctly |
| `test_default_resolution_empty_string` | Resolution defaults to `""` not `None` |
| `test_client_error_returns_error_dict` | AWS errors return `{"error": message}` not raise |
| `test_returns_sorted_by_created_at_desc` | `get_open_tickets` sorts newest first |
| `test_returns_empty_list_on_client_error` | Scan errors return `[]` gracefully |
| `test_scan_uses_correct_filter` | Filter includes both `open` and `escalated` statuses |
| `test_scan_filters_for_closed_and_not_vectorized` | Learning loop query is correct |
| `test_update_sets_vectorized_true` | `mark_ticket_vectorized` sets `vectorized=True` |

**`src/services/rag_service.py` — RAGService**

| Test | What It Proves |
|---|---|
| `test_high_confidence_returns_rag_resolution` | Score 0.9 → `resolution_type="rag"` |
| `test_confidence_exactly_at_threshold_passes` | Score 0.6 → passes (boundary inclusive) |
| `test_confidence_just_below_threshold_escalates` | Score 0.59 → escalates |
| `test_zero_confidence_escalates` | Score 0.0 → escalates |
| `test_empty_results_escalates` | No KB results → escalates |
| `test_missing_retrieval_results_key_escalates` | Malformed response → escalates safely |
| `test_uses_top_result_only` | Only first result used, not second |
| `test_query_text_passed_to_retrieve` | Exact query text forwarded to Bedrock KB |
| `test_knowledge_base_id_used` | Hardcoded KB ID `GGOGUNFQSH` used in every call |

---

### Agents (29 tests)

**`src/agents/action_agent.py` — ActionAgent**

| Test | What It Proves |
|---|---|
| `test_successful_action_resolution` | Valid response → `resolution_type="action"`, `confidence=1.0` |
| `test_escalate_keyword_triggers_escalation` | `"ESCALATE"` in response → escalated |
| `test_escalate_case_insensitive` | `"escalate"` (lowercase) also triggers escalation |
| `test_escalate_in_longer_response` | `ESCALATE` anywhere in response triggers it |
| `test_hitl_response_still_returns_action` | `[HITL]` tag → still `resolution_type="action"` |
| `test_empty_response_escalates` | Empty string from AgentCore → escalated |
| `test_exception_returns_escalated` | Network error → escalated with error message |
| `test_prompt_without_history` | No history → raw query text as prompt |
| `test_prompt_with_history_prepended` | History → `"Previous Conversation:\n..."` format |
| `test_runtime_session_id_is_customer_id` | `customer_id` used as `runtimeSessionId` |
| `test_content_type_and_accept_headers` | `application/json` for both content-type and accept |
| `test_env_var_overrides_default_arn` | `AGENTCORE_AGENT_ARN` env var overrides hardcoded ARN |

**`src/agents/orchestrator.py` — MasterOrchestrator**

| Test | What It Proves |
|---|---|
| `test_knowledge_query_goes_to_rag` | `KNOWLEDGE` classification → RAG called, ActionAgent not called |
| `test_alert_query_goes_to_action_agent` | `ALERT` classification → ActionAgent called |
| `test_alert_action_success_does_not_call_rag` | Successful action → RAG never called |
| `test_alert_escalated_falls_back_to_rag` | ActionAgent escalates → RAG fallback triggered |
| `test_alert_both_escalate_returns_action_escalation` | Both escalate → final result is escalated |
| `test_classification_with_extra_whitespace` | `"  ALERT  "` still routes correctly |
| `test_history_passed_to_action_agent` | Conversation history forwarded to ActionAgent |
| `test_bedrock_exception_returns_escalated` | Bedrock API failure → escalated with error text |
| `test_bedrock_exception_confidence_is_zero` | Error path always returns `confidence=0.0` |
| `test_query_text_sent_to_bedrock` | Exact query text in Bedrock Converse API call |
| `test_routing_system_prompt_used` | System prompt contains `ALERT`/`KNOWLEDGE` keywords |

---

### Learning Loop (9 tests)

**`learning_loop.py` — sync_closed_tickets**

| Test | What It Proves |
|---|---|
| `test_no_tickets_does_nothing` | Empty DynamoDB scan → no S3 uploads, no ingestion job |
| `test_single_ticket_uploaded_to_s3` | Correct S3 bucket and key path used |
| `test_s3_content_format` | Body is `"Issue: ...\nResolution: ..."` format |
| `test_multiple_tickets_all_uploaded` | All 3 tickets uploaded, correct keys |
| `test_each_ticket_marked_vectorized` | Every uploaded ticket marked `vectorized=True` |
| `test_ingestion_job_triggered_once` | `start_ingestion_job` called exactly once per sync |
| `test_ingestion_job_not_triggered_when_no_tickets` | No tickets → no ingestion job |
| `test_s3_upload_before_mark_vectorized` | Upload happens before marking — order enforced |
| `test_correct_kb_and_datasource_ids_used` | `GGOGUNFQSH` and `UMRQZBFETU` used |

---

## Key Design Decisions

### No Real AWS Calls
Every test mocks `boto3.client` and `boto3.resource`. The test suite runs in 2.90 seconds with zero AWS credentials, zero network calls, and zero cost.

### Boundary Testing
Every numeric constraint is tested at the boundary — not just "valid" and "clearly invalid". The RAG confidence threshold at exactly `0.6` is tested explicitly because it's a critical business rule.

### Error Path Coverage
Every service method has a test for `ClientError` / `Exception` handling. The system must degrade gracefully — a DynamoDB failure should return `[]` or `{"error": ...}`, never raise an unhandled exception to the UI.

### Ordering Proof
`test_s3_upload_before_mark_vectorized` uses side-effect call ordering to prove that S3 upload always precedes the DynamoDB `vectorized=True` update. If this order were reversed and S3 failed, a ticket would be permanently marked as synced without actually being in the knowledge base.

### Env Var Override
`test_env_var_overrides_default_arn` proves the `AGENTCORE_AGENT_ARN` environment variable correctly overrides the hardcoded ARN — critical for deployment to different environments without code changes.

---

## What Is Not Unit Tested (and Why)

| Component | Reason |
|---|---|
| `src/agentcore_entrypoint.py` (25 tools) | Each tool is a thin boto3 wrapper. Integration-tested via `agentcore invoke` against real AWS. |
| `app.py` / `sre_portal.py` | Streamlit UI — requires browser rendering. Tested manually. |
| `src/mcp/mcp_ticketing_server.py` | MCP stdio transport — tested via Kiro IDE tool calls. |
| AgentCore STM memory | Managed AWS service — tested via live HITL conversation flows. |

---

## Integration Validation (Manual)

Beyond unit tests, the following were validated against live AWS infrastructure:

| Scenario | Validation Method | Result |
|---|---|---|
| SSH port missing → agent diagnoses → HITL → fix applied | `agentcore invoke` with real EC2 instance | ✅ Port opened |
| Security breach → Forensic Isolation sequence | `agentcore invoke` with test instance | ✅ Quarantine + snapshot + revoke |
| Lambda throttling → concurrency analysis → increase | Streamlit UI with real Lambda function | ✅ Concurrency updated |
| Unknown query → escalation → DynamoDB ticket created | Streamlit UI | ✅ Ticket visible in SRE Portal |
| SRE closes ticket → learning loop → KB re-indexed | Admin trigger in SRE Portal | ✅ Ingestion job started |
| Same query after KB update → RAG returns human fix | Streamlit UI | ✅ RAG resolution returned |
| RAG confidence < 0.6 → escalates | Tested with low-relevance query | ✅ Escalated correctly |
