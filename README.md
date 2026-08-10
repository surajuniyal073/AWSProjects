# AWS Bedrock Agent: AWS Billing Chatbot

This project provides a ready-to-use action group Lambda for an **Amazon Bedrock Agent** that answers AWS billing questions (for example: "What did I spend this month?" or "Top 5 services by cost last month").

## What this solution does

- Creates a Bedrock Agent configured with billing-focused instructions.
- Connects the agent to a Lambda action group function.
- Uses AWS Cost Explorer (`ce:GetCostAndUsage`) to fetch billing data.
- Returns structured cost summaries that the agent can turn into natural language responses.

## Architecture

1. User asks a billing question in your app/chat UI.
2. Bedrock Agent decides to call `getBillingDetails`.
3. Action Group Lambda queries Cost Explorer.
4. Lambda returns totals + service breakdown.
5. Agent responds conversationally.

## Prerequisites

- AWS account with Bedrock Agents enabled in your region.
- IAM permissions to create/use:
  - Bedrock Agents
  - Lambda
  - IAM roles/policies
  - Cost Explorer API
- Cost Explorer enabled in the billing console.

## Files in this repo

- `billing_action_group_lambda.py` – Lambda function for the action group.
- `agent_instructions.md` – Suggested Bedrock Agent instructions.

## 1) Deploy the Lambda action group function

Create a Lambda (Python 3.12 recommended) and upload `billing_action_group_lambda.py`.

Set a handler of:

```text
billing_action_group_lambda.lambda_handler
```

### IAM policy for the Lambda role

Attach at least this policy (scope down as needed):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ce:GetCostAndUsage"
      ],
      "Resource": "*"
    }
  ]
}
```

> Note: Cost Explorer is a global endpoint, but API calls are typically made with `us-east-1` in SDK examples.

## 2) Create the Bedrock Agent

In **Amazon Bedrock Console → Agents → Create Agent**:

- Agent name: `billing-chatbot-agent`
- Foundation model: choose one available in your account.
- Instructions: copy from `agent_instructions.md`.

## 3) Add an Action Group

Create an action group in the agent:

- Action group name: `billing-actions`
- Action group type: Lambda
- Lambda: select your deployed function

Define one function schema:

- Function name: `getBillingDetails`
- Description: Retrieve AWS billing summary and top services by cost.
- Parameters:
  - `start_date` (string, required, format `YYYY-MM-DD`)
  - `end_date` (string, required, format `YYYY-MM-DD`)
  - `granularity` (string, optional: `DAILY` | `MONTHLY`, default `MONTHLY`)
  - `metric` (string, optional, default `UnblendedCost`)

## 4) Grant Bedrock permission to invoke Lambda

Add Lambda resource-based permission allowing the Bedrock agent service principal and your agent ARN. If you configure in console, this is typically handled automatically.

## 5) Test prompts

Use Bedrock Agent test console with prompts such as:

- "What is my total AWS bill from 2026-04-01 to 2026-04-25?"
- "Show top services by spend for last month."
- "Give daily AWS costs from 2026-04-01 to 2026-04-25."

## Notes and best practices

- Return currency and period boundaries in responses.
- Keep date ranges explicit (avoid ambiguity around "this month").
- For production, add:
  - Caching for repeated ranges
  - Guardrails for allowed date windows
  - CloudWatch alarms and structured logs
  - Authentication/authorization in your chat app
