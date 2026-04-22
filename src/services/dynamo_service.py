import boto3
import os
from datetime import datetime
from botocore.exceptions import ClientError


class DynamoDBService:
    def __init__(self):
        self.dynamodb = boto3.resource('dynamodb', region_name='us-east-1')
        self.table = self.dynamodb.Table('CloudOpsTickets')

    def create_ticket(self, ticket_id, query_text, category, urgency, status, resolution=""):
        try:
            self.table.put_item(Item={
                'ticket_id': ticket_id,
                'query_text': query_text,
                'category': category,
                'urgency': urgency,
                'status': status,
                'resolution': resolution,
                'vectorized': False,
                'created_at': datetime.utcnow().isoformat()
            })
            return {'ticket_id': ticket_id, 'result': 'created'}
        except ClientError as e:
            return {'error': e.response['Error']['Message']}

    def get_open_tickets(self):
        try:
            response = self.table.scan(
                FilterExpression='#s IN (:open, :escalated)',
                ExpressionAttributeNames={'#s': 'status'},
                ExpressionAttributeValues={':open': 'open', ':escalated': 'escalated'}
            )
            items = response.get('Items', [])
            # Sort by created_at descending
            return sorted(items, key=lambda x: x.get('created_at', ''), reverse=True)
        except ClientError as e:
            return []

    def get_unvectorized_closed_tickets(self):
        try:
            response = self.table.scan(
                FilterExpression='#s = :closed AND vectorized = :false',
                ExpressionAttributeNames={'#s': 'status'},
                ExpressionAttributeValues={':closed': 'closed', ':false': False}
            )
            return response.get('Items', [])
        except ClientError as e:
            return {'error': e.response['Error']['Message']}

    def mark_ticket_vectorized(self, ticket_id):
        try:
            self.table.update_item(
                Key={'ticket_id': ticket_id},
                UpdateExpression='SET vectorized = :true',
                ExpressionAttributeValues={':true': True}
            )
            return {'ticket_id': ticket_id, 'result': 'updated'}
        except ClientError as e:
            return {'error': e.response['Error']['Message']}
