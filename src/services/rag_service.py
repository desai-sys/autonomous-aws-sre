import boto3
from src.models.query import Query, Resolution

class RAGService:
    def __init__(self):
        self.client = boto3.client('bedrock-agent-runtime', region_name='us-east-1')
        self.knowledge_base_id = "GGOGUNFQSH"

    def resolve(self, query: Query) -> Resolution:
        response = self.client.retrieve(
            knowledgeBaseId=self.knowledge_base_id,
            retrievalQuery={'text': query.text}
        )
        results = response.get('retrievalResults', [])

        if not results:
            return Resolution(
                text="No known resolution found in history. Escalating to human SRE.",
                resolution_type="escalated",
                confidence=0.0,
                escalate=True
            )

        top = results[0]
        score = top.get('score', 0)
        top_text = top['content']['text']

        if score < 0.6:
            return Resolution(
                text="No known resolution found in history. Escalating to human SRE.",
                resolution_type="escalated",
                confidence=0.0,
                escalate=True
            )

        return Resolution(
            text=top_text,
            resolution_type="rag",
            confidence=score,
            escalate=False
        )
