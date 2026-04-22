# CloudOps Agent — Tools Reference & Sample Invocations

All 25 tools follow the HITL workflow: the agent diagnoses first, asks for confirmation, then executes. Use these sample statements in the Streamlit Command Center (`app.py`) or via `agentcore invoke`.

---

## EC2 Security Group Tools

### analyze_ec2_sg
Inspects an EC2 instance's security group and lists all currently open inbound ports.

**When the agent uses it:** Automatically triggered when you report SSH, RDP, or any port connectivity issue.

**Sample statements:**
- `SSH is down on i-09a191464d139d778`
- `I can't connect to my EC2 instance i-0abc123def456 on port 443`
- `Port 8080 is unreachable on instance i-0abc123def456`

---

### fix_ec2_sg
Opens a specific TCP port on an EC2 instance's security group.

**When the agent uses it:** After `analyze_ec2_sg` confirms a port is missing and you confirm with "Yes".

**Sample flow:**
```
You:   "SSH is down on i-09a191464d139d778"
Agent: "Port 22 is missing. Should I open it?"
You:   "Yes"
Agent: "Port 22 opened on sg-abc123."
```

---

### quarantine_instance
Replaces an EC2 instance's security groups with a zero-rule Quarantine-SG, cutting off all network access.

**When the agent uses it:** Step 1 of the Forensic Isolation sequence when a security breach is reported.

**Sample statements:**
- `Instance i-0abc123 is compromised and making unauthorized API calls`
- `Security breach on i-0abc123, isolate it immediately`

---

### snapshot_for_forensics
Creates an EBS snapshot of an instance's root volume as forensic evidence.

**When the agent uses it:** Step 2 of the Forensic Isolation sequence, after quarantine.

**Sample flow:**
```
You:   "i-0abc123 is compromised"
Agent: "I'll perform Forensic Isolation:
        1. Network quarantine
        2. Disk snapshot
        3. IAM session revocation
        Shall I proceed?"
You:   "Yes"
Agent: "Network isolated. Snapshot snap-0abc created. Sessions revoked."
```

---

## Lambda Tools

### analyze_lambda_concurrency
Checks the reserved concurrency setting for a Lambda function.

**Sample statements:**
- `My Lambda function payment-processor is getting throttled`
- `Check concurrency limits on my-api-function`
- `Lambda throttling errors on order-handler`

---

### fix_lambda_concurrency
Sets the reserved concurrent executions for a Lambda function.

**Sample flow:**
```
You:   "Lambda throttling on payment-processor"
Agent: "Currently 10 reserved executions. Increase to how many?"
You:   "Set it to 500"
Agent: "Reserved concurrency set to 500."
```

---

## S3 Security Tools

### check_s3_public_access
Audits the Block Public Access settings on an S3 bucket.

**Sample statements:**
- `Is my S3 bucket my-company-data publicly accessible?`
- `Check if prod-uploads bucket is secure`
- `Audit public access settings on customer-files bucket`

---

### secure_s3_bucket
Enables all four Block Public Access settings on an S3 bucket.

**Sample flow:**
```
You:   "Check if prod-uploads is publicly accessible"
Agent: "BlockPublicAcls: False, BlockPublicPolicy: False. Should I block all public access?"
You:   "Yes, secure it"
Agent: "Full Public Access Block applied to prod-uploads."
```

---

## Auto Scaling Group Tools

### check_asg_capacity
Returns the current desired, min, and max capacity of an ASG.

**Sample statements:**
- `My website is slow under high traffic, check the ASG web-servers-asg`
- `What's the current capacity of api-servers-asg?`
- `We're getting hammered with traffic, check web-tier-asg`

---

### scale_asg_capacity
Sets a new desired instance count on an ASG.

**Sample flow:**
```
You:   "High traffic on web-servers-asg"
Agent: "Currently 3 instances (range 2-10). Increase to how many?"
You:   "Scale to 8"
Agent: "Desired capacity updated to 8."
```

---

## RDS Tools

### check_rds_status
Returns the status, engine type, and endpoint of an RDS instance.

**Sample statements:**
- `Database connection errors on prod-mysql-db`
- `My RDS instance prod-postgres is unresponsive`
- `Check the health of orders-db`

---

### reboot_rds_instance
Initiates a reboot of an RDS DB instance.

**Sample flow:**
```
You:   "prod-mysql-db is unresponsive"
Agent: "Status is 'incompatible-parameters'. Should I reboot it?"
You:   "Yes"
Agent: "Reboot initiated. Back online shortly."
```

---

## EBS Cost Optimization Tools

### check_unused_ebs_volumes
Scans for all unattached (available) EBS volumes across the account.

**Sample statements:**
- `Find unused EBS volumes to save costs`
- `What unattached disks do I have?`
- `Audit my EBS volumes for cost savings`

---

### delete_ebs_volume
Permanently deletes a specific unattached EBS volume.

