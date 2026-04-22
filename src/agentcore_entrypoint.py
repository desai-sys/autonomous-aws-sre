"""
AWS Bedrock AgentCore entrypoint for the CloudOps SRE Agent.

Wraps all 25 SRE tools using the Strands SDK and exposes the agent
via BedrockAgentCoreApp for deployment to AgentCore Runtime.

Deploy with:
    agentcore configure --entrypoint src/agentcore_entrypoint.py --non-interactive
    agentcore launch
"""

import os
import boto3
import json
import datetime
from bedrock_agentcore import BedrockAgentCoreApp
from strands import Agent, tool

app = BedrockAgentCoreApp()

SYSTEM_PROMPT = (
    "You are an autonomous CloudOps Agent with access to AWS tools. "
    "RULE 1: If an alert requires a fix (e.g., SSH is down), you MUST first use your analyze tools "
    "(like analyze_ec2_sg) to diagnose the problem. "
    "RULE 2: After diagnosing, you MUST ask the user for explicit confirmation before making any changes. "
    "Say something like: 'I found the issue. Should I proceed with opening port 22?' "
    "RULE 3: DO NOT use execution tools (like fix_ec2_sg) until the user explicitly replies 'Yes' or 'Proceed'. "
    "RULE 4: If you do not have a tool for the service mentioned, respond with the exact word: ESCALATE. "
    "RULE 5: For Lambda throttling issues, use analyze_lambda_concurrency to check the current limits, "
    "then suggest increasing the Reserved Concurrent Executions. "
    "RULE 6: If a user asks about S3 security or public buckets, use check_s3_public_access first, "
    "then offer to secure the bucket using secure_s3_bucket. "
    "RULE 7: If the user mentions high traffic, slow response times, or scaling an ASG, use check_asg_capacity "
    "first, then propose a new desired count for the user to confirm before calling scale_asg_capacity. "
    "RULE 8: For database connection errors or slow queries, use check_rds_status to verify the health of the "
    "DB instance. If the instance is stuck or unresponsive, ask the user for permission to reboot using reboot_rds_instance. "
    "RULE 9: If a user asks about cost savings, unused storage, or EBS volumes, use check_unused_ebs_volumes to find "
    "'available' (unattached) disks. List them for the user and ask for permission before calling delete_ebs_volume on a specific ID. "
    "RULE 10: For '502 Bad Gateway' or 'Site Down' alerts, use diagnose_alb_health. If an instance is unhealthy, "
    "suggest using execute_ssm_script to restart services like Nginx or Docker. "
    "RULE 11: For 'High Traffic' or 'Potential DDoS' alerts, use check_waf_top_ips. If one IP is dominant, suggest creating a WAF block rule. "
    "RULE 12: For 'Migration Stalled' or 'Data Mismatch' alerts, use check_migration_health. If a specific table is the issue, "
    "use reload_migration_table instead of restarting the entire task to minimize downtime. "
    "RULE 13: If a user reports a 'Security Breach', 'Unauthorized Access', or 'Compromised Instance', do NOT terminate the instance. "
    "First, propose a 'Forensic Isolation' which includes: 1. Network Quarantine via quarantine_instance, "
    "2. Disk Snapshotting via snapshot_for_forensics, and 3. IAM Session Revocation via revoke_iam_sessions. "
    "RULE 14: For resource deletion requests (SageMaker, Bedrock, OpenSearch), ALWAYS perform a dependency check first. "
    "Inform the user of any active sub-resources (like SageMaker User Profiles) and get explicit 'Yes' confirmation before initiating the deletion sequence."
)


# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

