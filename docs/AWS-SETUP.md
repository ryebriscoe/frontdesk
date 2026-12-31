# AWS Setup

Every AWS step done by hand, in order, so task 2.1 can bring it into Terraform. If it is not here, it did not happen (`DESIGN.md` section 17).

**No account ID, email, or secret in this file.** `<ACCOUNT_ID>` and `<ALERT_EMAIL>` stand in for them. Everything is in `us-east-2` (Ohio) unless it says global.

---

## 1. Terraform state bucket (December 22, 2026)

Made in the S3 console, before the switch to CLI commands. Used from task 2.1. Empty until then.

| Setting | Value |
|---|---|
| Name | `frontdesk-tfstate-<ACCOUNT_ID>` |
| Region | `us-east-2` |
| Object ownership | Bucket owner enforced (ACLs off) |
| Block all public access | On, all four |
| Versioning | On |
| Encryption | SSE-S3 |
| Object Lock | Off |

## 2. $1 budget alert (December 30, 2026, global)

Emails Ariya when the month's actual cost goes over $1. It counts usage before credits, so credits cannot hide a problem. The email only warns. The kill switch in section 3 stops the API.

`budget.json`:

```json
{
  "BudgetName": "frontdesk-monthly",
  "BudgetLimit": { "Amount": "1", "Unit": "USD" },
  "TimeUnit": "MONTHLY",
  "BudgetType": "COST",
  "CostTypes": { "IncludeCredit": false, "IncludeRefund": false }
}
```

`alert.json`:

```json
[
  {
    "Notification": {
      "NotificationType": "ACTUAL",
      "ComparisonOperator": "GREATER_THAN",
      "Threshold": 100,
      "ThresholdType": "PERCENTAGE"
    },
    "Subscribers": [{ "SubscriptionType": "EMAIL", "Address": "<ALERT_EMAIL>" }]
  }
]
```

```
aws budgets create-budget --account-id <ACCOUNT_ID> --budget file://budget.json --notifications-with-subscribers file://alert.json
```

Check it:

```
aws budgets describe-budget --account-id <ACCOUNT_ID> --budget-name frontdesk-monthly
```

## 3. Kill switch (December 30, 2026)

Over $1, the budget posts to a topic, the topic runs a small function, and the function sets the API's limit to 0 copies. The API stops until Ariya turns it back on (`RUNBOOK.md`). The code is `infra/kill_switch/handler.py`. This `alert.json` is only the notification part of the one in section 2.

`topic-policy.json`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowBudgetsToPublish",
      "Effect": "Allow",
      "Principal": {
        "Service": "budgets.amazonaws.com"
      },
      "Action": "SNS:Publish",
      "Resource": "arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts",
      "Condition": {
        "StringEquals": {
          "aws:SourceAccount": "<ACCOUNT_ID>"
        },
        "ArnLike": {
          "aws:SourceArn": "arn:aws:budgets::<ACCOUNT_ID>:*"
        }
      }
    }
  ]
}
```

`trust.json`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

`permissions.json`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "WriteOwnLogs",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-2:<ACCOUNT_ID>:log-group:/aws/lambda/frontdesk-kill-switch:*"
    },
    {
      "Sid": "StopNamedFunctions",
      "Effect": "Allow",
      "Action": "lambda:PutFunctionConcurrency",
      "Resource": [
        "arn:aws:lambda:us-east-2:<ACCOUNT_ID>:function:frontdesk-api",
        "arn:aws:lambda:us-east-2:<ACCOUNT_ID>:function:frontdesk-worker"
      ]
    }
  ]
}
```

`environment.json`:

```json
{
  "Variables": {
    "FUNCTION_NAMES": "frontdesk-api,frontdesk-worker"
  }
}
```

`alert.json`:

```json
{
  "NotificationType": "ACTUAL",
  "ComparisonOperator": "GREATER_THAN",
  "Threshold": 100,
  "ThresholdType": "PERCENTAGE"
}
```

Make the zip, in `infra/kill_switch/`: `Compress-Archive handler.py kill_switch.zip`

```
aws sns create-topic --name frontdesk-budget-alerts
aws sns set-topic-attributes --topic-arn arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts --attribute-name Policy --attribute-value file://topic-policy.json
aws iam create-role --role-name frontdesk-kill-switch --assume-role-policy-document file://trust.json
aws iam put-role-policy --role-name frontdesk-kill-switch --policy-name kill-switch --policy-document file://permissions.json
aws logs create-log-group --log-group-name /aws/lambda/frontdesk-kill-switch
aws logs put-retention-policy --log-group-name /aws/lambda/frontdesk-kill-switch --retention-in-days 14
aws lambda create-function --function-name frontdesk-kill-switch --runtime python3.12 --architectures arm64 --handler handler.handler --timeout 30 --memory-size 128 --role arn:aws:iam::<ACCOUNT_ID>:role/frontdesk-kill-switch --environment file://environment.json --zip-file fileb://kill_switch.zip
aws lambda add-permission --function-name frontdesk-kill-switch --statement-id AllowBudgetTopic --action lambda:InvokeFunction --principal sns.amazonaws.com --source-arn arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts
aws sns subscribe --topic-arn arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts --protocol lambda --notification-endpoint arn:aws:lambda:us-east-2:<ACCOUNT_ID>:function:frontdesk-kill-switch
aws budgets create-subscriber --account-id <ACCOUNT_ID> --budget-name frontdesk-monthly --notification file://alert.json --subscriber SubscriptionType=SNS,Address=arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts
```

**Tested the same day** with a stand-in `frontdesk-api` that answered "ok". It has been deleted.

```
aws lambda create-function --function-name frontdesk-api --runtime python3.12 --architectures arm64 --handler test_api.handler --role arn:aws:iam::<ACCOUNT_ID>:role/frontdesk-kill-switch --zip-file fileb://test_api.zip
aws lambda invoke --function-name frontdesk-api before.json
aws sns publish --topic-arn arn:aws:sns:us-east-2:<ACCOUNT_ID>:frontdesk-budget-alerts --message test
aws lambda get-function-concurrency --function-name frontdesk-api
aws lambda invoke --function-name frontdesk-api during.json
aws lambda delete-function-concurrency --function-name frontdesk-api
aws lambda invoke --function-name frontdesk-api after.json
aws lambda delete-function --function-name frontdesk-api
```

- Result: it answered, then the limit went to 0 and the call was refused (`ReservedFunctionConcurrentInvocationLimitExceeded`), then it answered again
- Setting 0 works even with this account's limit of 10 at once
- **Not proven yet:** AWS Budgets posting to the topic by itself. The test message was sent by hand. Test it in 1.3 with a temporary budget.