**Sample flow:**
```
You:   "Find unused EBS volumes"
Agent: "Found 3: vol-0abc (20GiB), vol-0def (100GiB), vol-0ghi (50GiB). Which to delete?"
You:   "Delete vol-0abc"
Agent: "vol-0abc deleted. Cost savings initiated."
```

---

## ALB Health Tools

### diagnose_alb_health
Lists unhealthy targets in an ALB target group and their failure reasons.

**Sample statements:**
- `My website is showing 502 Bad Gateway errors, target group arn:aws:elasticloadbalancing:us-east-1:123:targetgroup/web-tg/abc`
- `Site is down, check target group arn:aws:elasticloadbalancing:...`
- `502 errors on my load balancer`

---

### execute_ssm_script
Runs a shell command on an EC2 instance via AWS Systems Manager.

**Sample flow:**
```
You:   "502 errors on my ALB"
Agent: "Instance i-0abc is unhealthy (health check failed). Should I restart Nginx?"
You:   "Yes, restart nginx on i-0abc"
Agent: "Command sent. Command ID: abc-123."
```

**Other commands you can ask it to run:**
- `Restart docker on i-0abc123`
- `Run df -h on i-0abc123 to check disk space`
- `Restart the application service on i-0abc123`

---

## WAF & DDoS Tools

### check_waf_top_ips
Samples the last hour of WAF requests and returns the top 3 source IPs by volume.

**Sample statements:**
- `We're getting a DDoS attack, check WAF ACL my-web-acl`
- `High traffic spike, who are the top IPs hitting my-api-acl?`
- `Potential DDoS on my-cloudfront-acl`

---

## IAM Tools

### revoke_iam_sessions
Attaches a Deny-All inline policy to an IAM role, immediately invalidating all active STS tokens.

**When the agent uses it:** Step 3 of the Forensic Isolation sequence.

**Sample statements:**
- `Revoke all sessions for IAM role CompromisedEC2Role`
- `The role DataPipelineRole has been compromised, revoke all its sessions`
- `Emergency: invalidate all tokens for role prod-app-role`

---

## DMS Migration Tools

### check_migration_health
Returns the status, progress percentage, and stop reason of a DMS replication task.

**Sample statements:**
- `My database migration is stalled, task ARN arn:aws:dms:us-east-1:123:task:abc`
- `DMS task seems stuck`
- `Data mismatch in migration task arn:aws:dms:...`

---

### remediate_stalled_migration
Resumes a stopped or failed DMS replication task.

**Sample flow:**
```
You:   "Migration task is stalled"
Agent: "Status: stopped, 67% complete. Should I resume it?"
You:   "Yes"
Agent: "Migration task resumed."
```

---

### reload_migration_table
Reloads a single table in a DMS migration without restarting the full task.

**Sample statements:**
- `The users table has a data mismatch in my migration, reload just that table`
- `Reload the orders table in migration task arn:aws:dms:... without restarting everything`

---

## SageMaker Tools

### check_sagemaker_dependencies
Lists active UserProfiles and Apps in a SageMaker Domain before deletion.

**Sample statements:**
- `I want to delete SageMaker domain d-abc123, what needs to be cleaned up first?`
- `Check dependencies before deleting domain d-abc123`

---

### delete_sagemaker_domain_safely
Deletes all Apps and UserProfiles in a SageMaker Domain, then deletes the Domain itself.

**Sample flow:**
```
You:   "Delete SageMaker domain d-abc123"
Agent: "Found 3 UserProfiles and 5 Apps. Should I delete them all and then the domain?"
You:   "Yes, proceed"
Agent: "Decommissioning sequence started for domain d-abc123."
```

---

## Bedrock & OpenSearch Cleanup Tools

### delete_bedrock_knowledge_base
Deletes a Bedrock Knowledge Base.

**Sample statements:**
- `Delete Bedrock Knowledge Base Z821BIZJ9U`
- `Remove the knowledge base we no longer need, ID: abc123`

---

### delete_oss_collection
Deletes an OpenSearch Serverless collection by name.

**Sample statements:**
- `Delete OpenSearch Serverless collection cloudops-vectors`
- `Remove the OSS collection my-kb-index`

---

## How to Invoke via CLI

```powershell
# PowerShell — no spaces in prompt value
agentcore invoke '{"prompt":"SSHdownoni-09a191464d139d778"}'

# With session continuity for HITL (session ID must be 33+ chars)
agentcore invoke --session-id "a1b2c3d4-e5f6-7890-abcd-ef1234567890" '{"prompt":"SSHdownoni-09a191464d139d778"}'
agentcore invoke --session-id "a1b2c3d4-e5f6-7890-abcd-ef1234567890" '{"prompt":"Yes"}'
```

## How to Invoke via Streamlit UI

Type naturally in the chat box in `app.py`. The agent understands natural language — describe the problem and it selects the right tool automatically.

Examples:
- `SSH is down on i-09a191464d139d778`
- `My Lambda is throttling`
- `Check if my S3 bucket prod-data is public`
- `We're getting DDoSed`
- `Instance i-0abc123 is hacked`
- `Find unused EBS volumes`
- `My website is showing 502 errors`