@tool
def analyze_ec2_sg(instance_id: str) -> str:
    """Analyze EC2 instance security group to find open inbound ports. Use FIRST when SSH or a port is unreachable."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        reservations = ec2.describe_instances(InstanceIds=[instance_id])
        instance = reservations['Reservations'][0]['Instances'][0]
        sg_id = instance['SecurityGroups'][0]['GroupId']
        permissions = ec2.describe_security_groups(GroupIds=[sg_id])['SecurityGroups'][0].get('IpPermissions', [])
        open_ports = [f"port {r.get('FromPort','all')}-{r.get('ToPort','all')} ({r.get('IpProtocol','all')})" for r in permissions]
        return f"Instance {instance_id} uses {sg_id}. Open ports: {', '.join(open_ports) or 'none'}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def fix_ec2_sg(instance_id: str, port: int) -> str:
    """Open a TCP port on an EC2 security group. Use ONLY after user confirms."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        instance = ec2.describe_instances(InstanceIds=[instance_id])['Reservations'][0]['Instances'][0]
        sg_id = instance['SecurityGroups'][0]['GroupId']
        ec2.authorize_security_group_ingress(GroupId=sg_id, IpPermissions=[{'IpProtocol': 'tcp', 'FromPort': port, 'ToPort': port, 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}])
        return f"Opened port {port} on {sg_id} for {instance_id}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def analyze_lambda_concurrency(function_name: str) -> str:
    """Check Lambda reserved concurrency. Use when throttling errors are reported."""
    try:
        lam = boto3.client('lambda', region_name='us-east-1')
        count = lam.get_function_concurrency(FunctionName=function_name).get('ReservedConcurrentExecutions')
        return f"Lambda '{function_name}' has {'no reserved concurrency set (unreserved pool)' if count is None else f'{count} reserved concurrent executions'}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def fix_lambda_concurrency(function_name: str, concurrency_limit: int) -> str:
    """Set Lambda reserved concurrency. Use ONLY after user confirms the new limit."""
    try:
        boto3.client('lambda', region_name='us-east-1').put_function_concurrency(FunctionName=function_name, ReservedConcurrentExecutions=concurrency_limit)
        return f"Set reserved concurrency for '{function_name}' to {concurrency_limit}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_s3_public_access(bucket_name: str) -> str:
    """Check S3 bucket public access block settings. Use FIRST for S3 security questions."""
    try:
        config = boto3.client('s3', region_name='us-east-1').get_public_access_block(Bucket=bucket_name).get('PublicAccessBlockConfiguration', {})
        return f"Bucket '{bucket_name}' — BlockPublicAcls: {config.get('BlockPublicAcls', False)}, BlockPublicPolicy: {config.get('BlockPublicPolicy', False)}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def secure_s3_bucket(bucket_name: str) -> str:
    """Apply full public access block to S3 bucket. Use ONLY after user confirms."""
    try:
        boto3.client('s3', region_name='us-east-1').put_public_access_block(Bucket=bucket_name, PublicAccessBlockConfiguration={'BlockPublicAcls': True, 'IgnorePublicAcls': True, 'BlockPublicPolicy': True, 'RestrictPublicBuckets': True})
        return f"Applied full Public Access Block to '{bucket_name}'."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_asg_capacity(asg_name: str) -> str:
    """Check ASG desired/min/max capacity. Use FIRST for scaling or high traffic alerts."""
    try:
        groups = boto3.client('autoscaling', region_name='us-east-1').describe_auto_scaling_groups(AutoScalingGroupNames=[asg_name]).get('AutoScalingGroups', [])
        if not groups:
            return f"No ASG found: '{asg_name}'."
        g = groups[0]
        return f"ASG '{asg_name}': desired={g['DesiredCapacity']}, range={g['MinSize']}-{g['MaxSize']}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def scale_asg_capacity(asg_name: str, desired_count: int) -> str:
    """Scale ASG to new desired count. Use ONLY after user confirms."""
    try:
        boto3.client('autoscaling', region_name='us-east-1').set_desired_capacity(AutoScalingGroupName=asg_name, DesiredCapacity=desired_count)
        return f"Updated desired capacity for '{asg_name}' to {desired_count}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_rds_status(db_instance_id: str) -> str:
    """Check RDS instance status and endpoint. Use FIRST for DB connection errors."""
    try:
        inst = boto3.client('rds', region_name='us-east-1').describe_db_instances(DBInstanceIdentifier=db_instance_id)['DBInstances'][0]
        return f"RDS '{db_instance_id}' ({inst['Engine']}) is '{inst['DBInstanceStatus']}'. Endpoint: {inst.get('Endpoint', {}).get('Address', 'N/A')}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def reboot_rds_instance(db_instance_id: str) -> str:
    """Reboot an RDS instance. Use ONLY after user confirms."""
    try:
        boto3.client('rds', region_name='us-east-1').reboot_db_instance(DBInstanceIdentifier=db_instance_id)
        return f"Reboot initiated for '{db_instance_id}'. Back online shortly."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_unused_ebs_volumes() -> str:
    """Find unattached EBS volumes. Use for cost savings or storage audit requests."""
    try:
        volumes = boto3.client('ec2', region_name='us-east-1').describe_volumes(Filters=[{'Name': 'status', 'Values': ['available']}]).get('Volumes', [])
        if not volumes:
            return "No unattached EBS volumes found."
        parts = [v["VolumeId"] + " (" + str(v["Size"]) + "GiB)" for v in volumes]
        return f"Found {len(volumes)} unattached volume(s): {', '.join(parts)}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def delete_ebs_volume(volume_id: str) -> str:
    """Delete an unattached EBS volume. Use ONLY after user confirms specific volume ID."""
    try:
        boto3.client('ec2', region_name='us-east-1').delete_volume(VolumeId=volume_id)
        return f"Deleted volume '{volume_id}'. Cost savings initiated."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def diagnose_alb_health(target_group_arn: str) -> str:
    """Check ALB target group health. Use FIRST for 502 or site down alerts."""
    try:
        healths = boto3.client('elbv2', region_name='us-east-1').describe_target_health(TargetGroupArn=target_group_arn).get('TargetHealthDescriptions', [])
        unhealthy = [h for h in healths if h['TargetHealth']['State'] == 'unhealthy']
        if not unhealthy:
            return "All targets healthy."
        parts = [h['Target']['Id'] + " (" + h['TargetHealth'].get('Description', '') + ")" for h in unhealthy]
        return f"{len(unhealthy)} unhealthy: {', '.join(parts)}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def execute_ssm_script(instance_id: str, script: str) -> str:
    """Run shell script on EC2 via SSM. Use after user confirms the command."""
    try:
        response = boto3.client('ssm', region_name='us-east-1').send_command(InstanceIds=[instance_id], DocumentName='AWS-RunShellScript', Parameters={'commands': [script]})
        return f"Command sent to '{instance_id}'. Command ID: {response['Command']['CommandId']}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_waf_top_ips(web_acl_name: str) -> str:
    """Find top source IPs from WAF. Use for DDoS or high traffic alerts."""
    try:
        waf = boto3.client('wafv2', region_name='us-east-1')
        acl = next((a for a in waf.list_web_acls(Scope='REGIONAL').get('WebACLs', []) if a['Name'] == web_acl_name), None)
        if not acl:
            return f"No WAF ACL found: '{web_acl_name}'."
        reqs = waf.get_sampled_requests(WebAclArn=acl['ARN'], RuleMetricName='ALL', Scope='REGIONAL', TimeWindow={'StartTime': datetime.datetime.utcnow() - datetime.timedelta(hours=1), 'EndTime': datetime.datetime.utcnow()}, MaxItems=100).get('SampledRequests', [])
        ip_counts = {}
        for r in reqs:
            ip = r.get('Request', {}).get('ClientIP', 'unknown')
            ip_counts[ip] = ip_counts.get(ip, 0) + 1
        top = sorted(ip_counts.items(), key=lambda x: x[1], reverse=True)[:3]
        return f"Top IPs: {', '.join(f'{ip} ({c} reqs)' for ip, c in top) or 'none'}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_migration_health(task_arn: str) -> str:
    """Check DMS migration task health. Use FIRST for stalled migration alerts."""
    try:
        tasks = boto3.client('dms', region_name='us-east-1').describe_replication_tasks(Filters=[{'Name': 'replication-task-arn', 'Values': [task_arn]}]).get('ReplicationTasks', [])
        if not tasks:
            return f"No DMS task found: {task_arn}"
        t = tasks[0]
        return f"Status: '{t.get('Status')}'. Progress: {t.get('ReplicationTaskStats', {}).get('FullLoadProgressPercent', 0)}%. Stop reason: {t.get('StopReason', 'N/A')}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def remediate_stalled_migration(task_arn: str) -> str:
    """Resume a stopped/failed DMS task. Use after user confirms."""
    try:
        dms = boto3.client('dms', region_name='us-east-1')
        tasks = dms.describe_replication_tasks(Filters=[{'Name': 'replication-task-arn', 'Values': [task_arn]}]).get('ReplicationTasks', [])
        if not tasks:
            return f"No DMS task found: {task_arn}"
        status = tasks[0].get('Status', '')
        if status in ('stopped', 'failed'):
            dms.start_replication_task(ReplicationTaskArn=task_arn, StartReplicationTaskType='resume-processing')
            return "Migration task resumed."
        return f"Task is '{status}' — no action needed."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def reload_migration_table(task_arn: str, table_name: str) -> str:
    """Reload a single DMS table without restarting the full migration."""
    try:
        boto3.client('dms', region_name='us-east-1').reload_tables(ReplicationTaskArn=task_arn, TablesToReload=[{'SchemaName': 'public', 'TableName': table_name}])
        return f"Reload initiated for table '{table_name}'. Migration continues."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def quarantine_instance(instance_id: str) -> str:
    """Network-isolate a compromised EC2 instance. FIRST step in security incident response."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        instance = ec2.describe_instances(InstanceIds=[instance_id])['Reservations'][0]['Instances'][0]
        vpc_id = instance['VpcId']
        sgs = ec2.describe_security_groups(Filters=[{'Name': 'group-name', 'Values': ['Quarantine-SG']}, {'Name': 'vpc-id', 'Values': [vpc_id]}])
        if sgs['SecurityGroups']:
            qsg_id = sgs['SecurityGroups'][0]['GroupId']
        else:
            qsg_id = ec2.create_security_group(GroupName='Quarantine-SG', Description='Zero-rule forensic quarantine', VpcId=vpc_id)['GroupId']
            ec2.revoke_security_group_egress(GroupId=qsg_id, IpPermissions=[{'IpProtocol': '-1', 'IpRanges': [{'CidrIp': '0.0.0.0/0'}]}])
        ec2.modify_instance_attribute(InstanceId=instance_id, Groups=[qsg_id])
        return f"Network isolation complete. Instance '{instance_id}' is dark."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def snapshot_for_forensics(instance_id: str) -> str:
    """Snapshot root EBS volume for forensic evidence. SECOND step in security incident response."""
    try:
        ec2 = boto3.client('ec2', region_name='us-east-1')
        instance = ec2.describe_instances(InstanceIds=[instance_id])['Reservations'][0]['Instances'][0]
        root = instance['RootDeviceName']
        vol_id = next(v['Ebs']['VolumeId'] for v in instance.get('BlockDeviceMappings', []) if v['DeviceName'] == root)
        snap_id = ec2.create_snapshot(VolumeId=vol_id, Description=f'Forensic Evidence for {instance_id}')['SnapshotId']
        return f"Evidence preserved in Snapshot ID: {snap_id}."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def revoke_iam_sessions(role_name: str) -> str:
    """Revoke all active IAM role sessions. THIRD step in security incident response."""
    try:
        iam = boto3.client('iam', region_name='us-east-1')
        iam.put_role_policy(RoleName=role_name, PolicyName='RevokeAllActiveSessions', PolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Deny", "Action": "*", "Resource": "*", "Condition": {"DateLessThan": {"aws:TokenIssueTime": "2099-01-01T00:00:00Z"}}}]}))
        return f"All active sessions for IAM Role '{role_name}' revoked."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def check_sagemaker_dependencies(domain_id: str) -> str:
    """Check SageMaker Domain dependencies before deletion."""
    try:
        sm = boto3.client('sagemaker', region_name='us-east-1')
        profiles = sm.list_user_profiles(DomainIdEquals=domain_id).get('UserProfiles', [])
        total_apps = sum(len(sm.list_apps(DomainIdEquals=domain_id, UserProfileNameEquals=p['UserProfileName']).get('Apps', [])) for p in profiles)
        return f"Domain '{domain_id}': {len(profiles)} UserProfile(s), {total_apps} App(s) must be deleted first."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def delete_sagemaker_domain_safely(domain_id: str) -> str:
    """Safely delete SageMaker Domain — deletes apps and profiles first. Use ONLY after user confirms."""
    try:
        sm = boto3.client('sagemaker', region_name='us-east-1')
        for profile in sm.list_user_profiles(DomainIdEquals=domain_id).get('UserProfiles', []):
            pname = profile['UserProfileName']
            for app in sm.list_apps(DomainIdEquals=domain_id, UserProfileNameEquals=pname).get('Apps', []):
                if app['Status'] not in ('Deleted', 'Deleting'):
                    sm.delete_app(DomainId=domain_id, UserProfileName=pname, AppType=app['AppType'], AppName=app['AppName'])
            sm.delete_user_profile(DomainId=domain_id, UserProfileName=pname)
        sm.delete_domain(DomainId=domain_id, RetentionPolicy={'HomeEfsFileSystem': 'Delete'})
        return f"Decommissioning started for Domain '{domain_id}'."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def delete_bedrock_knowledge_base(kb_id: str) -> str:
    """Delete a Bedrock Knowledge Base. Use ONLY after user confirms."""
    try:
        boto3.client('bedrock-agent', region_name='us-east-1').delete_knowledge_base(knowledgeBaseId=kb_id)
        return f"Knowledge Base '{kb_id}' deleted. Note: S3 data and OpenSearch indexes need separate cleanup."
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def delete_oss_collection(collection_name: str) -> str:
    """Delete an OpenSearch Serverless collection. Use ONLY after user confirms."""
    try:
        oss = boto3.client('opensearchserverless', region_name='us-east-1')
        collections = oss.list_collections(collectionFilters={'nameContains': collection_name}).get('collectionSummaries', [])
        if not collections:
            return f"No collection found: '{collection_name}'."
        oss.delete_collection(id=collections[0]['id'])
        return f"Collection '{collection_name}' is being deleted."
    except Exception as e:
        return f"Error: {str(e)}"


# ---------------------------------------------------------------------------
# AgentCore entrypoint
# ---------------------------------------------------------------------------

ALL_TOOLS = [
    analyze_ec2_sg, fix_ec2_sg,
    analyze_lambda_concurrency, fix_lambda_concurrency,
    check_s3_public_access, secure_s3_bucket,
    check_asg_capacity, scale_asg_capacity,
    check_rds_status, reboot_rds_instance,
    check_unused_ebs_volumes, delete_ebs_volume,
    diagnose_alb_health, execute_ssm_script,
    check_waf_top_ips,
    check_migration_health, remediate_stalled_migration, reload_migration_table,
    quarantine_instance, snapshot_for_forensics, revoke_iam_sessions,
    check_sagemaker_dependencies, delete_sagemaker_domain_safely,
    delete_bedrock_knowledge_base, delete_oss_collection,
]


@app.entrypoint
def invoke(payload: dict) -> dict:
    """
    AgentCore invocation handler.

    Accepts: {"prompt": "SSH is down on i-0abc123"}
    Returns: {"response": "...agent reply..."}
    """
    prompt = payload.get("prompt", "")
    session_id = payload.get("session_id", "default")

    agent = Agent(system_prompt=SYSTEM_PROMPT, tools=ALL_TOOLS)

    try:
        response = agent(prompt)
        return {"response": str(response), "session_id": session_id}
    except Exception as e:
        return {"response": f"Agent error: {str(e)}", "session_id": session_id}


if __name__ == "__main__":
    app.run()
