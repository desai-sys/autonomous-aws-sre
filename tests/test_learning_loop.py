"""
Tests for the learning loop (sync_closed_tickets).
Validates S3 upload, DynamoDB marking, ingestion job trigger,
and no-op behaviour when there are no tickets.
"""
import pytest
from unittest.mock import MagicMock, patch, call
from learning_loop import sync_closed_tickets, S3_BUCKET_NAME, KNOWLEDGE_BASE_ID, DATA_SOURCE_ID


def make_ticket(ticket_id, query_text, resolution):
    return {
        "ticket_id": ticket_id,
        "query_text": query_text,
        "resolution": resolution,
        "status": "closed",
        "vectorized": False,
    }


@pytest.fixture
def mock_deps():
    with patch("learning_loop.boto3.client") as mock_client_factory, \
         patch("learning_loop.DynamoDBService") as mock_dynamo_cls:

        mock_s3 = MagicMock()
        mock_bedrock_agent = MagicMock()
        mock_dynamo = MagicMock()

        def client_factory(service, **kwargs):
            if service == "s3":
                return mock_s3
            if service == "bedrock-agent":
                return mock_bedrock_agent
            return MagicMock()

        mock_client_factory.side_effect = client_factory
        mock_dynamo_cls.return_value = mock_dynamo

        yield mock_s3, mock_bedrock_agent, mock_dynamo


class TestSyncClosedTickets:

    def test_no_tickets_does_nothing(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = []

        sync_closed_tickets()

        mock_s3.put_object.assert_not_called()
        mock_bedrock_agent.start_ingestion_job.assert_not_called()
        mock_dynamo.mark_ticket_vectorized.assert_not_called()

    def test_single_ticket_uploaded_to_s3(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("abc12345", "SSH is down", "Opened port 22")
        ]

        sync_closed_tickets()

        mock_s3.put_object.assert_called_once()
        call_kwargs = mock_s3.put_object.call_args[1]
        assert call_kwargs["Bucket"] == S3_BUCKET_NAME
        assert call_kwargs["Key"] == "resolutions/abc12345.txt"

    def test_s3_content_format(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("t1", "Lambda throttling", "Increased concurrency to 500")
        ]

        sync_closed_tickets()

        call_kwargs = mock_s3.put_object.call_args[1]
        body = call_kwargs["Body"]
        assert "Issue: Lambda throttling" in body
        assert "Resolution: Increased concurrency to 500" in body

    def test_multiple_tickets_all_uploaded(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        tickets = [
            make_ticket("t1", "SSH down", "Opened port 22"),
            make_ticket("t2", "502 errors", "Restarted nginx"),
            make_ticket("t3", "S3 public", "Blocked public access"),
        ]
        mock_dynamo.get_unvectorized_closed_tickets.return_value = tickets

        sync_closed_tickets()

        assert mock_s3.put_object.call_count == 3
        keys = [c[1]["Key"] for c in mock_s3.put_object.call_args_list]
        assert "resolutions/t1.txt" in keys
        assert "resolutions/t2.txt" in keys
        assert "resolutions/t3.txt" in keys

    def test_each_ticket_marked_vectorized(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("t1", "q1", "r1"),
            make_ticket("t2", "q2", "r2"),
        ]

        sync_closed_tickets()

        assert mock_dynamo.mark_ticket_vectorized.call_count == 2
        calls = [c[0][0] for c in mock_dynamo.mark_ticket_vectorized.call_args_list]
        assert "t1" in calls
        assert "t2" in calls

    def test_ingestion_job_triggered_once(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("t1", "q1", "r1"),
            make_ticket("t2", "q2", "r2"),
        ]

        sync_closed_tickets()

        mock_bedrock_agent.start_ingestion_job.assert_called_once_with(
            knowledgeBaseId=KNOWLEDGE_BASE_ID,
            dataSourceId=DATA_SOURCE_ID
        )

    def test_ingestion_job_not_triggered_when_no_tickets(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = []

        sync_closed_tickets()

        mock_bedrock_agent.start_ingestion_job.assert_not_called()

    def test_s3_upload_before_mark_vectorized(self, mock_deps):
        """S3 upload must happen before marking vectorized — order matters."""
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        call_order = []
        mock_s3.put_object.side_effect = lambda **kwargs: call_order.append("s3_upload")
        mock_dynamo.mark_ticket_vectorized.side_effect = lambda tid: call_order.append("mark_vectorized")
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("t1", "q1", "r1")
        ]

        sync_closed_tickets()

        assert call_order.index("s3_upload") < call_order.index("mark_vectorized")

    def test_correct_kb_and_datasource_ids_used(self, mock_deps):
        mock_s3, mock_bedrock_agent, mock_dynamo = mock_deps
        mock_dynamo.get_unvectorized_closed_tickets.return_value = [
            make_ticket("t1", "q1", "r1")
        ]

        sync_closed_tickets()

        call_kwargs = mock_bedrock_agent.start_ingestion_job.call_args[1]
        assert call_kwargs["knowledgeBaseId"] == "GGOGUNFQSH"
        assert call_kwargs["dataSourceId"] == "UMRQZBFETU"
