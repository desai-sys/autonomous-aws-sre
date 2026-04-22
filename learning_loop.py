import boto3
from src.services.dynamo_service import DynamoDBService

S3_BUCKET_NAME = "bedrock-agents-knowledgebase-18982"
KNOWLEDGE_BASE_ID = "GGOGUNFQSH"
DATA_SOURCE_ID = "UMRQZBFETU"


def sync_closed_tickets():
    s3 = boto3.client('s3', region_name='us-east-1')
    bedrock_agent = boto3.client('bedrock-agent', region_name='us-east-1')

    dynamo = DynamoDBService()
    tickets = dynamo.get_unvectorized_closed_tickets()

    if not tickets:
        print("No new closed tickets to sync.")
        return

    print(f"Found {len(tickets)} closed tickets. Syncing to S3...")

    for ticket in tickets:
        content = f"Issue: {ticket['query_text']}\nResolution: {ticket['resolution']}"
        s3.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=f"resolutions/{ticket['ticket_id']}.txt",
            Body=content
        )
        dynamo.mark_ticket_vectorized(ticket['ticket_id'])

    bedrock_agent.start_ingestion_job(
        knowledgeBaseId=KNOWLEDGE_BASE_ID,
        dataSourceId=DATA_SOURCE_ID
    )
    print(f"Successfully uploaded {len(tickets)} resolutions to S3 and triggered Bedrock ingestion job.")


if __name__ == "__main__":
    sync_closed_tickets()
