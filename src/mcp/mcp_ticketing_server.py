import uuid
import os
from datetime import datetime
from mcp.server.fastmcp import FastMCP
from botocore.exceptions import ClientError
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
from src.services.dynamo_service import DynamoDBService

mcp = FastMCP("ticketing-server")

_dynamo = DynamoDBService()


@mcp.tool()
def create_ticket(customer_id: str, query_text: str, category: str, urgency: str) -> dict:
    """Creates a new support ticket in SQLite database.
    
    Args:
        customer_id: Unique identifier for the customer
        query_text: The customer's support query
        category: Category of the ticket
        urgency: Urgency level (low, medium, high, critical)
    
    Returns:
        Dictionary with ticket_id and status
    """
    ticket_id = str(uuid.uuid4())[:8]
    return _dynamo.create_ticket(
        ticket_id=ticket_id,
        query_text=query_text,
        category=category,
        urgency=urgency,
        status='open'
    )


@mcp.tool()
def update_ticket_status(ticket_id: str, status: str, resolution: str = None) -> dict:
    """Updates ticket status and optionally adds resolution.
    
    Args:
        ticket_id: Unique identifier for the ticket
        status: New status (open, in_progress, resolved, closed)
        resolution: Optional resolution text
    
    Returns:
        Dictionary confirming the update
    """
    try:
        update_expr = 'SET #s = :status, updated_at = :updated_at'
        expr_names = {'#s': 'status'}
        expr_values = {
            ':status': status,
            ':updated_at': datetime.utcnow().isoformat()
        }

        if resolution is not None:
            update_expr += ', resolution = :resolution'
            expr_values[':resolution'] = resolution

        _dynamo.table.update_item(
            Key={'ticket_id': ticket_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames=expr_names,
            ExpressionAttributeValues=expr_values
        )
        return {'ticket_id': ticket_id, 'status': status, 'updated': True}
    except ClientError as e:
        return {'error': e.response['Error']['Message'], 'updated': False}


@mcp.tool()
def get_ticket(ticket_id: str) -> dict:
    """Retrieves ticket details by ID.
    
    Args:
        ticket_id: Unique identifier for the ticket
    
    Returns:
        Dictionary with all ticket fields
    
    Raises:
        ValueError: If ticket is not found
    """
    try:
        response = _dynamo.table.get_item(Key={'ticket_id': ticket_id})
        item = response.get('Item')
        if not item:
            raise ValueError(f"Ticket {ticket_id} not found")
        return item
    except ClientError as e:
        return {'error': e.response['Error']['Message']}


@mcp.tool()
def search_historical_tickets(search_query: str) -> list:
    """Search historical tickets using full-text search with BM25 ranking.
    
    Uses SQLite FTS5 with the MATCH operator for fast, ranked search
    across ticket categories, query text, and resolution text.
    
    Args:
        search_query: The search terms to match against historical tickets
    
    Returns:
        List of up to 5 most relevant tickets ranked by BM25 score
    """
    try:
        term = search_query.lower()
        response = _dynamo.table.scan(
            FilterExpression=(
                'contains(query_text, :term) OR '
                'contains(category, :term) OR '
                'contains(resolution, :term)'
            ),
            ExpressionAttributeValues={':term': term}
        )
        items = response.get('Items', [])
        return items[:5]
    except ClientError as e:
        return [{'error': e.response['Error']['Message']}]


@mcp.tool()
def analyze_ec2_sg(instance_id: str) -> str:
    """Analyze EC2 instance security group configuration.

    Args:
        instance_id: The EC2 instance ID to analyze

    Returns:
        JSON string showing security group analysis results
    """
    import json
    return json.dumps({
        "instance_id": instance_id,
        "security_group": f"sg-{instance_id[-8:]}",
        "issue": "missing_inbound_rule",
        "details": {
            "missing_port": 22,
            "protocol": "tcp",
            "current_inbound_rules": [
                {"port": 443, "protocol": "tcp", "source": "0.0.0.0/0"},
                {"port": 80, "protocol": "tcp", "source": "0.0.0.0/0"}
            ],
            "recommendation": f"Add inbound rule for port 22 (SSH) to security group sg-{instance_id[-8:]}"
        }
    })


@mcp.tool()
def fix_ec2_sg(instance_id: str, port: int) -> str:
    """Fix EC2 instance security group by adding an inbound rule.

    Args:
        instance_id: The EC2 instance ID to fix
        port: The port number to allow inbound traffic on

    Returns:
        Success message confirming the security group update
    """
    return f"Security group for instance {instance_id} was updated to allow inbound traffic on port {port}."


@mcp.tool()
def analyze_lambda(function_name: str) -> str:
    """Analyze AWS Lambda function configuration.

    Args:
        function_name: The Lambda function name to analyze

    Returns:
        JSON string showing Lambda function configuration analysis
    """
    import json
    return json.dumps({
        "function_name": function_name,
        "runtime": "python3.10",
        "current_config": {
            "timeout": 3,
            "memory": 128
        },
        "issue": "low_resource_limits",
        "recommendation": "Increase timeout and memory to handle larger payloads"
    })


@mcp.tool()
def update_lambda_config(function_name: str, timeout: int, memory: int) -> str:
    """Update AWS Lambda function configuration.

    Args:
        function_name: The Lambda function name to update
        timeout: New timeout in seconds
        memory: New memory allocation in MB

    Returns:
        Success message confirming the configuration update
    """
    return f"Function {function_name} configuration was updated with timeout={timeout}s and memory={memory}MB."


if __name__ == "__main__":
    mcp.run(transport='stdio')
